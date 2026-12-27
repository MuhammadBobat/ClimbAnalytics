"""The pause list of a clip: the one source of truth for every pause count and band the app shows (tips job, phase 1; OD-34).

Why this exists. A pause (plateau stop, D-036, D-060: the hips stay inside a box of 0.35 torso lengths for 3 s or more) is
found by absolute_immobility.plateau_stops, which returns a list of (first frame, last frame, seconds). measures.json keeps
only the count and the total. frames.csv keeps a 0/1 `plateau` column, and two pauses that touch (one ends on frame k, the
next starts on frame k + 1; plateau_stops restarts its search on the frame after a pause) become ONE run of 1s there. The
charts used to draw a band per run of 1s, so on IMG_2416 the text said 4 pauses and Figure 1 showed 3 bands.

Now every place (measures text, observation line, tips, PDF caption, PDF pause table, both charts) takes the pauses from
here. They are re-found with the same pipeline call and settings on the saved frames.csv (rechain.build_filled, no pose
re-run; a zero-noise re-run matches the stored measures, OD-25). `count` is len(pauses); `stored_count` is the measures.json
value, kept so a test (and a reader) can see that the two agree.
"""
from __future__ import annotations

from pathlib import Path

from . import paths, rechain

import absolute_immobility as ai  # noqa: E402  (rechain put the pipeline on sys.path)

DECISION_REFS = ["D-036", "D-060"]
_CACHE: dict = {}


def _params(clip: dict) -> tuple[float, float]:
    used = ((clip.get("settings_used") or {}).get("pelvis_plateau")) or {}
    if used.get("displacement_torso") is not None and used.get("min_duration_s") is not None:
        return float(used["displacement_torso"]), float(used["min_duration_s"])
    cfg = paths.load_json(paths.KNOWN_GROUPS_CONFIG)["plateau_grid"]["primary"]
    return float(cfg["displacement_torso"]), float(cfg["min_duration_s"])


def from_runs(plateaus: list, fps: float) -> list[dict]:
    """Numbered pauses from plateau_stops' (first, last, seconds) tuples. Start = first frame's time; end = start + seconds."""
    out = []
    for k, (a, b, dur) in enumerate(plateaus, 1):
        start = a / fps
        out.append({"n": k, "first": int(a), "last": int(b), "start_s": round(start, 3), "end_s": round(start + float(dur), 3),
                    "duration_s": round(float(dur), 3)})
    return out


def pause_list(clip_dir: Path) -> dict:
    """{"status", "count", "pauses": [{"n", "first", "last", "start_s", "end_s", "duration_s"}], "total_s", "stored_count",
    "min_duration_s", "displacement_torso", "decision_refs"}. count is None when the pauses could not be found."""
    clip_dir = Path(clip_dir)
    f = clip_dir / "frames.csv"
    key = (str(clip_dir), f.stat().st_mtime_ns if f.exists() else None)
    if key in _CACHE:
        return _CACHE[key]
    clip = paths.load_json(clip_dir / "clip.json")
    fps = clip["video"]["fps"]
    disp, mind = _params(clip)
    stored = None
    if (clip_dir / "measures.json").exists():
        stored = next((m.get("value") for m in paths.load_json(clip_dir / "measures.json")["measures"] if m["id"] == "plateau_count"), None)
    out = {"status": "not_available", "count": None, "pauses": [], "total_s": None, "stored_count": stored,
           "min_duration_s": mind, "displacement_torso": disp, "decision_refs": DECISION_REFS}
    if f.exists():
        try:
            res = ai.plateau_stops(rechain.build_filled(rechain.read_frames(f), fps), disp, mind)
        except Exception:  # noqa: BLE001  (no pauses shown, the count says not available)
            res = None
        if res is not None and res.status == "ok":
            ps = from_runs(res.plateaus, fps)
            out.update(status="ok", count=len(ps), pauses=ps, total_s=round(float(res.total_s), 3))
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def hips_still_spans(clip_dir: Path) -> dict:
    """The pause list under its export name (tips follow-up, item 4; OD-41): the spans in which the hips stayed still, kept as
    data while the pause measure is being checked and not shown as pauses. Same spans as pause_list."""
    pl = pause_list(clip_dir)
    return {"name": "hips_still_spans", "status": pl["status"], "shown": False,
            "note": "The pause measure is being checked. These spans are data only; the app does not show them as pauses.",
            "count": pl["count"], "spans": pl["pauses"], "total_s": pl["total_s"], "min_duration_s": pl["min_duration_s"],
            "displacement_torso": pl["displacement_torso"], "decision_refs": pl["decision_refs"] + ["OD-41"]}
