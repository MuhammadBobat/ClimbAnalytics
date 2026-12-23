"""
E1 step 6 (exploratory, post hoc, not pre-registered): re-run the chosen combination on the five own clips and compare
with the current results (validation/output_full_lock1/, YOLOv8n + D-027 gated lock + ViTPose-L, read only).
  python own_clips.py cache  [detector-name weights imgsz]   (e1-detectors)  detector boxes at floor 0.05
  python own_clips.py tracks "<rule label>"                  (e1-detectors)  track CSVs
  python own_clips.py pose   <vitpose|rtmpose|yolopose>      (the matching env; see run_own.sh)
  python own_clips.py eval   <pose run name>                 (e1-detectors)  own_clips_comparison.csv
Whole clip = window; criteria 1 and 2 only (no seated person is known on these clips).
"""
import csv
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO = HERE.parents[1]
CLIPS = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419", "IMG_2420"]
EXP = Path.home() / "lab22-data/exp"
TAKES = ",".join(f"{c}={REPO / 'footage/test' / (c + '.MOV')}" for c in CLIPS)
ENV = {"E1_TAKES": TAKES}


def nframes(c):
    return int(cv2.VideoCapture(str(REPO / "footage/test" / f"{c}.MOV")).get(cv2.CAP_PROP_FRAME_COUNT))


def main():
    import os
    cmd = sys.argv[1]
    e1py = str(Path.home() / "venvs/e1-detectors/bin/python")
    env = {**os.environ, **ENV, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    if cmd == "cache":
        name, w, sz = (sys.argv[2:5] + ["own_yolov8lpose_640", "yolov8l-pose.pt", "640"][len(sys.argv[2:5]):])[:3]
        subprocess.run([e1py, str(HERE / "cache_detector.py"), "--name", name, "--weights", w, "--imgsz", sz,
                        "--takes", ",".join(CLIPS)], env=env, cwd=EXP / "weights", check=True)
    elif cmd == "tracks":
        import e1lib as L
        label = sys.argv[2]
        det = sys.argv[3] if len(sys.argv) > 3 else "own_yolov8lpose_640"
        for c in CLIPS:
            fr = L.load_cache(EXP / "cache" / det / f"{c}.csv", nframes(c))
            tr = L.track_from_label(fr, label)
            out = EXP / "tracks" / "OWN_A"
            out.mkdir(parents=True, exist_ok=True)
            with open(out / f"{c}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["frame", "x", "y", "w", "h", "conf"])
                for i, b in enumerate(tr):
                    w.writerow([i] + ([b.x, b.y, b.w, b.h, b.conf] if b else [""] * 5))
    elif cmd == "pose":
        kind = sys.argv[2]
        sk = len(sys.argv) > 3 and sys.argv[3] == "sk"
        py = str(Path.home() / "venvs/climbanalytics-np232/bin/python") if kind == "vitpose" else e1py
        subprocess.run([py, str(HERE / "pose_run.py"), "--pose", kind, "--tracks", "OWN_A", "--out", f"OWN_A_{kind}" + ("_sk" if sk else ""),
                        "--takes", ",".join(CLIPS), "--yolo-weights", "yolov8l-pose.pt"] + (["--skbox"] if sk else []), env=env,
                       cwd=EXP / "weights", check=True)
    elif cmd == "eval":
        evaluate(sys.argv[2])


def trunk_stats(kp, lo, hi):
    TR = [5, 6, 11, 12]
    pres = [i for i in range(lo, hi + 1) if not np.isnan(kp[i, 0, 0]) and (kp[i, TR, 2] >= 0.3).all()]
    ps, steps = set(pres), []
    for i in pres:
        if i + 1 in ps:
            sh = (kp[i, 5, :2] + kp[i, 6, :2]) / 2
            hp = (kp[i, 11, :2] + kp[i, 12, :2]) / 2
            tl = float(np.hypot(*(sh - hp)))
            if tl > 1:
                steps += (np.hypot(*(kp[i + 1, TR, :2] - kp[i, TR, :2]).T) / tl).tolist()
    n = hi - lo + 1
    return len(pres) / n, (float(np.median(steps)) if steps else float("nan")), (float(np.percentile(steps, 95)) if steps else float("nan"))


def evaluate(run):
    import e1lib as L
    from e1lib import Box
    rows = []
    for c in CLIPS:
        n = nframes(c)
        # new
        kp = np.full((n, 17, 3), np.nan)
        box = [None] * n
        for r in csv.DictReader(open(EXP / "pose" / run / f"{c}.csv")):
            i = int(r["frame"])
            if r["bx"] == "":
                continue
            box[i] = Box(float(r["bx"]), float(r["by"]), float(r["bw"]), float(r["bh"]), 1.0)
            if r["x0"] != "":
                for k in range(17):
                    kp[i, k] = [float(r[f"x{k}"]), float(r[f"y{k}"]), float(r[f"c{k}"])]
        good = [(not np.isnan(kp[i, 0, 0])) and (kp[i, :, 2] >= 0.3).sum() >= 6 for i in range(n)]
        new = L.metrics([box[i] if good[i] else None for i in range(n)], None, [], window=(0, n - 1))
        new.update(zip(("trunk_presence", "jitter_median", "jitter_p95"), trunk_stats(kp, 0, n - 1)))
        # current (read only): validation/output_full_lock1
        kc = np.full((n, 17, 3), np.nan)
        bc = [None] * n
        for r in csv.DictReader(open(REPO / "validation/output_full_lock1" / f"{c}_keypoints.csv")):
            i, k = int(r["frame_idx"]), int(r["keypoint_id"])
            kc[i, k] = [float(r["x"]), float(r["y"]), float(r["confidence"])]
            bc[i] = Box(float(r["bbox_x"]), float(r["bbox_y"]), float(r["bbox_w"]), float(r["bbox_h"]), 1.0)
        goodc = [(not np.isnan(kc[i, 0, 0])) and (kc[i, :, 2] >= 0.3).sum() >= 6 for i in range(n)]
        cur = L.metrics([bc[i] if goodc[i] else None for i in range(n)], None, [], window=(0, n - 1))
        cur.update(zip(("trunk_presence", "jitter_median", "jitter_p95"), trunk_stats(kc, 0, n - 1)))
        for tag, m in (("current", cur), ("new", new)):
            rows.append(dict(clip=c, combination=tag if tag == "current" else run,
                             **{k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in m.items()
                                if k not in ("seated_frames", "n_clusters")}))
    with open(HERE / "own_clips_comparison.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("wrote own_clips_comparison.csv")


if __name__ == "__main__":
    main()
