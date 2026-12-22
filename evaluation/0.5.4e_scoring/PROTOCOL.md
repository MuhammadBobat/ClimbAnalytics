# Scoring the hold detector arms on larger test sets (exploratory) — protocol

Written 2026-12-22, committed **before** any arm was scored on these sets. Scoring only: no training, no retraining, no
checkpoint copied into `hold_detection_weights/`. **Exploratory, not pre-registered** (`DECISIONS.md` D-043, proposed).
The pre-registered final detector test is separate and uses none of these photos (no photo is designated for it in the
repo; the only sets used here are the ones named in section 2).

## 1. Arms (names used in every table; run folders and decision IDs unchanged)

| table name | run | checkpoint | decision |
|---|---|---|---|
| own-volumes | B | `training/checkpoints/b/weights/best.pt` | D-031 |
| external-volumes | BV | `training/checkpoints/bv/weights/best.pt` | D-040 |
| own-volumes repeat | B2 | `training/checkpoints/b2/weights/best.pt`, added when its CSF run has finished and been fetched | D-042 |

Facts to be stated with the results, from the committed files: **B trained on external data** (the external train split,
4,587 images with 11,326 `volume` instances, plus the own train photos repeated; `manifest_0.5.4a.json`), and so did BV and
B2. All three arms therefore saw external volume labels; the arms differ in how the author's own volume labels were used
(B and B2 trained on them, BV did not). The external test set is not favoured towards one arm by exposure to external data,
but external `volume` is the class definition BV was built around, so it may still suit BV; this is stated, not tested.

## 2. Test sets (reported separately, never pooled)

**Set 1, own gym.** The 22 volume calibration photos (the author's corrected export, `training/calibration_photos/volumes_corrected_v1`;
classes mapped by name as in `PROTOCOL.md` addendum B1: `Hold` -> hold, `Volumes` -> volume; IMG_3705 was skipped by the
author) scored on the sRGB copies (`training/calibration_photos/srgb/`, polygons are normalised so size does not matter),
plus the 5 own test photos (`training/combined/own/test`, three classes). The calibration photos have no `descent_hold`
label (descent holds are `hold` there, addendum A6), so for the calibration photos **a predicted `descent_hold` is relabelled
`hold`** before matching; the own test photos are scored with their three classes as they are. Both parts are also
reported on their own (22 photos; 5 photos) as extra rows, never as a replacement.

**Set 2, external, held out.** Candidates: the external `valid` (191) and `test` (153) splits of the dataset of D-031 (no arm
trained or validated on them). Rule, fixed now, **all images that qualify** (no sampling):
1. the image has at least one `volume` label;
2. **no source-name match with any external train image** (the Roboflow name before `.rf.`; bare numbers also count: conservative);
3. **no near-duplicate of any external train image**: 64-bit DCT perceptual hash, Hamming distance <= 10 of 64, mirrored copy
   included (the cut-off of D-031's audit; an assistant choice with no literature source);
4. no near-duplicate (same hash rule) of any own train or validation photo.
Predicted `descent_hold` is relabelled `hold` (the external data has no such class). If **no** image qualifies, scoring of Set 2
stops and is reported as impossible. The qualifying photos are clustered (same source name, or hash distance <= 10 inside the
set, connected components) because the dataset holds 3 augmented versions of each source photo; **the bootstrap resamples these
clusters** and the cluster counts are reported next to the photo counts.

## 3. Checks before scoring (reported)

- Set 1: each of the 27 photos against the 12 own train and 4 own validation photos by hash (Hamming <= 10 of 64, mirrored
  included) and by SIFT + RANSAC homography on 1200 px (inliers >= 100, the rule of D-031 / `own_photo_overlap.py`); and the
  hash against all external train images. Any photo that fails is **dropped from Set 1 and listed** (not scored).
- Set 2: the rule above, with the count lost at each step.

## 4. Scoring (ultralytics 8.4.108, `~/venvs/climbanalytics-np232`, CPU)

Per photo and arm: `val` settings as in `evaluate_arms.py` (conf 0.001, NMS IoU 0.7, imgsz 1024, batch 1), per-photo
true-positive matrices kept. Per class (`hold`, `descent_hold` where it exists, `volume`): box and mask **mAP50-95, recall,
precision** (recall and precision at ultralytics' maximum-F1 confidence, as its own tables), computed from the pooled
per-photo matrices with `ultralytics.utils.metrics.ap_per_class`. **Check:** on the 5 own test photos the arms' values must
reproduce the committed `evaluation/0.5.4a/test_B.csv` and `evaluation/0.5.4a_bv/test_BV.csv` within 0.005 (the difference is
reported either way).
**95% confidence intervals:** 1,000 bootstrap resamples (seed 20261222) of photos (Set 1) or clusters (Set 2), percentile
interval; the same resamples are used for every arm so **paired differences** (external-volumes minus own-volumes; repeat minus
own-volumes; external-volumes minus repeat) get their own interval. The number of photos, clusters and objects per class is
printed with every set. Intervals on 7 to 40 objects are wide; they are reported, not interpreted as tests.
**Same-object comparison:** runtime path (`hold_detection.detect_holds_in_frame`, `DEFAULT_DETECTOR_CONF` 0.5, the arm's own
imgsz). A ground-truth object is **found** by an arm if a detection of the same class has mask IoU >= 0.5 with it. For each pair of
arms: both found / only the first / only the second / neither, per class, and the same counts for `volume` objects alone with an
exact two-sided sign test on the two discordant counts (exploratory; no multiplicity correction; 3 pairs).

## 5. Cannot show

Exploratory only. Set 1 holds the author's gym and one phone; Set 2 holds other gyms and product-style photos, with Roboflow
augmentation already inside the dataset and an unmeasured labelling style (D-031 limits). Few `volume` objects; one training run
per arm; the B2 repeat measures run-to-run variation only roughly (one repeat). Whether any arm is good enough for the pipeline
is not decided here; no arm is chosen.
