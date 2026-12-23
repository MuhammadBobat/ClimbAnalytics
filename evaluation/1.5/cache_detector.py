"""
E1 stage A: cache every person box per frame for one detector on the two Ego-Exo4D takes
(exploratory, post hoc, not pre-registered; evaluation/1.5/PLAN.md).

Output (outside the repo): ~/lab22-data/exp/cache/<name>/<take>.csv with columns
video,frame_idx,box_idx,x,y,w,h,conf (same layout as evaluation/lock_rule/cache_boxes.py; a frame with no box is
one row with box_idx -1 and empty fields), <take>.ms.csv (frame,ms of the detector call) and a <take>.done marker.
Written to <take>.csv.part frame by frame, so a re-run resumes after the last complete frame.
Weights: ultralytics name/path, or 'yolox:<x|m|tiny>' through rtmlib (RTMDet person ONNX is not shipped by rtmlib).

Usage: e1-detectors/bin/python cache_detector.py --name yolov8m_640 --weights yolov8m.pt --imgsz 640
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

import cv2

EXP = Path.home() / "lab22-data/exp"
TAKES = {"uniandes": Path.home() / "lab22-data/smoke/in_uniandes/cam03.mp4",
         "minnesota": Path.home() / "lab22-data/smoke/in_minnesota/cam03.mp4"}
FLOOR = 0.05

if os.environ.get("E1_TAKES"):   # own clips: "name=path,name=path" replaces the two Ego-Exo4D takes
    TAKES = {kv.split("=", 1)[0]: Path(kv.split("=", 1)[1]) for kv in os.environ["E1_TAKES"].split(",")}


def log(logf, msg):
    with open(logf, "a") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def make_detector(weights, imgsz, device):
    if weights.startswith("yolox:"):
        from rtmlib import YOLOX
        urls = {"x": "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_x_8xb8-300e_humanart-a39d44ed.zip",
                "m": "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_m_8xb8-300e_humanart-c2c7a14a.zip",
                "tiny": "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_tiny_8xb8-300e_humanart-6f3252f9.zip"}
        det = YOLOX(urls[weights.split(":")[1]], model_input_size=(imgsz, imgsz), nms_thr=0.45, score_thr=FLOOR,
                    backend="onnxruntime", device="cpu")
        return lambda fr: _yolox_boxes(det, fr)
    from ultralytics import RTDETR, YOLO
    path = weights
    cls = RTDETR if "rtdetr" in weights else YOLO
    model = cls(path)
    return lambda fr: _ul_boxes(model, fr, imgsz, device)


def _ul_boxes(model, fr, imgsz, device):
    r = model.predict(fr, classes=[0], conf=FLOOR, imgsz=imgsz, device=device, verbose=False)[0]
    b = r.boxes
    out = []
    for (x1, y1, x2, y2), c in zip(b.xyxy.cpu().numpy(), b.conf.cpu().numpy()):
        out.append((float(x1), float(y1), float(x2 - x1), float(y2 - y1), float(c)))
    return out


def _yolox_boxes(det, fr):
    res = det(fr)
    out = []
    if isinstance(res, tuple):
        boxes, scores = res[0], res[1]
    else:
        boxes, scores = res, None
    for i, bx in enumerate(boxes):
        c = float(scores[i]) if scores is not None else 1.0
        out.append((float(bx[0]), float(bx[1]), float(bx[2] - bx[0]), float(bx[3] - bx[1]), c))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--takes", default="uniandes,minnesota")
    a = ap.parse_args()
    out = EXP / "cache" / a.name
    out.mkdir(parents=True, exist_ok=True)
    logf = EXP / "logs" / f"stageA_{a.name}.log"
    det = None
    for take in a.takes.split(","):
        done, part = out / f"{take}.done", out / f"{take}.csv.part"
        msf = out / f"{take}.ms.csv"
        if done.exists():
            log(logf, f"{take} already done, skipped")
            continue
        if det is None:
            det = make_detector(a.weights, a.imgsz, a.device)
            log(logf, f"loaded {a.weights} imgsz {a.imgsz} device {a.device}")
        start = 0
        if part.exists():
            with open(part) as f:
                rows = list(csv.reader(f))
            start = (int(rows[-1][1]) + 1) if len(rows) > 1 else 0
        cap = cv2.VideoCapture(str(TAKES[take]))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fp = open(part, "a", newline="")
        fm = open(msf, "a", newline="")
        w, wm = csv.writer(fp), csv.writer(fm)
        if start == 0:
            fp.seek(0); fp.truncate(); fm.seek(0); fm.truncate()
            w.writerow(["video", "frame_idx", "box_idx", "x", "y", "w", "h", "conf"])
            wm.writerow(["frame", "ms"])
        for _ in range(start):
            cap.read()
        i = start
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            t0 = time.perf_counter()
            boxes = det(fr)
            ms = (time.perf_counter() - t0) * 1000
            boxes.sort(key=lambda b: -b[4])
            if not boxes:
                w.writerow(["cam03.mp4", i, -1, "", "", "", "", ""])
            for k, (x, y, bw, bh, c) in enumerate(boxes):
                w.writerow(["cam03.mp4", i, k, x, y, bw, bh, c])
            wm.writerow([i, f"{ms:.2f}"])
            if i % 25 == 0:
                fp.flush(); fm.flush()
                log(logf, f"{take} frame {i}/{n}")
            i += 1
        fp.close(); fm.close(); cap.release()
        if i < n * 0.99:
            log(logf, f"{take} stopped early at {i}/{n}; not marked done")
            sys.exit(2)
        os.replace(part, out / f"{take}.csv")
        done.write_text(f"{i} frames\n")
        log(logf, f"{take} DONE {i} frames")


if __name__ == "__main__":
    main()
