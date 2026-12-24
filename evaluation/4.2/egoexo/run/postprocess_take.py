"""Ego-Exo4D whole-take run (D-061): per-frame table for ONE take after validation/validate_vitpose.py has run on it.

Stages, settings unchanged (as smoke_step.py): occlusion_handling.fill_gaps with default OcclusionParams (D-030), then
metrics.compute_com_working (D-026 addendum) for the male and the female table (the climbers' sex is unknown; D-005).
Nothing is tuned; the four-state classifier is NOT run (D-035), and no window is applied here (D-058 is applied after the run).

Writes into <out_dir>: perframe.csv (every video frame 0..n_video_frames-1: lock tier and reason, the 12 body joints' occlusion
flag, working CoM male and female; flags and CoM are blank after the last frame with a detection) and meta.json.
The keypoints with confidence and the lock files are copied by the caller (process_chunk.py); this module writes no frame data.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

import metrics
import occlusion_handling as oh

BODY = list(oh.BODY_JOINTS)
COLUMNS = (["frame", "t_s", "lock_tier", "lock_reason", "lock_gap_before", "n_boxes_main", "n_boxes_rescue"]
           + [f"flag_{j}" for j in BODY] + ["com_male_x", "com_male_y", "com_female_x", "com_female_y"])


def _fmt(p):
    return ("%.2f" % p[0], "%.2f" % p[1]) if p is not None else ("", "")


def postprocess(keypoints_csv: Path, lock_frames_csv: Path, video_meta: dict, out_dir: Path) -> dict:
    """video_meta: fps, width, height, n_video_frames (from the video file). Returns counts for meta.json (no identifiers)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nvid, fps = int(video_meta["n_video_frames"]), float(video_meta["fps"])
    lock = {int(r["frame_idx"]): r for r in csv.DictReader(open(lock_frames_csv, newline=""))}
    try:
        joints = metrics.load_keypoints_csv(keypoints_csv)
        n = len(next(iter(joints.values())).positions)
        status = "ok"
    except ValueError:                      # no row at all: the climber was never detected
        joints, n, status = None, 0, "no_detection"
    flags = {j: [""] * nvid for j in BODY}
    com = {s: [None] * nvid for s in ("male", "female")}
    if joints is not None:
        filled = oh.fill_gaps(joints, oh.OcclusionParams())
        jf = oh.as_joint_series(filled, raw_joints=joints)
        for s in ("male", "female"):
            com[s][:n] = metrics.compute_com_working(jf, s).positions[:n]
        for j in BODY:
            for t in range(min(n, nvid)):
                flags[j][t] = filled[j].flags[t].value
    with open(out_dir / "perframe.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for t in range(nvid):
            r = lock.get(t, {})
            w.writerow([t, "%.3f" % (t / fps), r.get("tier", ""), r.get("reason", ""), r.get("gap_before", ""),
                        r.get("n_boxes_main", ""), r.get("n_boxes_rescue", "")]
                       + [flags[j][t] for j in BODY] + [*_fmt(com["male"][t]), *_fmt(com["female"][t])])
    tiers = {}
    for j in BODY:
        for v in flags[j]:
            tiers[v] = tiers.get(v, 0) + 1
    frames_with_det = len({int(r["frame_idx"]) for r in csv.DictReader(open(keypoints_csv, newline=""))}) if joints is not None else 0
    return {"status": status, "n_video_frames": nvid, "n_series_frames": n, "frames_with_a_detection": frames_with_det,
            "lock_frames_logged": len(lock), "com_defined_male": sum(p is not None for p in com["male"]),
            "com_defined_female": sum(p is not None for p in com["female"]), "joint_frames_by_flag": tiers}
