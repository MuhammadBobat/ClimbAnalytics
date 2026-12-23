"""
Frozen pipeline (DECISIONS.md D-050, proposed) against the current results on the five own clips, both made by
validation/validate_vitpose.py (read only here): validation/output_full_lock1/ (preset yolov8n-d027) against
validation/output_full_frozen_d050/ (default preset). Exploratory, post hoc. Per clip: frames, missing-detection frames,
flagged frames, mean keypoint confidence (from summary.csv); frames with a pose in only one run; on frames with a pose in
both, the median and 95th percentile of the hip-midpoint distance in box heights, and the number of frames where the two
boxes' centres are further apart than 0.25 box heights (the old gate). Output: frozen_own_clips_comparison.csv.
"""
import csv
import math
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OLD, NEW = REPO / "validation/output_full_lock1", REPO / "validation/output_full_frozen_d050"
CLIPS = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419", "IMG_2420"]


def load(d, c):
    hip, box = {}, {}
    tmp = {}
    for r in csv.DictReader(open(d / f"{c}_keypoints.csv")):
        f, k = int(r["frame_idx"]), int(r["keypoint_id"])
        if k in (11, 12):
            tmp.setdefault(f, {})[k] = (float(r["x"]), float(r["y"]))
        box[f] = (float(r["bbox_x"]), float(r["bbox_y"]), float(r["bbox_w"]), float(r["bbox_h"]))
    for f, d2 in tmp.items():
        hip[f] = ((d2[11][0] + d2[12][0]) / 2, (d2[11][1] + d2[12][1]) / 2)
    return hip, box


def summary(d, c):
    for r in csv.DictReader(open(d / "summary.csv")):
        if r["video"].startswith(c):
            return r


rows = []
for c in CLIPS:
    so, sn = summary(OLD, c), summary(NEW, c)
    ho, bo = load(OLD, c)
    hn, bn = load(NEW, c)
    both = sorted(set(bo) & set(bn))
    dist, far = [], 0
    for f in both:
        h = bn[f][3]
        dist.append(math.hypot(hn[f][0] - ho[f][0], hn[f][1] - ho[f][1]) / h)
        co = (bo[f][0] + bo[f][2] / 2, bo[f][1] + bo[f][3] / 2)
        cn = (bn[f][0] + bn[f][2] / 2, bn[f][1] + bn[f][3] / 2)
        far += math.hypot(co[0] - cn[0], co[1] - cn[1]) / h > 0.25
    dist.sort()
    rows.append(dict(clip=c, frames=sn["total_frames"], missing_old=so["missing_detection_frames"],
                     missing_new=sn["missing_detection_frames"], flagged_old=so["flagged_frames"],
                     flagged_new=sn["flagged_frames"], mean_conf_old=f"{float(so['mean_confidence']):.4f}",
                     mean_conf_new=f"{float(sn['mean_confidence']):.4f}",
                     pose_only_in_old=len(set(bo) - set(bn)), pose_only_in_new=len(set(bn) - set(bo)),
                     frames_in_both=len(both), hip_dist_median_box_heights=f"{statistics.median(dist):.4f}",
                     hip_dist_p95_box_heights=f"{dist[int(0.95 * (len(dist) - 1))]:.4f}", box_centres_over_0p25h=far,
                     seconds_old=f"{float(so['processing_seconds']):.0f}", seconds_new=f"{float(sn['processing_seconds']):.0f}"))
out = Path(__file__).resolve().parent / "frozen_own_clips_comparison.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("wrote", out.name)
