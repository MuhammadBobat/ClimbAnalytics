"""
Step 0.5.5 stage 2 (D-034, D-022): pixel counts of the volume SURFACE in the author's volume calibration photos.
No colour is read and no colour rule is applied.

Input: a Roboflow YOLOv8 segmentation export of the 23 volume photos (classes exactly `volume` and `hold`,
LABELLING_GUIDE.md). For each volume polygon:
  1. every polygon in the photo is rasterised with hold_detection._polygon_mask (the runtime rasteriser, as in
     evaluation/0.5.4b/colour_check.py);
  2. each pixel belongs to the SMALLEST-area polygon covering it (the D-022 draft overlap rule, addendum
     2026-10-28), so a mounted hold takes its pixels from the volume under it;
  3. the volume's own pixels are eroded once with the square (2*5+1) kernel that
     hold_detection.compute_mask_pixel_counts uses at DEFAULT_MASK_ERODE_PX = 5 -- the same erosion as
     colour_check.py. The 5 px margin is an UNVALIDATED placeholder (D-022 addendum 2026-10-21). Erosion is applied
     after the holds are removed, so it also pulls the mask back from each mounted hold's edge.
  4. pixel counts are reported: full polygon, after removing mounted holds, after erosion. An emptied mask is
     reported as 0 (no fallback is used here, since nothing is sampled).
Polygons are scaled to the photo size given by volume_pack_index.csv (3024 x 4032, the resolution colour will be
sampled at), not to whatever size the export images have; a size mismatch in the export is reported.

Usage:
    python3.14 evaluation/0.5.5/volume_mask_check.py <export_dir> [--index evaluation/0.5.5/volume_pack_index.csv]
        [--out evaluation/0.5.5]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "training"))
from check_seg_labels import check_label_file, load_class_names  # noqa: E402
from hold_detection import DEFAULT_MASK_ERODE_PX, _polygon_mask  # noqa: E402

CLASSES = {"volume", "hold"}
N_SMALLEST = 10  # listing length in the summary, not a cut-off
RF_SUFFIX = re.compile(r"_(jpg|jpeg|png|heic)\.rf\.[0-9a-f]+$", re.IGNORECASE)
# Export names as the author's Roboflow project gives them -> protocol names (PROTOCOL.md addendum B1: checked
# against the overlay sheet and the unchanged proposals before use). Any other name is refused.
EXPORT_NAME_MAP = {"volume": "volume", "hold": "hold", "Volumes": "volume", "Hold": "hold"}


def protocol_names(names: list[str]) -> list[str] | None:
    """Export class names -> protocol names, or None if any name is unknown or the result is not {volume, hold}."""
    out = [EXPORT_NAME_MAP.get(n) for n in names]
    return out if None not in out and sorted(out) == ["hold", "volume"] else None


def photo_id_of(stem: str) -> str:
    """Roboflow export stem -> stable photo id (`volumes__IMG_3663_jpg.rf.abc123` -> `volumes__IMG_3663`; an
    upload of the original HEIC, `IMG_3663_HEIC.rf.abc123`, -> `volumes__IMG_3663`)."""
    pid = RF_SUFFIX.sub("", stem)
    return pid if pid.startswith("volumes__") else f"volumes__{pid}"


def erode(mask: np.ndarray, erode_px: int = DEFAULT_MASK_ERODE_PX) -> np.ndarray:
    """Same kernel and single iteration as hold_detection.compute_mask_pixel_counts."""
    kernel = np.ones((max(1, erode_px * 2 + 1),) * 2, dtype=np.uint8)
    return cv2.erode(mask.astype(np.uint8), kernel, iterations=1).astype(bool)


def owner_map(shape: tuple[int, int], polys: list[list[tuple[float, float]]]) -> tuple[np.ndarray, list[np.ndarray]]:
    """Per pixel: index of the smallest-area polygon covering it (-1 if none). Ties go to the earlier label line."""
    masks = [_polygon_mask(shape, p) for p in polys]
    areas = [int(m.sum()) for m in masks]
    owner = np.full(shape[:2], -1, np.int32)
    best = np.full(shape[:2], np.iinfo(np.int64).max, np.int64)
    for i, (m, a) in enumerate(zip(masks, areas)):
        take = m & (a < best)
        owner[take] = i
        best[take] = a
    return owner, masks


def analyse_photo(shape: tuple[int, int], labelled: list[tuple[int, str, list[tuple[float, float]]]],
                  erode_px: int = DEFAULT_MASK_ERODE_PX) -> list[dict]:
    """labelled: (label_line, class_name, polygon in pixels). One row per volume polygon."""
    owner, masks = owner_map(shape, [p for _, _, p in labelled])
    rows = []
    for i, (line, cls, _) in enumerate(labelled):
        if cls != "volume":
            continue
        surface = owner == i
        overlapping_holds = [labelled[j][0] for j in range(len(labelled))
                             if j != i and labelled[j][1] == "hold" and (masks[j] & masks[i]).any()]
        eroded = erode(surface, erode_px)
        rows.append(dict(volume_line=line, full_mask_px=int(masks[i].sum()), surface_px=int(surface.sum()),
                         removed_px=int(masks[i].sum() - surface.sum()), eroded_px=int(eroded.sum()),
                         emptied=int(eroded.sum() == 0), n_overlapping_holds=len(overlapping_holds),
                         overlapping_hold_lines=" ".join(map(str, overlapping_holds))))
    return rows


def read_export(export: Path) -> list[tuple[Path, Path]]:
    pairs = []
    for split in ("train", "valid", "test"):
        idir = export / split / "images"
        if not idir.is_dir():
            continue
        for img in sorted(idir.iterdir()):
            pairs.append((img, export / split / "labels" / f"{img.stem}.txt"))
    return pairs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export_dir", type=Path)
    ap.add_argument("--index", type=Path, default=Path(__file__).parent / "volume_pack_index.csv")
    ap.add_argument("--out", type=Path, default=Path(__file__).parent)
    a = ap.parse_args(argv)

    export_names = load_class_names(a.export_dir / "data.yaml")
    names = protocol_names(export_names) or export_names
    if set(names) != CLASSES:
        print(f"class names are {names}; expected exactly {sorted(CLASSES)} (LABELLING_GUIDE.md)", file=sys.stderr)
        return 2
    index = {r["photo_id"]: r for r in csv.DictReader(open(a.index))}

    pairs = read_export(a.export_dir)
    problems, notes, seen = [], [], set()
    for img, lab in pairs:
        if not lab.exists():
            problems.append(f"{img.name}: no label file")
            continue
        probs, _ = check_label_file(lab, len(names))
        problems += [f"{lab.name} line {p.line_no}: {p.reason}" for p in probs]
        pid = photo_id_of(img.stem)
        if pid not in index:
            problems.append(f"{img.name}: photo id {pid} not in {a.index.name}")
        elif pid in seen:
            problems.append(f"{img.name}: photo id {pid} appears twice in the export")
        seen.add(pid)
    missing = sorted(set(index) - seen)
    if problems:
        print("label or file problems; nothing computed:", *problems, sep="\n  ", file=sys.stderr)
        return 2

    rows = []
    for img, lab in pairs:
        pid = photo_id_of(img.stem)
        W, H = int(index[pid]["width"]), int(index[pid]["height"])
        im = cv2.imread(str(img))
        if im is not None and (im.shape[1], im.shape[0]) != (W, H):
            notes.append(f"{img.name}: export image is {im.shape[1]}x{im.shape[0]}, pack photo {W}x{H}; "
                         f"polygons scaled to the pack size")
        labelled = []
        for line_no, line in enumerate(lab.read_text().splitlines(), 1):
            t = line.split()
            if not t:
                continue
            pts = np.array(t[1:], float).reshape(-1, 2) * [W, H]
            labelled.append((line_no, names[int(t[0])], [(x, y) for x, y in pts]))
        n_holds = sum(c == "hold" for _, c, _ in labelled)
        photo_rows = analyse_photo((H, W), labelled)
        if not photo_rows:
            notes.append(f"{pid}: no volume polygon ({n_holds} hold polygons)")
        for r in photo_rows:
            rows.append(dict(photo_id=pid, set=index[pid]["set"], **r))

    a.out.mkdir(parents=True, exist_ok=True)
    if rows:
        with open(a.out / "volume_masks.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    md = ["# Volume surface masks (generated by volume_mask_check.py)", "",
          f"Export: `{a.export_dir}`. Erosion {DEFAULT_MASK_ERODE_PX} px (unvalidated placeholder, same as "
          f"colour_check.py). Smallest polygon wins on overlap. No colour read, no rule, no cut-off.", "",
          f"Photos in export: {len(pairs)}; missing from export: {', '.join(missing) or 'none'}; volume polygons: "
          f"{len(rows)}; emptied by erosion: {sum(r['emptied'] for r in rows)}.", ""]
    if notes:
        md += ["Notes:", *[f"- {n}" for n in notes], ""]
    md += [f"## The {N_SMALLEST} volume masks with fewest pixels after erosion (a listing length, not a cut-off)", "",
           "| photo | set | label line | full | after removing holds | after erosion | mounted holds overlapping |",
           "|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: r["eroded_px"])[:N_SMALLEST]:
        md.append(f"| {r['photo_id']} | {r['set']} | {r['volume_line']} | {r['full_mask_px']} | {r['surface_px']} | "
                  f"{r['eroded_px']} | {r['n_overlapping_holds']} |")
    (a.out / "volume_masks.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
