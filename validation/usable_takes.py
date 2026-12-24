"""
Usable-take filter (D-059, proposed; step before known_groups_eval.py). NOT a pipeline module.

Order (fixed in validation/known_groups_config.json, "usable_take"): (1) the climb window (given by the caller; D-058), (2) crop frames where any trunk joint
(both shoulders, both hips) has no usable position (usable = observed or D-030 tier 2; gaps of up to 20 frames are filled by D-030 first), (3) keep the
LONGEST continuous piece (no stitching), (4) the piece must last at least min_piece_s (a run of N frames lasts N frame intervals, D-035 item 8).
Returns the piece, or the reason the take is lost. Nothing here reads footage.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import absolute_immobility as ai  # noqa: E402
from occlusion_handling import TRUNK, FilledJoint, Flag  # noqa: E402

USABLE = (Flag.OBSERVED, Flag.TIER2)


def trunk_usable(filled: dict[str, FilledJoint]) -> np.ndarray:
    n = len(next(iter(filled.values())).flags)
    ok = np.ones(n, bool)
    for j in TRUNK:
        ok &= np.array([(f in USABLE) and (p is not None) for f, p in zip(filled[j].flags, filled[j].positions)])
    return ok


def longest_run(mask: np.ndarray, first: int, last: int):
    best, i = None, first
    while i <= last:
        if mask[i]:
            j = i
            while j + 1 <= last and mask[j + 1]:
                j += 1
            if best is None or (j - i) > (best[1] - best[0]):
                best = (i, j)          # ties: the earlier piece
            i = j + 1
        else:
            i += 1
    return best


def usable_piece(filled: dict[str, FilledJoint], window: tuple[int, int] | None, min_piece_s: float) -> dict:
    n = len(next(iter(filled.values())).flags)
    a, b = (0, n - 1) if window is None else (max(0, window[0]), min(n - 1, window[1]))
    n_window = b - a + 1
    if n_window <= 0:
        return {"status": "empty_window", "n_window": 0, "n_piece": 0, "share_cropped": np.nan}
    piece = longest_run(trunk_usable(filled), a, b)
    if piece is None:
        return {"status": "no_usable_frames", "n_window": n_window, "n_piece": 0, "share_cropped": 1.0}
    ts = list(next(iter(filled.values())).raw.timestamps)
    dur = ai._duration(ts, piece[0], piece[1])
    n_piece = piece[1] - piece[0] + 1
    out = {"n_window": n_window, "n_piece": n_piece, "share_cropped": 1 - n_piece / n_window, "first": piece[0], "last": piece[1], "duration_s": dur}
    out["status"] = "ok" if dur >= min_piece_s - 1e-9 else "too_short"
    return out


def slice_filled(filled: dict[str, FilledJoint], first: int, last: int) -> dict[str, FilledJoint]:
    from metrics import JointSeries
    sl = slice(first, last + 1)
    out = {}
    for n, f in filled.items():
        r = f.raw
        raw = JointSeries(r.joint_name, r.positions[sl], r.timestamps[sl], r.gap_reasons[sl], None if r.confidences is None else r.confidences[sl])
        out[n] = replace(f, raw=raw, positions=f.positions[sl], flags=f.flags[sl], methods=f.methods[sl], sigma_px=f.sigma_px[sl], events=[])
    return out
