# Cross-session alignment prototype (plan step 7.1; D-020, D-067, D-070, D-071)

**Exploratory, not pre-registered. No pass level is set. Not wired into the app or the pipeline.**

## What ran (2026-12-26, branch `alignment-7.1-1226`, from main `e919e78`)

- `align.py`: holds from arm B (D-049, `training/checkpoints/b/weights/best.pt`, loaded by path, CPU), centre + colour + class; colour-constrained two-point RANSAC, then a RANSAC homography. Settings in D-070.
- `run_all.py <scratch> . <local_inputs>`: 120 rule_setting photos (`evaluation/0.5.5/split.csv`, set rule_setting, without the 14 `volumes` photos), resized to a long side of 1600 px. No rule_checking or detector test photo was read. Seed 20261226. Run time 1,114 s for the synthetic stage.
- Because iCloud evicted `split.csv` and 152 sRGB photos during the job, the inputs were downloaded again and copied to a scratch folder (`split.csv` equal to git blob `455225e`). The scratch copies are deleted at the end of the job.

## (i) Synthetic test: `synthetic_runs.csv` (every run), `synthetic_summary.csv` (distributions)

Each photo was warped by a known homography of five sizes (L1 to L5; rotation 2 to 30°, scale change 3 to 40%, corner jitter 1 to 15%; D-070 item 5). Arm B was re-run on each warped photo. Its detections were then used as found (clean), thinned by 10% or 30%, or thinned and padded with the same share of false holds. Both errors are measured against the known homography: the mean corner reprojection error, and the hold-centre error at A's hold centres. Results are split into all photos, photos with ≥8 holds and photos with ≥15 holds. The diagonal is 2,000 px for a 1600 × 1200 photo.

How the error grows, read from `synthetic_summary.csv` (clean, colour gate on, photos with ≥15 holds, n = 23):
- **L1:** median corner error 2.8 px, p90 22.8 px; 4 of 23 photos over 1% of the diagonal.
- **L2:** median 7.9 px, p90 89.6 px; 9 of 23 over 1%.
- **L3:** median 37 px; 14 of 23 over 1%.
- **L4 and L5:** median 34 and 643 px; 13 of 21 and 14 of 15 of the photos with a homography are over 1%.
- **Missing and false holds** raise the error already at L1: drop 30% gives p90 902 px; drop 30% with 30% false holds gives p90 1,069 px.
- **The colour gate** helps in the synthetic test (L3 clean, ≥15 holds: median 37 px with the gate, 580 px without). Colour does not change under a synthetic warp, so this overstates the gate's value on real pairs.
- **With all photos**, many have fewer than 4 holds and give no homography: at L1 clean, 66 of 120 photos have one.

## (ii) Real-pair search: `real_pairs.csv`

- **Candidates:** every pair inside the 14 overlap groups of the 0.5.5 split (photos joined by SIFT as showing the same wall), 32 pairs. **These are colour-calibration close-ups** (1 to 44 holds per photo, scale change up to about 2.8× by SIFT). They are not wall views from two camera positions. **No such wall-view pair exists in the repo:** 0 of 5 clips open with a climber-free frame (D-046), and the app's reference frames are the author's data and were not opened.
- **Reference:** a SIFT homography computed here (Lowe ratio 0.75, RANSAC at 1% of the diagonal); 4 to 458 inliers per pair. It is an estimate, not ground truth.
- **Colour gate:** set from data as the p95 of the Lab distance between SIFT-paired holds. It rests on **only 4 paired holds** (gate 34.1), which is too few for a 95th percentile; stated, not fixed.
- **Result:** with the gate, 0 of 32 pairs gave a homography (13: fewer than 4 holds; 19: fewer than 4 consistent pairs in stage 1). Without the gate, 11 pairs gave one, each on exactly 4 correspondences (the minimum, so no check is possible), with mean corner error 0.16 to 2.3 diagonals against SIFT. **Those homographies are wrong.**

## (iii) Limit

A homography is exact only for points on the wall plane. Climber keypoints are in front of the wall, so warping them is approximate and **untested**. Holds and volumes also stand out of the plane, and a bouldering wall is often several planes. Nothing here claims otherwise.

## What this means, and what it cannot show

- Hold-centre matching alone is fragile: it needs many holds, small view changes and few detector misses. On the real close-up pairs SIFT found many more consistent matches than hold matching did. This supports the author's choice (D-071 addendum) to match whole wall images and use the holds as a check. **That method is not built or tested here.**
- Nothing here tests real attempt footage from two camera positions. The footage needed is listed in `evaluation/jobs/OVERNIGHT_REPORT_4.md`.
- Synthetic warps of one photo share lighting, lens and wall; real sessions do not.
