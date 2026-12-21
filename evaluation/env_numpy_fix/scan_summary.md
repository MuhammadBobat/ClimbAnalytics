# Static scan for the elision pattern (scan_elision_patterns.py)

Candidate sites: a binary arithmetic/bitwise operator in a function whose operand is a bare local name that is read again later (or sits in a loop). A superset: array size and reference count are unknown statically. Per result folder, counting the folder's own scripts plus the project modules they import (transitively). Full list: `scan_elision_sites.csv`.

| result folder | own scripts | scripts incl. imported project modules | candidate sites in own scripts | candidate sites incl. imports | modules carrying most sites (incl. imports) |
|---|---|---|---|---|---|
| evaluation/0.5.4 | 2 | 2 | 81 | 81 | external_volume_sheet.py (44), blind_compare_b_c.py (37) |
| evaluation/0.5.4a | 0 | 0 | 0 | 0 |  |
| evaluation/0.5.4b | 3 | 6 | 16 | 39 | hold_detection.py (22), merge_test.py (7), colour_check.py (6), box_overlap.py (3) |
| evaluation/0.5.5 | 9 | 12 | 131 | 154 | volume_proposals.py (27), central_masks.py (27), labelled_sheets.py (25), hold_detection.py (22) |
| evaluation/2.2 | 1 | 2 | 34 | 57 | report_metrics.py (34), metrics.py (23) |
| evaluation/2.2b | 3 | 4 | 84 | 107 | make_overlay_clips.py (64), metrics.py (23), compare_com_models.py (19), frame_detail_table.py (1) |
| evaluation/2.2c | 5 | 7 | 200 | 242 | random_review.py (73), make_candidate_overlays.py (57), compare_com_candidates.py (55), metrics.py (23) |
| evaluation/3.1 | 0 | 0 | 0 | 0 |  |
| evaluation/3.2 | 3 | 5 | 34 | 129 | occlusion_handling.py (72), metrics.py (23), make_blind_sheets.py (22), run_gap_filling.py (12) |
| evaluation/3.3 | 2 | 4 | 49 | 144 | occlusion_handling.py (72), hide_and_fill.py (36), metrics.py (23), matched_context.py (13) |
| evaluation/5.1a | 6 | 8 | 45 | 140 | occlusion_handling.py (72), metrics.py (23), run_sweep.py (18), measure_noise.py (11) |
| evaluation/lock_rule | 14 | 15 | 197 | 200 | make_lists_and_sheets.py (66), compare_old_new.py (31), lock_common.py (25), simulate_gaps.py (16) |
| validation | 2 | 4 | 40 | 66 | analyze_occlusion_gaps.py (26), metrics.py (23), validate_vitpose.py (14), person_lock.py (3) |
| training | 10 | 11 | 62 | 62 | convert_coco_to_yolo_seg.py (15), csf_probe.py (13), audit_hold_data.py (13), build_combined_dataset.py (10) |

Sites per file (files with at least one):

| file | sites |
|---|---|
| evaluation/2.2c/random_review.py | 73 |
| occlusion_handling.py | 72 |
| evaluation/lock_rule/make_lists_and_sheets.py | 66 |
| evaluation/2.2b/make_overlay_clips.py | 64 |
| evaluation/2.2c/make_candidate_overlays.py | 57 |
| evaluation/2.2c/compare_com_candidates.py | 55 |
| evaluation/0.5.4/external_volume_sheet.py | 44 |
| evaluation/0.5.4/blind_compare_b_c.py | 37 |
| evaluation/3.3/hide_and_fill.py | 36 |
| evaluation/2.2/report_metrics.py | 34 |
| evaluation/lock_rule/compare_old_new.py | 31 |
| evaluation/0.5.5/central_masks.py | 27 |
| evaluation/0.5.5/volume_proposals.py | 27 |
| absolute_immobility.py | 26 |
| validation/analyze_occlusion_gaps.py | 26 |
| evaluation/0.5.5/labelled_sheets.py | 25 |
| evaluation/lock_rule/lock_common.py | 25 |
| metrics.py | 23 |
| evaluation/3.2/make_blind_sheets.py | 22 |
| hold_detection.py | 22 |
| evaluation/2.2b/compare_com_models.py | 19 |
| evaluation/0.5.5/colour_stats.py | 18 |
| evaluation/5.1a/run_sweep.py | 18 |
| state_classifier.py | 18 |
| evaluation/lock_rule/reference_track_sheet.py | 16 |
| evaluation/lock_rule/simulate_gaps.py | 16 |
| training/convert_coco_to_yolo_seg.py | 15 |
| validation/validate_vitpose.py | 14 |
| evaluation/3.3/matched_context.py | 13 |
| training/audit_hold_data.py | 13 |
| training/csf_probe.py | 13 |
| evaluation/0.5.5/check_volume_export.py | 12 |
| evaluation/0.5.5/compare_corrections.py | 12 |
| evaluation/3.2/run_gap_filling.py | 12 |
| evaluation/2.2c/compare_with_first_run.py | 11 |
| evaluation/5.1a/measure_noise.py | 11 |
| training/build_combined_dataset.py | 10 |
| evaluation/lock_rule/compare_gated_run.py | 9 |
| evaluation/lock_rule/select_setting.py | 9 |
| evaluation/5.1a/make_tables.py | 8 |
| evaluation/lock_rule/bytetrack_reference.py | 8 |
| evaluation/0.5.4b/merge_test.py | 7 |
| evaluation/lock_rule/cache_boxes.py | 7 |
| evaluation/0.5.4b/colour_check.py | 6 |
| evaluation/5.1a/common.py | 6 |
| evaluation/lock_rule/sweep_lock_rule.py | 6 |
| evaluation/0.5.5/volume_mask_check.py | 5 |
| training/train_hold_detector.py | 5 |
| evaluation/0.5.5/split_photos.py | 4 |
| evaluation/2.2c/score_review.py | 4 |
| evaluation/0.5.4b/box_overlap.py | 3 |
| evaluation/lock_rule/lock_manifest.py | 3 |
| person_lock.py | 3 |
| evaluation/5.1a/manifest.py | 2 |
| training/evaluate_arms.py | 2 |
| training/extract_annotation_frames.py | 2 |
| evaluation/0.5.5/convert_srgb.py | 1 |
| evaluation/2.2b/frame_detail_table.py | 1 |
| evaluation/lock_rule/run_manifest.py | 1 |
| training/calibrate_hold_colours.py | 1 |
| training/check_seg_labels.py | 1 |
| hold_colours_config.py | 0 |
| evaluation/3.2/score_blind_sheets.py | 0 |
| evaluation/5.1a/analyze.py | 0 |
| evaluation/lock_rule/check_window.py | 0 |
| evaluation/lock_rule/replay_check.py | 0 |
| training/own_photo_overlap.py | 0 |
