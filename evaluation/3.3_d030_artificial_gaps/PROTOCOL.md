# Protocol: D-030 artificial-gap validation (exploratory, post hoc, not pre-registered)

Written 2026-12-23 before the full run. Plan label: the repo's step is 3.3 (the hide-and-fill test, D-029; `evaluation/3.3/` already
holds the first run and the matched-context run, which tested single joints on the model's own output and the Kalman/spline/hold
methods, before D-030). No E number is recorded in the repo for this evaluation (E1 is `evaluation/1.5/`). This folder is the new step "3.3 on D-030".

**Why not skipped.** D-030 is `adopted, implemented, not validated`. D-029 tested methods, not D-030 as implemented, did not hide joint
groups, did not measure downstream effects, and did not include the Ego-Exo4D takes.

## Data
Per-frame keypoints from the combination chosen by E1: YOLOv8l-pose person boxes at 640 + gated lock (gate 0.5) + ViTPose-L
(`~/lab22-data/exp/pose/OWN_A_vitpose` for the five own clips, whole clip; `.../A_vit` for the two Ego-Exo4D cam03 takes, E1 scoring window,
called take_1 and take_2 here). The freeze run `validation/output_full_frozen_d050` was still being produced by another session (4 of 5 clips at the start), so
the E1 output of the same combination was used, as instructed. Observed = confidence >= 0.5, as in `metrics.load_keypoints_csv`.

## Hiding
- Conditions (17): each of the 12 body joints alone; hips (both), shoulders (both), wrists (both), ankles (both), and all four trunk joints.
- Gap lengths L = 1, 2, 3, 4, 5, 7, 10, 15, 20, 25, 30, 40 frames (the production limit is 20).
- A span [s, s+L-1] is eligible if every hidden joint has confidence >= 0.7 on every hidden frame ("clearly detected") and is observed (>= 0.5)
  on the 10 frames before and after (the Kalman context). Spans of one draw keep >= 20 observed frames between them, at most 60 per draw.
  Each (clip, condition, length) has 3 independent draws; fixed seed 20261223 via `numpy.random.default_rng([seed, clip, condition, length, draw])`.
- Hidden frames get position None, reason missing_detection, as a real dropout would.

## Methods compared (on the same hidden spans)
- `d030`: `occlusion_handling.fill_gaps` with default parameters (what production does). Over 20 frames limbs get no position and trunk joints are unavailable: counted as unavailable, not as error.
- `kalman_any`: the same with `force_method="kalman"` (evaluation hook), only run for L > 20 ("what if the cut were longer"); identical to d030 up to 20.
- `linear`: straight line between the last visible frame before and the first after (uses the future: an offline baseline).
- `hold`: last visible position held.

## Measures
1. Error against the original keypoint, per frame, summarised per span-and-joint (mean over the span, plus the error at the middle and last frame), in px and in torso lengths (clip median torso, shoulder midpoint to hip midpoint, frames with all four trunk joints observed). Pooled by median, p90 and mean.
   Stratified by joint, by gap length, by pelvis speed (terciles of the span's mean pelvis speed in torso lengths/s over the hidden span plus the frame on each side, cut points pooled over all spans) and by the joint's own speed (same construction).
2. Downstream, against the same pipeline run on the unmodified clip (natural gaps filled by D-030 in both): working centre of mass (`metrics.compute_com_working`, male table, fed the filled joints), pelvis speed (hip midpoint, from `state_classifier`), and four-state labels (`state_classifier.classify_clip`) with z-thresholds 0.5 and 1.0 and no minimum-duration smoothing. These two thresholds are arbitrary and are NOT proposals (task 2 sweeps the threshold). A "flip" = the label differs where both runs know it; known-to-unknown and unknown-to-known are counted separately. Compared on the affected frames (hidden frames plus the frame after each span, whose velocity uses a hidden frame) and on the whole clip.

## What it cannot show
Hidden frames were visible ones, so this is an optimistic test: real occlusions happen in harder poses, where the pose model is less confident and the neighbouring frames are less reliable. The "truth" is the model's own confident output, not a human label (ground truth for keypoints: none). Trials within a draw are non-overlapping but draws overlap; trials are not independent, and the five own clips are one gym and one climber type.
No threshold, parameter or decision is changed. Numbers in REPORT.md come from `analyze.py` output only.
