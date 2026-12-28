"""Climber corrections and the Moves tab (job 7; CONTRACT.md 0.8.0, section 13). EXPLORATORY. DECISIONS.md D-090, D-097.

The climber can correct three things: the climb start and end (`window`), which holds are the route (`route`) and the
move list (`moves`: add, remove or merge moves; never single contacts). Corrections are stored in <clip>/corrections.json,
apart from the system output, and every corrections file carries kind "climber_correction" and not_a_label true.

NEVER A LABEL (D-090). validation/score_own_labels.py refuses anything with that marker, and the labelling page's guess
(labelling.system_guess) never reads this file. The system's own files (frames.csv, measures.json, contacts.csv,
route.json, holds.json) are never changed by a correction, so the climber can always go back to the app's version.

What is recalculated, with the light steps only (pose is never re-run; D-097):
  window  the frozen measure chain on frames START..END of frames.csv (rechain.py, the same calls as the draft climb
          window, OD-25); and, when the hold layer ran, the climb start used to number the hand moves and find the first
          movement. ui-tidy-1228 (D-098, superseding D-097 item 1): these window measures ARE the headline numbers while the
          window is saved (headline.py decides the basis); measures.json, the whole clip, is never changed.
  route   the top route hold and whether both hands reached it (moves.reached_the_top_hold, D-072 item 9).
  moves   the edited rows, their numbers, the count of numbered hand moves and the first movement (moves.first_movement).
Move numbering after an edit repeats the rule moves.py uses (D-073 item 4: hand moves in time order, those that complete
at or before the climb start are not numbered); moves.py itself is not changed and is only read through its output.

Hold-based output (the Moves tab, route and move corrections) is shown only when the Settings switch
`show_hold_results` is on ("for testing", exploratory, unvalidated) and stays off for normal use until the hold check
passes (D-087, evaluation/protocol/hold_check_protocol.md). It is never in the PDF.
"""
from __future__ import annotations

import csv
import io
import math
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from . import holds_route, paths, rechain

SCHEMA = "climbanalytics.climber_corrections.v1"
KIND = "climber_correction"
FILE = holds_route.CORRECTIONS_FILE
PARTS = ("window", "route", "moves")
NOTE = ("Made by the climber in the app to correct the app's output. Never an accuracy label: the label scorer and the "
        "labelling page never read it (DECISIONS.md D-090).")
CORRECTED_TEXT = "corrected by you"
HOLD_SWITCH = "show_hold_results"
SWITCH_OFF = ("Hold-based results are switched off. They stay off for normal use until the hold check passes. To test "
              "them, turn on \"Show hold-based results (for testing)\" in Settings.")
NO_HOLDS = ("The hold layer did not run for this clip (its five settings are unset), so the app has no holds, contacts or "
            "moves for it.")
LIMB_NAME = {"left_wrist": "Left hand", "right_wrist": "Right hand", "left_ankle": "Left foot", "right_ankle": "Right foot"}
POINT_OF = {"left_hand": "left_wrist", "right_hand": "right_wrist", "left_foot": "left_ankle", "right_foot": "right_ankle"}
HANDS = ("left_wrist", "right_wrist")
# the reliability column: one short text per flag of moves.py that says the row rests on less certain data
RELIABILITY = {"lower_reliability_ankle_point": "Lower reliability: the foot point is the ankle",
               "filled_keypoints": "Partly filled across a gap",
               "unknown_in_flight": "Not seen during the reach"}
UNKNOWN_GAP_TEXT = "Not seen: the app does not know if it let go"
TOL = 1e-9


class CorrectionError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------------------------------------ storage

def empty_doc(clip_id: str | None = None) -> dict:
    return {"schema": SCHEMA, "kind": KIND, "not_a_label": True, "note": NOTE, "clip_id": clip_id, "created_at": _now(),
            "updated_at": None, "window": None, "route": None, "moves": None, "history": []}


def load(clip_dir: Path) -> dict | None:
    """corrections.json, or None. A route correction written before 0.8.0 (route_correction.json) is read as the route part."""
    clip_dir = Path(clip_dir)
    p = clip_dir / FILE
    doc = paths.load_json(p) if p.exists() else None
    legacy = clip_dir / holds_route.LEGACY_ROUTE_FILE
    if legacy.exists() and (doc is None or doc.get("route") is None):
        doc = doc or empty_doc(clip_dir.name)
        old = paths.load_json(legacy)
        doc["route"] = {k: old.get(k) for k in ("add", "remove", "start_holds")}
    return doc


def is_corrected(doc: dict | None) -> list[str]:
    return [k for k in PARTS if doc and doc.get(k) is not None]


def save_part(clip_dir: Path, part: str, value) -> dict:
    """Set (value) or clear (None) one part, keep the history of every change (before and after), write atomically."""
    clip_dir = Path(clip_dir)
    doc = load(clip_dir) or empty_doc(clip_dir.name)
    before = doc.get(part)
    if before == value:
        return doc
    doc[part] = value
    doc["updated_at"] = _now()
    doc.setdefault("history", []).append({"at": doc["updated_at"], "part": part, "before": before, "after": value})
    paths.write_json_atomic(clip_dir / FILE, doc)
    if part == "route":
        (clip_dir / holds_route.LEGACY_ROUTE_FILE).unlink(missing_ok=True)    # its content now lives in corrections.json
    return doc


def clear_all(clip_dir: Path) -> dict:
    doc = None
    for part in PARTS:
        doc = save_part(clip_dir, part, None)
    return doc


# ------------------------------------------------------------------------------------------------ validation

def _time(v, what: str, dur: float):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > dur + 1e-6:
        raise CorrectionError(400, "bad_request", f"{what} must be a time in seconds inside the clip (0 to {dur:.1f} s), or empty.")
    return round(float(v), 3)


def validate_window(body: dict, duration_s: float) -> dict:
    s = _time(body.get("start_s"), "The climb start", duration_s)
    e = _time(body.get("end_s"), "The climb end", duration_s)
    if s is None and e is None:
        raise CorrectionError(400, "bad_request", "Give a climb start, a climb end, or both. To go back to the app's version, "
                                                  "use undo.")
    if s is not None and e is not None and e <= s:
        raise CorrectionError(400, "bad_request", "The climb end must come after the climb start.")
    return {"start_s": s, "end_s": e}


def validate_moves(body: dict, system_rows: list[dict], hold_ids: set[int], duration_s: float) -> dict:
    """{'remove': [key], 'merge': [[key, key, ...]], 'add': [{'limb', 'release_s', 'grasp_s', 'from_hold', 'to_hold'}]}.
    Keys are the keys of the app's own rows. A row is in at most one edit. A merge joins two or more rows of one hand or foot
    that follow each other in the app's list (moves only). An added move gives the limb, the release and grasp times, and
    optionally the holds."""
    by_key = {r["key"]: r for r in system_rows}
    used: set[str] = set()

    def take(k):
        if not isinstance(k, str) or k not in by_key:
            raise CorrectionError(400, "bad_request", "Each move to remove or merge must be one of the app's moves.")
        if k in used:
            raise CorrectionError(400, "bad_request", "A move can be in only one correction (remove or merge).")
        used.add(k)
        return by_key[k]

    remove = [take(k)["key"] for k in body.get("remove") or []]
    merge = []
    for g in body.get("merge") or []:
        if not isinstance(g, list) or len(g) < 2:
            raise CorrectionError(400, "bad_request", "A merge needs two or more moves.")
        rows = [take(k) for k in g]
        limb = rows[0]["limb"]
        if any(r["limb"] != limb for r in rows) or any(r["kind"] != "move" for r in rows):
            raise CorrectionError(400, "bad_request", "Only moves of the same hand or foot can be merged.")
        same_limb = [r["key"] for r in system_rows if r["limb"] == limb]
        idx = sorted(same_limb.index(r["key"]) for r in rows)
        if idx != list(range(idx[0], idx[0] + len(idx))):
            raise CorrectionError(400, "bad_request", "Only moves that follow each other can be merged.")
        merge.append([same_limb[i] for i in idx])
    add = []
    for a in body.get("add") or []:
        if not isinstance(a, dict) or a.get("limb") not in POINT_OF:
            raise CorrectionError(400, "bad_request", "Each added move needs a hand or foot: left_hand, right_hand, left_foot or right_foot.")
        r = _time(a.get("release_s"), "The time the move starts", duration_s)
        gr = _time(a.get("grasp_s"), "The time the hold is grasped", duration_s)
        if r is None or gr is None or gr <= r:
            raise CorrectionError(400, "bad_request", "An added move needs a start time and a grasp time, and the grasp must come after the start.")
        holds = {}
        for k in ("from_hold", "to_hold"):
            v = a.get(k)
            if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v not in hold_ids):
                raise CorrectionError(400, "bad_request", "A hold of an added move must be one of the holds the app found, or empty.")
            holds[k] = v
        add.append({"limb": a["limb"], "release_s": r, "grasp_s": gr, **holds})
    if not (remove or merge or add):
        raise CorrectionError(400, "bad_request", "Nothing to correct: give moves to remove, merge or add. To go back to the "
                                                  "app's moves, use undo.")
    return {"remove": sorted(remove), "merge": merge, "add": sorted(add, key=lambda x: (x["release_s"], x["limb"]))}


# ------------------------------------------------------------------------------------------------ window measures

def window_frames(start_s, end_s, fps: float, n: int) -> tuple[int, int]:
    """Frames first..last (inclusive) of a window in seconds; a missing start is the first frame, a missing end the last."""
    first = 0 if start_s is None else min(n - 1, int(math.floor(start_s * fps + 1e-6)))
    last = n - 1 if end_s is None else min(n - 1, int(math.floor(end_s * fps + 1e-6)))
    return first, last


def window_view(clip_dir: Path, clip: dict, window: dict) -> dict:
    """The measures re-run on the climber's own window (rechain.py; the same calls as the draft climb window)."""
    fps, n = clip["video"]["fps"], clip["video"]["n_frames"]
    first, last = window_frames(window.get("start_s"), window.get("end_s"), fps, n)
    out = {"corrected_by_you": True, "label": CORRECTED_TEXT, "start_s": window.get("start_s"), "end_s": window.get("end_s"),
           "first": first, "last": last, "seconds": round((last - first + 1) / fps, 2), "decision_refs": ["D-090", "D-097"]}
    if last <= first:
        return {**out, "available": False, "reason": "The window is too short to measure.", "measures": []}
    fr = rechain.read_frames(Path(clip_dir) / "frames.csv")
    ms = rechain.chain_measures(rechain.slice_filled(rechain.build_filled(fr, fps), first, last))
    return {**out, "available": True, "measures": [{"id": m["id"], "value": m["value"], "status": m["status"],
                                                   "corrected_by_you": True} for m in ms]}


# ------------------------------------------------------------------------------------------------ moves

def _scorer():
    from . import labelling
    return labelling._scorer()


def _system_movelist(clip_dir: Path, clip: dict):
    """moves.py on the hold layer's saved contacts (contacts.csv) and the unknown frames of frames.csv, the same way the
    labelling page's guess and the label scorer build it (score_own_labels.build_movelist)."""
    from . import labelling
    contacts = holds_route.read_contacts(clip_dir)
    if contacts is None:
        return None
    ev = [{"limb": labelling.LIMB_OF[c["limb"]], "hold_id": c["hold_id"], "hold_class": c["class"],
           "start_frame": c["start_frame"], "end_frame": c["end_frame"], "start_s": c["start_s"],
           "end_s": round(c["start_s"] + c["duration_s"], 3), "provenance": c["provenance"]}
          for c in contacts if c["limb"] in labelling.LIMB_OF]
    unknown = labelling._unknown_runs(Path(clip_dir) / "frames.csv")
    return _scorer().build_movelist(ev, clip["video"]["fps"], clip["video"]["n_frames"], unknown)


def _key(r) -> str:
    return f"{r.limb}@{r.release_s:.3f}"


def _number(rows: list, start_s: float | None) -> None:
    """D-073 item 4, as moves.build_moves applies it: hand moves in time order are numbered from 1; a hand move that
    completes at or before the climb start is flagged before_climb_start and not numbered; with no start all are numbered."""
    from moves import BEFORE_CLIMB_START, MOVE
    k = 0
    for r in rows:
        r.number = None
        r.flags = tuple(f for f in r.flags if f != BEFORE_CLIMB_START)
        if r.limb not in HANDS or r.kind != MOVE:
            continue
        if start_s is not None and r.next_grasp_s <= start_s + TOL:
            r.flags = r.flags + (BEFORE_CLIMB_START,)
            continue
        k += 1
        r.number = k


def _sort(rows: list) -> list:
    from hold_contact import LIMBS
    order = list(LIMBS)
    return sorted(rows, key=lambda r: (r.release_s, order.index(r.limb)))


def _edit(ml, edits: dict) -> list[tuple[str, object, str | None]]:
    """The app's rows with the climber's edits: (key, row, how) with how None, 'added' or 'merged'."""
    from moves import FOOT_LIMBS, LOWER_RELIABILITY, MOVE, SAME_HOLD, MoveRow
    rows = {_key(r): replace(r) for r in ml.rows}
    how: dict[str, str] = {}
    for g in edits.get("merge") or []:
        if not all(k in rows for k in g):         # a row that no longer exists (the clip was processed again): skipped
            continue
        parts = [rows.pop(k) for k in g]
        a, b = parts[0], parts[-1]
        flags = []
        for p in parts:
            flags += [f for f in p.flags if f not in flags and f != SAME_HOLD]
        if a.from_hold == b.to_hold:
            flags.append(SAME_HOLD)
        m = MoveRow(a.limb, MOVE, None, a.from_hold, b.to_hold, a.from_class, b.to_class, a.grasp_s, a.release_s,
                    b.next_grasp_s, a.dwell_s, b.next_grasp_s - a.release_s, tuple(flags))
        rows["+".join(g)] = m
        how["+".join(g)] = "merged"
    for k in edits.get("remove") or []:
        rows.pop(k, None)
    for i, a in enumerate(edits.get("add") or []):
        limb = POINT_OF[a["limb"]]
        before = [c for c in ml.contacts.get(limb, []) if c.grasp_s <= a["release_s"] + TOL]
        held = before[-1] if before else None            # the hold this hand or foot was on before the added move
        frm = a.get("from_hold") if a.get("from_hold") is not None else (held.hold_id if held else None)
        grasp = held.grasp_s if held is not None and held.hold_id == frm else None
        flags = (LOWER_RELIABILITY,) if limb in FOOT_LIMBS else ()
        m = MoveRow(limb, MOVE, None, frm, a.get("to_hold"), None, None, grasp, a["release_s"], a["grasp_s"],
                    None if grasp is None else a["release_s"] - grasp, a["grasp_s"] - a["release_s"], flags)
        rows[f"added-{i + 1}"] = m
        how[f"added-{i + 1}"] = "added"
    return [(k, r, how.get(k)) for k, r in rows.items()]


def _row_json(r, key: str, how: str | None, classes: dict) -> dict:
    rel = [{"id": f, "text": RELIABILITY[f]} for f in r.flags if f in RELIABILITY]
    if r.kind == "unknown_gap":
        rel.append({"id": "unknown_gap", "text": UNKNOWN_GAP_TEXT})
    rnd = lambda v: None if v is None else round(float(v), 3)  # noqa: E731
    return {"key": key, "limb": r.limb, "limb_name": LIMB_NAME[r.limb], "is_hand": r.limb in HANDS, "kind": r.kind,
            "number": r.number, "from_hold": r.from_hold, "to_hold": r.to_hold,
            "from_class": r.from_class or classes.get(r.from_hold), "to_class": r.to_class or classes.get(r.to_hold),
            "release_s": rnd(r.release_s), "grasp_time_s": rnd(r.next_grasp_s), "reach_time_s": rnd(r.flight_s),
            "time_on_previous_hold_s": rnd(r.dwell_s), "flags": list(r.flags), "reliability": rel,
            "corrected_by_you": how is not None, "correction": how}


def _summary(ml, rows: list, start: dict, top: dict) -> dict:
    import moves as mv
    fm = mv.first_movement(rows, {"time_s": start.get("t_s")})
    return {"hand_moves": sum(1 for r in rows if r.number is not None),
            "foot_rows": sum(1 for r in rows if r.limb not in HANDS),
            "climb_start": start,
            "first_movement": {"status": fm["status"], "release_s": fm["release_s"], "grasp_s": fm["grasp_s"],
                               "limb": fm["limb"]},
            "top_hold": top}


def _top(ml, holds: list[dict], route_ids: list[int]) -> dict:
    f = _scorer().finish_of(ml, {"holds": holds, "route_hold_ids": route_ids})
    return {"status": f["status"], "hold_id": f.get("hold_id"), "time_s": f.get("time_s")}


def moves_view(clip_dir: Path, clip: dict, shown: bool) -> dict:
    """GET /clips/{id}/moves. With the switch off: shown false and nothing else. Otherwise the app's rows and summary
    ('system') and, when the climber corrected anything that changes them, the corrected rows and summary ('corrected')."""
    base = {"exploratory": True, "unvalidated": True, "display_allowed": False, "shown": shown,
            "decision_refs": ["D-072", "D-073", "D-087", "D-090", "D-097"]}
    if not shown:
        return {**base, "status": "hidden", "reason": SWITCH_OFF}
    clip_dir = Path(clip_dir)
    ml = _system_movelist(clip_dir, clip)
    if ml is None:
        return {**base, "status": "not_available", "reason": NO_HOLDS}
    holds = (paths.load_json(clip_dir / "holds.json").get("holds") if (clip_dir / "holds.json").exists() else []) or []
    classes = {h["id"]: h.get("class") for h in holds}
    route = holds_route.read_route(clip_dir) or {}
    found_route = route.get("found_route_hold_ids") or []
    sys_rows = _sort([replace(r) for r in ml.rows])
    sys_start = {"t_s": ml.climb_start.get("time_s"), "status": ml.climb_start.get("status"), "source": "holds",
                 "corrected_by_you": False}
    system = {"rows": [_row_json(r, _key(r), None, classes) for r in sys_rows],
              "summary": _summary(ml, sys_rows, sys_start, {**_top(ml, holds, found_route), "corrected_by_you": False}),
              "settings": ml.settings}
    doc = load(clip_dir)
    parts = is_corrected(doc)
    out = {**base, "status": "ok", "system": system, "corrected": None, "parts": parts, "holds_available": bool(holds)}
    if not parts:
        return out
    win = doc.get("window") or {}
    start = (dict(sys_start, t_s=win["start_s"], status="ok", source=CORRECTED_TEXT, corrected_by_you=True)
             if win.get("start_s") is not None else sys_start)
    edited = _edit(ml, doc.get("moves") or {})
    meta = {id(r): (k, h) for k, r, h in edited}
    rows = _sort([r for _k, r, _h in edited])
    _number(rows, start["t_s"])
    sys_numbers = {_key(r): r.number for r in sys_rows}
    route_ids = route.get("route_hold_ids") or []
    top = {**_top(ml, holds, route_ids), "corrected_by_you": "route" in parts}
    jrows = []
    for r in rows:
        k, h = meta[id(r)]
        j = _row_json(r, k, h, classes)
        if h is None and sys_numbers.get(k, "x") != r.number:      # an app row whose number changed after an edit
            j["corrected_by_you"], j["correction"] = True, "renumbered"
        jrows.append(j)
    out["corrected"] = {"label": CORRECTED_TEXT, "parts": parts, "rows": jrows,
                        "summary": _summary(ml, rows, start, top), "edits": doc.get("moves")}
    return out


# ------------------------------------------------------------------------------------------------ the whole view

def view(clip_dir: Path, clip: dict, show_hold: bool) -> dict:
    """GET /clips/{id}/corrections: what the climber corrected and every number recalculated from it."""
    clip_dir = Path(clip_dir)
    doc = load(clip_dir)
    parts = is_corrected(doc)
    has_holds = holds_route.read_contacts(clip_dir) is not None
    out = {"exploratory": True, "label": CORRECTED_TEXT, "note": NOTE, "corrected": bool(parts), "parts": parts,
           "can_correct": {"window": True, "route": bool(show_hold and has_holds), "moves": bool(show_hold and has_holds)},
           "show_hold_results": bool(show_hold), "window": None, "route": None, "moves": None,
           "history": (doc or {}).get("history", []), "decision_refs": ["D-090", "D-097"]}
    if doc and doc.get("window"):
        out["window"] = {"correction": doc["window"], **window_view(clip_dir, clip, doc["window"])}
    if show_hold and doc and doc.get("route"):
        r = holds_route.read_route(clip_dir) or {}
        out["route"] = {"correction": doc["route"], "route_hold_ids": r.get("route_hold_ids"),
                        "found_route_hold_ids": r.get("found_route_hold_ids"), "corrected_by_you": True}
    if show_hold and doc and doc.get("moves"):
        out["moves"] = {"correction": doc["moves"], "corrected_by_you": True}
    return out


def system_rows_for_validation(clip_dir: Path, clip: dict) -> tuple[list[dict], set[int]]:
    ml = _system_movelist(Path(clip_dir), clip)
    if ml is None:
        raise CorrectionError(409, "not_available", NO_HOLDS)
    hp = Path(clip_dir) / "holds.json"
    holds = (paths.load_json(hp).get("holds") if hp.exists() else []) or []
    return [_row_json(r, _key(r), None, {}) for r in _sort(list(ml.rows))], {h["id"] for h in holds}


# ------------------------------------------------------------------------------------------------ exports

MOVES_CSV_COLUMNS = ["number", "hand_or_foot", "kind", "from_hold", "to_hold", "grasp_time_s", "reach_time_s",
                     "time_on_previous_hold_s", "reliability", "source"]


def moves_csv(mv: dict) -> str:
    """The Moves tab as CSV: the corrected list when there is one (each changed row says "corrected by you" in `source`),
    else the app's list. Exploratory, unvalidated (header comment line is not used: plain CSV)."""
    use = mv["corrected"] or mv["system"]
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(MOVES_CSV_COLUMNS)
    for r in use["rows"]:
        w.writerow(["" if r["number"] is None else r["number"], r["limb_name"], r["kind"],
                    "" if r["from_hold"] is None else r["from_hold"], "" if r["to_hold"] is None else r["to_hold"],
                    "" if r["grasp_time_s"] is None else r["grasp_time_s"], "" if r["reach_time_s"] is None else r["reach_time_s"],
                    "" if r["time_on_previous_hold_s"] is None else r["time_on_previous_hold_s"],
                    "; ".join(x["text"] for x in r["reliability"]), CORRECTED_TEXT if r["corrected_by_you"] else "app"])
    return f.getvalue()
