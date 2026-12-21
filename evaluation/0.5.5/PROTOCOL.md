# Step 0.5.5: colour calibration and the D-034 colour-rule test — protocol

Written 2026-12-21 and committed **before** the split was run and before any colour statistic was computed.
Decisions touched: D-017a (HSV calibration), D-017c (match-distance threshold, not yet written), D-034 (volume by a
colour rule, proposed, not adopted). Status of every entry is unchanged by this file. Choices marked **assistant
choice** have no literature source: engineering heuristics, to be validated empirically.

## 1. Data

- The author photographed every hold colour at their gym and 23 photos of volumes (2026-12-20), folder
  `~/Downloads/boulder-colours/` with sub-folders `black blue green orange pink purple red white yellow volumes`.
  The originals are never modified. Byte-identical copies (SHA-256 checked) are in `training/calibration_photos/originals/`
  (gitignored; **no photo is committed**). Inventory with checksums: `inventory.csv` (written by `split_photos.py`).
- Decoding: Apple ImageIO (`decode_photos.swift`), with the EXIF/HEIF orientation applied. No colour conversion:
  pixels keep each file's own profile (Display P3 for the HEIC files, sRGB for the black JPGs); see §5.
- Known differences between folders (from `photo_props.txt`): `black` holds 21 JPGs, 1200x1600 (one 1600x1200, one
  1254x1600), sRGB, with no EXIF date, camera or orientation (re-exported, not camera originals); every other
  folder holds iPhone 14 Pro HEIC files, 4032x3024 stored with orientation 6 (3024x4032 upright), Display P3.

## 2. Unit of independence and grouping

Photos of the same hold or the same volume must stay in the same set. Within each folder, two photos are joined if
their 64-bit DCT pHash differs by at most 10 bits (also against the mirror) **or** SIFT + RANSAC homography gives at
least 100 inliers at 1200 px long side; groups are connected components. Both methods and cut-offs are reused
unchanged from D-031 (`training/audit_hold_data.py`, `training/own_photo_overlap.py`,
`training/build_combined_dataset.py`), where they were set on whole-wall photos; **they were not re-tuned for
close-ups** (assistant choice to reuse them). Every pair's Hamming distance, ratio-test matches and inliers are written
to `pairs.csv`, so the grouping does not rest on the cut-offs alone. Only pairs within a folder are compared (a hold
appears in one colour folder; a volume photo can show holds of other colours, but those are different objects).
Two photos of neighbouring holds that share a stretch of wall may be joined; this errs towards keeping photos
together. The assistant looks at the joined pairs and the pairs just below the cut-offs by eye and reports them;
any change to the grouping is the author's decision and is recorded, not made silently.

## 3. Split

- Two sets per folder (each hold colour and the volumes): **rule-setting** (descriptive statistics in stage 1; the
  candidate rule and any cut-off in stage 3) and **rule-checking** (used once, in stage 3, for the single run of the
  author's success rule; not looked at for colour statistics before then).
- Seed **20261221** (new, written in `split_photos.py` before its first run), per-folder shuffle of whole groups.
- Ratio: about **60 % rule-setting / 40 % rule-checking by photo count**, whole groups only (a group goes to
  rule-setting while that set holds fewer than round(0.6 × photos) photos). **Assistant choice, not from the
  literature.**
- Warning level: if any folder has **fewer than 5 groups** (distinct holds or volumes) in either set, the assistant
  reports the counts and stops. No rule is lowered and nothing is re-split to pass. **Assistant choice.**
- The 23 volume photos are a calibration set: never used for detector training, validation or the final test.

## 4. Stage 1 descriptive statistics (rule-setting set only)

Per photo, for the photographed hold: median and spread (interquartile range) in HSV (OpenCV 8-bit, H 0–179;
hue summarised circularly) and in CIELAB (sensitivity check), plus saturation and value alone (hue is unstable for
grey, white and black). Per colour: S and V distributions; overlap of each colour with every other (table, a
hue–saturation scatter and a value–saturation scatter). **No cut-off, no classifier, no accuracy figure.**
The region sampled in each photo ("the hold's central region") is **not yet defined**: the photos are close-ups with
wall and neighbouring holds in frame, not tight crops, so the region needs a mask or a crop rule. It is decided by the
author and added to this file as an addendum before any statistic is computed (§6).

## 5. Open points recorded before any statistic

1. Sampling region in the hold photos (above), and its consistency with runtime sampling inside a segmentation mask
   eroded by 5 px (D-022; `hold_detection.py` `DEFAULT_MASK_ERODE_PX`, unvalidated).
2. Colour space: HEIC files are Display P3, the black JPGs sRGB, and the five clips in `footage/test/` are 10-bit
   HLG BT.2020 (HDR). Whether to convert all photos to one space before measuring, and how calibration on SDR photos
   relates to frames decoded from HLG video, is not decided.
3. Volumes (stage 2): the author labels all 23 photos in a NEW Roboflow project (classes `volume`, `hold`;
   `LABELLING_GUIDE.md`); `volume_mask_check.py` turns the exported polygons into the volume surface minus mounted
   holds, eroded by the same unvalidated 5 px, and reports pixel counts. No colour rule in stage 1 or 2.

## 6. Addenda

### Addendum A (2026-12-21, author's answers; written before any colour statistic)

**A1. Split.** The author judged green IMG_3532/3534, green IMG_3545/3546 and pink IMG_3660/3661 to be the same hold
each; they are joined (`AUTHOR_JOINS` in `split_photos.py`) and the split re-run with the same seed 20261221. Only
green and pink change (16 photos move; `split_review.md`).

**A2. Colour space (author's decision).** Every photo is converted to sRGB before anything is measured: decoded upright
with ImageIO (`decode_photos.swift`, full size, PNG, embedded profile kept), then converted from its embedded ICC
profile (Display P3 for the HEIC files) to sRGB IEC61966-2.1 with LittleCMS through Pillow `ImageCms`, rendering intent
relative colorimetric, 8 bits per channel, alpha dropped (`convert_srgb.py`). For matrix/TRC profiles such as P3 and
sRGB, LittleCMS uses the same colorimetric transform for every intent, so the intent is not a real choice here
(checked on one photo in `convert_srgb.py`'s log). The black JPGs are tagged sRGB and are copied through unchanged.
HDR video is not handled (author's decision; a limit in the notes).

**A3. Black (author's decision).** Provenance unknown (re-exported JPGs; the author is looking for originals). Black is
measured and reported on its own, marked "provenance unknown", and is not pooled into any comparison, table of
overlaps or shared plot with the other colours.

**A4. The sampled region: arm B's central mask (author's decision: option 2, detector as a helper only).**
- Detector: arm B, `training/checkpoints/b/weights/best.pt`, loaded by path in place (not copied), called through
  `hold_detection.detect_holds_in_frame` at `DEFAULT_DETECTOR_CONF` (0.5) on the full-size upright sRGB image;
  image size from the checkpoint (1024); other predict settings ultralytics defaults. Run on **rule-setting photos
  only**.
- **"The central mask" (assistant's rule, no literature source):** the detection whose polygon mask (rasterised with
  `hold_detection._polygon_mask`) contains the **centre pixel** of the upright photo (column W // 2, row H // 2). If
  several contain it, the **smallest by mask area** (the D-022 draft "smallest polygon wins" rule). Any of arm B's
  three classes is accepted (the colour comes from the author's folder, not from the detector's class); the class is
  recorded. **If no mask contains the centre pixel, the photo is excluded and listed** — no search for the nearest
  mask, no centre-crop fallback.
- Sample: that mask eroded with `hold_detection.compute_mask_pixel_counts` at `DEFAULT_MASK_ERODE_PX` = 5 px, the
  **unvalidated** runtime placeholder, applied at full photo size (note: 5 px is a much smaller share of a close-up
  hold than of a hold in a video frame). An emptied mask is excluded and listed (no un-eroded fallback, so the sample
  is always the eroded region).
- **Target check, by eye** from a per-photo overlay (outline of the sampled pixels, all other detections in thin
  lines, centre marked): if the sampled region is not on the photographed hold (the hold the photo was taken of), the
  photo is excluded and listed with the reason.
- **Out-of-training check:** arm B was trained on whole-wall photos (own holds about 23 px median square-root area at
  1024, `evaluation/0.5.4a/stage1_report.md`). For each photo the selected mask's square-root area at the 1024
  inference scale is reported against that, with the number of detections per photo; the by-eye target check is the
  main evidence.
- **Flag "mixed" (assistant's rule, by eye, decided from the overlays before any statistic is computed):** flagged,
  not removed, if the sampled region visibly contains material that is not the target hold's surface beyond a thin
  edge sliver: wall, another hold or a volume, a tag or plate, or background. Chalk, shadow, glare, bolt holes and
  screws on the target hold are **noted, not flagged** (they are part of what runtime sampling would see). As a
  numeric aid only (not the flag rule), the share of sampled pixels also inside another detected mask is written.
  The author decides any exclusions after looking at the sheets.

**A5. Statistics (rule-setting set only; no cut-off, no classifier, no accuracy figure).** Per photo, over the sampled
pixels of the sRGB image: HSV as at runtime (OpenCV `COLOR_BGR2HSV`, H 0–179, S and V 0–255): hue circular mean and
circular standard deviation (angles 2H in degrees, reported in OpenCV units) and the plain median (as
`hold_detection.match_colour` uses); S and V median and interquartile range. CIELAB (OpenCV, float sRGB in 0–1, D65):
L*, a*, b* median and IQR. Per colour, with the photo as the unit (photos of one hold are not independent; group
counts are given): S and V distributions; overlap of colour A with colour B = how many of A's photos have a per-photo
median inside B's minimum-to-maximum range of per-photo medians on (i) S and V together, (ii) hue (B's smallest
circular arc), S and V together, (iii) L*, a*, b* together. A table and two scatter plots (hue against saturation,
value against saturation). Reported twice: all usable photos, and with flagged photos removed. Black reported on its
own (A3).

**A6. Volumes (author's decision).** Arm B (same settings as A4) is run on all 23 volume photos to propose polygons;
`volume` stays `volume`; `hold` and `descent_hold` both become `hold` (the calibration project has two classes; a
mounted descent hold is a mounted hold). Written as a YOLO segmentation import (sRGB JPEG images, labels,
`data.yaml`) for a NEW Roboflow project. **Bias:** the labels start from detector proposals, so volumes or holds the
detector misses can stay missing. After the author's corrected export, `compare_corrections.py` reports per photo and
class how many proposals were accepted, edited, deleted, and how many polygons were added. Matching (assistant's
choices, no literature source): greedy by mask IoU; a pair with IoU >= 0.5 is the same object; it is "accepted" if the
class is unchanged and IoU >= 0.99 (allows for coordinate rounding), otherwise "edited"; every pair's IoU is written.
These photos are a calibration set only: never used for training, validation or the final test.

### Addendum B (2026-12-21, corrected volume export; written before compare_corrections.py was run on it)

**B1. Export class names.** The author's export (`Volumes.v1-first-version-labelled-holds-and-volumes.yolov8.zip`,
SHA-256 a9d31ad82153965e2601ad252e2e92244a54803e97eb3035fb410c176b4f85cc) has `names: ['Hold', 'Volumes']`, not
`[volume, hold]`: different spelling and the reverse index order. Mapped by name, `Hold -> hold` and
`Volumes -> volume` (`volume_mask_check.EXPORT_NAME_MAP`; any other name is refused). Checked before use, not
assumed: (a) on the overlay sheet `sheets/volume_corrected.jpg`, class 1 outlines the volume in every photo and class
0 outlines holds; (b) with this mapping, compare_corrections.py (after the B5 fix) pairs 20 of the 23 `Volumes`
polygons with a volume proposal and none with a hold proposal; the only two class changes are volume proposals
re-labelled `Hold`, and both are the large black holds at the left of IMG_3663 and IMG_3664 on the sheet; (c) every
`Volumes` polygon is volume-sized (sqrt-area 1057-2201 px at 3024x4032). Assistant's mapping, supported by these
checks; **confirmed by the author 2026-12-21** (the classes were created in Roboflow as `Hold` and `Volumes`). (A first version of check (b) used the faulty IoU of B5 and is withdrawn.)

**B2. Export images.** The export file names (`IMG_3663_HEIC.rf.<hash>`) show the author uploaded the original HEIC
files, not the sRGB JPEGs in `volume_import/`. The export images are 3024x4032, upright, and pixel-aligned with the
sRGB copies (mean absolute difference 0.9-2.8 levels at 378x504), but carry no ICC profile and differ slightly in
colour (blue channel 1.2-5.4 levels higher on average). So only the polygons are taken from the export; any colour
measured on these photos uses our sRGB copies (`training/calibration_photos/srgb/`), as in addendum A2. Neither
script reads colour from the export images. `photo_id_of` accepts the `_HEIC.rf.` form.

**B3. Skipped photo.** The author skipped one of the 23 photos as too blurry; the export holds 22. The missing one is
IMG_3705 (one of the four whose volume proposals were self-crossing); **confirmed by the author 2026-12-21**. It is listed as "not in export" and counted
nowhere else.

**B4. Black (author, 2026-12-21).** The black photos were taken on a friend's camera, not the author's iPhone; only
the re-exported JPGs exist. Recorded as "different camera, originals not available". Black stays separate: out of
any rule and any pooled comparison. The author plans to retake black on the iPhone.

**B5. NumPy fault found while running compare_corrections.py (2026-12-21).** The first run gave impossible results
(every final volume paired with a small hold proposal at IoU 1.0). Cause, reproduced: NumPy 2.2.6 on Python 3.14.7
(the environment in MANIFEST.md) can write the result of a Python operator (`a + b`, `a & b`, `a | b`) into a large
(>= 256 KiB) local operand inside a function ("temporary elision"); in a scratch test `z = x + y` inside a function
changed `x`. `compare_corrections.iou` used `ma | mb` and `ma & mb` on full-size masks, so its IoUs were wrong and
depended on call order. Fix: explicit `np.logical_or` / `np.logical_and` (ufunc calls never elide), with a test on
large masks that fails on the old code. The first run's outputs were discarded (not committed). The matching rule (A6)
is unchanged. Other code run in this environment may be affected; see DISSERTATION_NOTES.md gaps.

**B6. Reading the correction counts.** Every export polygon has been resampled (median 26 vertices against 52 for the
proposals; Roboflow or the editor), so no polygon reaches the A6 "accepted" bar of IoU >= 0.99, even one the author
did not touch. "Edited" therefore mixes "kept but resampled" and "redrawn"; the per-pair IoUs in
`corrections_pairs.csv` are the evidence. The A6 rule is not changed here. **Author's decision 2026-12-21:** the A6 rule stays unchanged, because changing it after seeing the results would be post hoc; the finding to report is the overlap of the author's outlines with arm B's proposals (median IoU 0.84 for the 20 matched volumes, range 0.61 to 0.96; 0.94 for the 79 matched holds, range 0.54 to 0.99; `corrections_pairs.csv`). The calibration set has only 23 volumes in 22 photos, so any volume colour range rests on a small sample.

**B7. Environment (2026-12-21).** Results here were computed with NumPy 2.2.6 on Python 3.14.7. The 0.5.5 scripts were re-run in a new environment (NumPy 2.3.2) and gave byte-identical files (colour statistics with the committed masks, central masks and overlays, volume proposals, corrections, export check, split); `DECISIONS.md` D-038 (proposed), `evaluation/env_numpy_fix/rerun_comparison.md`. Further 0.5.5 runs, including the re-run of the statistics with the author's exclusion list, are to use the new environment.

### Addendum C (2026-12-21, the author's sheet review applied; written before the statistics were re-run)

**C0. Author's rules.** The review text in `author_sheet_review.md` is the exclusion list. A photo the author marked wrong ("Excluded") is excluded; a photo marked perfect is kept; a photo the author did not mention keeps the assistant's earlier mark in `central_review.csv` (usable stays usable, excluded stays excluded; not being mentioned is not a reason to exclude). "Usable, but misses about half the hold" counts as usable and FLAGGED: it stays in the "all usable" statistics and leaves the "flagged removed" ones. The black photos stay apart (B4).

**C1 to C4. Assistant's interpretations where C0 is silent** (assistant's choices, no literature source, made before any re-run result; the author can overrule):
- **C1.** A remark that the sample covers only "approximately half" or "a small section" of the hold is a partial capture: usable and flagged. "Misses a tiny/small section" or "misses some" is not.
- **C2.** The final flag of a usable photo is the assistant's earlier flag OR the partial-capture flag. Remarks about outline quality ("perfect", "near perfect", "good") do not clear an earlier flag: the flag concerns what is inside the sample (a hole through the hold showing wall, a neighbouring or mounted hold, spurs), not how the outline looks.
- **C3.** A photo the author describes as usable but the assistant had excluded (no usable sample, or the mask is not on the hold) stays excluded, and the conflict is listed.
- **C4.** "All usable images: Perfect." (green) keeps every usable green photo; "All remaining images: Excluded." (yellow) matches the assistant's marks (every unmentioned yellow photo was already excluded; the script stops if one were not).

**C5. Outputs.** `apply_author_review.py` writes `final_review_list.csv` (colour, tile number, photo, status, flag, reason, whose mark) and `central_review_final.csv` (the table `colour_stats.py` reads with `--review`). The list is also in `docs/DISSERTATION_NOTES.md` item 28. The statistics are re-run once on it, in the NumPy 2.3.2 environment (B7); nothing is chosen from them: no cut-off, no colour rule, no classifier. Anything decided after seeing the results is marked not pre-registered.

**C6 (2026-12-21, author's confirmation).** C1 to C4 confirmed by the author. Partial capture means about half the hold or more is missed from the sample (yellow 7 partial; purple 11 not). Red 7 stays excluded (the mask is on the screw, not the hold); using the screw's colour is not adopted. Red 8 stays usable, flagged as before.
