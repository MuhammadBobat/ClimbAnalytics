"""
Build the three-arm hold-detector dataset (step 0.5.4a option (c), DECISIONS.md
D-031): split the author's photos, combine them with the converted external
train split, write one data yaml per arm, the manifest and the archive.

Own photos are split by *group*: photos that show the same stretch of wall
(own_photo_overlap.py, or MANUAL_PAIRS) always land in the same split. The
split is the first shuffle from SPLIT_SEED for which val and test each hold at
least MIN_PER_CLASS instances of every class and train holds every class.
MIN_PER_CLASS = 5 is the author's decision (2026-12-14, taken after seeing that
the first rule, "at least one", left one volume in test; before any training).
The other constants below are assistant choices with no literature source,
fixed before any training.

The external valid and test splits are not used. Labels are only re-numbered to
the canonical class order (read by name from each data.yaml), never edited.
The script stops if check_seg_labels.py finds anything in either input.

Arms: data_a.yaml (own train), data_b.yaml (external train + own train repeated),
data_c1.yaml (external train; arm C then fine-tunes on data_a.yaml). All share
own val and test.

Usage:
    python3 training/build_combined_dataset.py --own training/own/export \
        --external training/external/yolo --overlap training/own/overlap.csv \
        --out training/combined [--manifest training/manifest_0.5.4a.json] \
        [--archive training/dist/hold_054a.tar]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from check_seg_labels import load_class_names  # noqa: E402

SPLIT_SEED = 20261214
MIN_PER_CLASS = 5             # instances of each class in val and in test (author)
N_VAL, N_TEST = 4, 4          # minimum photos; a whole group may overshoot
OVERLAP_MIN_INLIERS = 100     # observed gap: 405+ for six pairs, 46 for the next
MANUAL_PAIRS = [("IMG_2500", "IMG_2502")]  # two faces of one pillar, seen by eye
OWN_SHARE_B = 0.20            # target share of arm B's epoch that is own photos

CANONICAL = ["hold", "descent_hold", "volume"]
NAME_MAP = {"hold": "hold", "Holds": "hold", "descent_hold": "descent_hold",
            "Descent Holds": "descent_hold", "volume": "volume", "Volumes": "volume"}

EXTERNAL_SOURCE = {
    "title": "Climbing Hold Detection Dataset",
    "author": "climbtag",
    "url": "https://universe.roboflow.com/climbtag/climbing-hold-detection-7uehq",
    "licence": "CC BY 4.0",
    "version": "29 (from the export's README and COCO info)",
    "export_date": "2026-03-24",
    "download_date": "2026-12-14",
    "zip_sha256": "d0fd2959eb8678a7003fb993cb3541a6fe17a993fe8a926cee9b90aff54dc613",
}
OWN_SOURCE = {
    "title": "ClimbAnalytics (author's own gym photos)",
    "author": "Muhammad Bobat",
    "licence": "private",
    "version": "4",
    "download_date": "2026-12-14",
    "zip_sha256": "abfd6f8e2c567551f338a55fcaff93933f8e1ecc8d9dbc4113b7f50770ed3766",
}


def photo_id(path: Path) -> str:
    return path.name.split("_HEIC")[0]


def check(export_dir: Path):
    result = subprocess.run([sys.executable, str(Path(__file__).parent / "check_seg_labels.py"), str(export_dir)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout[-6000:], result.stderr[-2000:])
        sys.exit(f"STOP: check_seg_labels.py failed on {export_dir}")


def place(img: Path, label: Path, names: list[str], dest: Path) -> Counter:
    """Hard-link the image and write its label with canonical class ids."""
    (dest / "images").mkdir(parents=True, exist_ok=True)
    (dest / "labels").mkdir(parents=True, exist_ok=True)
    try:
        os.link(img, dest / "images" / img.name)
    except OSError:
        shutil.copy2(img, dest / "images" / img.name)
    counts, lines = Counter(), []
    for line in label.read_text().splitlines():
        t = line.split()
        if not t:
            continue
        cls = NAME_MAP[names[int(t[0])]]
        counts[cls] += 1
        lines.append(" ".join([str(CANONICAL.index(cls)), *t[1:]]))
    (dest / "labels" / f"{img.stem}.txt").write_text("".join(x + "\n" for x in lines))
    return counts


def split_own(ids: list[str], counts_by_id: dict[str, Counter], overlap_csv: Path):
    parent = {i: i for i in ids}

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i

    with open(overlap_csv) as f:
        pairs = [(r["photo_a"], r["photo_b"]) for r in csv.DictReader(f)
                 if int(r["homography_inliers"]) >= OVERLAP_MIN_INLIERS]
    for a, b in pairs + MANUAL_PAIRS:
        parent[find(a)] = find(b)
    groups: dict[str, list] = {}
    for i in sorted(ids):
        groups.setdefault(find(i), []).append(i)
    ordered = sorted(groups.values())

    rng = random.Random(SPLIT_SEED)
    for attempt in range(1, 10001):
        order = ordered[:]
        rng.shuffle(order)
        split = {"test": [], "val": [], "train": []}
        for g in order:
            name = "test" if len(split["test"]) < N_TEST else "val" if len(split["val"]) < N_VAL else "train"
            split[name] += g
        totals = {k: sum((counts_by_id[i] for i in v), Counter()) for k, v in split.items()}
        if (all(totals[k][c] >= MIN_PER_CLASS for k in ("val", "test") for c in CANONICAL)
                and all(totals["train"][c] > 0 for c in CANONICAL)):
            return {k: sorted(v) for k, v in split.items()}, ordered, attempt
    sys.exit("STOP: no split meets the per-class minimum")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--own", type=Path, required=True)
    ap.add_argument("--external", type=Path, required=True)
    ap.add_argument("--overlap", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--archive", type=Path)
    args = ap.parse_args()

    check(args.own)
    check(args.external)
    if args.out.exists():
        sys.exit(f"{args.out} already exists; remove it first.")

    own_names = load_class_names(args.own / "data.yaml")
    own = {photo_id(p): p for p in sorted((args.own / "train" / "images").iterdir())}
    label_of = lambda p: p.parent.parent / "labels" / f"{p.stem}.txt"
    per_photo = {i: Counter(NAME_MAP[own_names[int(l.split()[0])]]
                            for l in label_of(p).read_text().splitlines() if l.strip())
                 for i, p in own.items()}
    split, groups, attempt = split_own(list(own), per_photo, args.overlap)

    counts = {}
    for name, ids in split.items():
        total = Counter()
        for i in ids:
            total += place(own[i], label_of(own[i]), own_names, args.out / "own" / name)
        counts[f"own_{name}"] = {"images": len(ids), **{c: total[c] for c in CANONICAL}}

    ext_names = load_class_names(args.external / "data.yaml")
    ext = sorted((args.external / "train" / "images").iterdir())
    total = Counter()
    for p in ext:
        total += place(p, label_of(p), ext_names, args.out / "external" / "train")
    counts["external_train"] = {"images": len(ext), **{c: total[c] for c in CANONICAL}}

    repeat = max(1, round(OWN_SHARE_B / (1 - OWN_SHARE_B) * len(ext) / len(split["train"])))
    lines = [f"./external/train/images/{p.name}" for p in ext]
    lines += [f"./own/train/images/{own[i].name}" for i in split["train"]] * repeat
    (args.out / "train_b.txt").write_text("\n".join(lines) + "\n")

    for fname, train in (("data_a.yaml", "own/train/images"), ("data_b.yaml", "train_b.txt"),
                         ("data_c1.yaml", "external/train/images"), ("data.yaml", "own/train/images")):
        (args.out / fname).write_text(yaml.safe_dump(
            {"train": train, "val": "own/val/images", "test": "own/test/images",
             "nc": len(CANONICAL), "names": CANONICAL}, sort_keys=False))
    check(args.out)

    manifest = {
        "step": "0.5.4a option (c)", "decision": "D-031",
        "sources": {"external": EXTERNAL_SOURCE, "own": OWN_SOURCE},
        "classes": CANONICAL,
        "counts": counts,
        "own_split": {"seed": SPLIT_SEED, "min_per_class_val_test": MIN_PER_CLASS, "min_val": N_VAL, "min_test": N_TEST,
                      "shuffle_accepted": attempt, "overlap_groups": [g for g in groups if len(g) > 1], **split},
        "arm_b": {"own_repeat": repeat, "own_entries": repeat * len(split["train"]), "external_entries": len(ext),
                  "own_share": round(repeat * len(split["train"]) / (repeat * len(split["train"]) + len(ext)), 4)},
        "external_valid_test_used": False,
    }
    if args.archive:
        args.archive.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(args.archive, "w") as tar:
            tar.add(args.out, arcname="combined",
                    filter=lambda m: None if m.name.endswith((".cache", ".DS_Store")) else m)
        with open(args.archive, "rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        Path(f"{args.archive}.sha256").write_text(f"{digest}  {args.archive.name}\n")
        manifest["archive"] = {"name": args.archive.name, "sha256": digest, "bytes": args.archive.stat().st_size}
    if args.manifest:
        args.manifest.write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
