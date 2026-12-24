"""Overlay export (B9, CONTRACT.md section 8): play.mp4 with the skeleton drawn from frames.csv, H.264, made on request.

Skeleton only: bones and joints of the 17 COCO points that have a position in frames.csv (no centre of mass, no boxes, no
states, no text). The picture is play.mp4 (already upright, H.264). Frames are drawn with OpenCV and piped as raw video to
ffmpeg (libx264); mp4v is never written. The skeleton edges are the pose script's SKELETON_EDGES (validate_vitpose.py).
"""
from __future__ import annotations

import csv
import subprocess
from pathlib import Path

import cv2
import numpy as np

from .run_clip import COCO17

EDGES = [(0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12), (11, 13),
         (13, 15), (12, 14), (14, 16)]
BONE_BGR, JOINT_BGR = (60, 200, 60), (40, 40, 230)


def read_points(frames_csv: Path) -> np.ndarray:
    """(n_frames, 17, 2) float array, NaN where a joint has no position."""
    with open(frames_csv, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    pts = np.full((len(rows), 17, 2), np.nan)
    for t, r in enumerate(rows):
        for k, j in enumerate(COCO17):
            if r[f"{j}_x"] != "" and r[f"{j}_y"] != "":
                pts[t, k] = (float(r[f"{j}_x"]), float(r[f"{j}_y"]))
    return pts


def draw_skeleton(frame: np.ndarray, pts: np.ndarray, scale: tuple[float, float]) -> None:
    h, w = frame.shape[:2]
    thick = max(2, round(min(h, w) / 300))
    xy = [None if np.isnan(p[0]) else (int(round(p[0] * scale[0])), int(round(p[1] * scale[1]))) for p in pts]
    for a, b in EDGES:
        if xy[a] is not None and xy[b] is not None:
            cv2.line(frame, xy[a], xy[b], BONE_BGR, thick, cv2.LINE_AA)
    for p in xy:
        if p is not None:
            cv2.circle(frame, p, thick + 2, JOINT_BGR, -1, cv2.LINE_AA)


def make_overlay(clip_dir: Path, video_w: int, video_h: int) -> Path:
    """Write exports/overlay.mp4 (reused if newer than frames.csv). video_w/h: upright size of the keypoints (clip.json)."""
    clip_dir = Path(clip_dir)
    out = clip_dir / "exports" / "overlay.mp4"
    frames_csv, play = clip_dir / "frames.csv", clip_dir / "play.mp4"
    if out.exists() and out.stat().st_mtime >= frames_csv.stat().st_mtime:
        return out
    pts = read_points(frames_csv)
    cap = cv2.VideoCapture(str(play))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    scale = (w / video_w, h / video_h)
    tmp = out.with_name("overlay.tmp.mp4")
    out.parent.mkdir(exist_ok=True)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-",
         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(tmp)], stdin=subprocess.PIPE)
    try:
        t = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if t < len(pts):
                draw_skeleton(frame, pts[t], scale)
            enc.stdin.write(np.ascontiguousarray(frame).tobytes())
            t += 1
    finally:
        cap.release()
        enc.stdin.close()
        code = enc.wait()
    if code != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg could not write the overlay")
    tmp.replace(out)
    return out
