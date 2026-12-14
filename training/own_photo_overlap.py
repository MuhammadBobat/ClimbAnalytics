"""
Which of the author's photos show overlapping stretches of wall (step 0.5.4a,
DECISIONS.md D-031). Photos that share physical holds must not be split across
train / validation / test.

SIFT keypoints, ratio test 0.75 (Lowe 2004, IJCV 60(2)), RANSAC homography; the
number of inliers is written for every pair. The cut-off that decides "these
two overlap" lives in build_combined_dataset.py.

Usage:
    python3 training/own_photo_overlap.py training/own/export training/own/overlap.csv
"""

from __future__ import annotations

import csv
import itertools
import sys
from pathlib import Path

import cv2
import numpy as np


def main():
    images = sorted((Path(sys.argv[1]) / "train" / "images").iterdir())
    cv2.setRNGSeed(0)
    sift = cv2.SIFT_create(nfeatures=6000)
    feats = {}
    for p in images:
        g = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        g = cv2.resize(g, None, fx=1200 / max(g.shape), fy=1200 / max(g.shape), interpolation=cv2.INTER_AREA)
        feats[p.name.split("_HEIC")[0]] = sift.detectAndCompute(g, None)

    matcher = cv2.BFMatcher(cv2.NORM_L2)
    rows = []
    for a, b in itertools.combinations(sorted(feats), 2):
        (ka, da), (kb, db) = feats[a], feats[b]
        good = [m[0] for m in matcher.knnMatch(da, db, k=2) if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        inliers = 0
        if len(good) >= 4:
            src = np.float32([ka[m.queryIdx].pt for m in good])
            dst = np.float32([kb[m.trainIdx].pt for m in good])
            _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
            inliers = int(mask.sum()) if mask is not None else 0
        rows.append((a, b, len(good), inliers))

    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(("photo_a", "photo_b", "ratio_test_matches", "homography_inliers"))
        w.writerows(rows)


if __name__ == "__main__":
    main()
