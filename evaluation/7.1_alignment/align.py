"""Plan step 7.1: cross-session hold-layout alignment prototype (D-020, D-067; exploratory, not pre-registered).

NOT wired into the app or the pipeline. Estimates a plane homography between two views of the same wall from the hold
centres the detector finds, with colour (and class) as a constraint, by RANSAC. Manual four-corner points (D-013) are
the documented fallback and are NOT tested here (they need the author's clicks).

Method (every setting is an engineering heuristic with no literature source; DECISIONS.md D-070):
  holds   arm B (D-049) via hold_detection.load_detector(device, checkpoint=Path(...)) and detect_holds_in_frame at
          hold_detection.DEFAULT_DETECTOR_CONF; per detection: polygon area centroid, sqrt(area), class, median CIELAB
          colour (OpenCV 8-bit Lab) over the rasterised polygon (hold_detection._polygon_mask).
  pairs   candidate correspondences: same class and, if a colour gate is set, Lab distance <= gate.
  stage 1 RANSAC over 2-correspondence samples -> similarity (scale, rotation, shift); scale limited to [0.25, 4];
          score = A holds whose mapped centre has a colour-compatible B hold within R1 = 3% of B's diagonal.
  stage 2 the best hypothesis' one-to-one nearest pairs -> cv2.findHomography(RANSAC, R2 = 1% of the diagonal);
          two rounds of re-pairing under the current homography and refitting on the inliers.
  output  H (A -> B) or no homography if fewer than 4 correspondences survive.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MAIN = Path("/Users/muhammadbobat/Desktop/University/ClimbAnalytics")   # read-only inputs (photos, checkpoint)
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import hold_detection as hd  # noqa: E402

CKPT = MAIN / "training/checkpoints/b/weights/best.pt"     # D-049 arm B, sha256 7b27cbc3...
SCALE_RANGE = (0.25, 4.0)
R1_FRAC = 0.03
R2_FRAC = 0.01
N_ITER = 3000
MIN_CORR = 4


@dataclass
class Holds:
    xy: np.ndarray      # (n, 2) centroids, px
    size: np.ndarray    # (n,) sqrt(area), px
    cls: np.ndarray     # (n,) class id
    lab: np.ndarray     # (n, 3) median Lab (OpenCV 8-bit scale)
    shape: tuple        # (h, w)


def load(device: str = "cpu"):
    det = hd.load_detector(device, checkpoint=CKPT)
    return det, hd.resolve_class_names(det)


def detect(det, img: np.ndarray, device: str = "cpu") -> Holds:
    dets = hd.detect_holds_in_frame(det, img, hd.DEFAULT_DETECTOR_CONF, device)
    lab_img = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    xy, size, cls, lab = [], [], [], []
    for cid, poly, _box, _conf in dets:
        p = np.asarray(poly, np.float32)
        m = cv2.moments(p)
        if m["m00"] <= 1.0:
            continue
        mask = hd._polygon_mask(img.shape[:2], poly)
        px = lab_img[mask.astype(bool)]
        if len(px) == 0:
            continue
        xy.append((m["m10"] / m["m00"], m["m01"] / m["m00"]))
        size.append(math.sqrt(m["m00"]))
        cls.append(cid)
        lab.append(np.median(px, axis=0))
    return Holds(np.asarray(xy, float).reshape(-1, 2), np.asarray(size, float), np.asarray(cls, int),
                 np.asarray(lab, float).reshape(-1, 3), img.shape[:2])


def _compat(a: Holds, b: Holds, gate: float | None) -> np.ndarray:
    ok = a.cls[:, None] == b.cls[None, :]
    if gate is not None:
        d = np.linalg.norm(a.lab[:, None, :] - b.lab[None, :, :], axis=2)
        ok &= d <= gate
    return ok


def _similarity(p1, p2, q1, q2):
    """2x3 similarity taking p1->q1, p2->q2 (complex-number form)."""
    zp1, zp2, zq1, zq2 = complex(*p1), complex(*p2), complex(*q1), complex(*q2)
    if abs(zp2 - zp1) < 1e-6:
        return None, None
    a = (zq2 - zq1) / (zp2 - zp1)
    b = zq1 - a * zp1
    return np.array([[a.real, -a.imag, b.real], [a.imag, a.real, b.imag]]), abs(a)


def _pair_nearest(pa_mapped: np.ndarray, b: Holds, compat: np.ndarray, radius: float):
    """One-to-one greedy nearest pairing of mapped A points to compatible B holds within radius."""
    if len(pa_mapped) == 0 or len(b.xy) == 0:
        return []
    d = np.linalg.norm(pa_mapped[:, None, :] - b.xy[None, :, :], axis=2)
    d[~compat] = np.inf
    pairs, used_a, used_b = [], set(), set()
    for k in np.argsort(d, axis=None):
        i, j = divmod(int(k), d.shape[1])
        if d[i, j] > radius:
            break
        if i in used_a or j in used_b:
            continue
        pairs.append((i, j))
        used_a.add(i)
        used_b.add(j)
    return pairs


def _apply(H: np.ndarray, p: np.ndarray) -> np.ndarray:
    if len(p) == 0:
        return p.reshape(0, 2)
    return cv2.perspectiveTransform(p.reshape(-1, 1, 2).astype(np.float64), H).reshape(-1, 2)


def estimate(a: Holds, b: Holds, gate: float | None, seed: int = 0) -> dict:
    """Homography A -> B from hold layouts. Returns dict with H (or None), counts and the reason for a failure."""
    diag = math.hypot(*b.shape)
    r1, r2 = R1_FRAC * diag, R2_FRAC * diag
    out = {"H": None, "n_a": len(a.xy), "n_b": len(b.xy), "n_candidates": 0, "stage1_inliers": 0, "n_corr": 0,
           "reason": None}
    if len(a.xy) < MIN_CORR or len(b.xy) < MIN_CORR:
        out["reason"] = "fewer_than_4_holds"
        return out
    compat = _compat(a, b, gate)
    cand = np.argwhere(compat)
    out["n_candidates"] = int(len(cand))
    if len(cand) < 2:
        out["reason"] = "too_few_candidate_pairs"
        return out
    rng = np.random.default_rng(seed)
    best, best_M = -1, None
    for _ in range(N_ITER):
        k1, k2 = rng.choice(len(cand), 2, replace=False)
        (i1, j1), (i2, j2) = cand[k1], cand[k2]
        if i1 == i2 or j1 == j2:
            continue
        M, s = _similarity(a.xy[i1], a.xy[i2], b.xy[j1], b.xy[j2])
        if M is None or not (SCALE_RANGE[0] <= s <= SCALE_RANGE[1]):
            continue
        mapped = a.xy @ M[:, :2].T + M[:, 2]
        n_in = len(_pair_nearest(mapped, b, compat, r1))
        if n_in > best:
            best, best_M = n_in, M
    out["stage1_inliers"] = int(max(best, 0))
    if best_M is None or best < MIN_CORR:
        out["reason"] = "stage1_fewer_than_4_inliers"
        return out
    pairs = _pair_nearest(a.xy @ best_M[:, :2].T + best_M[:, 2], b, compat, r1)
    H = None
    for _round in range(3):
        if len(pairs) < MIN_CORR:
            break
        src = a.xy[[i for i, _ in pairs]]
        dst = b.xy[[j for _, j in pairs]]
        Hn, inl = cv2.findHomography(src, dst, cv2.RANSAC, r2, maxIters=2000, confidence=0.999)
        if Hn is None or inl is None or int(inl.sum()) < MIN_CORR:
            break
        H = Hn
        pairs = _pair_nearest(_apply(H, a.xy), b, compat, r2)
    if H is None:
        out["reason"] = "stage2_no_homography"
        return out
    out["H"] = H
    out["n_corr"] = len(pairs)
    out["pairs"] = pairs
    return out


def corner_error(H_est: np.ndarray, H_ref: np.ndarray, shape_a) -> float:
    h, w = shape_a
    c = np.array([[0, 0], [w, 0], [w, h], [0, h]], float)
    return float(np.linalg.norm(_apply(H_est, c) - _apply(H_ref, c), axis=1).mean())


def point_errors(H_est: np.ndarray, H_ref: np.ndarray, pts: np.ndarray) -> np.ndarray:
    return np.linalg.norm(_apply(H_est, pts) - _apply(H_ref, pts), axis=1)
