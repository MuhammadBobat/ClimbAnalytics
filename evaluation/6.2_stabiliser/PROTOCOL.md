# Protocol: camera-motion diagnostic and (if needed) optional keypoint stabiliser (step 6.2, exploratory)

Written 2026-12-23, **before any camera-motion measurement was run**. The numbers in REPORT.md come from the scripts here only.

## a) The "needed" criterion (fixed now)
Camera shake counts as **needed** for a clip if ANY of A, B or C holds. "Comparable to" is defined as at least half of the reference scale (ratio >= 0.5), so that being comparable counts as needed.
Reference scales, in torso lengths of the clip (clip median shoulder-to-hip distance, same definition as `evaluation/3.3_d030_artificial_gaps/clips.py`):
- `resid_sd`: the pose jitter / CoM noise found in step 5.1a (`evaluation/5.1a/noise_estimates.csv`, cubic-fit residual SD in slow windows), own clips.
- `d2_sigma`: the second-difference noise estimate from the same file.
- For the two takes (not in 5.1a) the same two quantities are computed here from the hip midpoint in the slowest third of 1 s windows with the same estimators (`reference_noise.py`), and labelled as computed here.

A. **Position size.** RMS over frames of the high-passed camera translation, per axis, mapped to the pelvis (the estimated transform applied at the pelvis position, minus the same for the 1 s moving-median low-pass), in torso lengths, >= 0.5 x `resid_sd`.
B. **Frame-to-frame size.** The RMS second difference of the same pelvis-mapped camera motion, divided by sqrt(6) (the d2 estimator's scaling), in torso lengths, >= 0.5 x `d2_sigma`.
C. **Downstream effect.** Correcting the clip's keypoints by the estimated camera motion changes (i) the working CoM (`metrics.compute_com_working`) by a median of >= 0.5 x `resid_sd` torso lengths per frame, or (ii) more than 1 % of the frames' four-state labels (z = 1.0, no smoothing; an arbitrary reference value, not a proposal), or (iii) the median absolute pelvis-speed change is >= 0.5 x `d2_sigma` x fps torso lengths per second.

The estimator's own noise floor is measured too (two disjoint random halves of the tracked background features, difference of the two translation estimates, RMS / sqrt(2)): a shake estimate below this floor is not evidence of shake, and a clip whose A/B values are below the floor is reported as "not detectable" and does NOT count as meeting the criterion.

## b) Measurement
Background feature drift with the climber masked: Shi-Tomasi corners tracked frame to frame by pyramidal Lucas-Kanade (forward-backward check 0.3 px), points inside the tracked person box (expanded by 20 %) excluded in both frames, RANSAC similarity transform (translation, rotation, scale) per frame pair, chained to a cumulative transform. Frames are read and processed in memory only; no frame is written or displayed. Reported per clip: valid-pair share, inliers, translation and rotation high-pass RMS and p95, long-term drift, the criteria A to C.

## c) If any clip meets the criterion
An optional, OFF-by-default stage `stabilise_keypoints` that applies the per-frame global transform (estimated from the background) to the keypoints (and, for hold positions, to hold coordinates), so no detector or pose model has to be re-run. Frame warping only if keypoint correction cannot work (reason stated). Tested on shaky clips before/after and on shake-free clips for the identity (no change within the estimator floor). No existing pipeline file is edited.
