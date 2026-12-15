"""Blind side-by-side comparison of hold detector arms B and C on own footage frames.

Step 0.5.4, DECISIONS.md D-032 (proposed). Arms: B and C of D-031 / D-017b
(checkpoints training/checkpoints/b and c2, `weights/best.pt`). This script
chooses nothing; the author judges the sheets by eye and unblinds afterwards.

Two stages, run in this order, with a git commit between them:

  plan    picks the frames and the random panel order for each frame. Runs NO
          model. Writes frames.csv and panel_key.csv (the key: which arm is P1
          and P2 for each frame, plus the checkpoint checksums). The key is never
          printed and must not be opened until the author has judged.
  render  refuses to run unless this script, frames.csv and panel_key.csv are
          committed and unchanged. Runs both models, writes one sheet per frame
          (two panels P1 and P2: no arm name, no confidence, no counts), the
          judgement template, settings.json and detections_by_panel.json
          (detections keyed by panel, not by arm).

Run with: python3.14 evaluation/0.5.4/blind_compare_b_c.py plan|render
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
FOOTAGE_DIR = REPO / "footage" / "test"

# Assistant choices, no literature source (DECISIONS.md D-032).
SEED = 20261215  # frame choice and panel order; written before any model is run
CLIPS = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419", "IMG_2420"]
N_PER_CLIP = 4  # one random frame from each of 4 equal-length segments of the clip
CHECKPOINTS = {  # arm -> weights, loaded by path (hold_detection.load_detector cannot take one)
    "B": REPO / "training" / "checkpoints" / "b" / "weights" / "best.pt",
    "C": REPO / "training" / "checkpoints" / "c2" / "weights" / "best.pt",
}
IMGSZ = 1024  # author's instruction; same as training (D-017b)
CONF = None  # None = ultralytics' own default, nothing tuned; the resolved value is recorded
DEVICE = "cpu"
PANEL_MAX_SIDE = 1600  # frames are shrunk (INTER_AREA) so the longer side is at most this
CLASS_COLOURS_RGB = {  # Okabe-Ito colours, keyed by class name read from the model
    "hold": (240, 228, 66),
    "descent_hold": (213, 94, 0),
    "volume": (204, 121, 167),
}
FILL_ALPHA = 0.25

FRAMES_CSV = OUT / "frames.csv"
KEY_CSV = OUT / "panel_key.csv"
TEMPLATE_CSV = OUT / "judgements_template.csv"
SETTINGS_JSON = OUT / "settings.json"
DETECTIONS_JSON = OUT / "detections_by_panel.json"
SHEETS_DIR = OUT / "sheets"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def plan() -> None:
    if FRAMES_CSV.exists() or KEY_CSV.exists():
        sys.exit("frames.csv or panel_key.csv already exists; not overwriting.")
    import cv2  # frame counts only; no model is loaded here

    frame_rng = random.Random(f"{SEED}-frames")
    panel_rng = random.Random(f"{SEED}-panels")
    sha = {arm: sha256(p) for arm, p in CHECKPOINTS.items()}

    frames, key = [], []
    n = 0
    for clip in CLIPS:
        cap = cv2.VideoCapture(str(FOOTAGE_DIR / f"{clip}.MOV"))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        if total < N_PER_CLIP:
            sys.exit(f"{clip}: only {total} frames")
        for seg in range(N_PER_CLIP):
            lo = seg * total // N_PER_CLIP
            hi = (seg + 1) * total // N_PER_CLIP  # exclusive
            n += 1
            fid = f"F{n:02d}"
            frames.append({"frame_id": fid, "clip": clip, "frame_index": frame_rng.randrange(lo, hi),
                           "total_frames": total, "segment": seg + 1})
            order = ["B", "C"]
            panel_rng.shuffle(order)
            key.append({"frame_id": fid, "P1": order[0], "P2": order[1],
                        "sha256_B": sha["B"], "sha256_C": sha["C"]})

    with open(FRAMES_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(frames[0]))
        w.writeheader()
        w.writerows(frames)
    with open(KEY_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key[0]))
        w.writeheader()
        w.writerows(key)
    print(f"wrote {len(frames)} frames to frames.csv and a {len(key)}-row panel key (not shown).")


def _require_committed() -> None:
    paths = [Path(__file__).resolve(), FRAMES_CSV, KEY_CSV]
    for p in paths:
        r = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True)
        if r.returncode != 0:
            sys.exit(f"{p.name} is not committed. Commit script, frames.csv and panel_key.csv first.")
    r = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--"] + [str(p) for p in paths],
                       capture_output=True, text=True)
    if r.stdout.strip():
        sys.exit("script, frames.csv or panel_key.csv has uncommitted changes; commit them first.")


def _draw_panel(frame_small, polygons_small, names):
    import cv2
    import numpy as np

    canvas = frame_small.copy()
    overlay = frame_small.copy()
    for name, poly in polygons_small:
        rgb = CLASS_COLOURS_RGB[name]
        pts = np.round(poly).astype(np.int32).reshape((-1, 1, 2))
        cv2.fillPoly(overlay, [pts], rgb[::-1])
    canvas = cv2.addWeighted(overlay, FILL_ALPHA, canvas, 1 - FILL_ALPHA, 0)
    for name, poly in polygons_small:
        rgb = CLASS_COLOURS_RGB[name]
        pts = np.round(poly).astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(canvas, [pts], True, (0, 0, 0), 5, cv2.LINE_AA)  # dark halo for contrast
        cv2.polylines(canvas, [pts], True, rgb[::-1], 2, cv2.LINE_AA)
    return canvas


def _sheet(fid, panels):
    """panels: {"P1": image, "P2": image}, same size. Header has the frame id and the legend."""
    import cv2
    import numpy as np

    h, w = panels["P1"].shape[:2]
    gap, bar, head = 12, 70, 80
    sheet = np.full((head + bar + h, 2 * w + gap, 3), 255, np.uint8)
    cv2.putText(sheet, fid, (16, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3, cv2.LINE_AA)
    x = 260
    for name, rgb in CLASS_COLOURS_RGB.items():
        cv2.rectangle(sheet, (x, 22), (x + 44, 58), (0, 0, 0), -1)
        cv2.rectangle(sheet, (x + 3, 25), (x + 41, 55), rgb[::-1], -1)
        cv2.putText(sheet, name, (x + 56, 52), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2, cv2.LINE_AA)
        x += 56 + 14 * len(name) + 70
    for i, label in enumerate(["P1", "P2"]):
        x0 = i * (w + gap)
        cv2.putText(sheet, label, (x0 + 16, head + 52), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3, cv2.LINE_AA)
        sheet[head + bar:head + bar + h, x0:x0 + w] = panels[label]
    return sheet


def render() -> None:
    _require_committed()
    import cv2
    import numpy as np
    import torch
    import ultralytics
    from ultralytics import YOLO

    frames = list(csv.DictReader(open(FRAMES_CSV)))
    key = {r["frame_id"]: r for r in csv.DictReader(open(KEY_CSV))}
    for arm, p in CHECKPOINTS.items():  # the committed key must describe these very files
        if any(r[f"sha256_{arm}"] != sha256(p) for r in key.values()):
            sys.exit(f"checkpoint for arm {arm} differs from the one in the key; stopping.")
    models = {arm: YOLO(str(p)) for arm, p in CHECKPOINTS.items()}
    name_sets = {arm: set(m.names.values()) for arm, m in models.items()}
    if not (name_sets["B"] == name_sets["C"] == set(CLASS_COLOURS_RGB)):
        sys.exit(f"class names differ from {sorted(CLASS_COLOURS_RGB)}: {name_sets}")

    # Decode the chosen frames of each clip, in order.
    decoded = {}
    for clip in CLIPS:
        wanted = {int(r["frame_index"]): r["frame_id"] for r in frames if r["clip"] == clip}
        cap = cv2.VideoCapture(str(FOOTAGE_DIR / f"{clip}.MOV"))
        i = 0
        while wanted and i <= max(wanted):
            ok = cap.grab()
            if not ok:
                break
            if i in wanted:
                ok, img = cap.retrieve()
                if not ok:
                    sys.exit(f"{clip} frame {i}: decode failed")
                decoded[wanted.pop(i)] = img
            i += 1
        cap.release()
        if wanted:
            sys.exit(f"{clip}: frames not decoded: {wanted}")

    SHEETS_DIR.mkdir(exist_ok=True)
    detections, resolved_conf = {}, set()
    for r in frames:
        fid = r["frame_id"]
        img = decoded[fid]
        H, W = img.shape[:2]
        s = min(1.0, PANEL_MAX_SIDE / max(H, W))
        small = cv2.resize(img, (round(W * s), round(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
        panels, dets = {}, {}
        for label in ("P1", "P2"):
            arm = key[fid][label]
            kw = {} if CONF is None else {"conf": CONF}
            res = models[arm].predict(img, imgsz=IMGSZ, device=DEVICE, verbose=False, **kw)[0]
            resolved_conf.add(float(models[arm].predictor.args.conf))
            names = models[arm].names
            polys, rec = [], []
            if res.masks is not None and res.boxes is not None:
                for xy, c, cf in zip(res.masks.xy, res.boxes.cls.cpu().numpy(), res.boxes.conf.cpu().numpy()):
                    if len(xy) == 0:
                        continue
                    polys.append((names[int(c)], np.asarray(xy) * s))
                    rec.append({"class": names[int(c)], "conf": float(cf), "polygon": np.asarray(xy).round(1).tolist()})
            panels[label] = _draw_panel(small, polys, names)
            dets[label] = rec
        cv2.imwrite(str(SHEETS_DIR / f"{fid}.png"), _sheet(fid, panels))
        detections[fid] = dets

    json.dump(detections, open(DETECTIONS_JSON, "w"))
    if len(resolved_conf) != 1:
        sys.exit(f"confidence differed between predictors: {resolved_conf}")
    json.dump({
        "seed": SEED, "clips": CLIPS, "frames_per_clip": N_PER_CLIP, "imgsz": IMGSZ,
        "conf_passed": CONF, "conf_used_by_ultralytics": resolved_conf.pop(),
        "other_predict_arguments": "ultralytics defaults (iou, max_det, retina_masks etc. not set)",
        "device": DEVICE, "panel_max_side_px": PANEL_MAX_SIDE, "fill_alpha": FILL_ALPHA,
        "class_colours_rgb": CLASS_COLOURS_RGB,
        "versions": {"python": sys.version.split()[0], "torch": torch.__version__,
                     "ultralytics": ultralytics.__version__, "opencv": cv2.__version__},
    }, open(SETTINGS_JSON, "w"), indent=2)

    cols = ["frame_id", "clip", "frame_index"]
    for p in ("P1", "P2"):
        cols += [f"{p}_misses", f"{p}_false_on_climber", f"{p}_false_on_background",
                 f"{p}_descent_holds", f"{p}_volumes"]
    cols += ["notes"]
    with open(TEMPLATE_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in frames:
            w.writerow([r["frame_id"], r["clip"], r["frame_index"]] + [""] * (len(cols) - 3))
    print(f"wrote {len(frames)} sheets to {SHEETS_DIR}, the template and settings.json.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "render"])
    {"plan": plan, "render": render}[ap.parse_args().stage]()
