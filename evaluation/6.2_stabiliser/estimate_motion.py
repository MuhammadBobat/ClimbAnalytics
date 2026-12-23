"""
Step 6.2 (exploratory): estimate the camera motion of one clip from background features, climber masked (PROTOCOL.md part b).
Writes ~/lab22-data/exp/occl/shake/<clip>.npz (outside the repo): per frame pair t-1 -> t a 3x3 similarity matrix in ORIGINAL pixel
coordinates for (full, half1, half2) where half1/half2 are least-squares refits on two disjoint random halves of the inlier features,
plus inlier counts. Frames are processed in memory only; no frame is written or displayed.

  ~/venvs/climbanalytics-np232/bin/python estimate_motion.py [clip ...]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402

OUT = Path.home() / "lab22-data/exp/occl/shake"
MAXC, QUAL, MIND = 800, 0.01, 8
FB_TOL, RANSAC_THR, MIN_INL = 0.3, 0.5, 20
PAD = 0.20          # person box expansion


def video_path(name):
    if name in C.OWN:
        return C.REPO / "footage/test" / f"{name}.MOV"
    priv, _ = C.TAKES[name]
    return Path.home() / f"lab22-data/smoke/in_{priv}/cam03.mp4"


def lsq_similarity(src, dst):
    """x' = a x - b y + tx ; y' = b x + a y + ty, least squares. Returns 3x3."""
    x, y = src[:, 0], src[:, 1]
    A = np.zeros((2 * len(src), 4)); r = np.zeros(2 * len(src))
    A[0::2] = np.c_[x, -y, np.ones_like(x), np.zeros_like(x)]; r[0::2] = dst[:, 0]
    A[1::2] = np.c_[y, x, np.zeros_like(x), np.ones_like(x)]; r[1::2] = dst[:, 1]
    a, b, tx, ty = np.linalg.lstsq(A, r, rcond=None)[0]
    return np.array([[a, -b, tx], [b, a, ty], [0, 0, 1.0]])


def person_mask(shape, box, scale):
    m = np.full(shape, 255, np.uint8)
    if box is not None and not np.isnan(box).any():
        x, y, w, h = box * scale
        x0, y0 = int(max(0, x - PAD * w)), int(max(0, y - PAD * h))
        x1, y1 = int(min(shape[1], x + w * (1 + PAD))), int(min(shape[0], y + h * (1 + PAD)))
        m[y0:y1, x0:x1] = 0
    return m


def run(name, first=0, last=None, inject=None, out=None):
    """first/last (clip-relative frame indices) and inject(t, bgr_frame) -> bgr_frame are for validate_estimator.py only."""
    clip = C.load(name)
    a = (0 if name in C.OWN else C.TAKES[name][1][0]) + first
    cap = cv2.VideoCapture(str(video_path(name)))
    if a:
        cap.set(cv2.CAP_PROP_POS_FRAMES, a)
    n = (clip.n if last is None else last + 1) - first
    clip_box = clip.box[first:first + n]
    rng = np.random.default_rng(20261223)
    M = np.tile(np.eye(3), (3, n, 1, 1)); inl = np.zeros(n, int); trk = np.zeros(n, int); ok = np.zeros(n, bool)
    prev = None; scale = None; lastbox = None; t0 = time.time()
    for t in range(n):
        okr, fr = cap.read()
        if not okr:
            print(f"{name}: video ended at {t} of {n}", flush=True)
            break
        if scale is None:
            scale = 0.5 if fr.shape[1] > 1000 else 1.0
            print(f"{name}: frame shape {fr.shape}, scale {scale}", flush=True)
        if inject is not None:
            fr = inject(t, fr)
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        if scale != 1.0:
            g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        box = clip_box[t] if not np.isnan(clip_box[t]).any() else lastbox
        lastbox = box
        if prev is not None:
            pg, pbox = prev
            mask = person_mask(g.shape, box, scale) & person_mask(g.shape, pbox, scale)
            p0 = cv2.goodFeaturesToTrack(pg, MAXC, QUAL, MIND, mask=mask)
            if p0 is not None and len(p0) >= MIN_INL:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(pg, g, p0, None, winSize=(21, 21), maxLevel=3)
                p0b, st2, _ = cv2.calcOpticalFlowPyrLK(g, pg, p1, None, winSize=(21, 21), maxLevel=3)
                good = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.hypot(*(p0b - p0)[:, 0].T) < FB_TOL)
                s0, s1 = p0[good, 0], p1[good, 0]
                trk[t] = len(s0)
                if len(s0) >= MIN_INL:
                    A, inliers = cv2.estimateAffinePartial2D(s0, s1, method=cv2.RANSAC, ransacReprojThreshold=RANSAC_THR)
                    if A is not None and inliers is not None and inliers.sum() >= MIN_INL:
                        idx = np.flatnonzero(inliers[:, 0])
                        inl[t] = len(idx)
                        perm = rng.permutation(idx)
                        h = len(perm) // 2
                        for k, sel in enumerate((idx, perm[:h], perm[h:2 * h])):
                            m = lsq_similarity(s0[sel], s1[sel])
                            # to original coordinates: p_s = scale * p  ->  linear part same, translation / scale
                            m[0, 2] /= scale; m[1, 2] /= scale
                            # x' = A (s x) + b -> original: x'/s = A x + b/s
                            M[k, t] = m
                        ok[t] = True
        prev = (g, box)
        if t % 500 == 0:
            print(f"{name}: {t}/{n} {time.time()-t0:.0f}s", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if out is None:
        out = OUT / f"{name}.npz"
    np.savez_compressed(out, M=M, inliers=inl, tracked=trk, ok=ok, fps=clip.fps, n=n, scale=scale)
    print(f"{name}: valid pairs {ok.sum()} of {n - 1}, median inliers {np.median(inl[ok]) if ok.any() else 0}", flush=True)


if __name__ == "__main__":
    for nm in (sys.argv[1:] or C.ALL):
        if (OUT / f"{nm}.npz").exists():
            print(f"{nm}: cached", flush=True)
            continue
        run(nm)
