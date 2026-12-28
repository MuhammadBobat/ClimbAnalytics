"""Score the app's output against the author's labels of their own clips (labelling job 6). EXPLORATORY.

COUNTS AND RATES ONLY. This script sets no pass level and chooses no threshold: whether a result passes is decided in a
separate protocol file that the author freezes before scoring (DECISIONS.md D-087, D-095). The tIoU >= 0.5 count is
reported beside the main count and is not part of any pass rule.

Inputs
  --labels   evaluation/labels/own_clips_v0.json (the author's labels; the format of D-095)
  --guesses  a folder of system-output files, one per clip (app/tools/export_guesses.py writes them; the labelling page's
             "Show the system's guess" shows the same object)
Which labelling of a clip is scored: --which latest (default), first, or a labelling id such as L1. --self compares the
first and the latest labelling of every clip labelled more than once (the author's own consistency; the first is the
reference).

What is counted (D-095; no literature source for the counting rules, engineering choices, validate empirically)
  Contacts. A labelled contact and a detected contact OVERLAP when they have the same limb (left/right hand/foot; the app's
  wrist and ankle points stand for them, D-016), the same hold, and time ranges with tIoU above 0 (D-014). Per labelled
  contact: hit (at least one overlapping detection), missed (none), split (two or more). Per detected contact: correct
  (at least one overlapping label), extra (none), merged (two or more). One-to-one: a label with exactly one overlapping
  detection that overlaps only that label. tIoU >= 0.5: labels with at least one overlapping detection at tIoU >= 0.5.
  Reported for all limbs, hands only and feet only.
  Hold identity. When the label and the app used the same hold layout (same fingerprint) the hold ids are compared. When
  not, the labelled hold's centroid is placed in the app's layout (the smallest polygon that contains it); a labelled
  hold that lands in no polygon cannot match and is counted in `label_hold_not_in_app_layout` (and as missed).
  Move count. Hand moves numbered by the move builder (moves.py, D-072, D-073, default settings), run on the labelled
  contacts and on the app's contacts alike; difference = app minus label, per clip.
  Start and end. Error = app minus label, in seconds, signed, for each start and end the app gives (hold-based, D-088;
  the pose-only draft, kept hidden in the review).
  Pauses. The same event counts as contacts, without limb or hold, against the app's hold-based pauses if present, else
  against the pose-only hips-still spans (named in the output).
Anything the app or the label does not have is "not_available" or "not_labelled" and is left out of the pooled counts
(the number of clips left out is reported). Nothing is guessed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

SCHEMA = "climbanalytics.system_output.v1"
LIMB_TO_POINT = {"left_hand": "left_wrist", "right_hand": "right_wrist", "left_foot": "left_ankle", "right_foot": "right_ankle"}
POINT_TO_LIMB = {v: k for k, v in LIMB_TO_POINT.items()}
HANDS, FEET = ("left_hand", "right_hand"), ("left_foot", "right_foot")
NOTE = ("Exploratory. Counts and rates only: no pass level and no threshold is set here; pass rules live in a separate "
        "protocol file frozen before scoring (D-087, D-095). tIoU >= 0.5 is reported but is not part of any pass rule.")



# ------------------------------------------------------------------------------------------------ climber corrections
CORRECTION_KIND = "climber_correction"      # app/backend/corrections.py marks every corrections file with this kind (job 7)


def is_climber_correction(obj) -> bool:
    """True for a climber's own correction (the app's corrections.json, or anything carrying its marker). Corrections are
    NEVER labels and never system output (D-090): the scorer refuses them."""
    return isinstance(obj, dict) and (obj.get("kind") == CORRECTION_KIND or obj.get("not_a_label") is True
                                      or str(obj.get("schema", "")).startswith("climbanalytics.climber_corrections"))


def refuse_corrections(*objs) -> None:
    for o in objs:
        if is_climber_correction(o):
            raise ValueError("a climber correction was given where a label or a system output was expected; corrections "
                             "are never labels (D-090)")

# ------------------------------------------------------------------------------------------------ intervals

def tiou(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Temporal IoU |A and B| / |A or B| of two [start, end] intervals in seconds (D-014). 0 when they do not overlap."""
    inter = min(a[1], b[1]) - max(a[0], b[0])
    if inter <= 0:
        return 0.0
    union = max(a[1], b[1]) - min(a[0], b[0])
    return inter / union if union > 0 else 0.0


def _rate(k: int, n: int) -> float | None:
    return None if n == 0 else k / n


def match_events(labels: list[dict], system: list[dict], key=None) -> dict:
    """Counts of hit / missed / split (label side), correct / extra / merged (app side), one-to-one, tIoU >= 0.5.
    Each event is {'start_s', 'end_s', ...}; `key(e)` must be equal for two events to overlap (None: always equal).
    Also returns per-event tags (same order as the inputs), for the labelling page."""
    same = (lambda l, s: True) if key is None else (lambda l, s: key(l) is not None and key(l) == key(s))  # noqa: E731
    lab_hits = [[j for j, s in enumerate(system)
                 if same(l, s) and tiou((l["start_s"], l["end_s"]), (s["start_s"], s["end_s"])) > 0] for l in labels]
    sys_hits = [[i for i, l in enumerate(labels) if j in lab_hits[i]] for j in range(len(system))]
    one_to_one = sum(1 for i, hs in enumerate(lab_hits) if len(hs) == 1 and len(sys_hits[hs[0]]) == 1)
    t05 = sum(1 for i, hs in enumerate(lab_hits)
              if any(tiou((labels[i]["start_s"], labels[i]["end_s"]), (system[j]["start_s"], system[j]["end_s"])) >= 0.5 for j in hs))
    nl, ns = len(labels), len(system)
    hit = sum(1 for hs in lab_hits if hs)
    split = sum(1 for hs in lab_hits if len(hs) >= 2)
    correct = sum(1 for hs in sys_hits if hs)
    merged = sum(1 for hs in sys_hits if len(hs) >= 2)
    counts = {"n_labelled": nl, "n_app": ns, "hit": hit, "missed": nl - hit, "split": split,
              "split_app_pieces": sum(len(hs) for hs in lab_hits if len(hs) >= 2), "correct": correct, "extra": ns - correct,
              "merged": merged, "one_to_one": one_to_one, "tiou_0_5": t05}
    rates = {"hit_of_labelled": _rate(hit, nl), "missed_of_labelled": _rate(nl - hit, nl), "split_of_labelled": _rate(split, nl),
             "correct_of_app": _rate(correct, ns), "extra_of_app": _rate(ns - correct, ns), "merged_of_app": _rate(merged, ns),
             "one_to_one_of_labelled": _rate(one_to_one, nl), "tiou_0_5_of_labelled": _rate(t05, nl)}
    tag_l = ["missed" if not hs else "split" if len(hs) >= 2 else "hit" for hs in lab_hits]
    tag_s = ["extra" if not hs else "merged" if len(hs) >= 2 else "correct" for hs in sys_hits]
    return {"counts": counts, "rates": rates, "label_tags": tag_l, "app_tags": tag_s}


def add_counts(parts: list[dict]) -> dict:
    """Pool the counts of several match_events results and recompute the rates from the pooled counts."""
    keys = ["n_labelled", "n_app", "hit", "missed", "split", "split_app_pieces", "correct", "extra", "merged", "one_to_one", "tiou_0_5"]
    c = {k: sum(p["counts"][k] for p in parts) for k in keys}
    nl, ns = c["n_labelled"], c["n_app"]
    r = {"hit_of_labelled": _rate(c["hit"], nl), "missed_of_labelled": _rate(c["missed"], nl), "split_of_labelled": _rate(c["split"], nl),
         "correct_of_app": _rate(c["correct"], ns), "extra_of_app": _rate(c["extra"], ns), "merged_of_app": _rate(c["merged"], ns),
         "one_to_one_of_labelled": _rate(c["one_to_one"], nl), "tiou_0_5_of_labelled": _rate(c["tiou_0_5"], nl)}
    return {"counts": c, "rates": r}


# ------------------------------------------------------------------------------------------------ holds

def _inside(pt, poly) -> bool:
    """Ray casting; a point on an edge may fall either way (mechanical)."""
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _area(poly) -> float:
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))) / 2


def app_hold_for_label(contact: dict, label_layout: dict | None, app_layout: dict | None) -> int | None:
    """The app-layout hold id that a labelled contact's hold corresponds to, or None (D-095 'Hold identity')."""
    if not app_layout or app_layout.get("status") != "ok":
        return None
    if label_layout and label_layout.get("fingerprint") and label_layout.get("fingerprint") == app_layout.get("fingerprint"):
        return contact.get("hold_id")
    pt = contact.get("hold_centroid")
    if not pt:
        return None
    best = None
    for hd in app_layout.get("holds", []):
        if hd.get("class") == "descent_hold" or len(hd.get("polygon") or []) < 3:
            continue
        if _inside(pt, hd["polygon"]):
            a = _area(hd["polygon"])
            if best is None or a < best[0]:
                best = (a, hd["id"])
    return None if best is None else best[1]


# ------------------------------------------------------------------------------------------------ moves (D-072, D-073)

def build_movelist(contacts: list[dict], fps: float, n_frames: int, unknown: dict | None = None):
    """The move builder (moves.py, default settings) on contact intervals; returns moves.MoveList. Shared by the scorer, the
    labelling page's guess and the app's Moves tab (job 7), so all three number the same moves.
    contacts: [{'limb': 'left_hand'.., 'hold_id', 'hold_class' ('hold' | 'volume'), 'start_s', 'end_s'}; app contacts may
    also carry 'start_frame', 'end_frame' (used as given)]. unknown: {limb: [[first, last], ...]} frame runs where the
    limb's point has no position (tier 3 or unavailable); never bridged (D-073 item 2). Labels have none."""
    import moves as mv
    from hold_contact import ContactEvent, FrameContact
    n = int(n_frames)
    ts = [i / fps for i in range(n)]
    timeline = {p: [FrameContact(None, "observed") for _ in range(n)] for p in POINT_TO_LIMB}
    for limb, runs in (unknown or {}).items():
        for a, b in runs:
            for i in range(max(0, a), min(n - 1, b) + 1):
                timeline[LIMB_TO_POINT[limb]][i] = FrameContact(None, "unknown", "unavailable")
    events = []
    for c in contacts:
        p = LIMB_TO_POINT[c["limb"]]
        if "start_frame" in c and "end_frame" in c:
            a, b = int(c["start_frame"]), int(c["end_frame"])
        else:
            a = max(0, min(n - 1, int(round(c["start_s"] * fps))))
            b = max(a, min(n - 1, int(math.ceil(c["end_s"] * fps - 1e-9)) - 1))
        for i in range(a, b + 1):
            timeline[p][i] = FrameContact(int(c["hold_id"]), "observed")
        end_t = ts[b + 1] if b + 1 < n else ts[b] + 1 / fps
        events.append(ContactEvent(int(c["hold_id"]), p, c.get("hold_class") or "hold", a, b, ts[a], end_t - ts[a], "observed"))
    events.sort(key=lambda e: (e.start_frame, e.limb))
    return mv.build_moves(events, timeline, ts)


def finish_of(ml, route: dict | None) -> dict:
    """moves.reached_the_top_hold on route {'holds': [{'id', 'class', 'centroid'}], 'route_hold_ids': [...]}."""
    from types import SimpleNamespace
    import moves as mv
    if not (route and route.get("route_hold_ids")):
        return {"status": "no_route", "time_s": None, "hold_id": None}
    lay = [SimpleNamespace(hold_id=h["id"], class_name=h.get("class", "hold"), centroid=tuple(h["centroid"]))
           for h in route.get("holds", []) if h.get("centroid")]
    return mv.reached_the_top_hold(ml, lay, list(route["route_hold_ids"]))


def derive_from_contacts(contacts: list[dict], fps: float, n_frames: int, unknown: dict | None = None,
                         route: dict | None = None) -> dict:
    """Run the move builder (moves.py, default settings) on contact intervals (build_movelist).
    route: {'holds': [{'id', 'class', 'centroid'}], 'route_hold_ids': [...]} gives the finish (moves.reached_the_top_hold).
    Returns {'hand_moves' (numbered), 'climb_start_s', 'first_movement_s', 'finish', 'settings'}."""
    ml = build_movelist(contacts, fps, n_frames, unknown)
    finish = finish_of(ml, route)
    return {"hand_moves": sum(1 for r in ml.rows if r.number is not None),
            "climb_start_s": ml.climb_start.get("time_s"), "climb_start_status": ml.climb_start.get("status"),
            "first_movement_s": ml.first_movement.get("release_s"), "finish": finish, "settings": ml.settings}


# ------------------------------------------------------------------------------------------------ labels

def labellings_of(entry: dict) -> list[dict]:
    """The labellings of one clip entry: the D-095 'labellings' list, else the v0 clip-level start and end as one
    legacy labelling (no contacts or pause intervals were labelled in v0; its pause judgements are not intervals)."""
    if entry.get("labellings"):
        return entry["labellings"]
    if entry.get("start_s") is not None or entry.get("end_s") is not None:
        return [{"id": "v0", "legacy": True, "start_s": entry.get("start_s"), "end_s": entry.get("end_s"),
                 "contacts": None, "pauses": None, "layout": None}]
    return []


def pick(labs: list[dict], which: str) -> dict | None:
    if not labs:
        return None
    if which == "latest":
        return labs[-1]
    if which == "first":
        return labs[0]
    return next((l for l in labs if l.get("id") == which), None)


# ------------------------------------------------------------------------------------------------ one clip

def _times(label: dict, guess: dict) -> dict:
    out = {}
    for what in ("start", "end"):
        lab = label.get(f"{what}_s")
        res = {"label_s": lab, "app": {}}
        for src, v in ((guess.get(what) or {}).items()):
            if src == "pose_only_draft" and what == "end":
                for k, e in (v.get("ends") or {}).items():
                    res["app"][f"pose_only_draft_{k}"] = _err(lab, e)
            else:
                res["app"][src] = _err(lab, v.get("t_s") if v.get("status") == "ok" else None, v.get("status"))
        out[what] = res
    return out


def _err(lab, app_t, status=None) -> dict:
    if app_t is None:
        return {"status": status if status and status != "ok" else "not_available", "app_s": None, "error_s": None}
    if lab is None:
        return {"status": "not_labelled", "app_s": app_t, "error_s": None}
    return {"status": "ok", "app_s": app_t, "error_s": round(app_t - lab, 3), "abs_error_s": round(abs(app_t - lab), 3)}


def score_clip(label: dict, guess: dict, fps: float | None = None, n_frames: int | None = None) -> dict:
    """Everything above for one clip. `label` is one labelling; `guess` is the app's output for the clip, or a second
    labelling turned into the same shape (labelling_as_guess) for --self."""
    refuse_corrections(label, guess)
    fps = fps or guess.get("fps") or label.get("fps")
    n_frames = n_frames or guess.get("n_frames") or label.get("n_frames")
    out = {"labelling": label.get("id"), "times": _times(label, guess)}
    # contacts
    gc = guess.get("contacts") or {}
    if label.get("contacts") is None:
        out["contacts"] = {"status": "not_labelled"}
    elif gc.get("status") != "ok":
        out["contacts"] = {"status": "not_available", "reason": gc.get("reason")}
    else:
        lay = guess.get("layout")
        mapped = [dict(c, app_hold=app_hold_for_label(c, label.get("layout"), lay)) for c in label["contacts"]]
        not_in = sum(1 for c in mapped if c["app_hold"] is None)
        app = [dict(e, app_hold=e["hold_id"]) for e in gc.get("events", [])]
        key = lambda e: None if e.get("app_hold") is None else (e["limb"], e["app_hold"])  # noqa: E731
        groups = {}
        for name, limbs in (("all", HANDS + FEET), ("hands", HANDS), ("feet", FEET)):
            m = match_events([c for c in mapped if c["limb"] in limbs], [e for e in app if e["limb"] in limbs], key)
            groups[name] = {"counts": m["counts"], "rates": m["rates"]}
        tags = match_events(mapped, app, key)
        out["contacts"] = {"status": "ok", "groups": groups, "label_hold_not_in_app_layout": not_in,
                           "same_layout": bool(lay and label.get("layout") and lay.get("fingerprint") == label["layout"].get("fingerprint")),
                           "label_tags": tags["label_tags"], "app_tags": tags["app_tags"]}
    # moves
    gm = guess.get("moves") or {}
    if label.get("contacts") is None:
        out["moves"] = {"status": "not_labelled"}
    elif gm.get("status") != "ok" or fps is None or n_frames is None:
        out["moves"] = {"status": "not_available", "reason": gm.get("reason")}
    else:
        lab_m = derive_from_contacts(label["contacts"], fps, n_frames)["hand_moves"]
        out["moves"] = {"status": "ok", "label_hand_moves": lab_m, "app_hand_moves": gm["hand_moves"], "difference": gm["hand_moves"] - lab_m}
    # pauses
    gp = guess.get("pauses") or {}
    src = "hold_based" if (gp.get("hold_based") or {}).get("status") == "ok" else "hips_still_spans"
    sp = gp.get(src) or {}
    if label.get("pauses") is None:
        out["pauses"] = {"status": "not_labelled"}
    elif sp.get("status") != "ok":
        out["pauses"] = {"status": "not_available", "source": src}
    else:
        m = match_events(label["pauses"], sp.get("spans", []))
        out["pauses"] = {"status": "ok", "source": src, "counts": m["counts"], "rates": m["rates"],
                         "label_tags": m["label_tags"], "app_tags": m["app_tags"]}
    return out


def labelling_as_guess(lab: dict) -> dict:
    """A second labelling in the shape of a system-output file (for --self)."""
    ok = lambda v: {"status": "ok" if v is not None else "not_labelled", "t_s": v}  # noqa: E731
    c = lab.get("contacts")
    return {"schema": SCHEMA, "fps": lab.get("fps"), "n_frames": lab.get("n_frames"),
            "start": {"label": ok(lab.get("start_s"))}, "end": {"label": ok(lab.get("end_s"))},
            "contacts": {"status": "ok" if c is not None else "not_labelled",
                         "events": [dict(x) for x in c] if c is not None else []},
            "moves": {"status": "ok" if c is not None and lab.get("fps") and lab.get("n_frames") else "not_labelled",
                      "hand_moves": derive_from_contacts(c, lab["fps"], lab["n_frames"])["hand_moves"]
                      if c is not None and lab.get("fps") and lab.get("n_frames") else None},
            "pauses": {"hips_still_spans": {"status": "ok" if lab.get("pauses") is not None else "not_labelled",
                                            "spans": lab.get("pauses") or []}},
            "layout": {"status": "ok", "fingerprint": (lab.get("layout") or {}).get("fingerprint"), "holds": []}}


# ------------------------------------------------------------------------------------------------ all clips

def _strip(r: dict) -> dict:
    """Per-clip result without the per-event tags (the tags are for the labelling page)."""
    r = json.loads(json.dumps(r))
    for k in ("contacts", "pauses"):
        if isinstance(r.get(k), dict):
            r[k].pop("label_tags", None)
            r[k].pop("app_tags", None)
    return r


def score_all(labels_doc: dict, guesses: dict[str, dict], which: str = "latest", self_check: bool = False) -> dict:
    refuse_corrections(labels_doc)
    clips, pooled_c, pooled_p, move_diffs, times, left_out = [], {"all": [], "hands": [], "feet": []}, [], [], {}, {}
    for entry in labels_doc.get("clips", []):
        refuse_corrections(entry)
        name = entry.get("clip")
        labs = labellings_of(entry)
        if self_check:
            if len(labs) < 2:
                continue
            ref, other = labs[0], labs[-1]
            r = score_clip(ref, labelling_as_guess(other), ref.get("fps"), ref.get("n_frames"))
            r["compared"] = f"{ref.get('id')} (reference) against {other.get('id')}"
        else:
            lab = pick(labs, which)
            if lab is None:
                continue
            g = guesses.get(name)
            if g is None:
                left_out[name] = "no app output file"
                continue
            r = score_clip(lab, g)
        r["clip"] = name
        clips.append(r)
        if r["contacts"].get("status") == "ok":
            for k in pooled_c:
                pooled_c[k].append(r["contacts"]["groups"][k])
        if r["pauses"].get("status") == "ok":
            pooled_p.append(r["pauses"])
        if r["moves"].get("status") == "ok":
            move_diffs.append({"clip": name, "difference": r["moves"]["difference"]})
        for what in ("start", "end"):
            for src, e in r["times"][what]["app"].items():
                if e.get("error_s") is not None:
                    times.setdefault(f"{what}:{src}", []).append({"clip": name, "error_s": e["error_s"]})
    counted = lambda key: sum(1 for c in clips if c[key].get("status") == "ok")  # noqa: E731
    return {"note": NOTE, "mode": "self (first labelling against the latest)" if self_check else f"labels ({which}) against the app",
            "clips": [_strip(c) for c in clips], "left_out": left_out,
            "pooled": {"contacts": {k: add_counts(v) if v else None for k, v in pooled_c.items()},
                       "contacts_clips_counted": counted("contacts"),
                       "pauses": add_counts(pooled_p) if pooled_p else None, "pauses_clips_counted": counted("pauses"),
                       "moves_difference_per_clip": move_diffs, "time_errors_s": times}}


def load_guesses(folder: Path) -> dict[str, dict]:
    out = {}
    for p in sorted(Path(folder).glob("*.json")):
        g = json.loads(p.read_text())
        if is_climber_correction(g):
            print(f"skipped {p.name}: a climber correction, never a label or a system output (D-090)", file=sys.stderr)
            continue
        if g.get("schema") == SCHEMA and g.get("clip"):
            out[g["clip"]] = g
    return out


def text_table(res: dict) -> str:
    lines = [res["note"], f"Mode: {res['mode']}", ""]
    for c in res["clips"]:
        lines.append(f"{c['clip']}  (labelling {c['labelling']})")
        for what in ("start", "end"):
            t = c["times"][what]
            parts = [f"{src} {e['error_s']:+.3f} s" if e.get("error_s") is not None else f"{src} {e['status']}" for src, e in t["app"].items()]
            lines.append(f"  {what}: label {t['label_s']}; app minus label: " + ("; ".join(parts) or "no app value"))
        ct = c["contacts"]
        if ct.get("status") == "ok":
            for g in ("all", "hands", "feet"):
                k = ct["groups"][g]["counts"]
                lines.append(f"  contacts {g}: labelled {k['n_labelled']}, app {k['n_app']}; hit {k['hit']}, missed {k['missed']}, "
                             f"split {k['split']}; correct {k['correct']}, extra {k['extra']}, merged {k['merged']}; "
                             f"one-to-one {k['one_to_one']}; tIoU>=0.5 {k['tiou_0_5']}")
            lines.append(f"  labelled holds not in the app's layout: {ct['label_hold_not_in_app_layout']}")
        else:
            lines.append(f"  contacts: {ct['status']}")
        mv = c["moves"]
        lines.append(f"  hand moves: label {mv['label_hand_moves']}, app {mv['app_hand_moves']}, difference {mv['difference']:+d}"
                     if mv.get("status") == "ok" else f"  hand moves: {mv['status']}")
        p = c["pauses"]
        lines.append(f"  pauses ({p.get('source')}): " + (", ".join(f"{k} {v}" for k, v in p["counts"].items()) if p.get("status") == "ok" else p["status"]))
    if res["left_out"]:
        lines.append("")
        lines += [f"left out: {k} ({v})" for k, v in res["left_out"].items()]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", type=Path, default=REPO / "evaluation" / "labels" / "own_clips_v0.json")
    ap.add_argument("--guesses", type=Path, help="folder of system-output files (app/tools/export_guesses.py)")
    ap.add_argument("--which", default="latest", help="latest | first | a labelling id such as L1")
    ap.add_argument("--self", dest="self_check", action="store_true", help="first labelling against the latest, per clip")
    ap.add_argument("--out", type=Path, help="write the full result as JSON here")
    a = ap.parse_args(argv)
    if not a.self_check and not a.guesses:
        ap.error("--guesses is required unless --self is given")
    doc = json.loads(a.labels.read_text())
    res = score_all(doc, {} if a.self_check else load_guesses(a.guesses), a.which, a.self_check)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, indent=1))
    print(text_table(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
