# Re-run comparison, NumPy 2.2.6 (old) against 2.3.2 (new)

ref = committed results; old/new = re-run of the current scripts in the old / new environment (`compare_runs.py` docstring). **old-vs-new isolates the NumPy change.** Every file is in `rerun_comparison.csv`; below, per item, the counts of files.

| item | files | old = new | old != new | ref = old | ref = new | missing in a run |
|---|---|---|---|---|---|---|
| 0.5.5 colour statistics (committed masks) | 6 | 6 | 0 | 6 | 6 | 0 |
| 0.5.5 central masks (arm B on 120 photos) | 122 | 122 | 0 | 122 | 122 | 0 |
| 0.5.5 volume proposals (arm B on 23 photos) | 72 | 72 | 0 | 72 | 72 | 0 |
| 0.5.5 compare_corrections | 3 | 3 | 0 | 3 | 3 | 0 |
| 0.5.5 check_volume_export | 3 | 3 | 0 | 3 | 3 | 0 |
| 0.5.5 volume_mask_check (no committed copy) | 2 | 2 | 0 | 0 | 0 | 0 |
| 0.5.5 split_photos (pHash + SIFT grouping) | 4 | 4 | 0 | 4 | 4 | 0 |
| 3.1 occlusion gaps (lock1, full, first run) | 18 | 15 | 3 | 9 | 9 | 0 |
| 2.2 CoM metrics report | 26 | 21 | 0 | 16 | 16 | 5 |
| 2.2b CoM model comparison | 29 | 27 | 2 | 19 | 19 | 0 |
| 2.2c CoM candidates | 30 | 27 | 3 | 20 | 20 | 0 |
| 3.2 gap filling (D-030 run) | 10 | 8 | 1 | 8 | 8 | 1 |
| 5.1a speed-profile sweep | 14 | 12 | 2 | 13 | 12 | 0 |
| 3.3 hide-and-fill | 10 | 9 | 1 | 9 | 9 | 0 |
| 3.3 matched context | 9 | 8 | 1 | 8 | 8 | 0 |

## Files where old and new differ (NumPy effect)

| item | file | old vs new |
|---|---|---|
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full_lock1/manifest.txt | differs: 3 lines; first line 34: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/manifest.txt | differs: 3 lines; first line 34: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output/manifest.txt | differs: 3 lines; first line 34: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2412/cov_overlay.mp4 | missing: ref |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2416/cov_overlay.mp4 | missing: ref |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2417/cov_overlay.mp4 | missing: ref |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/cov_overlay.mp4 | missing: ref |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2420/cov_overlay.mp4 | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/manifest.txt | differs: 3 lines; first line 39: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 2.2b CoM model comparison | evaluation/2.2b/output_full/manifest.txt | differs: 3 lines; first line 39: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 2.2c CoM candidates | evaluation/2.2c/output_full_lock1/manifest.txt | differs: 3 lines; first line 66: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/manifest.txt | differs: 3 lines; first line 69: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 2.2c CoM candidates | evaluation/2.2c/output_full_lock1_d030/manifest.txt | differs: 3 lines; first line 67: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 3.2 gap filling (D-030 run) | evaluation/3.2/output_full_lock1_d030/comparison_previous.md | missing: ref |
| 3.2 gap filling (D-030 run) | evaluation/3.2/output_full_lock1_d030/manifest.txt | differs: 3 lines; first line 29: 'transformers: 5.14.1' vs 'transformers: not installed' |
| 5.1a speed-profile sweep | evaluation/5.1a/output/raw_results.npz | differs: arrays ['sweep|pad8'] |
| 5.1a speed-profile sweep | evaluation/5.1a/output/run_info.json | differs: 1 of 17 values, max |diff| 1; first /seconds |
| 3.3 hide-and-fill | evaluation/3.3/output_full_lock1/manifest.txt | differs: 5 lines; first line 16: 'cut points: cutpoints.csv, written at 2026-12-21T15:34:07 (r' vs 'cut points: cutpoints.csv, written at 2026-12-21T15:34:15 (r' |
| 3.3 matched context | evaluation/3.3/output_matched_context_lock1/manifest.txt | differs: 5 lines; first line 15: 'cut points: cutpoints.csv, written at 2026-12-21T16:02:37 (r' vs 'cut points: cutpoints.csv, written at 2026-12-21T16:02:39 (r' |

## Files where the committed result differs from the old-environment re-run (not caused by the NumPy change)

| item | file | kind | ref vs old |
|---|---|---|---|
| 0.5.5 volume_mask_check (no committed copy) | evaluation/0.5.5/volume_masks.csv |  | missing: ref |
| 0.5.5 volume_mask_check (no committed copy) | evaluation/0.5.5/volume_masks.md |  | missing: ref |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full_lock1/manifest.txt | manifest/provenance | differs: 9 lines; first line 2: 'date: 2026-11-03' vs 'date: 2026-12-21' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/events.csv |  | differs: 559 vs 561 rows |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/frame_losses.csv |  | differs: 19 vs 18 rows |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/manifest.txt | manifest/provenance | differs: 27 lines; first line 2: 'date: 2026-10-28' vs 'date: 2026-12-21' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/report.md |  | differs: 119 lines; first line 28: '    plus 18 frame(s) excluded by list (not detector drops), ' vs '- IMG_2420.MOV: 5 event(s) total, 7 frame(s) excluded from j' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output_full/summary.csv |  | differs: 154 of 1725 cells, max |diff| 306; first row 59 col 11: '18' vs '0' |
| 3.1 occlusion gaps (lock1, full, first run) | evaluation/3.1/output/manifest.txt | manifest/provenance | differs: 27 lines; first line 2: 'date: 2026-10-28' vs 'date: 2026-12-21' |
| 3.1 occlusion gaps (lock1, full, first run) | validation/output_full/occlusion_gap_report.md |  | differs: 119 lines; first line 28: '    plus 18 frame(s) excluded by list (not detector drops), ' vs '- IMG_2420.MOV: 5 event(s) total, 7 frame(s) excluded from j' |
| 3.1 occlusion gaps (lock1, full, first run) | validation/output/occlusion_gap_report.md |  | differs: 42 lines; first line 20: '    <5 frames: 1 event(s) (0.067-0.067s), 0 touching a clip ' vs '    <5 frames: 1 event(s) (0.067-0.067s), 0 touching a clip ' |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2412/cov_overlay.mp4 |  | missing: re-run |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2416/cov_overlay.mp4 |  | missing: re-run |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2417/cov_overlay.mp4 |  | missing: re-run |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/com_speed.png |  | differs: 34505 pixels, max |diff| 255 |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/com_xy.png |  | differs: 20271 pixels, max |diff| 255 |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/cov_overlay.mp4 |  | missing: re-run |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/gap_timeline.png |  | differs: 7106 pixels, max |diff| 175 |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2419/joint_metrics.csv |  | differs: 125 of 209 cells, max |diff| 2.87e+04; first row 2 col 5: '18' vs '0' |
| 2.2 CoM metrics report | evaluation/2.2/output_full/IMG_2420/cov_overlay.mp4 |  | missing: re-run |
| 2.2 CoM metrics report | evaluation/2.2/output_full/summary.csv |  | differs: 6 of 72 cells, max |diff| 2.22e+04; first row 5 col 4: '825' vs '843' |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/IMG_2412/com_compare.png |  | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/IMG_2416/com_compare.png |  | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/IMG_2417/com_compare.png |  | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/IMG_2419/com_compare.png |  | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/IMG_2420/com_compare.png |  | missing: ref |
| 2.2b CoM model comparison | evaluation/2.2b/output_full_lock1/manifest.txt | manifest/provenance | differs: 7 lines; first line 2: 'date: 2026-11-03' vs 'date: 2026-12-21' |
| 2.2b CoM model comparison | evaluation/2.2b/output_full/IMG_2419/com_compare.png |  | differs: 19365 pixels, max |diff| 255 |
| 2.2b CoM model comparison | evaluation/2.2b/output_full/IMG_2419/frames.csv |  | differs: 234 of 14467 cells, max |diff| 0; first row 599 col 3: '' vs '1025.4650' |
| 2.2b CoM model comparison | evaluation/2.2b/output_full/manifest.txt | manifest/provenance | differs: 24 lines; first line 2: 'date: 2026-10-28' vs 'date: 2026-12-21' |
| 2.2b CoM model comparison | evaluation/2.2b/output_full/summary.csv |  | differs: 117 of 551 cells, max |diff| 18; first row 5 col 5: '18' vs '0' |
| 2.2c CoM candidates | evaluation/2.2c/output_full_lock1/manifest.txt | manifest/provenance | differs: 8 lines; first line 2: 'date: 2026-11-03' vs 'date: 2026-12-21' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/IMG_2412/frames.csv |  | differs: 10758 of 39545 cells, max |diff| 0.225; first row 2 col 8: '886.8138' vs '886.8094' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/IMG_2416/frames.csv |  | differs: 13243 of 50490 cells, max |diff| 0.16; first row 2 col 8: '918.7130' vs '918.7107' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/IMG_2417/frames.csv |  | differs: 14643 of 53955 cells, max |diff| 0.194; first row 2 col 9: '1380.1132' vs '1380.1379' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/IMG_2419/frames.csv |  | differs: 900 of 46805 cells, max |diff| 0; first row 599 col 3: '' vs '69.1513' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/IMG_2420/frames.csv |  | differs: 36311 of 133210 cells, max |diff| 0.37; first row 2 col 8: '328.4548' vs '328.4509' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/loco_trunk_weight.csv |  | differs: 23 of 48 cells, max |diff| 15; first row 2 col 2: '0.749346' vs '0.749461' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/manifest.txt | manifest/provenance | differs: 31 lines; first line 2: 'date: 2026-11-01' vs 'date: 2026-12-21' |
| 2.2c CoM candidates | evaluation/2.2c/output_full/summary.csv |  | differs: 1120 of 3476 cells, max |diff| 2.22e+04; first row 5 col 4: '18' vs '0' |
| 2.2c CoM candidates | evaluation/2.2c/output_full_lock1_d030/manifest.txt | manifest/provenance | differs: 7 lines; first line 2: 'date: 2026-11-26' vs 'date: 2026-12-21' |
| 3.2 gap filling (D-030 run) | evaluation/3.2/output_full_lock1_d030/comparison_previous.md |  | missing: re-run |
| 3.2 gap filling (D-030 run) | evaluation/3.2/output_full_lock1_d030/manifest.txt | manifest/provenance | differs: 3 lines; first line 2: 'date: 2026-11-25' vs 'date: 2026-12-21' |
| 5.1a speed-profile sweep | evaluation/5.1a/output/run_info.json | manifest/provenance | differs: 1 of 17 values, max |diff| 29; first /seconds |
| 3.3 hide-and-fill | evaluation/3.3/output_full_lock1/manifest.txt | manifest/provenance | differs: 4 lines; first line 2: 'date: 2026-11-25' vs 'date: 2026-12-21' |
| 3.3 matched context | evaluation/3.3/output_matched_context_lock1/manifest.txt | manifest/provenance | differs: 4 lines; first line 2: 'date: 2026-11-25' vs 'date: 2026-12-21' |
