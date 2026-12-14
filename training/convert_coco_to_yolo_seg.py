"""
Convert a COCO Segmentation export (the external climbtag hold dataset, step
0.5.4a) to YOLO segmentation labels. See DECISIONS.md D-031.

Images are not resized or changed (hard-linked into the output). The class list
is read from the COCO "categories"; a category with no annotations in any split
(Roboflow's parent category) is ignored. Nothing is repaired: run-length
encoded masks, empty polygons, parts with fewer than 3 points and coordinates
outside the image are reported, and the script exits non-zero.

Not a runtime module (ARCHITECTURE.md section 8.5).

Usage:
    python3 training/convert_coco_to_yolo_seg.py training/external/coco training/external/yolo
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

SPLITS = ("train", "valid", "test")
CANONICAL = ("hold", "descent_hold", "volume")  # order written to data.yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("coco_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args()

    if args.out_dir.exists():
        sys.exit(f"{args.out_dir} already exists; remove it first.")

    docs = {s: json.loads((args.coco_dir / s / "_annotations.coco.json").read_text()) for s in SPLITS}

    used = Counter(a["category_id"] for d in docs.values() for a in d["annotations"])
    names = {}
    for split, doc in docs.items():
        for cat in doc["categories"]:
            if names.setdefault(cat["id"], cat["name"]) != cat["name"]:
                sys.exit(f"category id {cat['id']} has different names across splits")
    ignored = [n for i, n in names.items() if not used[i]]
    unknown = [names.get(i, i) for i in used if names.get(i) not in CANONICAL]
    if unknown:
        sys.exit(f"annotated categories with no canonical class: {unknown}")
    to_yolo = {i: CANONICAL.index(names[i]) for i in used}
    print(f"COCO categories: {names}; ignored (no annotations): {ignored}")

    problems: list[str] = []
    mismatch = False
    for split, doc in docs.items():
        src = args.coco_dir / split
        img_out = args.out_dir / split / "images"
        lbl_out = args.out_dir / split / "labels"
        img_out.mkdir(parents=True)
        lbl_out.mkdir(parents=True)

        by_image = defaultdict(list)
        for a in doc["annotations"]:
            by_image[a["image_id"]].append(a)
        ids = {im["id"] for im in doc["images"]}
        for orphan in set(by_image) - ids:
            problems.append(f"{split}: annotations for unknown image id {orphan}")

        listed = {im["file_name"] for im in doc["images"]}
        on_disk = {p.name for p in src.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")}
        if listed != on_disk:
            problems.append(f"{split}: {len(listed - on_disk)} listed images missing, "
                            f"{len(on_disk - listed)} files not listed")

        written = Counter()
        multi = 0
        for im in doc["images"]:
            w, h = im["width"], im["height"]
            lines = []
            for a in by_image[im["id"]]:
                seg = a["segmentation"]
                where = f"{split}/{im['file_name']} ann {a['id']}"
                if isinstance(seg, dict):
                    problems.append(f"{where}: run-length encoded mask")
                    continue
                if not seg or any(len(p) < 6 or len(p) % 2 for p in seg):
                    problems.append(f"{where}: empty, odd-length or under-3-point polygon")
                    continue
                if len(seg) > 1:
                    from ultralytics.data.converter import merge_multi_segment
                    multi += 1
                    flat = [float(v) for part in merge_multi_segment(seg) for v in part.reshape(-1)]
                else:
                    flat = seg[0]
                xy = [v / (w if k % 2 == 0 else h) for k, v in enumerate(flat)]
                if min(xy) < 0 or max(xy) > 1:
                    problems.append(f"{where}: coordinate outside the image ({min(xy):.6f}..{max(xy):.6f})")
                cls = to_yolo[a["category_id"]]
                lines.append(f"{cls} " + " ".join(f"{v:.8f}" for v in xy))
                written[cls] += 1
            stem = Path(im["file_name"]).stem
            (lbl_out / f"{stem}.txt").write_text("".join(line + "\n" for line in lines))
            os.link(src / im["file_name"], img_out / im["file_name"])

        coco = Counter(to_yolo[a["category_id"]] for a in doc["annotations"])
        for cls in sorted(set(coco) | set(written)):
            ok = coco[cls] == written[cls]
            mismatch |= not ok
            print(f"{split:5s} {CANONICAL[cls]:12s} coco={coco[cls]:7d} written={written[cls]:7d} "
                  f"{'OK' if ok else 'MISMATCH'}")
        print(f"{split:5s} images={len(doc['images'])} multi-part annotations={multi}")

    # One data.yaml for the whole converted set; class order is CANONICAL.
    (args.out_dir / "data.yaml").write_text(yaml.safe_dump(
        {"train": "train/images", "val": "valid/images", "test": "test/images",
         "nc": len(CANONICAL), "names": list(CANONICAL)}, sort_keys=False))

    print(f"\n{len(problems)} conversion problem(s)")
    for p in problems[:200]:
        print("  " + p)
    sys.exit(1 if problems or mismatch else 0)


if __name__ == "__main__":
    main()
