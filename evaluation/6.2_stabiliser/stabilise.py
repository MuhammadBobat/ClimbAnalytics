"""
Optional keypoint stabiliser (step 6.2, exploratory, OFF by default, not wired into the pipeline; proposed, nothing validated).

Why keypoints and not frames: the camera motion is a per-frame global similarity transform estimated from the background (estimate_motion.py),
so the keypoints (and hold positions) can be mapped through it without re-running the person detector or the pose model; warping frames would
need both re-run for no gain at this precision (the estimate is already sub-pixel, see REPORT.md).

Modes:
  "shake"  (default when enabled) remove only the high-frequency camera motion (1 s moving median of the transform parameters is kept as the
           camera path); slow drift and pans stay. Local, so no accumulation error.
  "full"   map every frame to the first frame (all camera motion removed). Accumulates the error of chaining similarity transforms; a similarity is
           only an approximation of a tilting or approaching camera, so use only for gentle camera motion (REPORT.md).

Usage:
    m = stabilise.load_motion(npz_path)
    joints = stabilise.maybe_stabilise(joints, m, enabled=False)        # enabled=False returns `joints` itself, unchanged
    joints = stabilise.maybe_stabilise(joints, m, enabled=True, mode="shake")
    pt = stabilise.map_point(m, frame_idx, (x, y), mode="shake")        # a hold (or any point) seen in frame `frame_idx`
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shake_lib as S  # noqa: E402
from metrics import JointSeries  # noqa: E402


@dataclass
class Motion:
    C: np.ndarray      # (n,3,3) cumulative camera transform, reference frame -> frame t
    fps: float
    ok: np.ndarray     # per frame pair: estimate valid

    def K(self, mode: str) -> np.ndarray:
        if mode not in ("shake", "full"):
            raise ValueError("mode must be 'shake' or 'full'")
        return S.correction_matrices(self.C, S.window_frames(self.fps), full=(mode == "full"))


def load_motion(path) -> Motion:
    z = np.load(path)
    return Motion(S.cumulative(z["M"][0], z["ok"]), float(z["fps"]), z["ok"])


def stabilise_joints(joints: dict[str, JointSeries], motion: Motion, mode: str = "shake") -> dict[str, JointSeries]:
    """New JointSeries with every position mapped through the per-frame correction. Gaps stay gaps; timestamps, reasons and confidences kept."""
    K = motion.K(mode)
    out = {}
    for name, js in joints.items():
        n = len(js.positions)
        if n != len(K):
            raise ValueError(f"{name}: {n} frames but motion has {len(K)}")
        pts = np.array([p if p is not None else (np.nan, np.nan) for p in js.positions], float)
        mapped = S.apply_points(K, pts)
        pos = [None if js.positions[t] is None else (float(mapped[t, 0]), float(mapped[t, 1])) for t in range(n)]
        out[name] = JointSeries(name, pos, list(js.timestamps), list(js.gap_reasons), None if js.confidences is None else list(js.confidences))
    return out


def maybe_stabilise(joints, motion: Motion | None, enabled: bool = False, mode: str = "shake"):
    """The switch: with enabled False (the default) the input is returned as is (same object)."""
    if not enabled:
        return joints
    if motion is None:
        raise ValueError("stabilisation enabled but no motion given")
    return stabilise_joints(joints, motion, mode)


def map_point(motion: Motion, frame_idx: int, xy, mode: str = "shake"):
    """Map a point seen in frame `frame_idx` (a hold detected in that frame) into the stabilised coordinates of the keypoints."""
    K = motion.K(mode)[frame_idx]
    v = K @ np.array([xy[0], xy[1], 1.0])
    return float(v[0]), float(v[1])
