"""Re-run the frozen measure chain on a clip's saved frames.csv, without re-running pose (job 3, phases 2 and 3).

frames.csv carries, per body joint and frame, the gap-filled position and the occlusion tier (CONTRACT.md section 4). That is
what the chain after gap filling needs: the four-state classifier (D-035), pelvis speed and its summary (D-036) and the
plateau stops (D-036, D-060) all read FilledJoint positions and flags only. This module rebuilds those FilledJoint objects
from frames.csv and calls the same pipeline functions with the same settings as run_clip.compute_and_write. Nothing in the
pipeline is edited and no formula is copied.

What frames.csv does not carry, and what that changes:
- the pose script's own per-frame timestamps: here t = frame_idx / fps rounded to the millisecond, as the pose script writes
  timestamp_s (fps from clip.json, itself rounded to 4 decimals, so about 1 frame in 150 lands 1 ms off and the speed of the
  steps next to it differs slightly);
- positions are rounded to 0.01 px when frames.csv is written;
- the raw gap reason of a frame with no position (missing detection, low confidence, excluded): here every such frame is
  "missing_detection". It changes only the wording of an unknown-state reason, never a state or a share.
rechain_check() measures how far a re-run with no change lands from the clip's stored measures.json (phase 3 reports it).
"""
from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import paths
from .run_clip import COCO17, REPO, build_measures  # noqa: F401  (REPO puts the pipeline on sys.path)

import absolute_immobility as ai  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

BODY12 = [j for j in COCO17 if j not in ("nose", "left_eye", "right_eye", "left_ear", "right_ear")]
TIER_FLAG = {0: oh.Flag.OBSERVED, 1: oh.Flag.TIER1, 2: oh.Flag.TIER2, 3: oh.Flag.TIER3, 4: oh.Flag.UNAVAILABLE}


def read_frames(frames_csv: Path) -> dict:
    """Arrays from frames.csv: positions (n, 2) with NaN where none, tiers (n,) with -1 where empty, plus a few columns."""
    with open(frames_csv, newline="") as f:
        rows = list(csv.DictReader(f))
    n = len(rows)
    num = lambda s: float(s) if s not in ("", None) else np.nan  # noqa: E731
    pos = {j: np.array([[num(r[f"{j}_x"]), num(r[f"{j}_y"])] for r in rows], float).reshape(n, 2) for j in COCO17}
    tier = {j: np.array([int(r[f"{j}_tier"]) if r[f"{j}_tier"] not in ("", None) else -1 for r in rows], int) for j in COCO17}
    conf = {j: np.array([num(r[f"{j}_conf"]) for r in rows], float) for j in COCO17}
    box = np.array([[num(r[k]) for k in ("box_x1", "box_y1", "box_x2", "box_y2")] for r in rows], float).reshape(n, 4)
    return {"n": n, "pos": pos, "tier": tier, "conf": conf, "box": box,
            "found": np.array([r["climber_found"] == "1" for r in rows]),
            "state": [r["state"] for r in rows],
            "speed": np.array([num(r["pelvis_speed_torso_per_s"]) for r in rows], float),
            "plateau": np.array([r["plateau"] == "1" for r in rows])}


def build_filled(fr: dict, fps: float, pos: dict | None = None) -> dict:
    """FilledJoint per body joint from frames.csv arrays. `pos` replaces the positions (for the noise re-run); the flags
    stay those of frames.csv. A frame keeps a position only where its tier is 0 or 2 (as written), and a position given in
    `pos` for any other frame is ignored."""
    n = fr["n"]
    ts = [round(t / fps, 3) for t in range(n)]       # the pose script writes timestamp_s to the millisecond (see rechain_check)
    P = pos or fr["pos"]
    out = {}
    for j in BODY12:
        tiers = fr["tier"][j]
        flags = [TIER_FLAG.get(int(k), oh.Flag.UNAVAILABLE) for k in tiers]
        positions = [(float(P[j][t, 0]), float(P[j][t, 1])) if flags[t] in (oh.Flag.OBSERVED, oh.Flag.TIER2)
                     and np.isfinite(P[j][t]).all() else None for t in range(n)]
        raw_pos = [p if flags[t] == oh.Flag.OBSERVED else None for t, p in enumerate(positions)]
        reasons = [None if p is not None else metrics.GAP_MISSING_DETECTION for p in raw_pos]
        confs = [None if not np.isfinite(c) else float(c) for c in fr["conf"][j]]
        raw = metrics.JointSeries(j, raw_pos, list(ts), reasons, confs)
        out[j] = oh.FilledJoint(j, raw, positions, flags, [None] * n, [None] * n, [])
    return out


def slice_filled(filled: dict, first: int, last: int) -> dict:
    """Frames first..last of every joint (the same slicing as validation/usable_takes.slice_filled, D-059)."""
    sl = slice(first, last + 1)
    out = {}
    for name, f in filled.items():
        r = f.raw
        raw = metrics.JointSeries(r.joint_name, r.positions[sl], r.timestamps[sl], r.gap_reasons[sl],
                                  None if r.confidences is None else r.confidences[sl])
        out[name] = replace(f, raw=raw, positions=f.positions[sl], flags=f.flags[sl], methods=f.methods[sl],
                            sigma_px=f.sigma_px[sl], events=[])
    return out


def chain_measures(filled: dict) -> list[dict]:
    """The displayed measures of run_clip.build_measures, from the same pipeline calls and settings as compute_and_write
    (classifier: known_groups_config primary z and minimum duration, D-004a, D-035; speed summary D-036; plateaus: the
    plateau_grid primary, D-060). A call that fails leaves its measures not_available, as in compute_and_write."""
    cfg = paths.load_json(paths.KNOWN_GROUPS_CONFIG)
    z, dur = cfg["primary"]["threshold_z"], cfg["primary"]["min_state_duration_s"]
    pd_, pm = cfg["plateau_grid"]["primary"]["displacement_torso"], cfg["plateau_grid"]["primary"]["min_duration_s"]
    cls = speed = plateau = None
    try:
        cls = sc.classify_clip(filled, threshold_z=z, min_state_duration_s=dur).summary()
    except Exception:  # noqa: BLE001
        cls = None
    try:
        speed = ai.speed_summary(filled)
    except Exception:  # noqa: BLE001
        speed = None
    try:
        plateau = ai.plateau_stops(filled, pd_, pm)
    except Exception:  # noqa: BLE001
        plateau = None
    return build_measures(cls, speed, plateau, {"displacement_torso": pd_, "min_duration_s": pm})


def values(measures: list[dict]) -> dict:
    return {m["id"]: m["value"] for m in measures}


def rechain_check(clip_dir: Path) -> dict:
    """Largest absolute difference, per measure, between the stored measures.json and a re-run from frames.csv with no change."""
    clip = paths.load_json(clip_dir / "clip.json")
    fr = read_frames(clip_dir / "frames.csv")
    again = values(chain_measures(build_filled(fr, clip["video"]["fps"])))
    stored = values(paths.load_json(clip_dir / "measures.json")["measures"])
    out = {}
    for k, v in stored.items():
        w = again.get(k)
        out[k] = None if (v is None or w is None) else abs(float(v) - float(w))
        if (v is None) != (w is None):
            out[k] = "one is missing"
    return out
