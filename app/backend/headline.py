"""The basis of the headline numbers: the ONE place that decides it (ui-tidy-1228; DECISIONS.md D-098, supersedes the
"separate set" choice of D-097 item 1). EXPLORATORY.

Rule (author, 2026-12-28): there is one set of headline numbers, never two.
  - No corrected start and end saved: the headline is the whole-clip measures (measures.json), as before.
  - A corrected start and end saved (corrections.json `window`): the headline IS the measures inside that window, re-run
    with the frozen light chain (rechain.py, via corrections.window_view; pose is never re-run). The whole-clip set is not
    shown beside it. Undo (deleting the window part) restores the whole-clip headline.
Every consumer of headline numbers (GET /clips/{id} `headline`, the Route page table and comparison, the PDF, the
corrections export) calls `for_clip` and nothing else, so the basis is decided here only.

Not recalculated in a window (D-097 item 6, D-098 item 9): the pause measures (PAUSE_IDS, the pose-only plateau stops,
hidden while the pause measure is checked, OD-41). They keep their whole-clip value and say so (`basis: "whole_clip"`).
Hold-based pauses and route segments are not headline numbers and are not touched.

FUTURE DEFAULT (D-098 item 8; not made now): when the climb start and end are validated, the window is meant to become the
default for every clip. Make that change in `_window_for` only: return the validated window when the climber has not
saved one (and give it its own basis id and note). Nothing else needs to change.
"""
from __future__ import annotations

from pathlib import Path

from . import corrections

WHOLE_CLIP = "whole_clip"
CORRECTED_WINDOW = "corrected_window"
PAUSE_IDS = ("plateau_count", "plateau_total_s", "plateau_share_of_clip")      # not recalculated in a window (D-097 item 6)
LABEL = "Corrected by you"
_cache: dict = {}


def _t(v) -> str:
    """1.2 s, 25.55 s: at most 2 decimals, no trailing zeros."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return f"{s} s"


def window_text(w: dict) -> str:
    """'1.2 s to 25.55 s'; a missing start or end is the start or end of the clip."""
    a = "the start of the clip" if w.get("start_s") is None else _t(w["start_s"])
    b = "the end of the clip" if w.get("end_s") is None else _t(w["end_s"])
    return f"{a} to {b}"


def note_for(w: dict) -> str:
    return f"* Based on your corrected start and end ({window_text(w)})"


def _window_for(clip_dir: Path) -> tuple[str, dict] | None:
    """(basis id, window) the headline uses, or None for the whole clip. THE one switch point (see the module note)."""
    doc = corrections.load(clip_dir)
    w = (doc or {}).get("window")
    return (CORRECTED_WINDOW, w) if w else None


def _window_measures(clip_dir: Path, clip: dict, w: dict) -> dict:
    """corrections.window_view, cached on the corrections and frames files (it re-runs the light chain)."""
    key = str(clip_dir)
    stamp = tuple((clip_dir / n).stat().st_mtime_ns if (clip_dir / n).exists() else None
                  for n in (corrections.FILE, "frames.csv")) + (w.get("start_s"), w.get("end_s"))
    hit = _cache.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    wv = corrections.window_view(clip_dir, clip, w)
    _cache[key] = (stamp, wv)
    return wv


def for_clip(clip_dir: Path, clip: dict, measures: list[dict] | None) -> dict | None:
    """The headline of a done clip: {"basis", "corrected_by_you", "label", "window", "note", "unavailable_reason",
    "measures"}. `measures` are measures.json's (whole clip); each returned measure is that object with `value` and
    `status` taken from the basis, plus `basis`. None when the clip has no measures."""
    if measures is None:
        return None
    clip_dir = Path(clip_dir)
    out = {"basis": WHOLE_CLIP, "corrected_by_you": False, "label": None, "window": None, "note": None,
           "unavailable_reason": None, "decision_refs": ["D-098"],
           "measures": [{**m, "basis": WHOLE_CLIP} for m in measures]}
    pick = _window_for(clip_dir)
    if pick is None:
        return out
    basis, w = pick
    wv = _window_measures(clip_dir, clip, w)
    if not wv.get("available"):
        # a window too short to measure: the headline stays the whole clip, and says why
        out["unavailable_reason"] = (f"Your corrected start and end ({window_text(w)}) are too close together to measure, so "
                                     "the headline numbers are for the whole clip.")
        return out
    win = {m["id"]: m for m in wv["measures"]}
    ms = []
    for m in measures:
        x = win.get(m["id"])
        if m["id"] in PAUSE_IDS or x is None:
            ms.append({**m, "basis": WHOLE_CLIP})
            continue
        ms.append({**m, "value": x["value"], "status": x["status"], "basis": basis})
    return {**out, "basis": basis, "corrected_by_you": True, "label": LABEL,
            "window": {"start_s": w.get("start_s"), "end_s": w.get("end_s"), "first": wv["first"], "last": wv["last"],
                       "seconds": wv["seconds"], "text": window_text(w)},
            "note": note_for(w), "decision_refs": ["D-090", "D-097", "D-098"], "measures": ms}


def summary(h: dict | None) -> dict:
    """The basis alone, for exports and the comparison: {"basis", "corrected_by_you", "window", "note"}."""
    if h is None:
        return {"basis": None, "corrected_by_you": False, "window": None, "note": None}
    return {k: h.get(k) for k in ("basis", "corrected_by_you", "window", "note", "unavailable_reason")}
