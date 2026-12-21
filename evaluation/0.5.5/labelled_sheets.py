"""
Step 0.5.5: re-draw the per-colour central-mask contact sheets with a large tile number (1 to N per sheet, in
central_review.csv order) and the photo's original filename in smaller type, so the author can say which photos to
exclude by colour and number. The key is sheet_numbers.csv (committed). Black gets its own sheet (kept separate, addenda A3/B4).

Drawing only: the tiles are the overlays central_masks.py already wrote to sheets/overlays/ (selection unchanged);
order, status and flags are read from central_review.csv (unchanged). No detector, statistic, selection or flag is
recomputed. Output: sheets/central_<colour>.jpg (gitignored).

usage: python3.14 evaluation/0.5.5/labelled_sheets.py
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SHEETS = HERE / "sheets"
TILE_W, COLS = 420, 4
FONT = cv2.FONT_HERSHEY_SIMPLEX


def tile(path: Path, number: int, filename: str, status_line: str) -> np.ndarray:
    img = cv2.imread(str(path))
    img = cv2.resize(img, (TILE_W, round(img.shape[0] * TILE_W / img.shape[1])), interpolation=cv2.INTER_AREA)
    banner = np.zeros((96, TILE_W, 3), np.uint8)
    cv2.putText(banner, str(number), (8, 62), FONT, 2.2, (255, 255, 255), 5, cv2.LINE_AA)
    cv2.putText(banner, status_line, (110, 34), FONT, 0.6, (0, 255, 255), 1, cv2.LINE_AA)
    name = filename if len(filename) <= 32 else filename[:29] + "..."
    cv2.putText(banner, name, (110, 70), FONT, 0.55, (200, 200, 200), 1, cv2.LINE_AA)
    return np.vstack([banner, img])


def main() -> None:
    files = {r["photo_id"]: r["file"] for r in csv.DictReader(open(HERE / "inventory.csv"))}
    review = list(csv.DictReader(open(HERE / "central_review.csv")))
    key = []
    for colour in dict.fromkeys(r["folder"] for r in review):
        tiles = []
        for n, r in enumerate((r for r in review if r["folder"] == colour), start=1):
            status = r["status"] + (" - flagged mixed" if r["status"] == "usable" and r["flag_mixed"] == "1" else "")
            tiles.append(tile(SHEETS / "overlays" / f"{r['photo_id']}.jpg", n, files[r["photo_id"]], status))
            key.append(dict(sheet=f"central_{colour}.jpg", number=n, photo_id=r["photo_id"],
                            file=files[r["photo_id"]], status=r["status"], flag_mixed=r["flag_mixed"]))
        th = max(t.shape[0] for t in tiles)
        rows = math.ceil(len(tiles) / COLS)
        gap = 6
        sheet = np.full((rows * (th + gap), COLS * (TILE_W + gap), 3), 255, np.uint8)
        for k, t in enumerate(tiles):
            r, c = divmod(k, COLS)
            sheet[r * (th + gap):r * (th + gap) + t.shape[0], c * (TILE_W + gap):c * (TILE_W + gap) + TILE_W] = t
        out = SHEETS / f"central_{colour}.jpg"
        cv2.imwrite(str(out), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(out.name, len(tiles), "tiles")
    with open(HERE / "sheet_numbers.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key[0]))
        w.writeheader()
        w.writerows(key)


if __name__ == "__main__":
    main()
