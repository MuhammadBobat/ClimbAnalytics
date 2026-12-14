"""
Audit of the converted external hold dataset and the author's own export
(step 0.5.4a, DECISIONS.md D-031): counts, polygon size and validity, augmented
copies, and near-duplicate images by perceptual hash (within the external set
across splits, and between external images and own photos). Read-only.

The perceptual hash is the usual 64-bit DCT "pHash" (32x32 greyscale, top-left
8x8 DCT terms thresholded at their median). HAMMING_NEAR and the size bands are
assistant choices with no literature source; the full nearest-distance counts
are reported so the conclusion does not rest on the cut-off.

Box-format lines are counted and skipped, never repaired.

Usage:
    python3 training/audit_hold_data.py --external training/external/yolo \
        --own training/own/export --out training/external/audit
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml
from scipy.fft import dctn

HAMMING_NEAR = 10  # of 64 bits; assistant choice, see module docstring


def phash_pair(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """64-bit pHash of the image and of its horizontal mirror."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    small = cv2.resize(img, (32, 32), interpolation=cv2.INTER_AREA).astype(float)
    bits = []
    for a in (small, small[:, ::-1]):
        d = dctn(a, norm="ortho")[:8, :8].ravel()
        bits.append(d > np.median(d))
    return bits[0], bits[1]


def self_intersects(p: np.ndarray) -> bool:
    """True if any two non-adjacent edges of the closed polygon properly cross."""
    a, b = p, np.roll(p, -1, axis=0)
    d = b - a

    def cross(u, v):
        return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]

    s1 = np.sign(cross(d[:, None], a[None, :] - a[:, None]))
    s2 = np.sign(cross(d[:, None], b[None, :] - a[:, None]))
    straddle = s1 * s2 < 0
    return bool((straddle & straddle.T).any())


def read_split(split_dir: Path, names: list[str]):
    """Per image: (path, width, height, [(class_name, polygon_px)], n_box_lines)."""
    for img in sorted((split_dir / "images").iterdir()):
        h, w = cv2.imread(str(img), cv2.IMREAD_GRAYSCALE).shape
        polys, boxes = [], 0
        for line in (split_dir / "labels" / f"{img.stem}.txt").read_text().splitlines():
            t = line.split()
            if not t:
                continue
            if len(t) == 5:
                boxes += 1
                continue
            polys.append((names[int(t[0])], np.array(t[1:], float).reshape(-1, 2) * (w, h)))
        yield img, w, h, polys, boxes


def pct(values, qs=(0, 1, 10, 50, 90, 99, 100)):
    return {f"p{q}": round(float(np.percentile(values, q)), 1) for q in qs} if len(values) else {}


def stats(images):
    out = {"images": len(images), "instances": Counter(), "box_lines": 0}
    per_image, side, frac = [], defaultdict(list), []
    bad = Counter()
    for _, w, h, polys, boxes in images:
        out["box_lines"] += boxes
        per_image.append(len(polys))
        for name, p in polys:
            out["instances"][name] += 1
            x, y = p[:, 0], p[:, 1]
            area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
            side[name].append(area ** 0.5)
            frac.append(area / (w * h))
            bad["zero_area"] += area < 1
            bad["area_under_16x16_px"] += area < 256
            bad["area_under_32x32_px"] += area < 1024
            bad["area_over_25pct_of_image"] += area > 0.25 * w * h
            bad["area_over_50pct_of_image"] += area > 0.50 * w * h
            bad["self_intersecting"] += self_intersects(p)
    out["instances"] = dict(out["instances"])
    out["instances_per_image"] = pct(per_image)
    out["images_with_no_instances"] = int(sum(n == 0 for n in per_image))
    out["sqrt_area_px_by_class"] = {k: pct(v) for k, v in side.items()}
    out["polygon_flags"] = {k: int(v) for k, v in bad.items()}
    out["image_sizes"] = dict(Counter(f"{w}x{h}" for _, w, h, _, _ in images))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--external", type=Path, required=True)
    ap.add_argument("--own", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    result = {}
    ext_names = yaml.safe_load((args.external / "data.yaml").read_text())["names"]
    paths, split_of, source_of, hashes, flips = [], [], [], [], []
    for split in ("train", "valid", "test"):
        images = list(read_split(args.external / split, ext_names))
        result[f"external_{split}"] = stats(images)
        for img, *_ in images:
            paths.append(img)
            split_of.append(split)
            source_of.append(img.name.rsplit(".rf.", 1)[0])  # Roboflow source name
            h, f = phash_pair(img)
            hashes.append(h)
            flips.append(f)

    own_names = yaml.safe_load((args.own / "data.yaml").read_text())["names"]
    own = list(read_split(args.own / "train", own_names))
    result["own"] = stats(own)

    by_source = defaultdict(list)
    for i, s in enumerate(source_of):
        by_source[s].append(i)
    result["source_names"] = len(by_source)
    result["versions_per_source_name"] = dict(sorted(Counter(len(v) for v in by_source.values()).items()))
    result["source_names_in_more_than_one_split"] = sorted(
        s for s, v in by_source.items() if len({split_of[i] for i in v}) > 1)

    H = np.array(hashes, np.int16)
    F = np.array(flips, np.int16)
    dist = lambda A, B: A.sum(1)[:, None] + B.sum(1)[None, :] - 2 * (A.astype(np.int32) @ B.T.astype(np.int32))
    D = np.minimum(dist(H, H), dist(F, H))

    # Within the external set: images from different splits that look alike.
    cross = {}
    for a, b in (("train", "valid"), ("train", "test"), ("valid", "test")):
        ia = [i for i, s in enumerate(split_of) if s == a]
        ib = [i for i, s in enumerate(split_of) if s == b]
        sub = D[np.ix_(ib, ia)]
        nearest = sub.min(1)
        cross[f"{b}_images_with_a_near_copy_in_{a}"] = {
            str(t): int((nearest <= t).sum()) for t in (0, 2, 4, 6, 8, 10)} | {"of": len(ib)}
        order = np.argsort(nearest)[:12]
        cross[f"closest_{b}_{a}"] = [
            (str(paths[ib[k]]), str(paths[ia[int(sub[k].argmin())]]), int(nearest[k])) for k in order]
    result["external_cross_split"] = cross

    # Within train: how often a look-alike exists under a *different* source name.
    ia = np.array([i for i, s in enumerate(split_of) if s == "train"])
    src = np.array([source_of[i] for i in ia])
    sub = D[np.ix_(ia, ia)].copy()
    sub[src[:, None] == src[None, :]] = 99
    result["train_images_with_near_copy_under_other_source_name"] = {
        str(t): int((sub.min(1) <= t).sum()) for t in (0, 4, 8, HAMMING_NEAR)}

    # External against own photos (both hash orientations).
    own_rows, closest = [], []
    for img, *_ in own:
        h, f = phash_pair(img)
        d = np.minimum(np.count_nonzero(H != h, axis=1), np.count_nonzero(H != f, axis=1))
        i = int(d.argmin())
        own_rows.append(int(d[i]))
        closest.append((str(img), str(paths[i]), int(d[i])))
    result["own_vs_external_min_distance_per_photo"] = sorted(own_rows)
    result["own_vs_external_closest"] = sorted(closest, key=lambda r: r[2])[:12]
    result["own_vs_external_pairs_within_threshold"] = [c for c in closest if c[2] <= HAMMING_NEAR]

    (args.out / "audit.json").write_text(json.dumps(result, indent=1))

    # Contact sheet of the closest own/external pairs, for a visual check.
    def tile(p):
        im = cv2.imread(p)
        s = 320 / max(im.shape[:2])
        im = cv2.resize(im, None, fx=s, fy=s)
        t = np.zeros((320, 320, 3), np.uint8)
        t[:im.shape[0], :im.shape[1]] = im
        return t

    rows = [np.hstack([tile(a), tile(b), np.full((320, 90, 3), 0, np.uint8)])
            for a, b, _ in result["own_vs_external_closest"][:6]]
    for row, (_, _, d) in zip(rows, result["own_vs_external_closest"]):
        cv2.putText(row, f"d={d}", (650, 160), 0, 0.7, (255, 255, 255), 1)
    cv2.imwrite(str(args.out / "own_vs_external_closest.jpg"), np.vstack(rows))
    print(json.dumps({k: v for k, v in result.items()}, indent=1)[:12000])


if __name__ == "__main__":
    main()
