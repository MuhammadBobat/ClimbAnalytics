"""
Step 3.6 (exploratory, not pre-registered): pose-only climb-window rule, DRAFT. Not in DECISIONS.md. Inputs: wlib.W (frozen D-050 keypoints, D-030 gap filling).
START: first frame where both feet are in frame and off the floor and stay off (N_STAY frames); floor re-estimated from the frames before START (fixed point).
END candidates: (a) highest pelvis / highest wrists, (b) both wrists together near the top and held, (c) clip end.
All cut-off VALUES are in cutoffs.json, computed by cutoffs.py from the clips' own signals before any comparison with the author's frames.
Camera assumption D-008 (fixed, perpendicular) is what makes image-y a floor-relative height; it fails for IMG_2420 (pans).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

CUT = None
def cut():
    global CUT
    if CUT is None:
        CUT = json.load(open(Path(__file__).parent / "cutoffs.json"))
    return CUT

EDGE_FRAC = 0.99      # box bottom at or beyond this share of image height = feet cut by the frame edge (tolerance, no literature source)
NREF = 30             # frames in the first floor reference window (about 1 s; convention, no literature source)
MAX_ITER = 10

def feet_state(w):
    la, ra = w.pos["left_ankle"][:, 1], w.pos["right_ankle"][:, 1]
    edge = (w.box[:, 1] + w.box[:, 3]) >= w.img_h * EDGE_FRAC
    in_frame = np.isfinite(la) & np.isfinite(ra) & ~edge
    return la, ra, in_frame

def lowest_foot_y(la, ra):
    return np.fmax(la, ra)        # image y grows downward: the lower foot has the larger y

def runs(mask):
    d = np.diff(np.r_[0, mask.astype(int), 0]); s = np.where(d == 1)[0]; e = np.where(d == -1)[0]
    return list(zip(s.tolist(), (e - 1).tolist()))

def off_mask(w, floor, h_off):
    la, ra, ok = feet_state(w)
    low = lowest_foot_y(la, ra)
    return ok & ((floor - low) / w.torso > h_off)       # lower foot higher than floor + h_off  =>  both feet off the floor

def first_stay(mask, n):
    for s, e in runs(mask):
        if e - s + 1 >= n:
            return s
    return None

def find_start(w, h_off=None, n_stay=None):
    h_off = cut()["H_OFF"] if h_off is None else h_off
    n_stay = int(cut()["N_STAY"]) if n_stay is None else n_stay
    la, ra, ok = feet_state(w)
    low = lowest_foot_y(la, ra)
    idx = np.where(ok)[0]
    if len(idx) < NREF:
        return dict(start=None, floor=None, note="feet never in frame for a reference window", iters=0)
    ref = idx[:NREF]
    floor = float(np.median(low[ref])); hist = []
    start = None
    for it in range(1, MAX_ITER + 1):
        m = off_mask(w, floor, h_off)
        s = first_stay(m, n_stay)
        hist.append((it, round(floor, 1), s))
        if s is None:
            return dict(start=None, floor=floor, note="no stay-off run found", iters=it, hist=hist)
        pre = idx[idx < s][-NREF:]               # the NREF in-frame frames just before START
        if len(pre) < 5:
            start = s; break
        nf = float(np.median(low[pre]))
        if abs(nf - floor) < 1e-6 or (start is not None and s == start):
            start = s; floor = nf; break
        floor, start = nf, s
    return dict(start=start, floor=floor, iters=it, hist=hist, first_feet_in_frame=int(idx[0]),
                note="start possibly late: feet out of frame before first_feet_in_frame" if idx[0] > 0 else "")

def pelvis_y(w):
    return (w.pos["left_hip"][:, 1] + w.pos["right_hip"][:, 1]) / 2

def wrist_stats(w):
    lw, rw = w.pos["left_wrist"], w.pos["right_wrist"]
    sep = np.hypot(*(lw - rw).T) / w.torso
    my = (lw[:, 1] + rw[:, 1]) / 2
    return sep, my

def end_a(w, start):
    py = pelvis_y(w).copy(); py[:start] = np.nan
    pel = int(np.nanargmin(py)) if np.isfinite(py).any() else None
    sep, my = wrist_stats(w); my = my.copy(); my[:start] = np.nan
    wri = int(np.nanargmin(my)) if np.isfinite(my).any() else None
    return pel, wri

def end_b(w, start, d_pair=None, q_top=None, n_hold=None):
    c = cut()
    d_pair = c["D_PAIR"] if d_pair is None else d_pair
    q_top = c["Q_TOP"] if q_top is None else q_top
    n_hold = int(c["N_HOLD"]) if n_hold is None else n_hold
    sep, my = wrist_stats(w)
    seg = np.arange(w.n) >= start
    known = np.isfinite(sep) & np.isfinite(my) & seg
    level = np.quantile(my[known], q_top)                 # per-clip near-top level (top decile of mean-wrist height in window)
    m = known & (sep <= d_pair) & (my <= level)
    for s, e in runs(m):
        if e - s + 1 >= n_hold:
            return s, e, float(level)
    return None, None, float(level)
