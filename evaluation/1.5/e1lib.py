"""
E1 library (exploratory, post hoc, not pre-registered; evaluation/1.5/PLAN.md): cache reading, tracking rules
replayed from cached boxes, the seated-person cluster, and the per-take metrics. Pure Python + numpy.
Tracking rule T1 follows person_lock.py (D-024, D-027) with an extra acquisition option; with acq="conf" it must
give the same boxes as person_lock.select_climber_box (checked in test_e1lib.py).
"""
from __future__ import annotations

import csv
import math
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from person_lock import Box  # noqa: E402

EXP = Path.home() / "lab22-data/exp"
# climb windows (inclusive), PLAN.md. Minnesota start unknown: scored from frame 0.
WINDOWS = {"uniandes": (336, 1462), "minnesota": (0, 598)}
OUTSIDE = {"uniandes": [(0, 335), (1463, 10**9)], "minnesota": [(599, 10**9)]}
N_FRAMES = {"uniandes": 1521, "minnesota": 970}


def load_cache(path: Path, n_frames: int, floor: float = 0.0) -> list[list[Box]]:
    out: list[list[Box]] = [[] for _ in range(n_frames)]
    with open(path) as f:
        for r in csv.DictReader(f):
            if r["box_idx"] == "-1":
                continue
            c = float(r["conf"])
            if c >= floor:
                out[int(r["frame_idx"])].append(Box(float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"]), c))
    return out


def load_ms(path: Path) -> float:
    v = [float(r["ms"]) for r in csv.DictReader(open(path))]
    return statistics.median(v) if v else float("nan")


# ---------- T0 / T1: nearest-box lock with optional gates (person_lock.py rule family) ----------
@dataclass(frozen=True)
class Rule:
    conf_main: float = 0.5
    conf_rescue: float | None = None
    g0: float | None = None
    size_s: float | None = None
    size_k: int = 10
    release_n: int | None = None
    acq: str = "conf"          # first / re-acquired box: "conf" = highest confidence, "tall" = tallest

    def label(self) -> str:
        return (f"cm={self.conf_main:g} g0={self.g0} s={self.size_s} c={self.conf_rescue} "
                f"N={self.release_n} acq={self.acq}")


def _pick(boxes: list[Box], acq: str) -> Box:
    return max(boxes, key=(lambda b: b.conf) if acq == "conf" else (lambda b: (b.h, b.conf)))


def replay_lock(frames: list[list[Box]], rule: Rule) -> list[Box | None]:
    center, heights, gap = None, [], 0
    out: list[Box | None] = []
    for boxes in frames:
        main = [b for b in boxes if b.conf >= rule.conf_main]
        resc = ([b for b in boxes if rule.conf_rescue <= b.conf < rule.conf_main] if rule.conf_rescue else [])
        chosen, reset = None, False
        if center is None:
            if main:
                chosen, reset = _pick(main, rule.acq), True
        elif rule.release_n is not None and gap >= rule.release_n and main:
            chosen, reset = _pick(main, rule.acq), True
        else:
            href = statistics.median(heights[-rule.size_k:])

            def ok(b):
                if rule.g0 is not None:
                    if math.hypot(b.center[0] - center[0], b.center[1] - center[1]) > rule.g0 * href:
                        return False
                if rule.size_s is not None:
                    r = b.h / href
                    if r > rule.size_s or r < 1 / rule.size_s:
                        return False
                return True
            for pool in (main, resc):
                c = [b for b in pool if ok(b)]
                if c:
                    chosen = min(c, key=lambda b: (b.center[0] - center[0]) ** 2 + (b.center[1] - center[1]) ** 2)
                    break
        if chosen is not None:
            center = chosen.center
            heights = [chosen.h] if reset else (heights + [chosen.h])[-rule.size_k:]
            gap = 0
        elif center is not None:
            gap += 1
        out.append(chosen)
    return out


# ---------- T2: ByteTrack replay (ultralytics BYTETracker on cached boxes) ----------
class _Det:
    def __init__(self, boxes: list[Box]):
        self.conf = np.array([b.conf for b in boxes], dtype=np.float32)
        self.xywh = np.array([[b.x + b.w / 2, b.y + b.h / 2, b.w, b.h] for b in boxes], dtype=np.float32).reshape(-1, 4)
        self.cls = np.zeros(len(boxes), dtype=np.float32)

    def __len__(self):
        return len(self.conf)

    def __getitem__(self, idx):
        d = _Det([])
        d.conf, d.xywh, d.cls = self.conf[idx], self.xywh[idx], self.cls[idx]
        return d

    @property
    def xyxy(self):
        x = self.xywh
        return np.stack([x[:, 0] - x[:, 2] / 2, x[:, 1] - x[:, 3] / 2, x[:, 0] + x[:, 2] / 2, x[:, 1] + x[:, 3] / 2], 1)


def replay_bytetrack(frames: list[list[Box]], high: float = 0.25, buffer: int = 30, acq: str = "conf",
                     low: float = 0.1) -> list[Box | None]:
    from types import SimpleNamespace
    from ultralytics.trackers.byte_tracker import BYTETracker
    args = SimpleNamespace(track_high_thresh=high, track_low_thresh=low, new_track_thresh=high,
                           track_buffer=buffer, match_thresh=0.8, fuse_score=True)
    trk = BYTETracker(args)
    cid, absent, out = None, 0, []
    dummy = np.zeros((8, 8, 3), np.uint8)
    for boxes in frames:
        det = _Det([b for b in boxes if b.conf >= low])
        tr = trk.update(det, dummy)
        tracked = []
        for t in tr:
            x1, y1, x2, y2, tid, sc = t[:6]
            tracked.append((int(tid), Box(float(x1), float(y1), float(x2 - x1), float(y2 - y1), float(sc))))
        if cid is None or absent >= buffer:
            if tracked:
                cid, b = max(tracked, key=lambda ib: ib[1].conf if acq == "conf" else ib[1].h)
                absent = 0
                out.append(b)
                continue
        hit = next((b for i, b in tracked if i == cid), None)
        if hit is not None:
            absent = 0
            out.append(hit)
        else:
            absent += 1 if cid is not None else 0
            out.append(None)
    return out


# ---------- seated-person cluster (boxes outside the climb window only) ----------
def find_clusters(pooled: list[tuple[int, Box]], take: str, min_frames: int = 100, conf: float = 0.3):
    """pooled: (frame, box) from all stage A caches. Returns [{cx, cy, h, n_frames, ...}]."""
    segs = OUTSIDE[take]
    pts = [(f, b) for f, b in pooled if b.conf >= conf and any(a <= f <= z for a, z in segs)]
    if not pts:
        return []
    fr = np.array([f for f, _ in pts])
    cx = np.array([b.center[0] for _, b in pts]); cy = np.array([b.center[1] for _, b in pts])
    hh = np.array([b.h for _, b in pts]); ww = np.array([b.w for _, b in pts])
    alive = np.ones(len(pts), bool)
    rng = np.random.default_rng(0)
    clusters = []
    while alive.sum() > 0:
        idx = np.flatnonzero(alive)
        seeds = rng.choice(idx, size=min(400, len(idx)), replace=False)
        best, best_n, best_mask = None, 0, None
        for s in seeds:
            m = alive & (np.hypot(cx - cx[s], cy - cy[s]) <= 0.3 * hh[s]) & (hh / hh[s] >= 0.7) & (hh / hh[s] <= 1.4)
            n = len(set(fr[m].tolist()))
            if n > best_n:
                best, best_n, best_mask = s, n, m
        if best is None or best_n < min_frames:
            break
        clusters.append(dict(cx=float(np.median(cx[best_mask])), cy=float(np.median(cy[best_mask])),
                             h=float(np.median(hh[best_mask])), w=float(np.median(ww[best_mask])),
                             n_frames=best_n, n_boxes=int(best_mask.sum())))
        alive &= ~best_mask
    return clusters


def in_cluster(b: Box, clusters) -> bool:
    for c in clusters:
        if (math.hypot(b.center[0] - c["cx"], b.center[1] - c["cy"]) <= 0.3 * c["h"]
                and 0.7 <= b.h / c["h"] <= 1.4):
            return True
    return False


# ---------- metrics ----------
def metrics(track: list[Box | None], take: str | None, clusters=None, window=None) -> dict:
    lo, hi = window or WINDOWS[take]
    hi = min(hi, len(track) - 1)
    tracked = [f for f in range(lo, hi + 1) if track[f] is not None]
    n = hi - lo + 1
    gaps, run = [], 0
    for f in range(lo, hi + 1):
        if track[f] is None:
            run += 1
        elif run:
            gaps.append(run); run = 0
    if run:
        gaps.append(run)
    flags, hist, last = 0, [], None
    for f in tracked:
        b = track[f]
        if last is not None and hist:
            g = f - last[0]
            href = statistics.median(hist[-10:])
            d = math.hypot(b.center[0] - last[1].center[0], b.center[1] - last[1].center[1])
            if d > 0.5 * href * min(g, 10):
                flags += 1
        hist.append(b.h)
        last = (f, b)
    seated = (sum(1 for f in tracked if in_cluster(track[f], clusters)) if clusters else 0)
    return dict(window_frames=n, tracked=len(tracked), coverage=len(tracked) / n,
                longest_gap=max(gaps) if gaps else 0, gaps_over_20=sum(1 for g in gaps if g > 20),
                switch_flags=flags, seated_frames=seated, n_clusters=len(clusters) if clusters is not None else -1)


# ---------- rule labels <-> rules (labels are what combos.csv stores) ----------
def track_from_label(frames: list[list[Box]], label: str) -> list[Box | None]:
    kv = dict(p.split("=", 1) for p in label.split() if "=" in p)
    acq = kv.get("acq", "conf")
    if label.startswith("T0"):
        return replay_lock(frames, Rule(conf_main=float(kv["cm"]), acq=acq))
    if label.startswith("T1"):
        num = lambda v: None if v == "None" else float(v)  # noqa: E731
        rel = None if kv["N"] == "None" else int(kv["N"])
        return replay_lock(frames, Rule(conf_main=float(kv["cm"]), conf_rescue=num(kv["c"]), g0=num(kv["g0"]),
                                        size_s=num(kv["s"]), release_n=rel, acq=acq))
    if label.startswith("T2"):
        return replay_bytetrack(frames, high=float(kv["high"]), buffer=int(kv["buf"]), acq=acq)
    raise ValueError(label)
