# Labelling guide: the 23 volume calibration photos (step 0.5.5, stage 2)

**For:** the author, labelling in Roboflow. **Photos:** `training/calibration_photos/volume_label_pack/` (23 JPEGs,
upright, full size, named `volumes__IMG_xxxx.jpg`; index with checksums and set labels: `volume_pack_index.csv`).

## Project

- Create a **new** Roboflow project (type: Instance Segmentation). **Not** the main hold dataset: these photos are a
  calibration set and must never be used for training, validation or the final test of the detector.
- Two classes, spelled exactly: **`volume`** and **`hold`**. No `descent_hold` in this project.
- Upload the 23 files as they are. No preprocessing (no resize, no auto-orient change, no crop) and no augmentation.
  Put all images in one split; the split that matters is in `split.csv`, not Roboflow's.
- Export: **YOLOv8** format (segmentation polygons, not boxes). Keep the file names (Roboflow adds a `_jpg.rf.<hash>`
  suffix; the check script maps it back).

## Rules

1. **Polygon around the volume surface.** Trace the whole visible outline of every volume on the climbed wall
   in the photo, including the parts under mounted holds (do not cut holes around holds). A volume cut off by the
   frame edge is still labelled; the polygon runs along the edge (D-022 addendum, 2026-10-28).
2. **Each hold mounted on a volume gets its own `hold` polygon**, drawn on top of the volume polygon, one per hold.
   Holds that are not on a volume do not need labelling here.
3. **Overlap: the smallest polygon (by area) wins** (the D-022 draft rule). You do not have to do anything for this:
   the check script removes every mounted-hold polygon from the volume polygon it sits on.
4. **Polygons only.** A box-shaped label is a data error (`training/check_seg_labels.py` will report it).
5. **Ambiguous cases: skip and note, do not guess.** In particular:
   - a large object in a **route colour** (for example a coloured volume): under D-022 it is a `hold`, not a
     `volume`. If you are not sure whether it is a coloured volume, a macro or a hold, write the photo id down;
   - a dark object that may be a black hold or part of the volume (for example the black dome in IMG_3663/3664);
   - a stretch of wall that might be a flat volume.
   Send me the list of noted cases with the export.
6. Label every photo the same way, including blurred or chalky ones. Label both the rule-setting and the
   rule-checking photos; which is which is not shown in the file names, and does not change how you label.

## Afterwards

Send the export zip (its file name and, if you can, its SHA-256). I run `evaluation/0.5.5/volume_mask_check.py` on it:
volume mask minus mounted holds, eroded by 5 px (the unvalidated placeholder used in `colour_check.py`), and the
pixel counts after erosion, smallest first. No colour rule is applied at that point.
