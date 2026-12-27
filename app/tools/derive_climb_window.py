"""Derive the climb-window cut-offs from the own clips' frames.csv (job 3, phase 2; exploratory, not pre-registered).

Usage (app venv, from the repo root):
  python -m app.tools.derive_climb_window <clip_dir> [<clip_dir> ...] --exclude IMG_2420.MOV --out app/config/climb_window.json

The quantile LEVELS are those of evaluation/3.6_climb_window/cutoffs.py (conventions, no literature source); the VALUES come
from the clips given here. That earlier run also used two Ego-Exo4D takes; this one uses the own clips only (OD-25).
A clip named in --exclude is listed but not used for any value (IMG_2420: the camera pans, so image y is not a height,
D-008, D-052). Writes per-clip intermediate values beside the cut-offs, so every number can be traced.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.backend import climb_window as cw
from app.backend import paths, rechain

import absolute_immobility as ai  # noqa: E402  (rechain put the pipeline on sys.path)

# Tips job, phase 2 (OD-33): the run lengths are now in SECONDS. Each clip's runs are measured in its own frames and divided
# by its own frame rate before pooling; a pooled time is rounded up to 0.1 s. n_ref is 1.0 s (it was 30 frames, "about 1 s").
CONVENTIONS = {"n_ref_s": 1.0, "edge_frac": 0.99, "q_top": 0.10,
               "levels": {"h_off": "p95 per clip, then the median over clips", "n_stay_s": "p95, pooled, rounded up to 0.1 s",
                          "d_pair": "p10, pooled", "n_hold_s": "p75, pooled, rounded up to 0.1 s"}}


def _up(x: float) -> float:
    """Round a time up to the next 0.1 s (a tiny float error is not rounded up)."""
    return round(float(np.ceil(round(x * 10, 6))) / 10, 1)


def load(clip_dir: Path) -> dict:
    clip = paths.load_json(clip_dir / "clip.json")
    fr = rechain.read_frames(clip_dir / "frames.csv")
    torso = ai.torso_length(rechain.build_filled(fr, clip["video"]["fps"])).median_px
    sig = cw.signals(fr, clip["video"]["height"], CONVENTIONS["edge_frac"])
    return {"name": clip["original_filename"], "id": clip["id"], "fps": clip["video"]["fps"], "n": fr["n"], "torso": torso, "sig": sig}


def derive(clips: list[dict]) -> tuple[dict, dict]:
    per = {c["name"]: {"frames": c["n"], "fps": c["fps"], "torso_px": round(c["torso"], 2)} for c in clips}
    floors, hs = {}, []
    for c in clips:                                    # 1. on-floor noise band of the lower foot, first n_ref in-frame frames
        s = c["sig"]
        n_ref = cw.to_frames(CONVENTIONS["n_ref_s"], c["fps"])
        idx = np.where(s["in_frame"])[0]
        ref = idx[:n_ref]
        fl = float(np.median(s["lowest"][ref]))
        floors[c["name"]] = fl
        p95 = float(np.percentile((fl - s["lowest"][ref]) / c["torso"], 95))
        hs.append(p95)
        per[c["name"]].update(first_feet_in_frame=int(idx[0]), floor_y_px=round(fl, 1), ref_p95_foot_height_torso=round(p95, 4))
    h_off = float(np.median(hs))
    flicker, sep_pool, together = [], [], []
    longest = {}
    for c in clips:                                    # 2. lengths of off-floor runs other than each clip's longest
        rs = cw._runs(cw.off_mask(c["sig"], floors[c["name"]], c["torso"], h_off))
        L = sorted(e - s + 1 for s, e in rs)
        flicker += [x / c["fps"] for x in L[:-1]]
        longest[c["name"]] = max(rs, key=lambda r: r[1] - r[0]) if rs else None
        per[c["name"]].update(off_floor_run_lengths=L, longest_off_floor_run=list(longest[c["name"]]) if rs else None)
    n_stay_s = _up(np.percentile(flicker, 95)) if flicker else 0.1
    for c in clips:                                    # 3. wrist separation inside the longest off-floor run
        if longest[c["name"]] is None:
            continue
        a, b = longest[c["name"]]
        sep = c["sig"]["wrist_sep_px"] / c["torso"]
        seg = (np.arange(c["n"]) >= a) & (np.arange(c["n"]) <= b) & np.isfinite(sep)
        sep_pool += list(sep[seg])
        per[c["name"]]["wrist_sep_frames"] = int(seg.sum())
    d_pair = float(np.percentile(sep_pool, 10))
    for c in clips:                                    # 4. lengths of the wrists-together runs inside that run
        if longest[c["name"]] is None:
            continue
        a, b = longest[c["name"]]
        sep = c["sig"]["wrist_sep_px"] / c["torso"]
        seg = (np.arange(c["n"]) >= a) & (np.arange(c["n"]) <= b) & np.isfinite(sep)
        with np.errstate(invalid="ignore"):
            tr = sorted(e - s + 1 for s, e in cw._runs(seg & (sep <= d_pair)))
        together += [x / c["fps"] for x in tr]
        per[c["name"]]["together_run_lengths"] = tr
    n_hold_s = _up(np.percentile(together, 75)) if together else 0.1
    cut = {"h_off": round(h_off, 4), "n_stay_s": n_stay_s, "d_pair": round(d_pair, 4), "n_hold_s": n_hold_s,
           "q_top": CONVENTIONS["q_top"], "n_ref_s": CONVENTIONS["n_ref_s"], "edge_frac": CONVENTIONS["edge_frac"]}
    pools = {"n_off_floor_runs_not_longest": len(flicker), "n_wrist_sep_frames": len(sep_pool), "n_together_runs": len(together)}
    if flicker:
        pools["n_stay_s_before_rounding"] = round(float(np.percentile(flicker, 95)), 4)
    if together:
        pools["n_hold_s_before_rounding"] = round(float(np.percentile(together, 75)), 4)
    return cut, {"per_clip": per, "pools": pools}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dirs", nargs="+", type=Path)
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--frames-from", default="the app's own processing (D-050 preset) on a scratch data folder")
    a = ap.parse_args()
    loaded = [load(d) for d in a.clip_dirs]
    used = [c for c in loaded if c["name"] not in a.exclude]
    cut, detail = derive(used)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip()
    out = {
        "_comment": "Climb window (job 3, phase 2): DRAFT, exploratory, not pre-registered. Cut-off values derived from the own clips' "
                    "frames.csv by app/tools/derive_climb_window.py (OD-25). The quantile levels are the conventions of "
                    "evaluation/3.6_climb_window/cutoffs.py, no literature source; the values come from the clips listed. "
                    "Same rule shape as DECISIONS.md D-058 (proposed), which used two Ego-Exo4D takes as well; this file does not.",
        "draft": True, "exploratory": True, **cut,
        "units": {"h_off": "torso lengths", "d_pair": "torso lengths", "n_stay_s": "seconds", "n_hold_s": "seconds", "n_ref_s": "seconds",
                  "edge_frac": "share of the picture height", "q_top": "share of the clip's wrist heights after START"},
        "derivation": {
            "h_off": "per clip: p95 of the lower ankle's height above the floor (torso lengths) over the first n_ref_s of frames with both feet in frame, floor = their median; then the median over clips",
            "n_stay_s": "p95 of the lengths (seconds, each clip's frames over its own frame rate) of every off-floor run except each clip's longest (initial floor, h_off), pooled, rounded up to 0.1 s",
            "d_pair": "p10 of the wrist-to-wrist distance (torso lengths) over each clip's longest off-floor run, pooled",
            "n_hold_s": "p75 of the lengths (seconds) of runs with wrist distance <= d_pair inside each clip's longest off-floor run, pooled, rounded up to 0.1 s",
            "conventions": "n_ref_s 1.0 s (was 30 frames), edge_frac 0.99 and q_top 0.10 are conventions taken from cutoffs.py, not derived",
            "frames": "the app turns each time into frames with the clip's own frame rate: nearest frame, half up, at least 1 (backend/climb_window.py to_frames)"},
        "frames_before_seconds": {"n_stay": 120, "n_hold": 12, "n_ref": 30, "note": "the frame counts used until the tips job (job 3, OD-25), derived from clips at about 30 fps"},
        "clips_used": [c["name"] for c in used], "clips_excluded": {n: "camera pans, image y is not a height (D-008, D-052)" for n in a.exclude},
        **detail,
        "made": {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "code": commit,
                 "machine": "Apple M2, 8 GB, macOS (Darwin 25.6.0)", "frames_from": a.frames_from},
    }
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
