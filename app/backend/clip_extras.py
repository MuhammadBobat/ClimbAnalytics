"""Read-only extras computed on request from a done clip's saved files (job 3). Nothing here runs pose or changes a stored file.

- climb_window_view: the draft climb window (climb_window.py, OD-25) and the measures re-computed inside each candidate window
  by the frozen chain (rechain.py; the same slicing as D-059's usable piece). Whole-clip values stay the headline.
"""
from __future__ import annotations

from pathlib import Path

from . import climb_window as cw
from . import paths, rechain

import absolute_immobility as ai  # noqa: E402  (rechain put the pipeline on sys.path)

CW_CONFIG = paths.CONFIG_DIR / "climb_window.json"
END_TEXT = {"A": "Highest point the hips reach", "B": "Both wrists close together near the top, held", "C": "End of the clip"}


def _load(clip_dir: Path) -> tuple[dict, dict, dict]:
    clip = paths.load_json(clip_dir / "clip.json")
    fr = rechain.read_frames(clip_dir / "frames.csv")
    filled = rechain.build_filled(fr, clip["video"]["fps"])
    return clip, fr, filled


def climb_window_view(clip_dir: Path) -> dict:
    clip, fr, filled = _load(clip_dir)
    fps = clip["video"]["fps"]
    cut = cw.frame_cutoffs(paths.load_json(CW_CONFIG), fps)        # seconds -> this clip's frames (OD-33)
    torso = ai.torso_length(filled).median_px
    w = cw.window(fr, clip["video"]["height"], torso, cut)
    t = lambda f: None if f is None else round(f / fps, 3)  # noqa: E731
    out = {"draft": True, "exploratory": True, "status": w["status"], "n_frames": w["n_frames"], "fps": fps,
           "start": None if w["start"] is None else {"frame": w["start"], "t_s": t(w["start"])},
           "ends": {k: (None if f is None else {"frame": f, "t_s": t(f)}) for k, f in w["ends"].items()},
           "end_text": END_TEXT, "message": cw.REASON_TEXT.get(w["reason"]) if w["status"] != "ok" else None,
           "note": None, "windowed": {},
           "cutoffs": {**{k: cut[k] for k in ("h_off", "n_stay", "d_pair", "n_hold", "q_top", "n_ref", "edge_frac")},
                       **{ks: cut.get(ks) for ks in cw.SECONDS_KEYS.values()}},
           "decision_refs": ["D-008", "D-058"]}
    if w["status"] == "ok" and w.get("feet_out_of_frame_at_start"):
        out["note"] = "The feet were out of the picture at the start of the clip, so the start may be late."
    if w["status"] != "ok":
        return out
    s = w["start"]
    for k, e in w["ends"].items():
        if e is None:
            out["windowed"][k] = {"available": False, "reason": "This end was not found in this clip."}
        elif e <= s:
            out["windowed"][k] = {"available": False, "reason": "This end is not after the start."}
        else:
            ms = rechain.chain_measures(rechain.slice_filled(filled, s, e))
            out["windowed"][k] = {"available": True, "first": s, "last": e, "seconds": round((e - s + 1) / fps, 2),
                                  "measures": [{"id": m["id"], "value": m["value"]} for m in ms]}
    return out


# ------------------------------------------------------------------------------------------------ reliability (phase 4)
# Body part groups and the joints that stand for them (the app follows the wrists for the hands and the ankles for the
# feet, glossary "hand or foot"; D-035). Counts and seconds only: no good or bad label and no new threshold (OD-27).
BODY_GROUPS = [("hips", "Hips", ["left_hip", "right_hip"]), ("shoulders", "Shoulders", ["left_shoulder", "right_shoulder"]),
               ("left_hand", "Left hand", ["left_wrist"]), ("right_hand", "Right hand", ["right_wrist"]),
               ("left_foot", "Left foot", ["left_ankle"]), ("right_foot", "Right foot", ["right_ankle"])]


def reliability_counts(tiers: dict, n: int) -> list[dict]:
    """Per group, frames in which every joint of the group was seen (tier 0), had a position with at least one joint filled
    across a gap (tiers 1 and 2: estimated), or had no position for at least one joint (tier 3, 4, or none: not estimated)."""
    out = []
    for gid, name, joints in BODY_GROUPS:
        seen = filled = none = 0
        for t in range(n):
            ts = [int(tiers[j][t]) for j in joints]
            if any(k not in (0, 1, 2) for k in ts):
                none += 1
            elif all(k == 0 for k in ts):
                seen += 1
            else:
                filled += 1
        out.append({"id": gid, "name": name, "joints": joints, "frames": {"seen": seen, "filled": filled, "not_estimated": none}})
    return out


def reliability_view(clip_dir: Path) -> dict:
    clip = paths.load_json(clip_dir / "clip.json")
    fr = rechain.read_frames(clip_dir / "frames.csv")
    fps, n = clip["video"]["fps"], fr["n"]
    groups = reliability_counts(fr["tier"], n)
    for g in groups:
        f = g["frames"]
        g["seconds"] = {k: round(v / fps, 1) for k, v in f.items()}
        g["text"] = (f"{g['name']}: seen {g['seconds']['seen']:.1f} s ({f['seen']} frames), filled across a gap "
                     f"{g['seconds']['filled']:.1f} s ({f['filled']} frames), not estimated {g['seconds']['not_estimated']:.1f} s "
                     f"({f['not_estimated']} frames).")
    checks = paths.load_json(clip_dir / "checks.json") if (clip_dir / "checks.json").exists() else []
    return {"n_frames": n, "fps": fps, "duration_s": round(n / fps, 1), "groups": groups,
            "warnings": [{"id": c["id"], "label": c["label"]} for c in checks if c.get("result") == "warn"],
            "explanation": ["Seen: the pose model found the point in that frame.",
                            "Filled across a gap: the point was hidden for a short time, so the app drew a smooth estimate between "
                            "the frames where it was seen. These frames are estimates.",
                            "Not estimated: the point was hidden for too long, or the climber was not found, so the app gave no "
                            "position. Moments that need such a point are left unjudged."],
            "decision_refs": ["D-030", "D-035"]}
