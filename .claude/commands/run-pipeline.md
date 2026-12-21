---
description: Run the full pipeline on all clips in footage/test and write the tables to a new dated folder
argument-hint: [optional: lock rule or note]
---
Run the existing pipeline end to end on every clip in `footage/test/` and write the tables. Exploratory run: nothing here is a headline result. Optional note from the user: $ARGUMENTS

1. Environment: `~/venvs/climbanalytics-np232/bin/python` (NumPy 2.3.2, D-038). Record the git HEAD, `git status --short`, the package versions and the SHA-256 of each clip in `manifest.txt`.
2. Output goes to a **new** folder `evaluation/pipeline_runs/<YYYY-MM-DD_HHMM>/`. Never overwrite or delete any committed output or any `validation/output*` folder; if a stage would write into one, point it at the new folder with its output option, or stop and say which stage cannot.
3. Stages, in this order, each as the repo already runs it (read the stage's own script header and `evaluation/env_numpy_fix/items.json` for the exact command line and settings; use the recorded settings, change none):
   pose estimation with the gated person lock (`validation/validate_vitpose.py`) -> occlusion gap report (`validation/analyze_occlusion_gaps.py`) -> gap filling (`evaluation/3.2/run_gap_filling.py`, D-030) -> centre-of-mass candidates (`evaluation/2.2c/compare_com_candidates.py`) -> four-state classifier (`state_classifier.py`, D-035/D-036) -> absolute immobility (`absolute_immobility.py`) -> smoothness / speed profile tables (`evaluation/5.1a` scripts).
   If a stage script does not take an output option or an input folder, wrap it without editing it, or note the gap and skip the stages after it.
4. Pose estimation takes minutes per clip on the Mac (mps); run long stages in the background and check them, not in a loop.
5. Write the tables into the run folder: `summary_per_clip.csv` / `.md` (one row per clip: frames, pose coverage, gaps, state fractions, absolute immobility, LDLJ/SPARC as the repo defines them), plus each stage's own output. A number that a stage did not produce is written "not produced", never filled in.
6. Compare against the committed results for the same clips (`evaluation/*/output_full*`) with `evaluation/env_numpy_fix/compare_runs.py`, and list every file that differs and by how much. Differences are reported, not explained away; explain only what you have reproduced.
7. Update the notes (exploratory label), commit the run folder's small files by name (no videos or images; hooks enforce), no co-author or session line, `git fetch` before pushing.
8. Report in one screen: **Done** / **Decided and logged** / **Needs me** (at most three items).
