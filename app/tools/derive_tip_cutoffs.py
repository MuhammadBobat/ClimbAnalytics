"""Derive the provisional cut-offs of the tips job (exploratory, not pre-registered; OD-35, OD-39).

Usage (app venv, from the repo root):
  python -m app.tools.derive_tip_cutoffs <clip_dir> [<clip_dir> ...] --exclude-speed IMG_2420.MOV

Writes, with every per-clip value, so each number can be traced:
- app/config/body_point_warning.json cut_s (tips follow-up, item 2; OD-39): p95 of the pooled per-body-part LONGEST run of
  frames in a row that were filled across a gap or not estimated (clip_extras.longest_gaps), in seconds, over ALL clips given
  (not a speed or position measure, so IMG_2420 stays in). A body part warns when its longest run is ABOVE it. The level p95
  was fixed before this distribution was looked at (the same level as the retired OD-32 cut).
- app/config/tips.json cutoffs.R6_min_s: p25 of the time from the first frame with a climber to the draft climb-window
  start, over the clips not excluded (R6 fires BELOW it).
Retired, no longer written: observations.json worth_mentioning (OD-32, replaced by OD-39) and tips.json cutoffs.R7_cut (R7
retired, OD-40). Their last values stay in those files as history.
A clip in --exclude-speed is listed but not used for R6 (IMG_2420: the camera pans, so its heights are not valid, D-052).
The levels are this job's choices: no literature source, provisional, not validated. numpy's default (linear) quantile.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.backend import clip_extras, paths, rechain, tips

# body_point: p95 fixed before the longest-run distribution was seen (OD-39). R6: p25 (OD-35).
LEVELS = {"body_point": 95, "R6_min_s": 25}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dirs", nargs="+", type=Path)
    ap.add_argument("--exclude-speed", nargs="*", default=[])
    ap.add_argument("--frames-from", default="the app's own processing on a scratch data folder")
    a = ap.parse_args()
    gaps, r6, fps = {}, {}, {}
    for d in a.clip_dirs:
        clip = paths.load_json(d / "clip.json")
        name = clip["original_filename"]
        f = clip["video"]["fps"]
        fps[name] = f
        fr = rechain.read_frames(d / "frames.csv")
        gaps[name] = {g["id"]: round(g["frames"] / f, 3) for g in clip_extras.longest_gaps(fr["tier"], fr["n"])}
        m6 = tips.measure_r6(fr, clip_extras.climb_window_view(d), f)
        r6[name] = None if m6 is None else round(m6["seconds"], 3)
    pool = [v for c in gaps.values() for v in c.values()]
    bp = float(np.percentile(pool, LEVELS["body_point"]))
    used = [n for n in gaps if n not in a.exclude_speed]
    r6_pool = [r6[n] for n in used if r6[n] is not None]
    r6_cut = float(np.percentile(r6_pool, LEVELS["R6_min_s"])) if r6_pool else None
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip()
    made = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "code": commit, "tool": "app/tools/derive_tip_cutoffs.py",
            "frames_from": a.frames_from, "clip_fps": fps}

    B = paths.load_json(clip_extras.BODY_WARNING_CONFIG)
    B.update(cut_s=round(bp, 3), level=f"p{LEVELS['body_point']} of the {len(pool)} pooled per-part longest runs over the clips listed (numpy linear quantile); level fixed before the distribution was seen",
             distribution_s=gaps, clips_used=list(gaps), made=made,
             fires_on={n: [k for k, v in c.items() if v > round(bp, 3)] for n, c in gaps.items()})
    paths.write_json_atomic(clip_extras.BODY_WARNING_CONFIG, B)

    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R6_min_s"] = {
        "value": None if r6_cut is None else round(r6_cut, 3), "unit": "seconds", "fires": "below the value",
        "level": f"p{LEVELS['R6_min_s']} over the clips used (numpy linear quantile)", "measure": "tips.measure_r6: first frame with a climber to the draft climb-window start, over the clip's frame rate",
        "distribution": r6, "clips_used": used, "clips_excluded": {n: "camera pans, heights are not heights (D-008, D-052)" for n in a.exclude_speed},
        "provisional": True, "validated": False, "source": "no literature source, provisional (OD-35); the start rule itself is unchecked (OD-25)", "made": made}
    paths.write_json_atomic(tips.CONFIG, T)
    print(json.dumps({"body_point_warning": B, "R6_min_s": T["cutoffs"]["R6_min_s"]}, indent=1))


if __name__ == "__main__":
    main()
