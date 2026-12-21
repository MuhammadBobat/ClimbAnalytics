# Labelling guide: correcting arm B's proposals on the 23 volume calibration photos (step 0.5.5, stage 2)

**For:** the author, in Roboflow. **Upload:** the folder `training/calibration_photos/volume_import/` (gitignored):
`data.yaml` (classes `volume`, `hold`), `train/images/volumes__IMG_xxxx.jpg` (23 photos, upright, full size, sRGB),
`train/labels/volumes__IMG_xxxx.txt` (arm B's proposals, YOLO segmentation). Index with checksums and set labels:
`volume_pack_index.csv`. Overview of the proposals: `sheets/volume_proposals.jpg` (gitignored).

**You correct proposals, you do not label from scratch.** This has a bias that is recorded in the notes: a volume or
hold that arm B missed stays missing unless you add it. Please look for missed objects on every photo, not only at the
drawn ones. From the overview, arm B proposes **no volume** on IMG_3689 and IMG_3699, and several volume outlines are
self-crossing with streaks across the wall (for example IMG_3696, 3697, 3701, 3705): **redraw** those rather than
nudging points. Hold proposals mostly sit on holds.

## Project

- A **new** Roboflow project (Instance Segmentation), not the main hold dataset. These photos are a calibration set:
  never used for training, validation or the final test.
- Two classes, exactly **`volume`** and **`hold`** (arm B's `descent_hold` proposals were imported as `hold`).
- Upload the folder as it is (images with their label files). No preprocessing (no resize, no auto-orient change, no
  crop), no augmentation, one split.
- Export: **YOLOv8** segmentation. Keep the file names (Roboflow's `_jpg.rf.<hash>` suffix is handled).

## Rules

1. **Polygon around the volume surface.** The whole visible outline of every volume on the climbed wall, including
   the parts under mounted holds (no holes cut around holds). A volume cut off by the frame edge is labelled along the
   edge (D-022 addendum, 2026-10-28).
2. **Each hold mounted on a volume has its own `hold` polygon**, on top of the volume polygon. Holds that are not on a
   volume may stay as proposed or be deleted; they are not used.
3. **Overlap: the smallest polygon (by area) wins** (D-022 draft rule); the check script applies it, you do nothing.
4. **Polygons only**; a box-shaped label is an error.
5. **Ambiguous cases: skip and note, do not guess** — a large object in a route colour (under D-022 a coloured
   volume is a `hold`), a dark object that may be a black hold or part of the volume (for example the black dome in
   IMG_3663/3664), a stretch of wall that might be a flat volume. Send the list with the export.
6. Label every photo the same way; which photos are rule-setting or rule-checking is not shown and does not matter
   for labelling.

## Afterwards

Send the export zip (file name and, if you can, its SHA-256). Then:
- `compare_corrections.py <export>`: per photo and class, proposals accepted, edited, deleted and polygons added.
- `volume_mask_check.py <export>`: volume surface minus mounted holds, eroded by 5 px (unvalidated, as at runtime),
  pixel counts smallest first. No colour rule.
