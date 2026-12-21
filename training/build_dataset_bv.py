"""
Build the dataset for arm BV (DECISIONS.md D-040): arm B's data with `volume` learned from the EXTERNAL split only.

Starts from the existing step 0.5.4a dataset (training/combined, built by build_combined_dataset.py, same own split,
same external train split, same arm-B own repeat). Changes, and only these:
  * own TRAIN photos: the `volume` label lines are removed and the pixels of each volume polygon that are not inside
    any `hold` or `descent_hold` polygon are painted flat grey (114, 114, 114), so no volume is visible and none is
    left as unlabelled background (D-040; assistant's choice, no literature source). All hold / descent_hold label
    lines are copied unchanged. The masked image is a new JPEG (quality 98) with the original file name in a new folder; the original files are never modified.
  * own VAL and TEST photos and labels: unchanged (hard links); `volume` labels there are for scoring only.
  * external train split: unchanged (hard links).
DELTA ONLY (the full copy of the 4,587 external images is slow on this disk and not needed): this script writes only
what differs from the step 0.5.4a archive (hold_054a.tar, already on the CSF): own/train (masked PNGs and labels),
train_bv.txt (arm B's list, unchanged: the masked JPEGs have the same names) and data_bv.yaml, as hold_bv_delta.tar. The CSF
job extracts hold_054a.tar, deletes combined/own/train, then extracts the delta over it (csf_arm.sh, HOLD_DELTA).
Stops if check_seg_labels' per-file check finds anything in the new label files.

usage: python3 training/build_dataset_bv.py --src training/combined --out training/combined_bv_delta \
        --manifest training/manifest_bv.json --archive training/dist/hold_bv_delta.tar
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).parent))
from check_seg_labels import check_label_file  # noqa: E402

CANONICAL = ["hold", "descent_hold", "volume"]
FILL = (114, 114, 114)


def link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def mask_volumes(img: np.ndarray, label_lines: list[str]) -> tuple[np.ndarray, list[str], int, int]:
    """Return (masked image, kept label lines, n volume polygons, painted pixel count)."""
    H, W = img.shape[:2]
    vol = np.zeros((H, W), np.uint8)
    other = np.zeros((H, W), np.uint8)
    kept, n_vol = [], 0
    for line in label_lines:
        t = line.split()
        if not t:
            continue
        cls = CANONICAL[int(t[0])]
        pts = (np.array(t[1:], float).reshape(-1, 2) * [W, H]).round().astype(np.int32)
        if cls == "volume":
            n_vol += 1
            cv2.fillPoly(vol, [pts], 1)
        else:
            cv2.fillPoly(other, [pts], 1)
            kept.append(line)
    paint = (vol == 1) & (other == 0)
    out = img.copy()
    out[paint] = FILL
    return out, kept, n_vol, int(paint.sum())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--archive", type=Path)
    a = ap.parse_args()
    if a.out.exists():
        sys.exit(f"{a.out} already exists; remove it first.")
    src_names = yaml.safe_load((a.src / "data_b.yaml").read_text())["names"]
    assert src_names == CANONICAL, src_names
    base = a.out / "combined"

    masked, before, after = [], Counter(), Counter()
    (base / "own/train/images").mkdir(parents=True)
    (base / "own/train/labels").mkdir(parents=True)
    problems = []
    for img_path in sorted((a.src / "own/train/images").iterdir()):
        lines = (a.src / "own/train/labels" / f"{img_path.stem}.txt").read_text().splitlines()
        for l in lines:
            if l.strip():
                before[CANONICAL[int(l.split()[0])]] += 1
        img = cv2.imread(str(img_path))
        out, kept, n_vol, painted = mask_volumes(img, lines)
        cv2.imwrite(str(base / "own/train/images" / img_path.name), out, [cv2.IMWRITE_JPEG_QUALITY, 98])  # JPEG like the originals (PNG decode of 12 MP photos x96 repeats would slow the run)
        lab = base / "own/train/labels" / f"{img_path.stem}.txt"
        lab.write_text("".join(l + "\n" for l in kept))
        probs, _ = check_label_file(lab, len(CANONICAL))
        problems += [f"{lab.name}: {p.reason}" for p in probs]
        for l in kept:
            after[CANONICAL[int(l.split()[0])]] += 1
        masked.append(dict(photo=img_path.stem, size=[img.shape[1], img.shape[0]], volume_polygons=n_vol,
                           painted_px=painted, share_painted=round(painted / (img.shape[0] * img.shape[1]), 4)))
    if problems:
        sys.exit("STOP: label problems: " + "; ".join(problems))
    assert before["hold"] == after["hold"] and before["descent_hold"] == after["descent_hold"]
    assert after["volume"] == 0

    # arm B's list, own entries pointing to the masked copies (same repeat, same order)
    lines = []
    for l in (a.src / "train_b.txt").read_text().splitlines():
        if l.strip():
            lines.append(l)  # same file names as arm B: the masked JPEGs replace the originals in own/train
    (base / "train_bv.txt").write_text("\n".join(lines) + "\n")
    n_own = sum("/own/train/" in l for l in lines)
    (base / "data_bv.yaml").write_text(yaml.safe_dump(
        {"train": "train_bv.txt", "val": "own/val/images", "test": "own/test/images",
         "nc": len(CANONICAL), "names": CANONICAL}, sort_keys=False))

    manifest = dict(step="arm BV", decision="D-040", source_dataset=str(a.src), fill=FILL,
                    own_train_labels_before=dict(before), own_train_labels_after=dict(after),
                    own_train_volume_labels_removed=before["volume"], own_train_photos=masked,
                    train_list=dict(entries=len(lines), own_entries=n_own, external_entries=len(lines) - n_own,
                                    own_share=round(n_own / len(lines), 4)),
                    source_train_b_sha256=hashlib.sha256((a.src / "train_b.txt").read_bytes()).hexdigest(),
                    unchanged_parts="external/train, own/val, own/test, class order: from hold_054a.tar (sha256 in manifest_0.5.4a.json)")
    if a.archive:
        a.archive.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(a.archive, "w") as tar:
            tar.add(base, arcname="combined")
        with open(a.archive, "rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        Path(f"{a.archive}.sha256").write_text(f"{digest}  {a.archive.name}\n")
        manifest["archive"] = dict(name=a.archive.name, sha256=digest, bytes=a.archive.stat().st_size)
    if a.manifest:
        a.manifest.write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "own_train_photos"}, indent=1))
    for p in masked:
        print(p)


if __name__ == "__main__":
    main()
