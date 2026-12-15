"""30 random `volume` instances from the external train split, one numbered sheet.

Step 0.5.4, DECISIONS.md D-033 (candidate colour rule) background question: does the
external dataset's `volume` class contain coloured volumes? D-022 says a coloured
volume is a `hold` and only grey volumes are `volume`. The author judges by eye
(grey / coloured / unclear); nothing is measured and no threshold is set here.

The seed below is committed before this script is run. The instances are drawn
uniformly from all `volume` polygons of the external train split used in arms B and
C (training/external/yolo/train, class index read from its data.yaml).
Run with: python3.14 evaluation/0.5.4/external_volume_sheet.py
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "external_volume"
SPLIT = REPO / "training" / "external" / "yolo" / "train"
SEED = 20261215  # assistant choice, no literature source (DECISIONS.md D-033)
N = 30
EXPECTED_VOLUME_INSTANCES = 11326  # train volume count from the conversion check (stage1_report.md)
COLS, TILE = 6, 380
PAD_FRAC, PAD_MIN = 0.30, 24  # context around the polygon's bounding box, in px of the source image


def main() -> None:
    names = yaml.safe_load(open(REPO / "training" / "external" / "yolo" / "data.yaml"))["names"]
    vol = names.index("volume")
    inst = []
    for lab in sorted((SPLIT / "labels").glob("*.txt")):
        for i, line in enumerate(lab.read_text().splitlines()):
            p = line.split()
            if p and int(p[0]) == vol:
                inst.append((lab.stem, i, [float(v) for v in p[1:]]))
    if len(inst) != EXPECTED_VOLUME_INSTANCES:
        sys.exit(f"{len(inst)} volume instances, expected {EXPECTED_VOLUME_INSTANCES}; stopping.")
    pick = random.Random(f"{SEED}-external-volume").sample(inst, N)

    tiles, rows = [], []
    for n, (stem, line_i, coords) in enumerate(pick, 1):
        img_path = next((SPLIT / "images").glob(stem + ".*"))
        img = cv2.imread(str(img_path))
        H, W = img.shape[:2]
        pts = np.array(coords).reshape(-1, 2) * [W, H]
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        pad = max(PAD_MIN, PAD_FRAC * max(x1 - x0, y1 - y0))
        cx0, cy0 = int(max(0, x0 - pad)), int(max(0, y0 - pad))
        cx1, cy1 = int(min(W, x1 + pad)), int(min(H, y1 + pad))
        crop = img[cy0:cy1, cx0:cx1].copy()
        poly = np.round(pts - [cx0, cy0]).astype(np.int32).reshape(-1, 1, 2)
        s = TILE / max(crop.shape[:2])
        crop = cv2.resize(crop, (max(1, round(crop.shape[1] * s)), max(1, round(crop.shape[0] * s))),
                          interpolation=cv2.INTER_CUBIC)
        poly = np.round(poly * s).astype(np.int32)
        cv2.polylines(crop, [poly], True, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.polylines(crop, [poly], True, (255, 255, 0), 2, cv2.LINE_AA)
        tile = np.full((TILE, TILE, 3), 255, np.uint8)
        oy, ox = (TILE - crop.shape[0]) // 2, (TILE - crop.shape[1]) // 2
        tile[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = crop
        cv2.rectangle(tile, (0, 0), (92, 62), (255, 255, 255), -1)
        cv2.putText(tile, str(n), (8, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.rectangle(tile, (0, 0), (TILE - 1, TILE - 1), (200, 200, 200), 1)
        tiles.append(tile)
        rows.append({"number": n, "image": img_path.name, "label_line": line_i + 1})

    nrows = -(-N // COLS)
    sheet = np.full((nrows * TILE, COLS * TILE, 3), 255, np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, COLS)
        sheet[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = t
    OUT.mkdir(exist_ok=True)
    cv2.imwrite(str(OUT / "external_volume_sheet.png"), sheet)
    with open(OUT / "external_volume_sample.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["number", "image", "label_line"])
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "judgements_template.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["number", "grey_coloured_unclear", "notes"])
        for n in range(1, N + 1):
            w.writerow([n, "", ""])
    print(f"drew {N} of {len(inst)} volume instances")


if __name__ == "__main__":
    main()
