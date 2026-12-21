"""
Step 0.5.5 (colour calibration, D-017a / D-017c / D-034): inventory of the author's calibration photos, grouping of
photos that show the same hold or volume, and the seeded split into a RULE-SETTING and a RULE-CHECKING set.
See evaluation/0.5.5/PROTOCOL.md, which was committed before this script was first run.

Reads greyscale only. No colour statistic is computed here (PROTOCOL.md: none before the split is committed).

Grouping (within one folder): two photos are joined if EITHER
  - their 64-bit DCT pHash (training/audit_hold_data.py's method, also against the horizontal mirror) differs in
    <= HAMMING_NEAR bits, OR
  - SIFT + RANSAC homography (training/own_photo_overlap.py's method and parameters: 1200 px long side,
    nfeatures 6000, Lowe ratio 0.75, RANSAC 5.0 px, cv2.setRNGSeed(0)) gives >= MIN_INLIERS inliers.
Groups are the connected components. Both cut-offs are the values D-031 used on whole-wall photos (assistant
choices there, no literature source); they were not re-tuned for close-ups. Every pair's numbers are written out.

Split: per folder, groups are shuffled with SEED; a group goes to rule-setting while that set holds fewer than
round(SETTING_SHARE * n_photos) photos, otherwise to rule-checking. A whole group always goes to one set.
SETTING_SHARE and MIN_GROUPS_PER_SET are assistant choices, no literature source (PROTOCOL.md).

Usage (from the repo root):
    python3 evaluation/0.5.5/split_photos.py --originals training/calibration_photos/originals \
        --small training/calibration_photos/small1200 --props evaluation/0.5.5/photo_props.txt \
        --out evaluation/0.5.5
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import random
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.fft import dctn

SEED = 20261221            # new seed for this step, written here before the first run
SETTING_SHARE = 0.6        # share of photos (by whole groups) in the rule-setting set; assistant choice
MIN_GROUPS_PER_SET = 5     # warn-and-stop if any folder has fewer groups than this in either set; assistant choice
HAMMING_NEAR = 10          # of 64 bits, as training/audit_hold_data.py (D-031)
MIN_INLIERS = 100          # as training/build_combined_dataset.py OVERLAP_MIN_INLIERS (D-031)
# Pairs the AUTHOR judged to be the same hold (2026-12-21, split_review.md); joined in addition to the automatic rule.
AUTHOR_JOINS = [("green__IMG_3532", "green__IMG_3534"), ("green__IMG_3545", "green__IMG_3546"),
                ("pink__IMG_3660", "pink__IMG_3661")]


def phash_pair(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Same computation as training/audit_hold_data.phash_pair (copied: that module needs yaml and a dataset)."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    small = cv2.resize(img, (32, 32), interpolation=cv2.INTER_AREA).astype(float)
    bits = []
    for a in (small, small[:, ::-1]):
        d = dctn(a, norm="ortho")[:8, :8].ravel()
        bits.append(d > np.median(d))
    return bits[0], bits[1]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class DSU:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--originals", type=Path, required=True)
    ap.add_argument("--small", type=Path, required=True)
    ap.add_argument("--props", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    props = {}
    for line in a.props.read_text().splitlines():
        path, orient, wh, prof, date, model = line.split("|")
        rel = Path(path)
        props[(rel.parent.name, rel.name)] = dict(exif_orientation=orient, stored_wh=wh, profile=prof,
                                                  datetime_original=date, camera=model)

    photos = sorted((p.parent.name, p.name) for p in a.originals.glob("*/*") if p.is_file())
    inv = []
    for folder, name in photos:
        orig = a.originals / folder / name
        small = a.small / f"{folder}__{Path(name).stem}.png"
        g = cv2.imread(str(small), cv2.IMREAD_GRAYSCALE)
        inv.append(dict(folder=folder, file=name, photo_id=f"{folder}__{Path(name).stem}", sha256=sha256(orig),
                        bytes=orig.stat().st_size, **props[(folder, name)],
                        upright_small_wh=f"{g.shape[1]}x{g.shape[0]}"))

    cv2.setRNGSeed(0)
    sift = cv2.SIFT_create(nfeatures=6000)
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    pair_rows, split_rows, summary = [], [], []
    stop = []
    for folder in sorted({r["folder"] for r in inv}):
        ids = [r["photo_id"] for r in inv if r["folder"] == folder]
        hashes, feats = {}, {}
        for pid in ids:
            p = a.small / f"{pid}.png"
            hashes[pid] = phash_pair(p)
            g = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            g = cv2.resize(g, None, fx=1200 / max(g.shape), fy=1200 / max(g.shape), interpolation=cv2.INTER_AREA)
            feats[pid] = sift.detectAndCompute(g, None)
        dsu = DSU(ids)
        for x, y in itertools.combinations(ids, 2):
            (hx, fx), (hy, _) = hashes[x], hashes[y]
            ham = int(min((hx != hy).sum(), (fx != hy).sum()))
            (ka, da), (kb, db) = feats[x], feats[y]
            inl, good = 0, []
            if da is not None and db is not None and len(da) >= 2 and len(db) >= 2:
                good = [m[0] for m in matcher.knnMatch(da, db, k=2)
                        if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
                if len(good) >= 4:
                    src = np.float32([ka[m.queryIdx].pt for m in good])
                    dst = np.float32([kb[m.trainIdx].pt for m in good])
                    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
                    inl = int(mask.sum()) if mask is not None else 0
            joined = ham <= HAMMING_NEAR or inl >= MIN_INLIERS
            if joined:
                dsu.union(x, y)
            pair_rows.append(dict(folder=folder, photo_a=x, photo_b=y, phash_hamming=ham,
                                  ratio_test_matches=len(good), homography_inliers=inl, joined=int(joined), author_join=0))
        for x, y in AUTHOR_JOINS:
            if x in dsu.p and y in dsu.p:
                dsu.union(x, y)
                for r in pair_rows:
                    if {r["photo_a"], r["photo_b"]} == {x, y}:
                        r["joined"] = 1
                        r["author_join"] = 1
        groups: dict[str, list[str]] = {}
        for pid in ids:
            groups.setdefault(dsu.find(pid), []).append(pid)
        glist = sorted((sorted(v) for v in groups.values()), key=lambda v: v[0])
        random.Random(f"{SEED}:{folder}").shuffle(glist)
        target = round(SETTING_SHARE * len(ids))
        n_set = 0
        sets = {"rule_setting": [], "rule_checking": []}
        for gi, members in enumerate(glist):
            label = "rule_setting" if n_set < target else "rule_checking"
            if label == "rule_setting":
                n_set += len(members)
            sets[label].append(members)
            gid = f"{folder}_g{min(members)}"
            for m in members:
                split_rows.append(dict(folder=folder, photo_id=m, group_id=gid, group_size=len(members), set=label))
        s = dict(folder=folder, photos=len(ids), groups=len(glist),
                 setting_photos=sum(map(len, sets["rule_setting"])), setting_groups=len(sets["rule_setting"]),
                 checking_photos=sum(map(len, sets["rule_checking"])), checking_groups=len(sets["rule_checking"]),
                 multi_photo_groups=sum(1 for g in glist if len(g) > 1))
        summary.append(s)
        if s["setting_groups"] < MIN_GROUPS_PER_SET or s["checking_groups"] < MIN_GROUPS_PER_SET:
            stop.append(folder)

    a.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("inventory.csv", inv), ("pairs.csv", pair_rows), ("split.csv", split_rows),
                       ("split_summary.csv", summary)):
        with open(a.out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"{len(inv)} photos; seed {SEED}; share {SETTING_SHARE}; min groups per set {MIN_GROUPS_PER_SET}")
    for s in summary:
        print(s)
    if stop:
        print("WARNING: fewer than", MIN_GROUPS_PER_SET, "groups in a set for:", ", ".join(stop))
        sys.exit(2)


if __name__ == "__main__":
    main()
