"""
Step 0.5.5 (PROTOCOL.md addendum A6): read-only checks on the author's corrected Roboflow export of the volume
calibration photos, and an overlay sheet of the corrected polygons for the author to look at.

Calibration set only: never train on it, never use it as the final test.

Checks: every index photo (volume_pack_index.csv) has an image; every image has a label file and vice versa;
image size equals the index size; every label line passes training/check_seg_labels.check_label_file; at least 3
points per polygon; coordinates in [0, 1]; no empty label file; self-intersecting polygons are counted (reported,
not an error). Polygons are drawn coloured by the export's own class index and name from its data.yaml; no class
mapping is applied here.

usage: python3.14 evaluation/0.5.5/check_volume_export.py <export_dir> [--out evaluation/0.5.5]
           [--sheet evaluation/0.5.5/sheets/volume_corrected.jpg]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "training"))
from check_seg_labels import check_label_file, load_class_names  # noqa: E402

# Roboflow stem for an uploaded HEIC: IMG_3663_HEIC.rf.<hash>; also the jpg form of the import.
RF_STEM = re.compile(r"^(?:volumes__)?(IMG_\d+)_(?:HEIC|heic|jpg|jpeg|png)\.rf\.[0-9a-f]+$")
COLOURS = [(0, 220, 255), (255, 0, 255), (0, 255, 0)]  # BGR per export class index


def photo_id(stem: str) -> str | None:
    m = RF_STEM.match(stem)
    return f"volumes__{m.group(1)}" if m else None


def segments_cross(p: np.ndarray) -> bool:
    """True if any two non-adjacent edges of the closed polygon properly intersect."""
    n = len(p)
    e = [(p[i], p[(i + 1) % n]) for i in range(n)]

    def orient(a, b, c):
        return np.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))

    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            a, b = e[i]
            c, d = e[j]
            if orient(a, b, c) * orient(a, b, d) < 0 and orient(c, d, a) * orient(c, d, b) < 0:
                return True
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_dir", type=Path)
    ap.add_argument("--index", type=Path, default=HERE / "volume_pack_index.csv")
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--sheet", type=Path, default=HERE / "sheets/volume_corrected.jpg")
    a = ap.parse_args(argv)
    names = load_class_names(a.export_dir / "data.yaml")
    index = {r["photo_id"]: r for r in csv.DictReader(open(a.index))}
    imgs = {photo_id(p.stem): p for p in sorted((a.export_dir / "train/images").iterdir())}
    labs = {photo_id(p.stem): p for p in sorted((a.export_dir / "train/labels").iterdir())}
    report = [f"data.yaml names: {names}"]
    report += [f"unparsed image name: {p.name}" for k, p in imgs.items() if k is None]
    report += [f"index photo with no image: {k}" for k in sorted(set(index) - set(imgs))]
    report += [f"image not in index: {imgs[k].name}" for k in sorted(set(imgs) - set(index)) if k]
    report += [f"image with no label: {imgs[k].name}" for k in sorted(set(imgs) - set(labs))]
    report += [f"label with no image: {labs[k].name}" for k in sorted(set(labs) - set(imgs))]
    rows, tiles = [], []
    for k in sorted(set(imgs) & set(labs) & set(index)):
        img = cv2.imread(str(imgs[k]))
        H, W = img.shape[:2]
        if (W, H) != (int(index[k]["width"]), int(index[k]["height"])):
            report.append(f"{k}: size {W}x{H} differs from index {index[k]['width']}x{index[k]['height']}")
        probs, counts = check_label_file(labs[k], len(names))
        report += [f"{labs[k].name} line {p.line_no}: {p.reason}" for p in probs]
        lines = [l.split() for l in labs[k].read_text().splitlines() if l.strip()]
        if not lines:
            report.append(f"{labs[k].name}: empty label file")
        n_cross, n_few, n_out = 0, 0, 0
        for t in lines:
            xy = np.array(t[1:], float).reshape(-1, 2)
            n_few += len(xy) < 3
            n_out += bool(((xy < 0) | (xy > 1)).any())
            px = xy * [W, H]
            n_cross += segments_cross(px)
            ci = int(t[0])
            cv2.polylines(img, [np.round(px).astype(np.int32)], True, COLOURS[ci % len(COLOURS)], 9)
        rows.append(dict(photo_id=k, export_image=imgs[k].name, width=W, height=H,
                         **{f"n_idx{i}_{n}": sum(1 for t in lines if int(t[0]) == i) for i, n in enumerate(names)},
                         lt3_points=n_few, outside_0_1=n_out, self_crossing=n_cross))
        if n_few:
            report.append(f"{k}: {n_few} polygon(s) with fewer than 3 points")
        if n_out:
            report.append(f"{k}: {n_out} polygon(s) with coordinates outside [0, 1]")
        t = cv2.resize(img, (378, 504), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, 0), (378, 26), (0, 0, 0), -1)
        cv2.putText(t, k.split("__")[1], (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
    with open(a.out / "volume_export_check.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    cols = 6
    while len(tiles) % cols:
        tiles.append(np.full_like(tiles[0], 255))
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    key = np.full((40, sheet.shape[1], 3), 255, np.uint8)
    x = 8
    for i, n in enumerate(names):
        cv2.rectangle(key, (x, 10), (x + 30, 30), COLOURS[i % len(COLOURS)], -1)
        label = f"export class {i}: {n}"
        cv2.putText(key, label, (x + 38, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
        x += 60 + 12 * len(label)
    a.sheet.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(a.sheet), np.vstack([key, sheet]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    per_class = {c: sum(r[c] for r in rows) for c in rows[0] if c.startswith("n_idx")}
    report.append(f"photos checked: {len(rows)}; polygons per export class: {per_class}; "
                  f"self-crossing polygons: {sum(r['self_crossing'] for r in rows)}")
    (a.out / "volume_export_check.md").write_text("# Checks on the corrected volume export (check_volume_export.py)\n\n"
                                                  f"Export `{a.export_dir}`.\n\n" + "\n".join(f"- {r}" for r in report) + "\n")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
