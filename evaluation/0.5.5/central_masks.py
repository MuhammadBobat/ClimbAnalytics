"""
Step 0.5.5 stage 1 (PROTOCOL.md addendum A4): arm B as a helper to find the photographed hold in each RULE-SETTING
colour photo. No colour statistic is computed here.

Per photo (sRGB, full size, upright): arm B through hold_detection.detect_holds_in_frame at DEFAULT_DETECTOR_CONF;
"the central mask" = the detection whose rasterised polygon (hold_detection._polygon_mask) contains the centre pixel
(W // 2, H // 2); if several, the smallest by mask area (D-022 draft rule); if none, the photo is excluded (no nearest
search, no centre-crop fallback). Sample = that mask eroded by DEFAULT_MASK_ERODE_PX (5 px, UNVALIDATED) with
hold_detection.compute_mask_pixel_counts; an emptied mask excludes the photo (no fallback).

Writes central_masks.csv (one row per photo), central_masks.json (every detection's polygon, for the statistics
script and for re-drawing), an overlay per photo and a contact sheet per colour (images: sheets/, gitignored).

usage (repo root): python3.14 evaluation/0.5.5/central_masks.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
import hold_detection as hd  # noqa: E402

CKPT = REPO / "training/checkpoints/b/weights/best.pt"
SRGB = REPO / "training/calibration_photos/srgb"
SHEETS = HERE / "sheets"
TRAIN_SQRT_AREA_AT_1024 = 23  # own-photo hold median square-root area at 1024 (evaluation/0.5.4a/stage1_report.md)
OVERLAY_LONG = 1200


def device() -> str:
    # hold_detection.main's own order
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


def select_central(shape, dets):
    """Index of the smallest-area detection whose mask contains the centre pixel, its mask, and the candidates."""
    H, W = shape[:2]
    cy, cx = H // 2, W // 2
    cands = []
    for i, (_, poly, _, _) in enumerate(dets):
        m = hd._polygon_mask(shape, poly)
        if m[cy, cx]:
            cands.append((int(m.sum()), i, m))
    if not cands:
        return None, None, []
    cands.sort(key=lambda c: (c[0], c[1]))
    return cands[0][1], cands[0][2], [c[1] for c in cands]


def overlay(img, dets, sel, sample, names, label):
    s = OVERLAY_LONG / max(img.shape[:2])
    out = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    for i, (_, poly, _, _) in enumerate(dets):
        pts = (np.array(poly) * s).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(out, [pts], True, (255, 255, 255) if i != sel else (0, 255, 255), 1, cv2.LINE_AA)
    if sample is not None:
        sm = cv2.resize(sample.astype(np.uint8), (out.shape[1], out.shape[0]), interpolation=cv2.INTER_NEAREST)
        cnts, _ = cv2.findContours(sm, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cnts, -1, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.drawContours(out, cnts, -1, (255, 0, 255), 2, cv2.LINE_AA)
    cy, cx = out.shape[0] // 2, out.shape[1] // 2
    cv2.drawMarker(out, (cx, cy), (0, 0, 0), cv2.MARKER_CROSS, 26, 5)
    cv2.drawMarker(out, (cx, cy), (0, 255, 0), cv2.MARKER_CROSS, 24, 2)
    cv2.rectangle(out, (0, 0), (out.shape[1], 26), (0, 0, 0), -1)
    cv2.putText(out, label, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def contact_sheet(paths, out_path, cols=5, tw=300):
    tiles = [cv2.imread(str(p)) for p in paths]
    th = max(int(t.shape[0] * tw / t.shape[1]) for t in tiles)
    rows = math.ceil(len(tiles) / cols)
    sheet = np.full((rows * th, cols * tw, 3), 255, np.uint8)
    for k, t in enumerate(tiles):
        t = cv2.resize(t, (tw, int(t.shape[0] * tw / t.shape[1])), interpolation=cv2.INTER_AREA)
        r, c = divmod(k, cols)
        sheet[r * th:r * th + t.shape[0], c * tw:c * tw + tw] = t
    cv2.imwrite(str(out_path), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main() -> None:
    split = [r for r in csv.DictReader(open(HERE / "split.csv"))
             if r["set"] == "rule_setting" and r["folder"] != "volumes"]
    from ultralytics import YOLO
    dev = device()
    det = YOLO(str(CKPT))
    names = hd.resolve_class_names(det)
    (SHEETS / "overlays").mkdir(parents=True, exist_ok=True)
    rows, store = [], {}
    t0 = time.time()
    for r in sorted(split, key=lambda r: r["photo_id"]):
        pid = r["photo_id"]
        img = cv2.imread(str(SRGB / f"{pid}.png"))
        H, W = img.shape[:2]
        dets = hd.detect_holds_in_frame(det, img, hd.DEFAULT_DETECTOR_CONF, dev)
        sel, selmask, cands = select_central(img.shape, dets)
        row = dict(photo_id=pid, folder=r["folder"], group_id=r["group_id"], width=W, height=H, n_detections=len(dets),
                   n_containing_centre=len(cands), status="", reason="", cls="", conf="", mask_px="",
                   eroded_px="", sqrt_area_at_1024="", sqrt_area_ratio_to_training="",
                   share_sample_in_other_masks="")
        sample = None
        if sel is None:
            row.update(status="excluded", reason="no mask contains the centre pixel")
        else:
            cid, poly, _, conf = dets[sel]
            full, eroded, _, _, sample_m = hd.compute_mask_pixel_counts(img.shape, poly, hd.DEFAULT_MASK_ERODE_PX)
            other = np.zeros((H, W), bool)
            for j, (_, p2, _, _) in enumerate(dets):
                if j != sel:
                    other |= hd._polygon_mask(img.shape, p2)
            sq = math.sqrt(full) * 1024 / max(H, W)
            row.update(cls=names[cid], conf=round(conf, 4), mask_px=full, eroded_px=eroded,
                       sqrt_area_at_1024=round(sq, 1), sqrt_area_ratio_to_training=round(sq / TRAIN_SQRT_AREA_AT_1024, 1))
            if eroded == 0:
                row.update(status="excluded", reason="eroded mask empty")
            else:
                sample = sample_m
                row.update(status="candidate",
                           share_sample_in_other_masks=round(float((other & sample).sum() / sample.sum()), 4))
        store[pid] = dict(width=W, height=H, selected=sel, candidates=cands,
                          detections=[dict(cls=names[c], conf=round(cf, 4), polygon=[[round(x, 2), round(y, 2)] for x, y in p])
                                      for c, p, _, cf in dets])
        label = f"{pid}  sel={row['cls'] or '-'} {row['conf']}  dets={len(dets)}  {row['status']}"
        cv2.imwrite(str(SHEETS / "overlays" / f"{pid}.jpg"), overlay(img, dets, sel, sample, names, label),
                    [cv2.IMWRITE_JPEG_QUALITY, 88])
        rows.append(row)
        print(pid, row["status"], row["cls"], row["n_detections"], row["sqrt_area_at_1024"], flush=True)
    with open(HERE / "central_masks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (HERE / "central_masks.json").write_text(json.dumps(
        dict(checkpoint=str(CKPT.relative_to(REPO)), conf=hd.DEFAULT_DETECTOR_CONF, erode_px=hd.DEFAULT_MASK_ERODE_PX,
             device=dev, imgsz=det.predictor.args.imgsz, iou=det.predictor.args.iou, class_names=names, photos=store)))
    for folder in sorted({r["folder"] for r in rows}):
        ps = [SHEETS / "overlays" / f"{r['photo_id']}.jpg" for r in rows if r["folder"] == folder]
        contact_sheet(ps, SHEETS / f"central_{folder}.jpg")
    print(f"{len(rows)} photos, device {dev}, imgsz {det.predictor.args.imgsz}, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
