"""
Camera-motion helpers for step 6.2 (exploratory, optional, not wired into the pipeline). Pure numpy/scipy.
Convention: a wall point w (reference-frame pixel coordinates) appears at C[t] @ w in frame t; C[0] = I.
The correction maps a point seen in frame t to where it would be if the camera had followed its own smoothed path
(shake removed, slow drift and pans kept) or, with full=True, to the reference frame (all camera motion removed).
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter


def cumulative(M_pairs: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """M_pairs[t] maps frame t-1 -> t (3x3). Invalid pairs count as identity (no motion estimated)."""
    n = len(M_pairs)
    C = np.empty((n, 3, 3))
    C[0] = np.eye(3)
    for t in range(1, n):
        C[t] = (M_pairs[t] if ok[t] else np.eye(3)) @ C[t - 1]
    return C


def decompose(C: np.ndarray):
    a, b = C[:, 0, 0], C[:, 1, 0]
    return C[:, 0, 2].copy(), C[:, 1, 2].copy(), np.arctan2(b, a), np.log(np.hypot(a, b))


def compose(tx, ty, ang, ls) -> np.ndarray:
    s = np.exp(ls)
    out = np.zeros((len(tx), 3, 3))
    out[:, 0, 0], out[:, 0, 1] = s * np.cos(ang), -s * np.sin(ang)
    out[:, 1, 0], out[:, 1, 1] = s * np.sin(ang), s * np.cos(ang)
    out[:, 0, 2], out[:, 1, 2], out[:, 2, 2] = tx, ty, 1.0
    return out


def window_frames(fps: float, seconds: float = 1.0) -> int:
    w = int(round(fps * seconds))
    return w if w % 2 == 1 else w + 1


def smooth_path(C: np.ndarray, window: int) -> np.ndarray:
    """Moving median of the similarity parameters (tx, ty, angle, log scale), edges by nearest value."""
    tx, ty, ang, ls = decompose(C)
    f = lambda v: median_filter(v, size=window, mode="nearest")
    return compose(f(tx), f(ty), f(ang), f(ls))


def correction_matrices(C: np.ndarray, window: int, full: bool = False) -> np.ndarray:
    """K[t] with stabilised point = K[t] @ observed point. full=True: to the reference frame (K = C^-1)."""
    inv = np.linalg.inv(C)
    return inv if full else smooth_path(C, window) @ inv


def apply_points(K: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """pts (n,2) one point per frame (NaN stays NaN); K (n,3,3)."""
    out = np.einsum("nij,nj->ni", K[:, :2, :2], pts) + K[:, :2, 2]
    out[np.isnan(pts).any(axis=1)] = np.nan
    return out


def camera_displacement(C: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Image displacement of the fixed reference point q caused by the camera motion, (n,2) px."""
    return np.einsum("nij,j->ni", C[:, :2, :2], q) + C[:, :2, 2] - q


def highpass(v: np.ndarray, window: int) -> np.ndarray:
    return v - median_filter(v, size=(window,) + (1,) * (v.ndim - 1), mode="nearest")
