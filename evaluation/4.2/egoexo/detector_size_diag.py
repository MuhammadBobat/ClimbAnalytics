"""Ego-Exo4D smoke test, detector-size diagnostic on Minnesota cam03 frames 440 to 720 (D-037, EXPLORATORY; not a decision).

Usage: ~/venvs/climbanalytics-np232/bin/python -I detector_size_diag.py

Same call as validation/validate_vitpose.py's detector (person class only, full-resolution frame, conf floor 0.05 here so
that the 0.1 and 0.5 cut-offs can be counted; the cut-offs are unchanged). Settings: YOLOv8n (repo weights, the pipeline's
detector) at the default input size 640 (must reproduce the 0.05-floor cache), YOLOv8s / m / l at 640, YOLOv8n at 1280.
YOLOv8s/m/l weights: the public Ultralytics release assets (v8.4.0), downloaded by the ultralytics package on 2026-12-23 into
~/lab22-data/smoke/weights/ (outside the repo); SHA-256 in the output header. Prints and writes counts only.
"""
import csv, hashlib, sys
from pathlib import Path
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)
REPO = Path(__file__).resolve().parents[3]
import cv2, torch, ultralytics  # noqa: E402
from ultralytics import YOLO  # noqa: E402
SMOKE = Path.home() / "lab22-data" / "smoke"; FIRST, LAST = 440, 720
SETTINGS = [("yolov8n", REPO / "validation/weights/yolov8n.pt", None), ("yolov8s", SMOKE / "weights/yolov8s.pt", None),
            ("yolov8m", SMOKE / "weights/yolov8m.pt", None), ("yolov8l", SMOKE / "weights/yolov8l.pt", None),
            ("yolov8n", REPO / "validation/weights/yolov8n.pt", 1280)]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
cap = cv2.VideoCapture(str(SMOKE / "in_minnesota" / "cam03.mp4"))
frames = []
for t in range(LAST + 1):
    ok, fr = cap.read()
    if not ok: break
    if t >= FIRST: frames.append(fr)
rows = []
for name, w, imgsz in SETTINGS:
    det = YOLO(str(w)); c05 = c01 = c5 = 0; ok_frames = 0
    for fr in frames:
        kw = {} if imgsz is None else {"imgsz": imgsz}
        r = det.predict(fr, classes=[0], conf=0.05, device="mps", verbose=False, **kw)
        cf = r[0].boxes.conf.cpu().numpy() if r and r[0].boxes is not None else []
        c05 += len(cf) > 0; c01 += bool((cf >= 0.1).any()) if len(cf) else 0; c5 += bool((cf >= 0.5).any()) if len(cf) else 0
    rows.append((name, imgsz or 640, len(frames), c05, c01, c5)); print(*rows[-1])
with open(Path(__file__).resolve().parent / "detector_size_diag.csv", "w", newline="") as f:
    f.write("# script: evaluation/4.2/egoexo/detector_size_diag.py (EXPLORATORY diagnostic, D-037; counts only; not a decision)\n")
    f.write(f"# Minnesota cam03 frames {FIRST} to {LAST}; person class; conf floor 0.05 (cut-offs 0.1 and 0.5 unchanged); ultralytics {ultralytics.__version__}, torch {torch.__version__}, device mps, 2026-12-23\n")
    for n, w, i in SETTINGS[:4]: f.write(f"# weights {n}: sha256 {sha(w)}\n")
    f.write("# yolov8s/m/l: public Ultralytics release assets v8.4.0, auto-downloaded by the ultralytics package; yolov8n: repo validation/weights/yolov8n.pt\n")
    w = csv.writer(f); w.writerow(["model", "imgsz", "frames", "frames_with_box_ge_0.05", "frames_with_box_ge_0.1", "frames_with_box_ge_0.5"]); w.writerows(rows)
