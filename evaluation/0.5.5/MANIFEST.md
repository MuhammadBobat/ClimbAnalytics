# Manifest, step 0.5.5 stage 1 and 2

- Photo list with set labels: `split.csv` (photo_id, group, set); checksums, sizes and metadata: `inventory.csv`;
  raw properties: `photo_props.txt`. Photos themselves: `training/calibration_photos/` (gitignored, not committed).
- Originals: `~/Downloads/boulder-colours/` (author's Mac), never modified; copies checked byte for byte (SHA-256).
- Code commit for the split: `a2b1a13` (`split_photos.py`, `decode_photos.swift`, `photo_props.swift`, `PROTOCOL.md`).
- Environment: macOS 26.6.2, Apple Swift 6.2.3 (ImageIO decoding), Python 3.14.7,
  OpenCV 5.0.0, NumPy 2.2.6, SciPy 1.17.1, Pillow 12.0.0, Matplotlib 3.10.7.
- Colour statistics (stage 1 item 4): **not computed** (sampling region and colour space open, `PROTOCOL.md` §5).
