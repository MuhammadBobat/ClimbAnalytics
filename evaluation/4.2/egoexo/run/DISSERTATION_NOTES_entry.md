# Paste for docs/DISSERTATION_NOTES.md (Ego-Exo4D whole-take run preparation; rechecked 2026-12-24)

State of `docs/DISSERTATION_NOTES.md` at the recheck: the run-preparation entry of 2026-12-24 (commit `3cc697d`) is already in the file, directly above the D-062 entry. It was written before the author's answers, so two lines in it are now out of date. Do the two replacements below, then add the addendum under that entry. Nothing else in the entry changes.

## Replacements in the existing entry

1. In **Data and sample size**, replace "`tests/test_egoexo_run.py`, 12 tests" with "`tests/test_egoexo_run.py`, 17 tests after the addendum below".
2. In **References**, replace the sentence "The CSF facts used for partitions, modules and GPU limits come from `CSF3_GUIDE.md`, written for another project and read 2026-11-23: **unverified for this project**, to be re-checked on the live CSF pages." with "No CSF module or partition name is used from `CSF3_GUIDE.md` (written for another project); the names are placeholders until the author runs the read-only commands in `RUNBOOK.md` section H on the live CSF."

## Addendum to paste (after the "What it cannot show" and "References" lines of that entry)

- **Addendum 2026-12-24 (author's answers; `DECISIONS.md` D-061 item 12(i) to (iv), proposed; commit `05f9ac9`; still no video run, no result).**
  - **ViTPose-L hashes** recorded before the trial and logged in D-061: Hugging Face `usyd-community/vitpose-plus-large`, revision `e211df37...`, `model.safetensors` `8b249f74...` (full values in D-061 and `evaluation/4.2/egoexo/run/expected_hashes.json`). The staging script and the run stop if the staged weights differ; every take's `meta.json` and a run record carry them.
  - **Trial gate fixed and committed before the trial:** checks (a) to (d) with numbers (`RUNBOOK.md` section E, `trial_gate.py`). Trial = the 32 seeded takes plus one reference take already processed on the laptop; no group measure on trial takes; their outputs are reused by the full run.
    - (b) tolerance: median <= 0.010 and 95th percentile <= 0.050 laptop-box heights, boxes on the same frames within 1%. Basis: `evaluation/1.5/frozen_own_clips_comparison.csv` (own-clip run-to-run hip distance, medians 0.0022 to 0.0030, 95th percentile <= 0.0094), scaled up by about 3 and 5 for the change of hardware. **No literature source; not pre-registered as a test; exploratory check.**
    - (c) bounds: untracked share <= 0.020 and no untracked run over 20 frames, from `evaluation/1.5/REPORT.md` (tracked share 0.980 and 1.000, longest gap 8 and 0, 0 gaps over 20). Lock rejections per frame <= 0.0164 is **the author-reviewable choice of this session**: it equals the laptop whole-take output of the reference take (25 of 1,521 frames without a box), not a figure from the report.
  - **Cameras:** the three other exo cameras are deleted immediately after the fetch; only cam03 is copied to the CSF.
  - **Tests:** `tests/test_egoexo_run.py` has 17 synthetic tests (adds run record, hash guard, gate checks a to d). No real take, model or CSF job has been run.
  - **What it cannot show:** that the gate numbers are the right ones for the CSF hardware; they were fixed before any comparison and may fail for reasons unrelated to the pipeline.
