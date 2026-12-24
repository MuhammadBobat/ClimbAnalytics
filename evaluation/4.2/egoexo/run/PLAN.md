# PLAN: Ego-Exo4D whole-take run preparation (D-061, proposed). Prepared 2026-12-24. NOTHING HAS BEEN RUN ON VIDEO.

## What exists
| Task | Files (this folder unless stated) | State |
|---|---|---|
| 1 Take list | `build_take_list.py` | **Run on the metadata** (no video): 721 takes, 31 climbers, as the author's figures. Private lists in `~/lab22-data/run/`. |
| 2 Size check | `parse_dry_run.py`, `plan_batches.py`, RUNBOOK B | scripts tested on synthetic data; the dry run is the author's. |
| 3 Cluster staging | `staging/`, `slurm/egoexo_stage_*.sbatch` | not run. |
| 4 Trial | `choose_trial.py` (seed 20261224, committed first), `slurm/egoexo_trial.sbatch`, RUNBOOK D | list drawn (32 takes); job not submitted. |
| 5 Full run | `slurm/egoexo_run.sbatch`, `run_body.sh`, `process_chunk.py`, `postprocess_take.py`, `slurm/resubmit_failed.sh`; `validation/validate_vitpose.py --no-overlay` | `process_chunk.py` tested end to end with a stub in place of the models (resume, partial take, failure, offline guard); the real models were not run on any Ego-Exo4D data. |
| 6 Manifest | `build_manifest.py`, `slurm/egoexo_manifest.sbatch` | tested on synthetic keypoints. |
| 7 Runbook | `RUNBOOK.md` | go/no-go gate after the trial (section E). |
| 8 Estimates | below, `estimate.py` | provisional; final after the size check and trial. |
Tests: `tests/test_egoexo_run.py` (12), synthetic only; the 65 existing tests touching `validate_vitpose.py`, the lock and the known-groups code still pass.

## Design in one paragraph
Whole `cam03` takes (448 px) go through the frozen D-050 pipeline unchanged (`validate_vitpose.py --preset yolov8l-pose-gate0.5`, now with `--no-overlay`),
10 takes per model load, one GPU per array task, take by take with a `DONE` marker written last. Per take on CSF scratch: keypoints with confidence, lock
files, `perframe.csv` (lock tier and reason, D-030 occlusion flag of the 12 body joints, working CoM, male and female tables), `meta.json` (preset, YOLO hash,
video hash, frame counts). The climb window (D-058) and the usable piece (D-059) are applied afterwards to these whole-take outputs.

## Things that could not be known from the repo (stated, not assumed)
- The `lab22` manifest's column names (plan_batches.py looks for a path and a size column and prints the names if it cannot find them).
- Whether the CSF's miniforge module has Python 3.14 (CSF3_GUIDE.md says the default is 3.14.9; that guide was written for another project and read 2026-11-23).
- The CSF GPU's speed for this pipeline, the author's upload rate, the licence text (unread, gaps row 80), whether `lab22`'s `--uid-file` takes take UIDs exactly as `takes.json` writes them (the guide says take UIDs are accepted; the dry run will show a warning if not).
- That the four exo cameras of a take have similar sizes (assumed for the all-camera size below).
- The video frame rate of all takes (30 fps assumed; seen on the two smoke videos only).
- Whether the lock follows the climber on whole takes (D-050 was tested on two takes; the trial is the first whole-take test at scale).

## Provisional estimates (task 8). Ranges with their basis; every one is replaced after the size check and the trial
| Quantity | Range now | Basis | What is unknown |
|---|---|---|---|
| Frames | 671,643 | sum of `duration_sec` of the 721 takes (22,388 s, `takes.json`) x 30 fps | fps of every take |
| cam03 size | 0.50 to 1.07 GiB | the two smoke cam03 files: 23.9 kB/s (Minnesota, 774,176 B in 32.33 s) and 51.3 kB/s (Uniandes, 2,598,413 B in 50.70 s) x 22,388 s. Only one is the Uniandes family | the real sizes: `plan_batches.py` reads them from the manifest |
| Downloaded by lab22 (4 exo cameras) | 2.0 to 4.3 GiB | the row above x 4 cameras (all `frame_aligned_videos` of these takes list cam01 to cam04) | whether the cameras have similar sizes: the dry run gives the number |
| Batch size | probably 1 batch for the 689 non-trial takes | laptop free space 26 GiB on 2026-12-24 (df), minus the 10 GiB reserve and 1 GiB margin = 15 GiB budget, against the row above | free space changes; the real sizes |
| Transfer to the CSF | under 18 min at a floor of 1 MB/s for 1.07 GiB; 1.8 min at 10 MB/s | arithmetic on stated floors | the author's real upload rate: the trial copy measures it |
| GPU hours (one GPU, whole run) | **no lower bound known**; at most about 42 to 86 h IF the CSF GPU is no slower than the laptop | laptop MPS, frozen D-050 pipeline on the five own clips (`validation/output_full_frozen_d050/summary.csv`): 4.39, 4.43, 4.06, 3.69, 2.16 frames/s; 671,643 frames / 4.43 = 42 h, / 2.16 = 86 h | the CSF GPU's rate (the trial), the 448 px videos' cost, frames after a lost lock being cheaper, model-load overhead per mini-batch |
| Wall-clock | not given | GPU hours / 4 GPUs at once (a note from CSF3_GUIDE.md) plus queue time | queue time; the 4-GPU limit (a note, re-check) |
Own-clip rates are for 1080-px-class own footage on a Mac, so they are only a ceiling-style reference here, not a prediction.

## Limits of this preparation
The scripts were tested on synthetic data and stubs only. `stage_laptop_pack.sh`, the Slurm scripts and the rsync steps were syntax-checked (`bash -n`) but could not be run
(no CSF access, no key). The window rule (D-058) rests on six clips and is applied to takes it never saw; takes without a window are dropped from the manifest and counted.
