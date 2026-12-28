"""Fixtures for the back-end tests. All fixtures are synthetic (clip.json "source": "synthetic"); no real footage, no model.

The pose stage and the two helper checks are replaced by stand-ins (run_clip.run_pose, scan_empty_wall, camera_motion are
the seams); everything else is the real code: probe, thumbnail, play.mp4 (ffmpeg), fill_gaps, classify_clip, CoM,
speed, plateaus, frames.csv, measures. Test output goes under app/tmp/pytest/ (gitignored).
"""
from __future__ import annotations

import csv
import math
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from app.backend import paths, run_clip, server  # noqa: E402

TMP_ROOT = Path(os.environ["CLIMB_TEST_TMP"]) if os.environ.get("CLIMB_TEST_TMP") else REPO / "app" / "tmp" / "pytest"   # job 6: scratch under /tmp
FPS, N_FRAMES = 10, 60
LOCAL = "http://127.0.0.1"      # job 9 (D-100): the server refuses any other Host, so test clients use the real local name


@pytest.fixture(scope="session")
def video_file() -> Path:
    """A 6 s synthetic test pattern, 10 fps, 160x240 (H.264 in .mp4)."""
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    p = TMP_ROOT / "synthetic_testsrc.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=160x240:rate={FPS}:duration={N_FRAMES / FPS}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)], check=True)
    return p


@pytest.fixture()
def data_dir() -> Path:
    d = TMP_ROOT / f"data_{uuid.uuid4().hex[:8]}"
    d.mkdir(parents=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


def write_fake_pose(pose_dir: Path, n: int, mode: str = "normal") -> None:
    """Synthetic keypoints for a figure that sways and steps. mode: normal | none (no climber) | second (two boxes some frames)."""
    pose_dir.mkdir(parents=True, exist_ok=True)
    names = run_clip.COCO17
    # offsets from the pelvis (px), a plain upright figure
    off = {"nose": (0, -90), "left_eye": (-4, -94), "right_eye": (4, -94), "left_ear": (-8, -90), "right_ear": (8, -90),
           "left_shoulder": (-15, -60), "right_shoulder": (15, -60), "left_elbow": (-22, -35), "right_elbow": (22, -35),
           "left_wrist": (-24, -10), "right_wrist": (24, -10), "left_hip": (-10, 0), "right_hip": (10, 0),
           "left_knee": (-11, 40), "right_knee": (11, 40), "left_ankle": (-12, 80), "right_ankle": (12, 80)}
    with open(pose_dir / "clip_keypoints.csv", "w", newline="") as f, open(pose_dir / "clip_flags.csv", "w", newline="") as g:
        w, fl = csv.writer(f), csv.writer(g)
        w.writerow(["video", "frame_idx", "timestamp_s", "keypoint_id", "keypoint_name", "x", "y", "confidence", "bbox_x",
                    "bbox_y", "bbox_w", "bbox_h", "n_person_boxes"])
        fl.writerow(["video", "frame_idx", "timestamp_s", "reason", "mean_confidence", "min_confidence",
                     "num_low_conf_keypoints", "n_person_boxes"])
        for t in range(n):
            if mode == "none":
                fl.writerow(["clip.mov", t, f"{t / FPS:.3f}", "missing_detection", "", "", "", 0])
                continue
            px, py = 80 + 12 * math.sin(t / 5), 120 - 0.8 * t + 5 * math.sin(t / 2.3)
            nb = 2 if (mode in ("second", "second_rejected") and 10 <= t < 20) else 1
            for k, nm in enumerate(names):
                dx, dy = off[nm]
                w.writerow(["clip.mov", t, f"{t / FPS:.3f}", k, nm, f"{px + dx:.2f}", f"{py + dy:.2f}", "0.9000",
                            f"{px - 35:.1f}", f"{py - 105:.1f}", "70.0", "200.0", nb])
    if mode == "second_rejected":      # the person-lock log (validate_vitpose.py <clip>_lock.csv): one refused box
        with open(pose_dir / "clip_lock.csv", "w", newline="") as f:
            lw = csv.writer(f)
            lw.writerow(["video", "frame_idx", "timestamp_s", "rejected_x", "rejected_y", "rejected_w", "rejected_h", "rejected_conf",
                         "check_failed", "rule_outcome"])
            lw.writerow(["clip.mov", 12, "1.200", 200, 100, 60, 180, "0.80", "gate+size", "rescue"])
    with open(pose_dir / "summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["video", "total_frames", "missing_detection_frames", "flagged_frames", "mean_confidence",
                    "processing_seconds", "error"])
        w.writerow(["clip.mov", n, n if mode == "none" else 0, 0, 0.9, 1.0, ""])


@pytest.fixture()
def fake_stages(monkeypatch):
    """Replace pose and the two helper checks. Returns a dict the test can set: mode, pose_delay, fail_pose."""
    state = {"mode": "normal", "delay": 0.0, "fail_pose": False, "empty_wall": {"first_free_frame": 0, "frames_scanned": 1, "max_scan": 300}}

    def fake_pose(video, work, n_frames, progress=None):
        if state["delay"]:
            time.sleep(state["delay"])
        if state["fail_pose"]:
            raise run_clip.StageError("pose", "Pose estimation failed. See work/pose.log.")
        out = work / "pose"
        write_fake_pose(out, n_frames, state["mode"])
        if progress:
            progress(1.0)
        return out

    monkeypatch.setattr(run_clip, "run_pose", fake_pose)
    monkeypatch.setattr(run_clip, "scan_empty_wall", lambda video: dict(state["empty_wall"]))
    monkeypatch.setattr(run_clip, "camera_motion", lambda video, boxes, pelvis, work: {
        "median_step_px_per_frame": 0.05, "net_drift_px": 1.5, "n_pairs_valid": len(boxes) - 1, "n_pairs": len(boxes) - 1})
    return state


@pytest.fixture()
def client(data_dir, fake_stages):
    from fastapi.testclient import TestClient
    app = server.create_app(data_dir=data_dir, source_label="synthetic")
    with TestClient(app, base_url=LOCAL) as c:
        c.app_ = app
        c.data_dir = data_dir
        yield c


def wait_state(client, cid: str, states=("done", "failed"), timeout: float = 60.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        clip = client.get(f"/api/clips/{cid}").json()["clip"]
        if clip["state"] in states:
            return clip
        time.sleep(0.1)
    raise AssertionError(f"clip {cid} did not reach {states}; last state {clip['state']}")


def upload(client, video: Path, filename: str | None = None, content: bytes | None = None):
    data = content if content is not None else video.read_bytes()
    return client.post("/api/clips", files={"file": (filename or video.name, data, "video/mp4")})
