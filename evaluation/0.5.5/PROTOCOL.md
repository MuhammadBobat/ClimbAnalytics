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

(none yet)
