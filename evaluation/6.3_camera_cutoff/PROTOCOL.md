# Protocol: how much of each own clip has a still camera (step 6.3, exploratory)

Written 2026-12-24, **before any frame was counted**. Question (author, 2026-12-24): if only the frames where the camera moves are dropped, how much of each own clip remains? This protocol only fixes the cut-off and the counting rule; it proposes nothing and applies nothing to any pipeline.

## Rule (fixed now)
Input: the per-frame-pair camera motion of `evaluation/6.2_stabiliser/estimate_motion.py` (`~/lab22-data/exp/occl/shake/<clip>.npz`, outside the repo): `M[0]` = estimate from all tracked background features, `M[1]` and `M[2]` = estimates from two disjoint random halves of the same features.

1. Reference point `q` = the clip median of the hip midpoint (the pelvis proxy of D-035), pixels, from the same keypoints as in 4.1 / 6.2 (`evaluation/3.3_d030_artificial_gaps/clips.py`).
2. Camera step of pair t (frame t-1 to t), estimator k: `s_k(t) = M[k,t] q - q` (pixels moved by a fixed wall point at `q`). Camera step size `d(t) = |s_0(t)|`.
3. **Estimator step noise `sigma` (the noise level):** per axis `RMS_t(s_1(t) - s_2(t)) / sqrt(2)`; `sigma` = the larger of the two axes (same definition as the split-half floor of 6.2). Pairs with `ok` false are excluded from the noise estimate and count as "no estimate" (not still).
4. **Cut-off `c = 3 sigma`** (k = 3 is a convention with no literature source; engineering heuristic). A pair is **camera-still** if `ok` and `d(t) <= c`; otherwise **camera-moving**. A frame t is kept if the pair into it is camera-still (velocity-based measures use the step t-1 to t); frame 0 has no pair and is not kept.
5. Reported per own clip (the five clips, whole): `sigma` (px), `c` (px per frame), share of frames kept, longest run of kept frames (frames and seconds), share of frames lying in a run of kept frames of at least 1 s and of at least 5 s (a velocity-based state needs consecutive frames; isolated frames are not usable), median camera step `d` (px per frame).
6. **Sensitivity (descriptive, not a rule, not a proposal):** the same shares for fixed cut-offs of 0.01, 0.03, 0.1, 0.3 and 1.0 px per frame, to show how the answer depends on `c`.
7. The two Ego-Exo4D takes (shake-free by 6.2) are run through the same code as a check of the rule (aggregates only; take_1, take_2).

## Reading
`sigma` is the noise of one frame-pair estimate. If the camera drifts slowly but steadily, almost every pair exceeds `3 sigma`, and the rule then keeps almost nothing: that would be a result (the estimator is more precise than the pelvis-step noise that matters), not an error of the rule, and the rule is not changed afterwards. The sensitivity table (item 6) is what shows the trade-off.

## What this cannot show
The slow-part accuracy of the estimator (2.2 px RMS in one injection test, 6.2); that a camera-still frame has a correct pelvis speed (pose jitter remains); anything about the climber's own motion; the effect of the cut on the measures (not computed here).
