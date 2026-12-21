"""
Step 0.5.5 stage 3, step 2 (STAGE3_PROTOCOL.md section 5): numbered sheets for the RULE-CHECKING colour photos, so the
author can mark wrong-area photos BEFORE any rule is run. Same selection as Stage 1 (addendum A4; central_masks.py
functions, arm B, confidence 0.5, centre pixel, smallest mask, no nearest-mask search, 5 px erosion, emptied sample
excluded). **No colour is computed or read, no rule is run.** Output: central_masks_checking.{csv,json} (masks only),
sheet_numbers_checking.csv (the key), sheets/checking_<colour>.jpg (gitignored; black on its own sheet).

usage (repo root): ~/venvs/climbanalytics-np232/bin/python evaluation/0.5.5/stage3_checking_sheets.py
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))
import hold_detection as hd  # noqa: E402
import central_masks as cm  # noqa: E402
from labelled_sheets import tile, TILE_W, COLS  # noqa: E402


def main() -> None:
    split = [r for r in csv.DictReader(open(HERE / "split.csv"))
             if r["set"] == "rule_checking" and r["folder"] != "volumes"]
    files = {r["photo_id"]: r["file"] for r in csv.DictReader(open(HERE / "inventory.csv"))}
    from ultralytics import YOLO
    dev = cm.device()
    det = YOLO(str(cm.CKPT))
    names = hd.resolve_class_names(det)
    ov_dir = cm.SHEETS / "checking_overlays"
    ov_dir.mkdir(parents=True, exist_ok=True)
    rows, store = [], {}
    t0 = time.time()
    for r in sorted(split, key=lambda r: (r["folder"], r["photo_id"])):
        pid = r["photo_id"]
        img = cv2.imread(str(cm.SRGB / f"{pid}.png"))
        H, W = img.shape[:2]
        dets = hd.detect_holds_in_frame(det, img, hd.DEFAULT_DETECTOR_CONF, dev)
        sel, selmask, cands = cm.select_central(img.shape, dets)
        row = dict(photo_id=pid, folder=r["folder"], group_id=r["group_id"], width=W, height=H,
                   n_detections=len(dets), n_containing_centre=len(cands), status="", reason="", cls="", conf="",
                   mask_px="", eroded_px="")
        sample = None
        if sel is None:
            row.update(status="excluded", reason="no mask contains the centre pixel")
        else:
            cid, poly, _, conf = dets[sel]
            full, eroded, _, _, sample_m = hd.compute_mask_pixel_counts(img.shape, poly, hd.DEFAULT_MASK_ERODE_PX)
            row.update(cls=names[cid], conf=round(conf, 4), mask_px=full, eroded_px=eroded)
            if eroded == 0:
                row.update(status="excluded", reason="eroded mask empty")
            else:
                sample = sample_m
                row.update(status="candidate")
        store[pid] = dict(width=W, height=H, selected=sel, candidates=cands,
                          detections=[dict(cls=names[c], conf=round(cf, 4),
                                           polygon=[[round(x, 2), round(y, 2)] for x, y in p])
                                      for c, p, _, cf in dets])
        label = f"{pid}  sel={row['cls'] or '-'} {row['conf']}  dets={len(dets)}  {row['status']}"
        cv2.imwrite(str(ov_dir / f"{pid}.jpg"), cm.overlay(img, dets, sel, sample, names, label),
                    [cv2.IMWRITE_JPEG_QUALITY, 88])
        rows.append(row)
        print(pid, row["status"], row["cls"], flush=True)
    with open(HERE / "central_masks_checking.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (HERE / "central_masks_checking.json").write_text(json.dumps(
        dict(checkpoint=str(cm.CKPT.relative_to(REPO)), conf=hd.DEFAULT_DETECTOR_CONF, erode_px=hd.DEFAULT_MASK_ERODE_PX,
             device=dev, imgsz=det.predictor.args.imgsz, iou=det.predictor.args.iou, class_names=names, photos=store)))
    key = []
    for colour in dict.fromkeys(r["folder"] for r in rows):
        tiles = []
        for n, r in enumerate((r for r in rows if r["folder"] == colour), start=1):
            status = r["status"] + (f" - {r['reason']}" if r["reason"] else "")
            tiles.append(tile(ov_dir / f"{r['photo_id']}.jpg", n, files[r["photo_id"]], status))
            key.append(dict(sheet=f"checking_{colour}.jpg", number=n, photo_id=r["photo_id"], file=files[r["photo_id"]],
                            status=r["status"], reason=r["reason"]))
        th = max(t.shape[0] for t in tiles)
        nrow = math.ceil(len(tiles) / COLS)
        gap = 6
        sheet = np.full((nrow * (th + gap), COLS * (TILE_W + gap), 3), 255, np.uint8)
        for k, t in enumerate(tiles):
            rr, c = divmod(k, COLS)
            sheet[rr * (th + gap):rr * (th + gap) + t.shape[0], c * (TILE_W + gap):c * (TILE_W + gap) + TILE_W] = t
        cv2.imwrite(str(cm.SHEETS / f"checking_{colour}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(f"checking_{colour}.jpg", len(tiles), "tiles")
    with open(HERE / "sheet_numbers_checking.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key[0]))
        w.writeheader()
        w.writerows(key)
    print(f"{len(rows)} photos, device {dev}, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
