"""
Colour summary inside every ground-truth polygon of the author's own export (v4,
21 photos). No detector, no cut-off, no pass or fail (DECISIONS.md D-034).

Per polygon: median H, S, V (OpenCV scale, H 0-179, as hold_detection.match_colour
computes it) over the mask eroded with hold_detection.compute_mask_pixel_counts at
DEFAULT_MASK_ERODE_PX, an unvalidated placeholder, applied at the photos' own
resolution. As in hold_detection, an emptied mask falls back to the un-eroded one.
The median of H is a plain median: hue is circular, so it misleads for reds.

"Overlap" is descriptive only: a hold or descent_hold median lying inside the
minimum-to-maximum range of the volume medians (per channel, and on all three).

Run with: python3.14 evaluation/0.5.4b/colour_check.py         (export v4)
          python3.14 evaluation/0.5.4b/colour_check.py v5      (export v5, outputs "_v5")
v5 is v4 with one label corrected (IMG_2561 line 9, volume to hold; D-034 addendum).
The method and settings are the same for both.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "training"))
from check_seg_labels import load_class_names  # noqa: E402
from hold_detection import DEFAULT_MASK_ERODE_PX, _polygon_mask, compute_mask_pixel_counts  # noqa: E402

OUT = Path(__file__).resolve().parent
NAME_MAP = {"Holds": "hold", "Descent Holds": "descent_hold", "Volumes": "volume"}
CLASSES = ["hold", "descent_hold", "volume"]
CHANNELS = [("h", "hue", 180), ("s", "saturation", 256), ("v", "value", 256)]
EXPECTED_VOLUMES = {"v4": 36, "v5": 35}


def main(version: str = "v4") -> None:
    EXPORT = REPO / "training" / "own" / f"export_{version}"
    sfx = "" if version == "v4" else f"_{version}"
    names = load_class_names(EXPORT / "data.yaml")
    rows = []
    images = sorted((EXPORT / "train" / "images").iterdir())
    for img_path in images:
        img = cv2.imread(str(img_path))
        H, W = img.shape[:2]
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        label = EXPORT / "train" / "labels" / f"{img_path.stem}.txt"
        polys = []
        for line_no, line in enumerate(label.read_text().splitlines(), 1):
            t = line.split()
            if not t:
                continue
            pts = np.array(t[1:], float).reshape(-1, 2) * [W, H]
            polys.append((line_no, NAME_MAP[names[int(t[0])]], [(x, y) for x, y in pts]))
        # number of polygons covering each pixel, to report contamination by other objects
        cover = np.zeros((H, W), np.uint16)
        for _, _, p in polys:
            cover += _polygon_mask(img.shape, p)
        for line_no, cls, p in polys:
            full, eroded, fallback, _, sample = compute_mask_pixel_counts(img.shape, p)
            if full == 0:
                sys.exit(f"empty mask: {img_path.name} line {line_no}")
            med = np.median(hsv[sample], axis=0)
            rows.append({
                "class": cls, "photo": img_path.name.split("_HEIC")[0], "label_line": line_no,
                "median_h": float(med[0]), "median_s": float(med[1]), "median_v": float(med[2]),
                "mask_pixels": full, "eroded_pixels": eroded, "used_uneroded_fallback": fallback,
                "share_of_sample_in_other_polygons": round(float((cover[sample] > 1).mean()), 3),
            })

    vol = [r for r in rows if r["class"] == "volume"]
    if len(vol) != EXPECTED_VOLUMES[version]:
        sys.exit(f"{len(vol)} volume polygons, expected {EXPECTED_VOLUMES[version]}")
    rng = {c: (min(r[f"median_{c}"] for r in vol), max(r[f"median_{c}"] for r in vol)) for c, _, _ in CHANNELS}
    for r in rows:
        for c, _, _ in CHANNELS:
            r[f"in_volume_range_{c}"] = rng[c][0] <= r[f"median_{c}"] <= rng[c][1]
        r["in_volume_range_all"] = all(r[f"in_volume_range_{c}"] for c, _, _ in CHANNELS)

    with open(OUT / f"colour_per_polygon{sfx}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    for c, label, top in CHANNELS:
        fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
        for ax, cls in zip(axes, CLASSES):
            v = [r[f"median_{c}"] for r in rows if r["class"] == cls]
            ax.hist(v, bins=np.linspace(0, top, 46), color="#4477aa")
            ax.axvspan(*rng[c], color="0.5", alpha=0.15)
            ax.set_title(f"{cls} (n = {len(v)})", loc="left")
            ax.set_ylabel("polygons")
        axes[-1].set_xlabel(f"median {label} per polygon (OpenCV scale)")
        fig.suptitle(f"Median {label} by class, own export {version} (grey band: range of the volume medians)")
        fig.tight_layout()
        fig.savefig(OUT / f"colour_{label}{sfx}.png", dpi=130)
        plt.close(fig)

    out = [f"# Step 2: colour inside own ground-truth polygons (generated by colour_check.py{' ' + version if sfx else ''})", "",
           f"21 photos, {len(rows)} polygons. Erosion margin {DEFAULT_MASK_ERODE_PX} px (unvalidated placeholder).",
           "These are **not calibration photos** (no close-ups yet). No cut-off is chosen; nothing passes or fails.", ""]
    assert len(images) == 21
    out += ["## Per class", "",
            "| class | n | H min / median / max | S min / median / max | V min / median / max | eroded pixels min / median / max | fell back to un-eroded |",
            "|---|---|---|---|---|---|---|"]
    for cls in CLASSES:
        rs = [r for r in rows if r["class"] == cls]
        cells = []
        for key in ("median_h", "median_s", "median_v", "eroded_pixels"):
            v = [r[key] for r in rs]
            cells.append(f"{min(v):g} / {np.median(v):g} / {max(v):g}")
        out.append(f"| {cls} | {len(rs)} | {' | '.join(cells)} | {sum(r['used_uneroded_fallback'] for r in rs)} |")
    out += ["", "## The 15 polygons with fewest eroded pixels (a listing length, not a cut-off; all are in the CSV)", "",
            "| class | photo | label line | mask pixels | eroded pixels |", "|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: r["eroded_pixels"])[:15]:
        out.append(f"| {r['class']} | {r['photo']} | {r['label_line']} | {r['mask_pixels']} | {r['eroded_pixels']} |")

    others = [r for r in rows if r["class"] != "volume"]
    out += ["", "## Overlap with the volumes", "",
            f"Range of the {len(vol)} volume medians: " + ", ".join(f"{n} {rng[c][0]:g} to {rng[c][1]:g}" for c, n, _ in CHANNELS) + ".",
            "", "| class | n | inside H range | inside S range | inside V range | inside all three |", "|---|---|---|---|---|---|"]
    for cls in ("hold", "descent_hold"):
        rs = [r for r in others if r["class"] == cls]
        out.append(f"| {cls} | {len(rs)} | " + " | ".join(
            str(sum(r[f"in_volume_range_{k}"] for r in rs)) for k in ("h", "s", "v", "all")) + " |")
    out += ["", f"Polygons inside all three ranges, by photo (label line numbers in the {version} label file; `d` = descent_hold):", "",
            "| photo | volume label lines | overlapping count | overlapping label lines |", "|---|---|---|---|"]
    for photo in sorted({r["photo"] for r in rows}):
        hit = [r for r in others if r["photo"] == photo and r["in_volume_range_all"]]
        vl = [str(r["label_line"]) for r in vol if r["photo"] == photo]
        out.append(f"| {photo} | {', '.join(vl) or '-'} | {len(hit)} | " +
                   (", ".join(str(r["label_line"]) + ("d" if r["class"] == "descent_hold" else "") for r in hit) or "-") + " |")
    out += ["", f"## The {len(vol)} volume polygons", "",
            "| photo | label line | H | S | V | eroded pixels | share of sampled pixels also inside another polygon |",
            "|---|---|---|---|---|---|---|"]
    for r in vol:
        out.append(f"| {r['photo']} | {r['label_line']} | {r['median_h']:g} | {r['median_s']:g} | {r['median_v']:g} | "
                   f"{r['eroded_pixels']} | {r['share_of_sample_in_other_polygons']} |")
    if version == "v4":
        # Sensitivity, added after the first run: IMG_2561 label line 9 is labelled `volume`
        # but the assistant saw a pink hold mounted on a volume in the crop. The label is not
        # edited and every table above keeps it; this only shows how much the ranges rest on it.
        vol2 = [r for r in vol if (r["photo"], r["label_line"]) != ("IMG_2561", 9)]
        assert len(vol2) == len(vol) - 1
        rng2 = {c: (min(r[f"median_{c}"] for r in vol2), max(r[f"median_{c}"] for r in vol2)) for c, _, _ in CHANNELS}
        out += ["", "## Sensitivity: the same counts without IMG_2561 label line 9", "",
                "Line 9 is labelled `volume`; by the assistant's eye the crop is a pink hold mounted on a volume. "
                "The label is unchanged, the author has not confirmed this, and the tables above include it.", "",
                "Range of the other 35 medians: " + ", ".join(f"{n} {rng2[c][0]:g} to {rng2[c][1]:g}" for c, n, _ in CHANNELS) + ".",
                "", "| class | n | inside H range | inside S range | inside V range | inside all three |", "|---|---|---|---|---|---|"]
        for cls in ("hold", "descent_hold"):
            rs = [r for r in others if r["class"] == cls]
            inside = [[rng2[c][0] <= r[f"median_{c}"] <= rng2[c][1] for c, _, _ in CHANNELS] for r in rs]
            out.append(f"| {cls} | {len(rs)} | " + " | ".join(
                str(n) for n in [*(sum(x[i] for x in inside) for i in range(3)), sum(all(x) for x in inside)]) + " |")
    (OUT / f"colour_check{sfx}.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
