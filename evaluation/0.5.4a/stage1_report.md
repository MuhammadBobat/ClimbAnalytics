# Step 0.5.4a, Stage 1: convert, audit, build (2026-12-14)

> **Update 2026-12-15:** this report is the state at the first stop (own export
> v1). The author redrew the lines (v4 passes, `own_v4_label_check.txt`), the
> minimum became 5 instances per class in validation and test, and the split below
> from the dry run was replaced by the one in `training/manifest_0.5.4a.json`.
> Training results: `stage2_results.md`.

**Outcome: STOPPED before Stage 2.** Stop condition: the author's own export has
24 box-format label lines, so `check_seg_labels.py` fails on it. No combined
dataset or archive was built, nothing was trained, nothing was run on the CSF.

Decision: `DECISIONS.md` D-031 (proposed). Numbers: `stage1_audit.json`,
`own_box_lines.csv`, `own_photo_overlap.csv` in this folder.

## 1. Stop condition: box-format lines in the own export

`ClimbAnalytics.v1i.yolov8.zip`, 21 images. 24 lines in 17 label files are boxes
(23 `Holds`, 1 `Descent Holds`). Per image (photo, label line, class, size):
`own_box_lines.csv`. Crops: `training/own/box_lines/sheet.jpg` (not in git).

- All 24 crops show a real hold or coloured volume.
- None overlaps a polygon (best box IoU 0.05), so each is the only label of its
  object. Deleting the lines would leave those objects unlabelled.
- Ultralytics 8.4.108 reads a 5-value line in a segmentation file as a 2-point
  polygon (`ultralytics/data/utils.py`, label verification), without an error.
- Polygons plus boxes: 1,601 `Holds`, 88 `Descent Holds`, 36 `Volumes`, which is
  the author's stated count.

Nothing was repaired. **Fix:** redraw the 24 as polygons in Roboflow and export
again (YOLOv8, no augmentation, no resize).

The export names its classes `Descent Holds`, `Holds`, `Volumes`. The build
script maps them by name to `descent_hold`, `hold`, `volume`.

## 2. External set

`Climbing Hold Detection.v29i.coco-segmentation.zip`, version 29, exported
2026-03-24, CC BY 4.0. COCO categories: `holds` (parent, no annotations,
ignored), `hold`, `volume`.

Conversion (`training/convert_coco_to_yolo_seg.py`): every count matches.

| split | images | hold (COCO = written) | volume (COCO = written) |
|---|---|---|---|
| train | 4,587 | 165,987 | 11,326 |
| valid | 191 | 8,509 | 493 |
| test | 153 | 5,069 | 281 |

No run-length masks, empty polygons, multi-part annotations, parts under 3
points or coordinates outside the image. `check_seg_labels.py` passes (4,931
label files). Images are unchanged. Labels were not edited.

**It is augmented** (warning). Its README: resize to 1024x1024 with black edges,
3 versions per source image, with flip, crop, rotation, shear, brightness,
exposure and noise. The train split is therefore 4,587 images from about 1,529
source photos. This is Roboflow augmentation already inside the download; none is
added by this project.

**Near-copies** (warning; 64-bit perceptual hash, mirrored copy included):

| pair | identical hash | distance <= 10 |
|---|---|---|
| valid images with a near-copy in train (of 191) | 4 | 33 |
| test images with a near-copy in train (of 153) | 3 | 22 |
| test images with a near-copy in valid (of 153) | 1 | 4 |

The closest pairs, viewed by eye, include the same photo in two splits. The
external valid and test splits are not used by any arm. Inside train, 14 images
have an identical-hash match under a different source name (814 at distance <=
10, a looser cut that can also catch look-alike product shots). 40 source names
occur in more than one split; some names are bare numbers, so a shared name alone
does not prove a shared photo.

**Against the 21 own photos:** no near-match. The smallest distance is 12 of 64,
and the closest pairs viewed are different walls.

Polygon size and validity (train; native 1024 px):

| | hold | volume |
|---|---|---|
| median square-root area, px | 26.9 | 91.8 |
| 10th percentile | 11.0 | 39.2 |

Of 177,313 train polygons: 91 have area under 1 px, 40,321 under 16x16 px, 98,932
under 32x32 px, 485 cover over 25% of the image (107 over 50%), none
self-intersects. Instances per image: median 33, 90th percentile 88, maximum 404.
Some exact duplicate label rows exist; ultralytics removes them when loading.

## 3. Own photos

All 3024x4032. Instances per image: median 75, range 34 to 161 (polygons only).
Median hold square-root area 91 px at native size; longest side 640 / 1024 / 1280
would make that about 14 / 23 / 29 px.

**Overlapping photos.** Several photos show the same stretch of wall, so a split
by single photo would put the same physical holds in train and test.
`training/own_photo_overlap.py` (SIFT + homography) gives 405 or more inliers for
six pairs and 46 for the next. 2500/2502 (two faces of one pillar) was added by
eye. Groups that stay together: 2489+2492, 2493+2494, 2500+2502, 2501+2507,
2505+2506, 2508+2510, 2512+2513. Small shared edges between other photos are not
ruled out.

**Split (seed 20261214, fixed in `build_combined_dataset.py`).** Result from a
plumbing dry run on a scratch copy with the box lines dropped; photo membership
will be the same after the fix if class presence per photo does not change, but
the counts will rise.

| split | photos | hold | descent_hold | volume |
|---|---|---|---|---|
| train | 12: 2489 2492 2493 2494 2496 2498 2499 2500 2502 2512 2513 2561 | 918 | 55 | 26 |
| val | 5: 2501 2503 2507 2508 2510 | 348 | 14 | 9 |
| test | 4: 2505 2506 2511 2560 | 312 | 18 | **1** |

**Warning: one `volume` instance in the test set.** It meets the "at least one"
rule, but a test figure for `volume` from one object says almost nothing. Open
for the author to change before training.

## 4. Arm B repeat factor

Own train photos are repeated so that they are 20% of each epoch: repeat =
round(0.25 x external images / own train photos), 96 in the dry run (1,152 own
and 4,587 external entries). Assistant choice, not from the literature.

## 5. Other items

- Pretrained `yolov8n-seg.pt` downloaded to `training/weights/` (not in git),
  SHA-256 `a7cd8f929e1903d78a12a48efecab430209f18dc46cb96c3599a5980c63c423c`.
- Mac environment to reproduce: Python 3.14.7, ultralytics 8.4.108, torch 2.11.0,
  torchvision 0.26.0, numpy 2.2.6, opencv-python 5.0.0, pyyaml 6.0.3, pillow
  12.0.0.
- The manifest (`training/manifest_0.5.4a.json`) is written by the build, so it
  does not exist yet.

## Not shown by this audit

Whether external labels are complete or drawn the way D-022 draws them was not
checked. A perceptual hash misses crops and re-shots of the same wall.
