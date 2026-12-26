"""Derive the provisional cut-offs of the tips job (phase 4 and 5; exploratory, not pre-registered; OD-32, OD-35).

Usage (app venv, from the repo root):
  python -m app.tools.derive_tip_cutoffs <clip_dir> [<clip_dir> ...] --exclude-speed IMG_2420.MOV

Writes, with every per-clip value, so each number can be traced:
- app/config/observations.json worth_mentioning.cut: p95 of the pooled per-body-part shares of the clip that were filled
  across a gap or not estimated, over ALL clips given (not a speed or position measure, so IMG_2420 stays in);
- app/config/tips.json cutoffs.R6_min_s: p25 of the time from the first frame with a climber to the draft climb-window
  start, over the clips not excluded (R6 fires BELOW it);
- app/config/tips.json cutoffs.R7_cut: p75 of the largest difference between the median hip speeds of the clip's thirds,
  over the clips not excluded (R7 fires ABOVE it).
A clip in --exclude-speed is listed but not used for R6 or R7 (IMG_2420: the camera pans, so its speeds and heights are not
valid, D-052). The levels (p90, p25, p75) are this job's choices so that each rule fires on a minority of the own clips:
no literature source, provisional, not validated. numpy's default (linear) quantile.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.backend import clip_extras, observations, paths, rechain, tips

# worth_mentioning: p90 was run first and named a body part in 3 of the 5 own clips (2412, 2416, 2417: the left hand), which
# is not "only when something is wrong"; p95 was then chosen so it names a part in a minority of clips, as R6 and R7 do.
# Post hoc (chosen after seeing the p90 result), logged in OD-32.
LEVELS = {"worth_mentioning": 95, "R6_min_s": 25, "R7_cut": 75}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dirs", nargs="+", type=Path)
    ap.add_argument("--exclude-speed", nargs="*", default=[])
    ap.add_argument("--frames-from", default="the app's own processing on a scratch data folder")
    a = ap.parse_args()
    per_part, r6, r7, fps = {}, {}, {}, {}
    for d in a.clip_dirs:
        clip = paths.load_json(d / "clip.json")
        name = clip["original_filename"]
        f = clip["video"]["fps"]
        fps[name] = f
        fr = rechain.read_frames(d / "frames.csv")
        per_part[name] = {k: round(v, 4) for k, v in observations.not_seen_shares(clip_extras.reliability_view(d)).items()}
        m6 = tips.measure_r6(fr, clip_extras.climb_window_view(d), f)
        r6[name] = None if m6 is None else round(m6["seconds"], 3)
        m7 = tips.measure_r7(fr, f)
        r7[name] = None if m7 is None else {"thirds_median": [round(x, 4) for x in m7["medians"]], "range": round(m7["range"], 4)}
    pool = [v for c in per_part.values() for v in c.values()]
    wm = float(np.percentile(pool, LEVELS["worth_mentioning"]))
    used = [n for n in per_part if n not in a.exclude_speed]
    r6_pool = [r6[n] for n in used if r6[n] is not None]
    r7_pool = [r7[n]["range"] for n in used if r7[n] is not None]
    r6_cut = float(np.percentile(r6_pool, LEVELS["R6_min_s"])) if r6_pool else None
    r7_cut = float(np.percentile(r7_pool, LEVELS["R7_cut"])) if r7_pool else None
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip()
    made = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "code": commit, "tool": "app/tools/derive_tip_cutoffs.py",
            "frames_from": a.frames_from, "clip_fps": fps}

    W = paths.load_json(observations.CONFIG)
    W["worth_mentioning"].update(cut=round(wm, 5), level=f"p{LEVELS['worth_mentioning']} of the {len(pool)} pooled per-part shares over the clips listed (numpy linear quantile)",
                                 distribution=per_part, clips_used=list(per_part), made=made,
                                 level_history="p90 tried first (cut 0.03211): it named the left hand in 3 of 5 clips; p95 chosen after that, post hoc",
                                 fires_on={n: [k for k, v in c.items() if v > round(wm, 5)] for n, c in per_part.items()})
    paths.write_json_atomic(observations.CONFIG, W)

    T = paths.load_json(tips.CONFIG)
    T["cutoffs"]["R6_min_s"] = {
        "value": None if r6_cut is None else round(r6_cut, 3), "unit": "seconds", "fires": "below the value",
        "level": f"p{LEVELS['R6_min_s']} over the clips used (numpy linear quantile)", "measure": "tips.measure_r6: first frame with a climber to the draft climb-window start, over the clip's frame rate",
        "distribution": r6, "clips_used": used, "clips_excluded": {n: "camera pans, heights are not heights (D-008, D-052)" for n in a.exclude_speed},
        "provisional": True, "validated": False, "source": "no literature source, provisional (OD-35); the start rule itself is unchecked (OD-25)", "made": made}
    T["cutoffs"]["R7_cut"] = {
        "value": None if r7_cut is None else round(r7_cut, 4), "unit": "torso lengths per second", "fires": "above the value",
        "level": f"p{LEVELS['R7_cut']} over the clips used (numpy linear quantile)", "measure": "tips.measure_r7: largest difference between the median hip speeds of the three thirds of the whole clip",
        "distribution": r7, "clips_used": used, "clips_excluded": {n: "camera pans, speeds are not valid (D-052)" for n in a.exclude_speed},
        "provisional": True, "validated": False, "source": "no literature source, provisional (OD-35)", "made": made}
    paths.write_json_atomic(tips.CONFIG, T)
    print(json.dumps({"worth_mentioning": W["worth_mentioning"], "R6_min_s": T["cutoffs"]["R6_min_s"], "R7_cut": T["cutoffs"]["R7_cut"]}, indent=1))


if __name__ == "__main__":
    main()
