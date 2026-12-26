"""Things to try (tips job, phase 5; OD-30). Exploratory. Rule-based cards from app/config/tips.json; no model, no free text.

Each card says what the app measured and when ("What the app saw", with a Go-to time), gives one experiment line ("You could
try ... and see"), an evidence label, the Exploratory tag and a one-line limits note. Internally it carries the rule id,
decision ids and the time range, so any card can be traced to its rule and its data.

Rules built here (single clip; R1 also has a comparison form):
- R1 pauses (D-036, D-060): the longest pause of 3 s or more, from backend/pauses.py (the one pause list).
- R6 time before leaving the floor: first frame with a climber to the draft climb-window start (D-058 rule shape, OD-25;
  the start rule is unchecked). Fires below a provisional minimum set from the five own clips (OD-35).
- R7 pacing, drop-down only: median hip speed (D-036) in each third of the whole clip; fires when the largest difference
  between thirds is above a provisional cut set from the five own clips (OD-35).
- R15 film guidance: one card per input check that warned, and per body part that was not estimated and is named in the
  "About this clip" line (OD-32). About filming, not climbing.
R6 and R7 stay silent when the camera-motion check warned (speeds and heights may be off; D-052, D-055): if unreliable, say
nothing. The hold-based rules (R2, R3, R4, R5, R8, R11, R13) are records only, hidden until contacts pass their check.
Ranking: evidence rank (own attempt and mechanical argument 0, common tip 1), then the size beyond the noise floor where a
usable band exists (larger first), then the order of tips.json.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np

from . import clip_extras, observations, pauses, paths, rechain

CONFIG = paths.CONFIG_DIR / "tips.json"
NOISE = paths.CONFIG_DIR / "noise_floor.json"
WORDING = paths.CONFIG_DIR / "comparison_wording.json"


def _n(v: float, nd: int = 1) -> str:
    """Fixed decimals (seconds: one; hip speeds: three), so the numbers in one line read evenly."""
    return f"{float(v):.{nd}f}"


def _date(iso: str | None) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return "date not known"


# ------------------------------------------------------------------------------------------------ measures (shared with the tool)

def measure_r6(fr: dict, cw_view: dict, fps: float) -> dict | None:
    """Seconds from the first frame with a climber to the draft climb-window start; None without a start or a climber."""
    if cw_view.get("status") != "ok" or not cw_view.get("start") or not fr["found"].any():
        return None
    first = int(np.argmax(fr["found"]))
    s = cw_view["start"]["frame"]
    return {"seconds": (s - first) / fps, "first_found_frame": first, "start_frame": s, "first_found_s": first / fps, "start_s": s / fps}


def measure_r7(fr: dict, fps: float) -> dict | None:
    """Median hip speed (torso lengths per second) in each third of the whole clip, and the largest difference between them."""
    n = fr["n"]
    if n < 3:
        return None
    parts = np.array_split(np.arange(n), 3)
    med = []
    for p in parts:
        v = fr["speed"][p]
        v = v[np.isfinite(v)]
        if not len(v):
            return None
        med.append(float(np.median(v)))
    mid = float(np.median(med))
    far = int(np.argmax([abs(m - mid) for m in med]))
    return {"medians": med, "range": max(med) - min(med), "thirds": [[int(p[0]), int(p[-1])] for p in parts],
            "far_third": far, "far_range_s": [parts[far][0] / fps, (parts[far][-1] + 1) / fps]}


def longest_not_estimated(tiers: dict, joints: list[str], n: int) -> tuple[int, int] | None:
    """First and last frame of the longest run in which a joint of the group has no position (as reliability_counts)."""
    bad = np.array([any(int(tiers[j][t]) not in (0, 1, 2) for j in joints) for t in range(n)])
    best, a = None, None
    for t in range(n + 1):
        on = t < n and bad[t]
        if on and a is None:
            a = t
        if not on and a is not None:
            if best is None or (t - 1 - a) > (best[1] - best[0]):
                best = (a, t - 1)
            a = None
    return best


# ------------------------------------------------------------------------------------------------ cards

def _card(T: dict, rule: dict, card_id: str, title: str, saw: list[str], try_: str, limits: str, refs: list[str],
          time_range: list[float], jump: float, measure_ids: list[str], beyond: float | None = None) -> dict:
    ev = T["evidence_labels"][rule["evidence"]]
    return {"rule_id": rule["id"], "card_id": card_id, "title": title, "about": rule.get("about", "climbing"), "saw": saw,
            "try": try_, "limits": limits, "evidence": {"id": rule["evidence"], "text": ev["text"], "note": rule.get("evidence_note")},
            "status": "exploratory", "decision_refs": sorted(set(refs)), "time_range_s": [round(float(x), 2) for x in time_range],
            "jump_to_s": round(float(jump), 2), "go_to_label": T["labels"]["go_to"].format(t=_n(jump)), "measure_ids": measure_ids,
            "where": rule["where"], "beyond_floor": beyond, "_rank": ev["rank"]}


def _r1(T, rule, pl, other) -> list[dict]:
    if pl.get("status") != "ok" or not pl.get("count"):
        return []
    p = max(pl["pauses"], key=lambda x: (x["duration_s"], -x["n"]))
    saw = [rule["saw"].format(dur=_n(p["duration_s"]), t=_n(p["start_s"]))]
    refs = list(rule["decision_refs"])
    if other is not None and other.get("count") is not None:
        C = rule["compare"]
        a, b = pl["count"], other["count"]
        saw += [C["saw"].format(other=other["name"], b=b, noun_b="pause" if b == 1 else "pauses", a=a, d=_n(abs(a - b), 0)),
                C["no_band"], paths.load_json(WORDING)["always"][0]]
        refs += ["D-020"]
    return [_card(T, rule, "R1", rule["title"], saw, rule["try"], rule["limits"], refs, [p["start_s"], p["end_s"]], p["start_s"],
                  rule["measures"])]


def _r6(T, rule, fr, cw_view, fps, camera_warn) -> list[dict]:
    cut = T["cutoffs"]["R6_min_s"]["value"]
    m = measure_r6(fr, cw_view, fps) if fr is not None and cw_view else None
    if cut is None or m is None or camera_warn or m["seconds"] >= cut:
        return []
    saw = [rule["saw"].format(s=_n(m["seconds"]), t=_n(m["start_s"]))]
    return [_card(T, rule, "R6", rule["title"], saw, rule["try"], rule["limits"], rule["decision_refs"],
                  [m["first_found_s"], m["start_s"]], m["start_s"], rule["measures"])]


def _r7(T, rule, fr, fps, camera_warn) -> list[dict]:
    cut = T["cutoffs"]["R7_cut"]["value"]
    m = measure_r7(fr, fps) if fr is not None else None
    if cut is None or m is None or camera_warn or m["range"] <= cut:
        return []
    noise = paths.load_json(NOISE) if NOISE.exists() else {}
    band = ((noise.get("measures") or {}).get("pelvis_speed_median") or {}).get("similar_band")
    a, b, c = (_n(x, 3) for x in m["medians"])
    return [_card(T, rule, "R7", rule["title"], [rule["saw"].format(a=a, b=b, c=c)], rule["try"], rule["limits"], rule["decision_refs"],
                  m["far_range_s"], m["far_range_s"][0], rule["measures"], None if not band else m["range"] - band)]


def _r15(T, rule, checks, about, rel, fr, fps, duration) -> list[dict]:
    """An input check is about the whole clip, so its card's time range is the whole clip and its Go-to time is 0 s."""
    items = rule["items"]
    out = []
    for c in checks:
        if c.get("result") != "warn" or c.get("id") not in items:
            continue
        it, v = items[c["id"]], c.get("value")
        fmt = {"pct": _n(100 * v, 0) if isinstance(v, (int, float)) else "?", "deg": _n(abs(v), 0) if isinstance(v, (int, float)) else "?",
               "fps": _n(v, 0) if isinstance(v, (int, float)) else "?", "px": str(v), "s": _n(v) if isinstance(v, (int, float)) else "?"}
        out.append(_card(T, rule, f"R15.{c['id']}", rule["title"].format(label=c.get("label", c["id"]).lower()), [it["saw"].format(**fmt)],
                         it["try"], it["limits"], rule["decision_refs"] + it.get("decision_refs", []), [0.0, duration], 0.0, [f"checks.{c['id']}"]))
    if about and rel and fr is not None:
        it = items["body_part"]
        groups = {g["id"]: g for g in rel["groups"]}
        names = paths.load_json(observations.CONFIG)["part_names"]
        for gid in about.get("parts", []):
            g = groups[gid]
            if not g["frames"]["not_estimated"]:
                continue
            run = longest_not_estimated(fr["tier"], g["joints"], fr["n"])
            t0 = run[0] / fps if run else 0.0
            t1 = (run[1] + 1) / fps if run else 0.0
            out.append(_card(T, rule, f"R15.body_part.{gid}", rule["title"].format(label=it["label"]),
                             [it["saw"].format(part=names.get(gid, gid), s=_n(g["seconds"]["not_estimated"]), t=_n(t0))],
                             it["try"], it["limits"], rule["decision_refs"] + it["decision_refs"], [t0, t1], t0, [f"reliability.{gid}"]))
    return out


def rank(cards: list[dict], order: dict) -> list[dict]:
    """Evidence rank first; then cards with a usable noise band, larger size beyond it first; then cards without a band;
    then the order of tips.json and the card id."""
    def key(c):
        b = c["beyond_floor"]
        return (c["_rank"], 0 if b is not None else 1, -(b or 0.0), order.get(c["rule_id"], 99), c["card_id"])
    return sorted(cards, key=key)


def other_attempt(clip: dict, others: list[Path]) -> dict | None:
    """The latest other done attempt on the same route: its name and pause count (from the same pause list)."""
    best = None
    for d in others:
        try:
            oc = paths.load_json(d / "clip.json")
        except (OSError, ValueError):
            continue
        if oc.get("id") == clip.get("id") or oc.get("state") != "done" or not (d / "frames.csv").exists():
            continue
        if best is None or (oc.get("created_at") or "") > (best[0].get("created_at") or ""):
            best = (oc, d)
    if best is None:
        return None
    oc, d = best
    return {"id": oc["id"], "name": f"{oc.get('original_filename')} ({_date(oc.get('created_at'))})", "count": pauses.pause_list(d)["count"]}


def others_for(clip_dir: Path) -> list[Path]:
    """Folders of the other clips on this clip's route, read from the data folder (routes.json and each clip.json)."""
    clip_dir = Path(clip_dir)
    root = clip_dir.parent.parent
    rid = (paths.load_json(clip_dir / "clip.json").get("attempt") or {}).get("route_id")
    if not rid:
        return []
    ids = set()
    if (root / "routes.json").exists():
        ids |= set(next((r.get("clip_ids", []) for r in paths.load_json(root / "routes.json") if r.get("id") == rid), []))
    for d in sorted((root / "clips").glob("c_*")):
        try:
            if ((paths.load_json(d / "clip.json").get("attempt") or {}).get("route_id")) == rid:
                ids.add(d.name)
        except (OSError, ValueError):
            continue
    return [root / "clips" / x for x in sorted(ids) if x != clip_dir.name and (root / "clips" / x).exists()]


def build(clip_dir: Path, others: list[Path] | None = None) -> dict:
    """{"main": [cards], "more": [cards], "empty_text", ...}. `others`: folders of the other clips on the same route."""
    clip_dir = Path(clip_dir)
    T = paths.load_json(CONFIG)
    clip = paths.load_json(clip_dir / "clip.json")
    fps = clip["video"]["fps"]
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    camera_warn = any(c.get("id") == "camera_motion" and c.get("result") == "warn" for c in checks)
    fr = rel = cw_view = about = None
    if (clip_dir / "frames.csv").exists():
        fr = rechain.read_frames(clip_dir / "frames.csv")
        rel = clip_extras.reliability_view(clip_dir)
        about = observations.build(clip_dir)["about"]
        if clip_extras.CW_CONFIG.exists():
            cw_view = clip_extras.climb_window_view(clip_dir)
    pl = pauses.pause_list(clip_dir) if fr is not None else {"status": "not_available"}
    rules = {r["id"]: r for r in T["rules"] if r.get("status") == "active"}
    order = {r["id"]: i for i, r in enumerate(T["rules"])}
    cards = []
    if "R1" in rules:
        cards += _r1(T, rules["R1"], pl, other_attempt(clip, others or []) if clip["attempt"].get("route_id") else None)
    if "R6" in rules:
        cards += _r6(T, rules["R6"], fr, cw_view, fps, camera_warn)
    if "R7" in rules:
        cards += _r7(T, rules["R7"], fr, fps, camera_warn)
    if "R15" in rules:
        n = fr["n"] if fr is not None else (clip["video"].get("n_frames") or 0)
        cards += _r15(T, rules["R15"], checks, about, rel, fr, fps, n / fps if fps else 0.0)
    main_c = rank([c for c in cards if c["where"] == "main"], order)
    main, more = main_c[:T["max_main"]], main_c[T["max_main"]:] + rank([c for c in cards if c["where"] != "main"], order)
    for c in cards:
        c.pop("_rank", None)
    return {"exploratory": True, "title": T["section_title"], "note": T["section_note"], "labels": T["labels"],
            "empty_text": T["empty_text"], "more_label": T["more_label"], "main": main, "more": more,
            "hidden_rules": [r["id"] for r in T["rules"] if r.get("status") != "active"]}
