# Manifest, step 0.5.5 stages 1 and 2

## Photos and split
- Photo list with set labels: `split.csv` (photo_id, group, set); checksums, sizes, metadata: `inventory.csv`; raw
  properties: `photo_props.txt`. Photos: `training/calibration_photos/` (gitignored, never committed). Originals in
  `~/Downloads/boulder-colours/` on the author's Mac, never modified; copies checked byte for byte (SHA-256).
- Split: `split_photos.py`, seed 20261221, first run at `a2b1a13`; re-run with the author's three joins at `8feb3c4`
  (`split_review.md`). Protocol: `PROTOCOL.md` (committed before the split, addendum A before any statistic).
- Black: **different camera, originals not available** (author, 2026-12-21: taken on a friend's camera, not the
  author's iPhone; only the re-exported JPGs exist, no EXIF). Kept separate: out of any rule and any pooled
  comparison (addenda A3, B4). The author plans to retake black on the iPhone.

## Colour conversion (addendum A2)
- Decode: Apple ImageIO (`decode_photos.swift`, compiled with Apple Swift 6.2.3), orientation applied, full size, PNG
  with the embedded profile kept.
- Conversion: `convert_srgb.py`, Pillow 12.0.0 `ImageCms` with LittleCMS 2.17, embedded ICC profile -> sRGB
  IEC61966-2.1 (Pillow's built-in), rendering intent relative colorimetric, 8 bits, alpha dropped (checked fully
  opaque). 195 HEIC photos converted from Display P3; the 21 black JPGs (decoded without a profile, originals tagged
  sRGB) copied unchanged. Log: `convert_srgb_log.txt`; relative colorimetric and perceptual gave identical pixels on
  the first photo of each HEIC folder (9 of 9).
- HDR video (10-bit HLG BT.2020) not handled (author's decision).

## Detector (helper only; addenda A4, A6)
- Arm B `training/checkpoints/b/weights/best.pt`, SHA-256 `7b27cbc304201ce2a3de7a31f56d9fede2284684be57a0add98d317d425a443e`,
  loaded in place (not copied to `hold_detection_weights/`), via `hold_detection.detect_holds_in_frame`, confidence
  0.5 (`DEFAULT_DETECTOR_CONF`), image size 1024 and NMS IoU 0.7 from the checkpoint/ultralytics defaults
  (`central_masks.json`), device MPS (Apple GPU; not bit-for-bit reproducible across devices).
- Colour photos: `central_masks.py` (rule-setting only) -> `central_masks.csv`, `central_masks.json`; by-eye review
  `central_review.csv` (committed at `68b067a`, before the statistics).
- Volume photos: `volume_proposals.py` -> `volume_proposals/labels/`, `volume_proposals/proposals.csv`,
  `volume_pack_index.csv`; import folder `training/calibration_photos/volume_import/` (gitignored).

## Statistics
- `colour_stats.py` -> `colour_stats.md`, `colour_per_photo.csv`, `plots/*.png`. Rule-setting photos only.

## Environment
macOS 26.6.2; Python 3.14.7; OpenCV 5.0.0; NumPy 2.2.6; SciPy 1.17.1; Pillow 12.0.0 (LittleCMS 2.17); Matplotlib
3.10.7; ultralytics 8.4.108; torch 2.11.0; Apple Swift 6.2.3.

**Environment note (2026-12-21):** the results above were produced with NumPy 2.2.6, which has a fault on Python 3.14 (`DECISIONS.md` D-038, proposed). Re-running the 0.5.5 scripts with NumPy 2.3.2 (everything else the same) gave byte-identical outputs; see `PROTOCOL.md` B7 and `evaluation/env_numpy_fix/rerun_comparison.md`.
