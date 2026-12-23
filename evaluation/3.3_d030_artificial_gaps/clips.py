"""
Shared loader for the occlusion (3.3_d030_artificial_gaps), threshold-sweep (4.1) and camera-shake (6.2) evaluations.
Exploratory. Combination: YOLOv8l-pose person boxes at 640 + gated lock (gate 0.5) + ViTPose-L (E1 output, evaluation/1.5).
Reads per-frame keypoint CSVs from ~/lab22-data/exp/pose/ (outside the repo). Nothing here writes per-frame data to the repo.

Own clips: whole clip. Ego-Exo4D cam03 takes: the E1 scoring window (evaluation/1.5/e1lib.py WINDOWS), frames re-indexed to 0.
Takes are called take_1 and take_2 in everything written to the repo (licence: no take or participant ids).
"""
from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import metrics  # noqa: E402
from metrics import GAP_LOW_CONFIDENCE, GAP_MISSING_DETECTION, JointSeries  # noqa: E402

EXP = Path.home() / "lab22-data/exp"
COCO = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow",
        "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle",
        "right_ankle"]
BODY12 = COCO[5:]
OWN = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419", "IMG_2420"]
# public name -> (private name used in ~/lab22-data, window inclusive)
TAKES = {"take_1": ("uniandes", (336, 1462)), "take_2": ("minnesota", (0, 598))}
ALL = OWN + list(TAKES)
CONF = metrics.OCCLUSION_CONFIDENCE_THRESHOLD


@dataclass
class Clip:
    name: str
    n: int
    fps: float
    pos: dict          # joint -> (n,2) float, NaN where no keypoint row
    conf: dict         # joint -> (n,) float, NaN where no row
    box: np.ndarray    # (n,4) bx,by,bw,bh, NaN where no box
    times: np.ndarray

    def observed(self, j):                      # same rule as metrics.load_keypoints_csv
        return ~np.isnan(self.conf[j]) & (self.conf[j] >= CONF)

    def joints(self):
        """dict[str, JointSeries] for all 17 keypoints (positions None below the 0.5 confidence line or with no row)."""
        out = {}
        for j in COCO:
            o = self.observed(j)
            p = [(float(self.pos[j][t, 0]), float(self.pos[j][t, 1])) if o[t] else None for t in range(self.n)]
            reasons = [None if o[t] else (GAP_MISSING_DETECTION if np.isnan(self.conf[j][t]) else GAP_LOW_CONFIDENCE)
                       for t in range(self.n)]
            confs = [None if np.isnan(c) else float(c) for c in self.conf[j]]
            out[j] = JointSeries(j, p, [float(x) for x in self.times], reasons, confs)
        return out

    @property
    def torso(self) -> float:
        """Clip median of |shoulder midpoint - hip midpoint| over frames with all four trunk joints observed (px)."""
        ok = self.observed("left_shoulder") & self.observed("right_shoulder") & self.observed("left_hip") & self.observed("right_hip")
        sm = (self.pos["left_shoulder"] + self.pos["right_shoulder"]) / 2
        hm = (self.pos["left_hip"] + self.pos["right_hip"]) / 2
        d = np.hypot(*(sm - hm).T)[ok]
        return float(np.median(d))


def _fps(path) -> float:
    import cv2
    cap = cv2.VideoCapture(str(path))
    f = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return float(f) if f and f > 0 else 30.0


def load(name: str) -> Clip:
    if name in OWN:
        csvp = EXP / "pose/OWN_A_vitpose" / f"{name}.csv"
        fps, a, b = _fps(REPO / "footage/test" / f"{name}.MOV"), 0, None
    else:
        priv, (a, b) = TAKES[name]
        csvp = EXP / "pose/A_vit" / f"{priv}.csv"
        fps = _fps(Path.home() / f"lab22-data/smoke/in_{priv}/cam03.mp4")
    rows = list(csv.DictReader(open(csvp)))
    last = len(rows) - 1 if b is None else b
    rows = [r for r in rows if a <= int(r["frame"]) <= last]
    n = len(rows)
    pos = {j: np.full((n, 2), np.nan) for j in COCO}
    conf = {j: np.full(n, np.nan) for j in COCO}
    box = np.full((n, 4), np.nan)

    def f(s):
        return float(s) if s not in ("", None) else np.nan
    for i, r in enumerate(rows):
        box[i] = [f(r["bx"]), f(r["by"]), f(r["bw"]), f(r["bh"])]
        for k, j in enumerate(COCO):
            pos[j][i] = [f(r[f"x{k}"]), f(r[f"y{k}"])]
            conf[j][i] = f(r[f"c{k}"])
    return Clip(name, n, fps, pos, conf, box, np.arange(n) / fps)
