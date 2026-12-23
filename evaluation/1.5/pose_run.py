"""
E1 stage B: run one pose model on the tracked boxes of one combination (exploratory, post hoc, not pre-registered).
Works in any env that has cv2, numpy and the model's library (ViTPose-L: the project env, only run, not changed;
RTMPose / YOLOv8-pose: e1-detectors).
  python pose_run.py --pose vitpose|rtmpose|yolopose --tracks <slug> --out <name> [--skbox] [--yolo-weights w.pt]
Reads ~/lab22-data/exp/tracks/<slug>/<take>.csv; writes ~/lab22-data/exp/pose/<name>/<take>.csv
(frame, used box x y w h, 17 x (x, y, conf)) and <take>.ms.csv; .part files and .done markers make it resumable.
--skbox: box from the previous skeleton (extent of joints with conf >= 0.3, expanded 25 %) when at least 6 joints
qualified, otherwise the tracked box of that frame (PLAN.md).
Confidence scales differ between models; no accuracy against ground truth (D-010).
"""
import argparse
import csv
import os
import time
from pathlib import Path

import cv2
import numpy as np

EXP = Path.home() / "lab22-data/exp"
TAKES = {"uniandes": Path.home() / "lab22-data/smoke/in_uniandes/cam03.mp4",
         "minnesota": Path.home() / "lab22-data/smoke/in_minnesota/cam03.mp4"}
RTMW = "https://download.openmmlab.com/mmpose/v1/projects/rtmw/onnx_sdk/rtmw-dw-x-l_simcc-cocktail14_270e-384x288_20231122.zip"

if os.environ.get("E1_TAKES"):   # own clips: "name=path,name=path" replaces the two Ego-Exo4D takes
    TAKES = {kv.split("=", 1)[0]: Path(kv.split("=", 1)[1]) for kv in os.environ["E1_TAKES"].split(",")}


def log(name, msg):
    with open(EXP / "logs" / f"pose_{name}.log", "a") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def make_pose(kind, yolo_weights):
    if kind == "vitpose":
        import torch
        from PIL import Image
        from transformers import AutoProcessor, VitPoseForPoseEstimation
        dev = "mps" if torch.backends.mps.is_available() else "cpu"
        proc = AutoProcessor.from_pretrained("usyd-community/vitpose-plus-large")
        model = VitPoseForPoseEstimation.from_pretrained("usyd-community/vitpose-plus-large").to(dev).eval()

        def run(frame, box):
            arr = np.array([[box[0], box[1], box[2], box[3]]], dtype=np.float32)   # xywh
            img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            inp = proc(img, boxes=[arr], return_tensors="pt").to(dev)
            with torch.no_grad():
                out = model(**inp, dataset_index=torch.tensor([0], device=dev))
            r = proc.post_process_pose_estimation(out, boxes=[arr], threshold=0.0)[0][0]
            return r["keypoints"].cpu().numpy(), r["scores"].cpu().numpy()
        return run
    if kind == "rtmpose":
        from rtmlib import RTMPose
        m = RTMPose(RTMW, model_input_size=(288, 384), backend="onnxruntime", device="cpu")

        def run(frame, box):
            x, y, w, h = box
            k, s = m(frame, bboxes=[[x, y, x + w, y + h]])
            return k[0][:17], s[0][:17]          # first 17 of 133 are COCO body
        return run
    if kind == "yolopose":
        from ultralytics import YOLO
        m = YOLO(yolo_weights)

        def run(frame, box):
            r = m.predict(frame, conf=0.05, imgsz=1280, device="mps", verbose=False)[0]
            if r.boxes is None or len(r.boxes) == 0:
                return np.zeros((17, 2)), np.zeros(17)
            xyxy = r.boxes.xyxy.cpu().numpy()
            bx = np.array([box[0], box[1], box[0] + box[2], box[1] + box[3]])
            ix = np.maximum(0, np.minimum(xyxy[:, 2], bx[2]) - np.maximum(xyxy[:, 0], bx[0])) * \
                 np.maximum(0, np.minimum(xyxy[:, 3], bx[3]) - np.maximum(xyxy[:, 1], bx[1]))
            ua = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1]) + box[2] * box[3] - ix
            j = int(np.argmax(ix / np.maximum(ua, 1e-6)))
            return r.keypoints.xy[j].cpu().numpy(), r.keypoints.conf[j].cpu().numpy()
        return run
    raise ValueError(kind)


def sk_box(kp, sc, shape, expand=1.25):
    ok = sc >= 0.3
    if ok.sum() < 6:
        return None
    xs, ys = kp[ok, 0], kp[ok, 1]
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    w, h = (xs.max() - xs.min()) * expand, (ys.max() - ys.min()) * expand
    x0, y0 = max(0, cx - w / 2), max(0, cy - h / 2)
    return [x0, y0, min(shape[1], cx + w / 2) - x0, min(shape[0], cy + h / 2) - y0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skbox", action="store_true")
    ap.add_argument("--yolo-weights", default="yolov8x-pose.pt")
    ap.add_argument("--takes", default="uniandes,minnesota")
    a = ap.parse_args()
    out = EXP / "pose" / a.out
    out.mkdir(parents=True, exist_ok=True)
    run = None
    for take in a.takes.split(","):
        if (out / f"{take}.done").exists():
            continue
        if run is None:
            run = make_pose(a.pose, a.yolo_weights)
            log(a.out, "model loaded")
        trk = {int(r["frame"]): (None if r["x"] == "" else [float(r[k]) for k in "xywh"])
               for r in csv.DictReader(open(EXP / "tracks" / a.tracks / f"{take}.csv"))}
        part, msf = out / f"{take}.csv.part", out / f"{take}.ms.csv"
        start = 0
        if part.exists():
            rows = list(csv.reader(open(part)))
            start = int(rows[-1][0]) + 1 if len(rows) > 1 else 0
        fp, fm = open(part, "a", newline=""), open(msf, "a", newline="")
        w, wm = csv.writer(fp), csv.writer(fm)
        if start == 0:
            fp.seek(0); fp.truncate(); fm.seek(0); fm.truncate()
            w.writerow(["frame", "bx", "by", "bw", "bh"] + [f"{c}{k}" for k in range(17) for c in "xyc"])
            wm.writerow(["frame", "ms"])
        cap = cv2.VideoCapture(str(TAKES[take]))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for _ in range(start):
            cap.read()
        prev = None   # previous accepted skeleton box (for --skbox)
        if a.skbox and start > 0:
            prev = None   # resume restarts the skeleton chain from the tracked box; noted in the report
        i = start
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            box = trk.get(i)
            use = (prev if (a.skbox and prev is not None) else box)
            row = [i] + ([f"{v:.2f}" for v in use] if use else ["", "", "", ""])
            t0 = time.perf_counter()
            if use is not None:
                kp, sc = run(fr, use)
                for k in range(17):
                    row += [f"{kp[k][0]:.2f}", f"{kp[k][1]:.2f}", f"{float(sc[k]):.4f}"]
                prev = sk_box(kp, sc, fr.shape) if a.skbox else None
            else:
                row += [""] * 51
                prev = None
            wm.writerow([i, f"{(time.perf_counter() - t0) * 1000:.1f}"])
            w.writerow(row)
            if i % 25 == 0:
                fp.flush(); fm.flush(); log(a.out, f"{take} frame {i}/{n}")
            i += 1
        fp.close(); fm.close()
        if i < n * 0.99:
            log(a.out, f"{take} stopped early {i}/{n}"); raise SystemExit(2)
        os.replace(part, out / f"{take}.csv")
        (out / f"{take}.done").write_text(f"{i}\n")
        log(a.out, f"{take} DONE")


if __name__ == "__main__":
    main()
