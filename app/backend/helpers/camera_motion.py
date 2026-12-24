"""Camera-motion check for one clip (CONTRACT.md section 6, check `camera_motion`).

Uses the existing estimator of evaluation/6.2_stabiliser/estimate_motion.py (`run`, unedited): the camera motion of each
frame pair from background features with the climber's box masked. That script is written for the project's named clips
(its `clips` loader and its output folder are fixed), so this wrapper swaps the loader (`C`), `video_path` and `OUT` of the
imported module for the one clip. Nothing in the repo is edited. Then, as in evaluation/6.3_camera_cutoff/camera_cutoff.py,
the step of a wall point at the reference point q is s = M[0] q - q, with q the median pelvis (hip midpoint) position.

Reports measured values only: the median step (px per frame) over valid frame pairs and the net drift (px) of q over the
clip, from composing the valid pair matrices (the drift is this wrapper's own summary, not part of 6.3). No cut-off here.
Run with the pipeline python. Last stdout line is one JSON object.

  python camera_motion.py <video> <boxes.npy> <pelvis.npy> <work_dir>
boxes.npy: (n,4) bx,by,bw,bh with NaN where there is no box (top-left corner, width, height). pelvis.npy: (n,2), NaN where none.
"""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evaluation" / "6.2_stabiliser"))


def main(video: str, boxes_path: str, pelvis_path: str, work: str) -> dict:
    import cv2
    em = importlib.import_module("estimate_motion")
    work = Path(work)
    boxes = np.load(boxes_path)
    pelvis = np.load(pelvis_path)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    cap.release()
    n = len(boxes)
    name = "clip"
    em.C = SimpleNamespace(OWN=[name], TAKES={}, ALL=[name], load=lambda _n: SimpleNamespace(n=n, fps=fps, box=boxes))
    em.video_path = lambda _n: Path(video)
    em.OUT = work
    npz = work / "camera_motion.npz"
    em.run(name, out=npz)
    z = np.load(npz)
    M, ok = z["M"], z["ok"].astype(bool)
    if ok[1:].sum() < 1:
        return {"error": "no valid frame pair (too few background features)", "n_pairs": int(n - 1)}
    have = ~np.isnan(pelvis).any(axis=1)
    q = np.nanmedian(pelvis[have], axis=0) if have.any() else np.array([w / 2, h / 2])
    qh = np.array([q[0], q[1], 1.0])
    s = np.einsum("tij,j->ti", M[0], qh)[:, :2] - q
    d = np.hypot(s[:, 0], s[:, 1])
    P = np.eye(3)
    for t in range(1, n):
        if ok[t]:
            P = M[0, t] @ P
    net = float(np.hypot(*((P @ qh)[:2] - q)))
    return {"median_step_px_per_frame": float(np.median(d[1:][ok[1:]])), "net_drift_px": net,
            "n_pairs_valid": int(ok[1:].sum()), "n_pairs": int(n - 1), "reference_point_px": [float(q[0]), float(q[1])]}


if __name__ == "__main__":
    try:
        out = main(*sys.argv[1:5])
    except Exception as exc:
        out = {"error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(out))
