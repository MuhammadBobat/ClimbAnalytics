"""Frozen chain after pose, one clip at a time (overnight job 4; exploratory, not pre-registered).

Input: one validate_vitpose.py output folder (preset yolov8l-pose-gate0.5, D-050) and the clip files (for the frame
count and the frame rate only; no frame is decoded). For each clip:
  1. metrics.load_keypoints_csv, padded to the video's frame count with missing detections (the pose CSV ends at the
     last frame with a detection; same padding as the app's run_clip.pad_joints);
  2. occlusion_handling.fill_gaps with OcclusionParams(tier2_mirror=False) (D-030, D-051);
  3. metrics.compute_com_working on the gap-filled joints (D-026 addendum; only its coverage is reported here);
  4. state_classifier.classify_clip, threshold_z 1.0, min_state_duration_s 0.2 (D-004a primary, D-035);
  5. absolute_immobility.speed_summary and plateau_stops(0.35 torso, 3 s) (D-036, D-060);
  6. the per-frame torso length (hip midpoint to shoulder midpoint, on frames where all four trunk joints are
     observed, the frames absolute_immobility.torso_length uses), reported as a distribution: median, quartiles,
     IQR / median, and the share of those frames more than 20% from the clip median. The 20% is the brief's reporting
     band, not a threshold for anything (no frame is dropped by it).
Nothing in the pipeline is edited; the settings are passed explicitly. No lateral sway is computed.

usage: python chain.py <pose_dir> <video_dir> <out_json> [--ext .MOV]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import absolute_immobility as ai  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

THRESHOLD_Z = 1.0          # D-004a primary (validation/known_groups_config.json, commit 78bac8b)
MIN_STATE_DURATION_S = 0.2  # D-004a primary, a stated assumption
PLATEAU_DISPLACEMENT_TORSO = 0.35  # D-060 primary
PLATEAU_MIN_DURATION_S = 3.0       # D-060 primary
SEX = "male"               # D-005 / D-026: the own footage is male (author)
TORSO_BAND = 0.20          # reporting band from the job brief; not a threshold (nothing is dropped by it)


def video_meta(path: Path) -> dict:
    cap = cv2.VideoCapture(str(path))
    out = {"fps": cap.get(cv2.CAP_PROP_FPS), "frame_count_meta": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
           "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}
    cap.release()
    return out


def pad_joints(joints: dict, n: int, fps: float) -> dict:
    out = {}
    for name, js in joints.items():
        k = len(js.positions)
        if k >= n:
            out[name] = metrics.JointSeries(name, js.positions[:n], js.timestamps[:n], js.gap_reasons[:n],
                                            js.confidences[:n])
            continue
        add = n - k
        out[name] = metrics.JointSeries(
            name, js.positions + [None] * add, js.timestamps + [(k + i) / fps for i in range(add)],
            js.gap_reasons + [metrics.GAP_MISSING_DETECTION] * add, js.confidences + [None] * add)
    return out


def torso_distribution(filled: dict) -> dict:
    lengths = []
    for t in range(len(filled["left_hip"].flags)):
        if all(filled[j].flags[t] == oh.Flag.OBSERVED for j in ai.TRUNK):
            ls, rs, lh, rh = (filled[j].positions[t] for j in ai.TRUNK)
            lengths.append(math.hypot((ls[0] + rs[0]) / 2 - (lh[0] + rh[0]) / 2, (ls[1] + rs[1]) / 2 - (lh[1] + rh[1]) / 2))
    if len(lengths) < 2:
        return {"n_frames": len(lengths)}
    a = np.asarray(lengths)
    med = float(np.median(a))
    q25, q75 = (float(v) for v in np.percentile(a, [25, 75]))
    dev = np.abs(a - med) / med
    return {"n_frames": int(len(a)), "median_px": med, "q25_px": q25, "q75_px": q75, "iqr_over_median": (q75 - q25) / med,
            "min_px": float(a.min()), "max_px": float(a.max()),
            "n_more_than_20pct_from_median": int((dev > TORSO_BAND).sum()),
            "share_more_than_20pct_from_median": float((dev > TORSO_BAND).mean()),
            "n_more_than_20pct_below": int((a < med * (1 - TORSO_BAND)).sum()),
            "n_more_than_20pct_above": int((a > med * (1 + TORSO_BAND)).sum())}


def run_clip(kp_csv: Path, n_frames: int, fps: float) -> dict:
    joints = pad_joints(metrics.load_keypoints_csv(kp_csv), n_frames, fps)
    filled = oh.fill_gaps(joints, oh.OcclusionParams(tier2_mirror=False))
    js = oh.as_joint_series(filled, joints)
    com = metrics.compute_com_working(js, SEX)
    cls = sc.classify_clip(filled, threshold_z=THRESHOLD_Z, min_state_duration_s=MIN_STATE_DURATION_S).summary()
    speed = ai.speed_summary(filled)
    plat = ai.plateau_stops(filled, PLATEAU_DISPLACEMENT_TORSO, PLATEAU_MIN_DURATION_S)
    # tracked share: frames with a pose row (a climber box was locked) over the video's frames
    with open(kp_csv, newline="") as f:
        tracked = {int(r["frame_idx"]) for r in csv.DictReader(f)}
    ts = joints["left_hip"].timestamps
    dt = float(np.median(np.diff(ts))) if len(ts) > 1 else None
    known = cls["n_known"]
    return {
        "n_frames": n_frames, "fps": fps, "duration_s": (ts[-1] - ts[0] + dt) if dt else None,
        "n_tracked_frames": len(tracked), "tracked_share": len(tracked) / n_frames,
        "occlusion_flag_counts": oh.summarise(filled),
        "com_working_frames_with_position": sum(p is not None for p in com.positions),
        "torso_distribution": torso_distribution(filled),
        "classifier": {"params": {"threshold_z": THRESHOLD_Z, "min_state_duration_s": MIN_STATE_DURATION_S},
                       "n_frames": cls["n_frames"], "n_known": known, "n_unknown": cls["n_unknown"],
                       "unknown_share": cls["fraction_of_all"]["unknown"],
                       "unknown_by_reason": cls["unknown_by_reason"], "counts": cls["counts"],
                       "fraction_of_known": cls["fraction_of_known"],
                       "calmer_moments_s": (cls["counts"]["immobility"] * dt) if dt else None,
                       "signals": cls["signals"]},
        "speed_summary": speed,
        "plateaus": {"status": plat.status, "reason": plat.reason, "params": plat.params, "count": len(plat.plateaus),
                     "total_s": plat.total_s, "share_of_clip": plat.share_of_clip,
                     "plateaus": [list(p) for p in plat.plateaus]},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pose_dir", type=Path)
    ap.add_argument("video_dir", type=Path)
    ap.add_argument("out_json", type=Path)
    ap.add_argument("--ext", default=".MOV")
    a = ap.parse_args()
    with open(a.pose_dir / "summary.csv", newline="") as f:
        summ = {r["video"]: r for r in csv.DictReader(f)}
    out = {}
    for video, r in sorted(summ.items()):
        stem = Path(video).stem
        meta = video_meta(a.video_dir / video)
        n = int(r["total_frames"])
        res = run_clip(a.pose_dir / f"{stem}_keypoints.csv", n, meta["fps"])
        res["video_meta"] = meta
        res["pose_summary"] = r
        out[stem] = res
        print(stem, "frames", n, "tracked", res["n_tracked_frames"], "unknown", res["classifier"]["n_unknown"],
              "median speed", res["speed_summary"]["median"], "plateaus", res["plateaus"]["count"], flush=True)
    a.out_json.write_text(json.dumps(out, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
