"""
Step 0.5.5 stage 2 (PROTOCOL.md addendum A6): arm B proposes `volume` and `hold` polygons on the 23 volume
calibration photos, so the author corrects proposals instead of labelling from scratch.

BIAS (say it wherever these labels are used): the labels start from detector proposals; a volume or hold that arm B
misses stays missing unless the author adds it.

Arm B (training/checkpoints/b/weights/best.pt, in place) via hold_detection.detect_holds_in_frame at
DEFAULT_DETECTOR_CONF on the full-size upright sRGB image; class map: volume -> volume, hold -> hold,
descent_hold -> hold (two-class calibration project). Writes:
  training/calibration_photos/volume_import/  (gitignored) data.yaml, train/images/<photo_id>.jpg (sRGB, JPEG q95),
      train/labels/<photo_id>.txt  -> upload this folder to a NEW Roboflow project
  evaluation/0.5.5/volume_proposals/labels/<photo_id>.txt  (the same label files, committed: the baseline that
      compare_corrections.py compares the author's export against)
  evaluation/0.5.5/volume_proposals/proposals.csv  (one row per proposal: class, arm B class, confidence, area)
  evaluation/0.5.5/volume_pack_index.csv  (rewritten for the sRGB images)
  evaluation/0.5.5/sheets/volume_proposals.jpg  (overlay contact sheet, gitignored)
These photos are a calibration set: never used for training, validation or the final test.

usage (repo root): python3.14 evaluation/0.5.5/volume_proposals.py
"""
from __future__ import annotations

import csv
import hashlib
import math
import sys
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
IMPORT = REPO / "training/calibration_photos/volume_import"
CLASS_OUT = ["volume", "hold"]
CLASS_MAP = {"volume": "volume", "hold": "hold", "descent_hold": "hold"}
DRAW = {"volume": (255, 0, 255), "hold": (0, 255, 255)}


def main() -> None:
    from ultralytics import YOLO
    dev = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    det = YOLO(str(CKPT))
    names = hd.resolve_class_names(det)
    split = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "split.csv")) if r["folder"] == "volumes"}
    for d in (IMPORT / "train/images", IMPORT / "train/labels", HERE / "volume_proposals/labels", HERE / "sheets"):
        d.mkdir(parents=True, exist_ok=True)
    (IMPORT / "data.yaml").write_text("names: [volume, hold]\nnc: 2\n")
    prop_rows, index_rows, tiles = [], [], []
    for pid in sorted(split):
        img = cv2.imread(str(SRGB / f"{pid}.png"))
        H, W = img.shape[:2]
        dets = hd.detect_holds_in_frame(det, img, hd.DEFAULT_DETECTOR_CONF, dev)
        lines = []
        vis = img.copy()
        for k, (cid, poly, _, conf) in enumerate(dets):
            cls = CLASS_MAP[names[cid]]
            pts = np.array(poly)
            lines.append(f"{CLASS_OUT.index(cls)} " + " ".join(f"{x / W:.8f} {y / H:.8f}" for x, y in pts))
            area = int(hd._polygon_mask(img.shape, poly).sum())
            prop_rows.append(dict(photo_id=pid, line=k + 1, cls=cls, armb_cls=names[cid], conf=round(conf, 4),
                                  area_px=area, n_vertices=len(pts)))
            cv2.polylines(vis, [pts.astype(np.int32).reshape(-1, 1, 2)], True, DRAW[cls], 6, cv2.LINE_AA)
        text = "\n".join(lines) + ("\n" if lines else "")
        (IMPORT / "train/labels" / f"{pid}.txt").write_text(text)
        (HERE / "volume_proposals/labels" / f"{pid}.txt").write_text(text)
        jpg = IMPORT / "train/images" / f"{pid}.jpg"
        cv2.imwrite(str(jpg), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        index_rows.append(dict(pack_file=jpg.name, photo_id=pid, original=f"volumes/{pid.split('__')[1]}.HEIC",
                               width=W, height=H, colour="sRGB (converted, convert_srgb_log.txt)",
                               sha256=hashlib.sha256(jpg.read_bytes()).hexdigest(), set=split[pid]["set"],
                               n_volume_proposals=sum(1 for r in prop_rows if r["photo_id"] == pid and r["cls"] == "volume"),
                               n_hold_proposals=sum(1 for r in prop_rows if r["photo_id"] == pid and r["cls"] == "hold")))
        s = 360 / W
        t = cv2.resize(vis, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, 0), (t.shape[1], 18), (0, 0, 0), -1)
        cv2.putText(t, f"{pid.split('__')[1]} v={index_rows[-1]['n_volume_proposals']} h={index_rows[-1]['n_hold_proposals']}",
                    (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
        print(pid, len(dets), flush=True)
    for name, rows in (("volume_proposals/proposals.csv", prop_rows), ("volume_pack_index.csv", index_rows)):
        with open(HERE / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    cols = 6
    th = max(t.shape[0] for t in tiles)
    sheet = np.full((math.ceil(len(tiles) / cols) * th + 30, cols * 360, 3), 255, np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, cols)
        sheet[30 + r * th:30 + r * th + t.shape[0], c * 360:(c + 1) * 360] = t
    cv2.putText(sheet, "arm B proposals, conf 0.5: magenta = volume, yellow = hold (incl. descent_hold). "
                "Labels start from proposals: missed volumes stay missing unless added.", (6, 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(HERE / "sheets/volume_proposals.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"{len(index_rows)} photos, {len(prop_rows)} proposals, device {dev}")


if __name__ == "__main__":
    main()
