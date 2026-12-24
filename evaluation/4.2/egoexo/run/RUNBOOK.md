# RUNBOOK: Ego-Exo4D whole-take run (D-061). Written 2026-12-24; automated route added the same day on the author's instruction (D-061 item 13).

## 0. AUTOMATED ROUTE (the manual sections A to H below stay as the fallback and as the record of what each step does)
The author does two things: (1) logs in to the CSF once (`ssh csf3`, config in `staging/ssh_config_snippet.txt`) and leaves that window open; (2) starts the laptop driver once:
`caffeinate -i bash ~/Desktop/University/ClimbAnalytics/evaluation/4.2/egoexo/run/run_laptop_driver.sh`   (pause: `touch ~/lab22-data/run/driver/STOP`; resume: remove it and start again; progress: `~/lab22-data/run/driver/progress.log`).
- **The driver** (`run_laptop_driver.sh`, resumable by markers) does the size dry runs (stops on a bad part or file count, or if less than 10 GiB would stay free), then the trial batch FIRST, then every planned batch: fetch (named part only, exo view), delete the three other cameras at once, rsync cam03 to the CSF, CSF-side hash check, delete the laptop copy. It reads the Lab22 key into one subshell only and never prints it; the CSF is reached only through the open ControlMaster socket and it stops with a message if no session is open (it never logs in).
- **The assistant** (over the same open session; it never runs lab22, never reads the key, never authenticates, never prints the environment, never touches the author's other CSF project): RUNBOOK H read-only checks (done 2026-12-24; values in `slurm/csf_env.sh`), staging (environment, weights, hash checks), the trial job, `trial_gate.py` against section E, at most two resubmissions of a failed task, the manifest builder, counts-only reports.
- **Pre-authorised by the author (2026-12-24):** if EVERY gate check (a) to (d) of section E passes, the full run is submitted without waiting for a separate "go"; if ANY check fails, nothing is submitted and the failure is reported. **No gate number is changed after seeing a result.** Before the submission the author's GPU limits (sacctmgr) and the estimated GPU hours are reported.
- Confirmed on the live CSF (read-only commands, 2026-12-24): Python module `apps/binapps/conda/miniforge3/26.9.4-0` (Python 3.14.9); partitions `serial` (CPU) and `gpuL` (L40S, 4 per node, 4-day limit); the GPU account's QOS allows 4 GPUs at once in total, so arrays use `%4`; `-G 1` validated with `sbatch --test-only`. The Slurm account names are in `$EGO/site.env` on the CSF only (not in the repo). All submissions go through `slurm/csf_submit.sh cpu|gpu`.

## Manual route (fallback)
```bash
R=~/Desktop/University/ClimbAnalytics/evaluation/4.2/egoexo/run
V=~/lab22-data/egoexo4d_video          # one video folder for all batches (the metadata folder ~/lab22-data/egoexo4d is not touched)
P=~/lab22-data/run
export CSF=USERNAME@csf3.itservices.manchester.ac.uk   # the author's login (not stored anywhere)
```

## A. Lists (done by the assistant, metadata only; counts: 721 takes, 31 climbers)
`$P/takes_721.txt` (all), `$P/trial_uids.txt` (32 takes, seed 20261224, committed d2b1292 before the draw), `$P/takes_meta.csv`, and for the trial itself `$P/trial_run_uids.txt` / `$P/trial_names.txt` / `$P/reference_name.txt`: the 32 seeded takes **plus one reference take** (33 takes) that was already processed on the laptop with the D-050 configuration, so that gate check (b) can compare. The trial takes are takes of the 721: their outputs are kept and reused by the full run (it skips takes with a DONE marker; `plan_batches.py --exclude trial_run_uids.txt` leaves all 33 out).
NO group measure and no known-groups manifest is computed on trial takes (the trial scripts print pooled counts only; `egoexo_manifest.sbatch` refuses TAG=trial).

## B. Size check (author; no dataset file is fetched)
```bash
source ~/lab22-venv/bin/activate; export LAB22_API_KEY="$(cat ~/.lab22-key)"
mkdir -p $P/dry
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/takes_721.txt --dry-run --json > $P/dry/all721.json 2> $P/dry/all721.txt
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/trial_run_uids.txt --dry-run --json > $P/dry/trial.json 2> $P/dry/trial.txt
python3 -I $R/parse_dry_run.py $P/dry/all721.json --stderr $P/dry/all721.txt --expect-takes 721 --cams 4
python3 -I $R/parse_dry_run.py $P/dry/trial.json  --stderr $P/dry/trial.txt  --expect-takes 33  --cams 4
python3 -I $R/plan_batches.py --manifest $V/.lab22/manifest.csv.gz --takes-meta $P/takes_meta.csv --out-dir $P/batches --exclude $P/trial_run_uids.txt
```
Named part only (`downscaled_takes/448`), `--views exo` (the narrowest the filters allow: no per-camera filter exists, so all 4 exo cameras of a take are fetched
and 3 are deleted before the copy). Never `default`, `all`, `--delete`, `--force`, `--refresh-manifest`. Stop if `parse_dry_run.py` prints STOP, or if
`plan_batches.py` cannot find the manifest columns (it prints their names; send those, not data). Keep at least 10 GiB free on the laptop (`plan_batches.py` sizes batches for it).

## C. Cluster staging (author, from the laptop; nothing is run on the login node except ls/rsync/sbatch)
```bash
python3 -I $R/make_trial_run_list.py $P ~/lab22-data/check_takes.txt      # (already made: trial_run_uids.txt, trial_names.txt, reference_name.txt)
bash $R/staging/stage_laptop_pack.sh        # wheelhouse for Linux x86_64 / Python 3.14, code.tar (committed code), hash lists; checks the YOLO hash against D-050
ssh $CSF 'umask 077; mkdir -p ~/scratch/egoexo_pilot/{stage,logs,lists,data,pose}; chmod 700 ~/scratch/egoexo_pilot'
rsync -rlvz --partial ~/lab22-data/run/stage/ $CSF:scratch/egoexo_pilot/stage/
rsync -vz $P/takes_meta.csv $P/trial_names.txt $P/reference_name.txt $CSF:scratch/egoexo_pilot/lists/
rsync -vz ~/lab22-data/exp/pose/A_vit/uniandes.csv $CSF:scratch/egoexo_pilot/lists/reference_laptop_keypoints.csv   # the reference take's laptop keypoints (D-050 configuration, E1 'A_vit')
ssh $CSF
  cd ~/scratch/egoexo_pilot
  # FIRST run section H (read-only) and set CONDA_MODULE in stage/csf_env.sh; give -p <names> on every sbatch below (the scripts hold UNSET placeholders)
  sbatch -p $CPUP stage/slurm/egoexo_stage_verify.sbatch          # hashes of code, wheels, weights; YOLO pinned to D-050.  Read logs/egoexo_stage_verify.*.out: PASS
  sbatch -p $CPUP stage/slurm/egoexo_stage_install.sbatch         # venv from the wheelhouse (no network), code unpacked, weights linked
  sbatch -p $GPUP stage/slurm/egoexo_stage_check.sbatch           # one GPU job on a NOISE image: versions, NumPy 2.3.2, the D-038 fault test, CUDA, offline model load
```
`~/venvs/climbanalytics-np232` is not changed (pip only reads it). The wheelhouse exists because a macOS venv cannot run on Linux.
`$CPUP` / `$GPUP` = the partition names found in section H (set them in the ssh shell: `CPUP=...; GPUP=...`). Nothing in these scripts is assumed from `CSF3_GUIDE.md`.
If `install` stops because the module's Python is not 3.14, stop and tell the assistant (a different wheelhouse is needed; that is a new decision).

## D. Trial batch (33 takes: 32 seeded + the reference take), fetched, copied in one batch, laptop copy deleted
**Camera rule (author, 2026-12-24): after fetching all four exo cameras, delete the other three IMMEDIATELY; only cam03 is copied to the CSF.** The delete step is chained to the download with `&&` below, before anything else touches the folder (a later `lab22 download` of the same takes would fetch the deleted cameras again; the batch's take folders are removed after the verified copy).
```bash
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/trial_run_uids.txt -y && \
 python3 -I $R/make_batch_manifest.py --video-dir $V --names $P/trial_names.txt --batch trial --delete-other-cameras     # fetches 4 cameras, then at once deletes cam01/02/04, keeps and hashes cam03
echo "exit $?"
cut -c67- $P/transfer/trial.sha256 > $P/transfer/trial.files
rsync -rlvz -n --files-from=$P/transfer/trial.files $V/ $CSF:scratch/egoexo_pilot/data/trial/        # dry run first
rsync -rlvz    --files-from=$P/transfer/trial.files $V/ $CSF:scratch/egoexo_pilot/data/trial/        # NOTE the "bytes/sec" and seconds it prints
rsync -vz $P/transfer/trial.sha256 $CSF:scratch/egoexo_pilot/lists/trial.sha256
ssh $CSF "cd ~/scratch/egoexo_pilot && BATCH=trial sbatch -p $CPUP stage/slurm/egoexo_batch_verify.sbatch"   # log must end BATCH VERIFIED
python3 -I $R/delete_laptop_batch.py --video-dir $V --names $P/trial_names.txt --batch trial --verified                     # only after BATCH VERIFIED
ssh $CSF "cd ~/scratch/egoexo_pilot && sbatch -p $GPUP code/evaluation/4.2/egoexo/run/slurm/egoexo_trial.sbatch"
```
The trial log (`logs/egoexo_trial.<id>.out`) ends with the pooled counts-only summary and the four gate checks (section E). No manifest, window count per group or other group measure is made on trial takes.

## E. GO / NO-GO gate: explicit pass checks, FIXED AND COMMITTED BEFORE THE TRIAL RUNS (`trial_gate.py` prints each; the go decision stays the author's)
Not pre-registered in the dissertation sense (the trial is a QC step, not a headline result); fixed before the trial so they are not chosen after seeing it. Any change after the trial is marked "not pre-registered".
- **(a) Every trial take has all output files:** keypoints.csv, flags.csv, lock.csv, lock_frames.csv, perframe.csv, meta.json, DONE; and perframe.csv and lock_frames.csv have one row per video frame. Pass = 0 takes with a gap (33 of 33 complete).
- **(b) One take already processed on the laptop is re-run on the CSF and agrees.** The reference take (cam03, 1,521 frames; laptop result `exp/pose/A_vit`, D-050 configuration, E1). Tolerances, stated before any comparison: same number of video frames; boxes on the same frames within 1% of frames (15 of 1,521); over frames and joints where both runs have confidence >= 0.5, the distance in laptop box heights has **median <= 0.010 and 95th percentile <= 0.050**. Basis: D-050's own-clip comparison of two runs of the same configuration gave a median 0.002 to 0.003 and a 95th percentile of at most 0.0094 (`evaluation/1.5/frozen_own_clips_comparison.csv`); the tolerance is about 3x that median and 5x that 95th percentile because this comparison crosses hardware (Apple MPS vs NVIDIA) and uses all 17 joints. No literature source.
- **(c) Share of untracked frames and lock rejections no worse than the earlier results, pooled over the trial takes, whole takes.** Earlier numbers (reports): tracked share 0.980 (Uniandes climb window), 1.000 (Minnesota); longest gap 8 and 0 frames; gaps over 20 frames: 0 on both; switch flags 0 (`evaluation/1.5/REPORT.md`); whole-take laptop value for the reference take: 25 of 1,521 frames without a box = 0.0164; D-050 own clips: 0 lock rejections and 0 untracked frames in 5,866 frames. **Pass = untracked share <= 0.020; no take with an untracked run longer than 20 frames; lock-rejection rows per frame <= 0.0164** (my choice: the own clips have no other person in view, so the worst earlier whole-take untracked share is the bound). Identity switches cannot be counted without labels: not checked.
- **(d) Hashes match:** the CSF stage-verify job PASS (code, wheels, weights); every trial take's video hash equals the laptop's `trial.sha256`; the reference take's video hash equals the laptop file's (`expected_hashes.json`, from `smoke_summary.csv`); every take's meta.json holds the D-050 preset, the YOLO hash (D-050) and the three ViTPose-L file hashes logged in D-061 before the trial; the weight files re-hashed on the CSF equal `expected_hashes.json`.
Also required before "go" (not hash or numeric checks): the verify job said BATCH VERIFIED and the laptop copy was deleted; laptop free space is still at least 10 GiB; no frame-bearing file in the outputs (`find ~/scratch/egoexo_pilot/pose \( -name '*.mp4' -o -name '*.png' -o -name '*.jpg' \) | wc -l` is 0); timings measured and `estimate.py` run (F0), GPU hours acceptable to the author.
**Go** = the author writes "go". Any check FAIL or anything else = no-go; fix or stop. Nothing in F is submitted before that.

## F. Full run (after "go" only)
F0. Estimates from the trial:
```bash
python3 -I $R/estimate.py --takes-meta $P/takes_meta.csv --dry-run-json $P/dry/all721.json --cam03-gib <from plan_batches> --trial-fps-lo <a> --trial-fps-hi <b> \
        --overhead-s-per-minibatch <c> --transfer-mb-s-lo <d> --transfer-mb-s-hi <e>
```
F1. For each batch file `$P/batches/batch_NN.txt` (NN = 01...; the trial takes are excluded, they are already run), in turn:
```bash
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/batches/batch_NN.txt --dry-run     # size again; then the real run, with the cameras deleted at once:
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/batches/batch_NN.txt -y && \
 python3 -I $R/make_batch_manifest.py --video-dir $V --names $P/batches/batch_NN_names.txt --batch batch_NN --delete-other-cameras   # only cam03 is kept and copied
cut -c67- $P/transfer/batch_NN.sha256 > $P/transfer/batch_NN.files
rsync -rlvz --files-from=$P/transfer/batch_NN.files $V/ $CSF:scratch/egoexo_pilot/data/batch_NN/
rsync -vz $P/transfer/batch_NN.sha256 $P/batches/batch_NN_names.txt $CSF:scratch/egoexo_pilot/lists/      # the names file is used as lists/batch_NN_names.txt
ssh $CSF 'cd ~/scratch/egoexo_pilot && BATCH=batch_NN sbatch -p $CPUP stage/slurm/egoexo_batch_verify.sbatch'
python3 -I $R/delete_laptop_batch.py --video-dir $V --names $P/batches/batch_NN_names.txt --batch batch_NN --verified
ssh $CSF 'cd ~/scratch/egoexo_pilot && BATCH=batch_NN NCHUNK=8 sbatch -p $GPUP --array=1-8%4 code/evaluation/4.2/egoexo/run/slurm/egoexo_run.sbatch'     # K from the trial timing
```
F2. When the array ends: `ssh $CSF 'cd ~/scratch/egoexo_pilot && code/evaluation/4.2/egoexo/run/slurm/resubmit_failed.sh <ARRAY_JOB_ID> batch_NN 8'`
(each task is resubmitted at most twice; the script lists any it will not resubmit; pass `-p <gpu partition>` and e.g. `-t 2-0` after the 3 arguments; the `-p` is required: the scripts hold UNSET placeholders).
F3. After all batches: `sbatch -p $CPUP .../egoexo_manifest.sbatch` (manifest and window status on the CSF, private). Applying D-059 and running `known_groups_eval.py` is NOT part of this runbook.
Re-run any command after an interruption: it resumes (lab22 skips finished files; the job skips takes with a DONE marker).

## H. READ-ONLY checks of the live CSF (author, login node; nothing is loaded, submitted or changed). Paste back the output; the assistant then fixes the names.
```bash
module avail 2>&1 | grep -i -E 'conda|python|miniforge'            # names of the Python / conda modules (Lmod writes to stderr)
module show <one name from above> 2>&1 | head -40                   # prints what the module would set (incl. its Python); does NOT load it
sinfo -h -o '%P|%G|%l|%D|%c|%m' | sort -u                           # every partition: GRES (GPU type and count), time limit, nodes, cores, memory
sinfo -h -o '%P|%G' | grep -i gpu | sort -u                         # the GPU partitions only
scontrol show partition 2>&1 | grep -E 'PartitionName|AllowGroups|AllowAccounts|MaxTime|TRES'
sacctmgr -n -P show assoc user=$USER format=account,partition,qos 2>&1 | head -20     # what your account may submit to
sacctmgr -n -P show qos format=name,maxtrespu,maxwall 2>&1 | head -20                 # per-user GPU limits (the "4 GPUs" in CSF3_GUIDE.md is unconfirmed)
```
Then: set `CONDA_MODULE` in `~/scratch/egoexo_pilot/stage/csf_env.sh` to the module whose Python is 3.14, and `CPUP` / `GPUP` in your shell. The GPU request in the scripts is `-G 1`; if `sinfo` shows the GRES as `gpu:<type>:N`, send the output (a `--gres=gpu:1` form may be needed). The `4 GPUs at once` cap in `%4` is likewise unconfirmed: use the qos output.

## G. Deletion
Laptop copies are deleted after every verified copy (D-061). When the licence ends or the dissertation is marked, delete: `rm -rf ~/lab22-data/egoexo4d ~/lab22-data/egoexo4d_video ~/lab22-data/run ~/lab22-data/smoke ~/lab22-data/exp`
(check the folder list first) and on the CSF `rm -rf ~/scratch/egoexo_pilot/{data,pose,lists}` plus the manifests and window status files.
