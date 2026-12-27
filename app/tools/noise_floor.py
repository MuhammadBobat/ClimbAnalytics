"""Measurement noise floor from pose jitter only (job 3, phase 3; exploratory, not pre-registered; OD-26).

Usage (app venv, from the repo root):
  python -m app.tools.noise_floor <clip_dir> [...] --exclude-sigma IMG_2420.MOV --reps 200 --seed 20261226 --out app/config/noise_floor.json

1. Jitter size. In each clip, inside the pelvis pauses (frames.csv `plateau` = 1, D-036 / D-060), take the four trunk joints
   (shoulders and hips) where the joint is observed (tier 0) on three frames in a row inside one pause, and form the second
   difference p[t+1] - 2 p[t] + p[t-1] per image axis, in torso lengths. For independent jitter of size sigma per axis and a
   body that barely moves, that difference has standard deviation sqrt(6) x sigma; sigma = 1.4826 x MAD / sqrt(6) (a robust
   spread, so that the few real movements inside a pause count less). The same is reported over every frame as a check
   (movement makes it larger). The sigma used is the median of the per-clip values of the clips not excluded.
2. Re-run. To every body-joint position in frames.csv (observed and filled frames; the 12 joints the chain reads) add
   independent Gaussian noise of that sigma per axis (sigma x the clip's torso length in pixels), then run the frozen chain
   after gap filling (rechain.chain_measures: four-state classifier, hip speed summary, pauses; same settings as the app),
   `reps` times with a fixed seed. Change = noisy value - value of the same re-run without noise.
3. Per measure: per clip the 5th and 95th percentiles of the change; pooled over every clip's changes; and the "similar"
   band: the 5th to 95th percentile of the difference between two independent noisy re-runs of the same clip (pairs of
   re-runs), pooled, whose larger absolute end is the size of a difference that pose noise alone can make between two
   attempts (used by the route comparison, phase 6).
Covers pose noise only. It does not cover the practice effect, camera movement (D-054, D-052: the own clips carry a slow
camera drift), or differences between routes. Noise added on top of the pose model's own noise: an approximation.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.backend import paths, rechain

import absolute_immobility as ai  # noqa: E402

TRUNK = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]


def _sigma_from(d2: list[float]) -> float | None:
    if len(d2) < 20:
        return None
    a = np.asarray(d2)
    return float(1.4826 * np.median(np.abs(a - np.median(a))) / np.sqrt(6))


def jitter(fr: dict, torso_px: float) -> dict:
    n = fr["n"]
    in_pause = fr["plateau"]
    pause_id = np.cumsum(np.r_[in_pause[0], (in_pause[1:] & ~in_pause[:-1])]) * in_pause
    d_pause, d_all = [], []
    for j in TRUNK:
        p, obs = fr["pos"][j] / torso_px, fr["tier"][j] == 0
        for t in range(1, n - 1):
            if not (obs[t - 1] and obs[t] and obs[t + 1]):
                continue
            d2 = p[t + 1] - 2 * p[t] + p[t - 1]
            d_all += list(d2)
            if in_pause[t - 1] and in_pause[t] and in_pause[t + 1] and pause_id[t - 1] == pause_id[t + 1]:
                d_pause += list(d2)
    return {"sigma_pause_torso": _sigma_from(d_pause), "n_pause_values": len(d_pause),
            "sigma_all_frames_torso": _sigma_from(d_all), "n_all_values": len(d_all), "pause_frames": int(in_pause.sum())}


def run_clip(clip_dir: Path, sigma: float, reps: int, rng: np.random.Generator) -> dict:
    clip = paths.load_json(clip_dir / "clip.json")
    fps = clip["video"]["fps"]
    fr = rechain.read_frames(clip_dir / "frames.csv")
    filled0 = rechain.build_filled(fr, fps)
    torso_px = ai.torso_length(filled0).median_px
    base = rechain.values(rechain.chain_measures(filled0))
    ids = list(base)
    deltas = {k: [] for k in ids}
    t0 = time.time()
    for _ in range(reps):
        pos = {j: fr["pos"][j] + rng.normal(0.0, sigma * torso_px, fr["pos"][j].shape) for j in rechain.BODY12}
        v = rechain.values(rechain.chain_measures(rechain.build_filled(fr, fps, pos)))
        for k in ids:
            deltas[k].append(None if base[k] is None or v.get(k) is None else float(v[k]) - float(base[k]))
    return {"name": clip["original_filename"], "torso_px": torso_px, "base": base, "deltas": deltas,
            "seconds": round(time.time() - t0, 1), "jitter": jitter(fr, torso_px), "frames": fr["n"]}


def _q(x: list[float]) -> dict | None:
    a = np.asarray([v for v in x if v is not None])
    if not len(a):
        return None
    p5, p50, p95 = (float(v) for v in np.percentile(a, [5, 50, 95]))
    return {"p5": round(p5, 6), "median": round(p50, 6), "p95": round(p95, 6), "n": int(len(a))}


# Measures this method cannot move by construction: the noise is added only where a body point exists, so it never changes
# which frames lack one. Their zero spread says nothing, so they get no "similar" band (the comparison then says so).
NOT_MODELLED = {"state_share_unknown": "pose noise is added only where a body point exists, so it cannot change which moments the app could not judge"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dirs", nargs="+", type=Path)
    ap.add_argument("--exclude-sigma", nargs="*", default=[])
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    # 1. jitter per clip, sigma = median over the clips not excluded
    jit = {}
    for d in a.clip_dirs:
        clip = paths.load_json(d / "clip.json")
        fr = rechain.read_frames(d / "frames.csv")
        jit[clip["original_filename"]] = jitter(fr, ai.torso_length(rechain.build_filled(fr, clip["video"]["fps"])).median_px)
    use = [v["sigma_pause_torso"] for k, v in jit.items() if k not in a.exclude_sigma and v["sigma_pause_torso"] is not None]
    sigma = float(np.median(use))
    # 2. re-runs, one generator for all clips in the order given (fixed seed)
    rng = np.random.default_rng(a.seed)
    runs = [run_clip(d, sigma, a.reps, rng) for d in a.clip_dirs]
    # 3. bands
    ids = list(runs[0]["base"])
    measures = {}
    for k in ids:
        per, pooled, pair = {}, [], []
        for r in runs:
            d = r["deltas"][k]
            per[r["name"]] = {"value_without_added_noise": r["base"][k], **(_q(d) or {"p5": None, "median": None, "p95": None, "n": 0})}
            pooled += [v for v in d if v is not None]
            dd = [x for x in d if x is not None]
            pair += [dd[i] - dd[i + 1] for i in range(0, len(dd) - 1, 2)]
        pq, pp = _q(pooled), _q(pair)
        band = None if pp is None or k in NOT_MODELLED else round(max(abs(pp["p5"]), abs(pp["p95"])), 6)
        measures[k] = {"pooled": pq, "pair_difference": pp, "similar_band": band, "per_clip": per}
        if k in NOT_MODELLED:
            measures[k]["not_modelled"] = NOT_MODELLED[k]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip()
    out = {
        "_comment": "Measurement noise floor from pose noise only (job 3, phase 3; exploratory, not pre-registered; OD-26). Made by "
                    "app/tools/noise_floor.py; the method is written below and in that file.",
        "exploratory": True,
        "covers": "Pose noise only: how much each measure changes when the body points move by about as much as they jitter.",
        "not_covered": ["the practice effect (repeating a route changes the numbers on its own)",
                        "camera movement (D-052, D-054: the own clips carry a slow camera drift)", "differences between routes"],
        "method": {
            "jitter": "second differences p[t+1] - 2 p[t] + p[t-1] of the four trunk joints, observed on three frames in a row inside one pause "
                      "(frames.csv plateau = 1, D-036, D-060), per image axis, in torso lengths; sigma = 1.4826 x MAD / sqrt(6)",
            "sigma_used": "median of the per-clip pause sigmas of the clips not excluded",
            "rerun": "independent Gaussian noise of sigma per axis (sigma x torso px) added to every body-joint position in frames.csv "
                     "(observed and filled frames), then the frozen chain after gap filling (app/backend/rechain.py: four-state classifier, "
                     "hip speed summary, pauses; settings of the app), reps times with one fixed-seed generator",
            "change": "noisy value minus the value of the same re-run without added noise",
            "bands": "per clip and pooled: 5th and 95th percentile of the change; similar_band: the larger absolute end of the 5th to 95th "
                     "percentile of the difference between two independent noisy re-runs of the same clip (pairs), pooled",
            "conventions": "MAD scale 1.4826, the 5 to 95 percentile range, 200 re-runs and the seed are conventions, no literature source"},
        "sigma_torso": round(sigma, 6), "sigma_clips_used": [k for k in jit if k not in a.exclude_sigma],
        "sigma_clips_excluded": {k: "camera pans (D-052); listed, not used for sigma" for k in a.exclude_sigma},
        "jitter_per_clip": {k: {kk: (round(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in jit.items()},
        "reps": a.reps, "seed": a.seed, "clips": [r["name"] for r in runs], "frames": {r["name"]: r["frames"] for r in runs},
        "torso_px": {r["name"]: round(r["torso_px"], 2) for r in runs},
        "measures": measures,
        "made": {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "code": commit,
                 "machine": "Apple M2, 8 GB, macOS (Darwin 25.6.0)", "seconds_per_clip": {r["name"]: r["seconds"] for r in runs}},
    }
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("sigma_torso", "jitter_per_clip")}, indent=1))
    for k, m in measures.items():
        print(k, m["pooled"], "similar_band", m["similar_band"])


if __name__ == "__main__":
    main()
