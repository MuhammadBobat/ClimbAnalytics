# Step 0.5.4a, Stage 2: three-arm training and test (2026-12-14/15)

All arms trained and were evaluated on the test photos once each. **No arm is
chosen here**, and no checkpoint was copied into `hold_detection_weights/`.

Settings: `DECISIONS.md` D-017b. Data: D-031, `training/manifest_0.5.4a.json`.
Jobs and actions: `run_log.md`. Source numbers: `test_A.csv`, `test_B.csv`,
`test_C.csv` (the tables below are generated from them, rounded to 3 places).

- **A**: own photos only (12 training photos), 2000 epochs.
- **B**: external train split plus own photos repeated 96 times, 100 epochs.
- **C**: external train split (100 epochs), then own photos (2000 epochs).

## Runs

| run | job | wall time, h | best epoch on validation |
|---|---|---|---|
| A | 26473478 | 0.915 | 853 of 2000 |
| B | 26473472 | 2.670 | 71 of 100 |
| C stage 1 | 26473475 | 1.803 | 23 of 100 |
| C stage 2 | 26473481 | 0.928 | 541 of 2000 |

All on NVIDIA L40S; Python 3.14.7, torch 2.11.0+cu130, ultralytics 8.4.108
(`pip_freeze.txt`). Each finished on its first job (exit 0): no resume, no
out-of-memory, no NaN stop. The follow-up jobs never ran. Evaluation: job
26473484, on CPU (`hold_eval.26473484.out`). "Best epoch" is worked out from each
run's `results.csv` with ultralytics' fitness weighting.

## Test set

5 own photos (IMG_2489, 2492, 2503, 2505, 2506): 407 `hold`, 19 `descent_hold`,
7 `volume` (the volumes are in 4 of the photos).

### Box

| class | test instances | arm | precision | recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|---|
| hold | 407 | A | 0.957 | 0.779 | 0.868 | 0.741 |
| hold | 407 | B | 0.984 | 0.775 | 0.910 | 0.790 |
| hold | 407 | C | 0.894 | 0.854 | 0.907 | 0.781 |
| descent_hold | 19 | A | 0.884 | 1.000 | 0.993 | 0.858 |
| descent_hold | 19 | B | 0.948 | 0.953 | 0.993 | 0.852 |
| descent_hold | 19 | C | 0.888 | 0.836 | 0.930 | 0.785 |
| volume | 7 | A | 0.477 | 0.429 | 0.452 | 0.355 |
| volume | 7 | B | 0.439 | 0.857 | 0.651 | 0.622 |
| volume | 7 | C | 0.497 | 0.848 | 0.635 | 0.612 |

### Mask

| class | test instances | arm | precision | recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|---|
| hold | 407 | A | 0.948 | 0.771 | 0.845 | 0.576 |
| hold | 407 | B | 0.978 | 0.769 | 0.878 | 0.598 |
| hold | 407 | C | 0.871 | 0.831 | 0.883 | 0.606 |
| descent_hold | 19 | A | 0.884 | 1.000 | 0.993 | 0.694 |
| descent_hold | 19 | B | 0.948 | 0.953 | 0.993 | 0.680 |
| descent_hold | 19 | C | 0.888 | 0.835 | 0.930 | 0.637 |
| volume | 7 | A | 0.478 | 0.429 | 0.428 | 0.264 |
| volume | 7 | B | 0.440 | 0.857 | 0.651 | 0.551 |
| volume | 7 | C | 0.497 | 0.847 | 0.635 | 0.422 |

## What these numbers cannot show

- One training run per arm, one seed: differences between arms may be within
  run-to-run variation, which was not measured.
- The test set is 5 photos from one gym. With 7 `volume` and 19 `descent_hold`
  instances, one detection more or less moves those figures a lot.
- Precision and recall are at the confidence threshold ultralytics picks for best
  F1 on the set being scored, not at a threshold fixed beforehand.
- Arms had very different numbers of optimiser steps (D-017b), so A against B or C
  is not a like-for-like training budget.
- Nothing here measures colour matching, other gyms, other camera angles or video
  frames.

## Where the checkpoints are

`training/checkpoints/{a,b,c1,c2}/weights/best.pt` on the author's Mac (not in
git). Arm C is `c2`. SHA-256 sums match the copies on the CSF and the
`checkpoint_sha256` column of the test tables.
