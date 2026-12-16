"""
Step 4 support (DECISIONS.md D-034): box IoU between each own ground-truth volume
polygon and every other polygon of the same photo (export v4), against the two
IoU values hold_detection.py's path already uses: 0.5 (its cross-frame merge) and
0.7 (ultralytics' default in-frame NMS). Ground-truth boxes, not detections.

Run with: python3.14 evaluation/0.5.4b/box_overlap.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "training"))
from check_seg_labels import load_class_names  # noqa: E402
from hold_detection import DEFAULT_MERGE_IOU_THRESHOLD, _iou  # noqa: E402

EXPORT = REPO / "training" / "own" / "export_v4"


def main() -> None:
    vol = load_class_names(EXPORT / "data.yaml").index("Volumes")
    pairs = []
    for lab in sorted((EXPORT / "train" / "labels").glob("*.txt")):
        polys = []
        for n, line in enumerate(lab.read_text().splitlines(), 1):
            t = line.split()
            if t:
                pts = np.array(t[1:], float).reshape(-1, 2)  # normalised; IoU is unchanged by scale
                polys.append((n, int(t[0]), (*pts.min(0), *pts.max(0))))
        for i, a in enumerate(polys):
            for b in polys[i + 1:]:
                if vol in (a[1], b[1]):
                    iou = _iou(a[2], b[2])
                    if iou > 0:
                        pairs.append((iou, lab.name.split("_HEIC")[0], a[0], b[0], a[1] == b[1] == vol))
    out = ["# Box IoU of own ground-truth volume polygons with other polygons (box_overlap.py)", "",
           f"Overlapping pairs involving a volume: {len(pairs)}.",
           f"IoU >= {DEFAULT_MERGE_IOU_THRESHOLD}: {sum(p[0] >= DEFAULT_MERGE_IOU_THRESHOLD for p in pairs)}. "
           f"IoU > 0.7: {sum(p[0] > 0.7 for p in pairs)}.", "",
           "| IoU | photo | label lines | both volume |", "|---|---|---|---|"]
    out += [f"| {i:.3f} | {p} | {a}, {b} | {v} |" for i, p, a, b, v in sorted(pairs, reverse=True)[:10]]
    out += ["", "Ten highest listed (a listing length, not a cut-off)."]
    Path(__file__).with_name("box_overlap.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
