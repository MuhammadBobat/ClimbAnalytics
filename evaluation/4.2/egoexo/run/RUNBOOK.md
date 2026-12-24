# RUNBOOK: Ego-Exo4D whole-take run (D-061). NOT STARTED. Written 2026-12-24.

The author runs every `lab22` and `rsync`/`ssh` command and keeps the SSH session open. The assistant runs none of them, reads no key, prints no
environment. **The full run (section F) starts only when the author says go after the trial gate (section E) passes.**
Private files live in `~/lab22-data/run/` (mode 700; not in the repo, Desktop, Documents, Library or iCloud). Names below: `R` = the scripts folder.

```bash
R=~/Desktop/University/ClimbAnalytics/evaluation/4.2/egoexo/run
V=~/lab22-data/egoexo4d_video          # one video folder for all batches (the metadata folder ~/lab22-data/egoexo4d is not touched)
P=~/lab22-data/run
export CSF=USERNAME@csf3.itservices.manchester.ac.uk   # the author's login (not stored anywhere)
```

## A. Lists (done by the assistant, metadata only; counts: 721 takes, 31 climbers)
`$P/takes_721.txt` (all), `$P/trial_uids.txt` (32 takes, seed 20261224, committed d2b1292 before the draw), `$P/takes_meta.csv`, `$P/trial_names.txt`.

## B. Size check (author; no dataset file is fetched)
```bash
source ~/lab22-venv/bin/activate; export LAB22_API_KEY="$(cat ~/.lab22-key)"
mkdir -p $P/dry
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/takes_721.txt --dry-run --json > $P/dry/all721.json 2> $P/dry/all721.txt
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/trial_uids.txt --dry-run --json > $P/dry/trial.json 2> $P/dry/trial.txt
python3 -I $R/parse_dry_run.py $P/dry/all721.json --stderr $P/dry/all721.txt --expect-takes 721 --cams 4
python3 -I $R/parse_dry_run.py $P/dry/trial.json  --stderr $P/dry/trial.txt  --expect-takes 32  --cams 4
python3 -I $R/plan_batches.py --manifest $V/.lab22/manifest.csv.gz --takes-meta $P/takes_meta.csv --out-dir $P/batches --exclude $P/trial_uids.txt
```
Named part only (`downscaled_takes/448`), `--views exo` (the narrowest the filters allow: no per-camera filter exists, so all 4 exo cameras of a take are fetched
and 3 are deleted before the copy). Never `default`, `all`, `--delete`, `--force`, `--refresh-manifest`. Stop if `parse_dry_run.py` prints STOP, or if
`plan_batches.py` cannot find the manifest columns (it prints their names; send those, not data). Keep at least 10 GiB free on the laptop (`plan_batches.py` sizes batches for it).

## C. Cluster staging (author, from the laptop; nothing is run on the login node except ls/rsync/sbatch)
```bash
python3 -I $R/make_lists.py --meta $P/takes_meta.csv --uids $P/trial_uids.txt --out $P/trial_names.txt      # (already made)
bash $R/staging/stage_laptop_pack.sh        # wheelhouse for Linux x86_64 / Python 3.14, code.tar (committed code), hash lists; checks the YOLO hash against D-050
ssh $CSF 'umask 077; mkdir -p ~/scratch/egoexo_pilot/{stage,logs,lists,data,pose}; chmod 700 ~/scratch/egoexo_pilot'
rsync -rlvz --partial ~/lab22-data/run/stage/ $CSF:scratch/egoexo_pilot/stage/
rsync -vz $P/takes_meta.csv $P/trial_names.txt $CSF:scratch/egoexo_pilot/lists/
ssh $CSF
  cd ~/scratch/egoexo_pilot
  sbatch stage/slurm/egoexo_stage_verify.sbatch          # hashes of code, wheels, weights; YOLO pinned to D-050.  Read logs/egoexo_stage_verify.*.out: PASS
  sbatch stage/slurm/egoexo_stage_install.sbatch         # venv from the wheelhouse (no network), code unpacked, weights linked
  sbatch stage/slurm/egoexo_stage_check.sbatch           # one GPU job on a NOISE image: versions, NumPy 2.3.2, the D-038 fault test, CUDA, offline model load
```
`~/venvs/climbanalytics-np232` is not changed (pip only reads it). The wheelhouse exists because a macOS venv cannot run on Linux.
If `install` stops because the module's Python is not 3.14, stop and tell the assistant (a different wheelhouse is needed; that is a new decision).

## D. Trial batch (32 takes), fetched, copied in one batch, laptop copy deleted
```bash
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/trial_uids.txt -y ; echo "exit $?"     # 0 = done
python3 -I $R/make_batch_manifest.py --video-dir $V --names $P/trial_names.txt --batch trial --delete-other-cameras         # keeps cam03, hashes it
cut -c67- $P/transfer/trial.sha256 > $P/transfer/trial.files
rsync -rlvz -n --files-from=$P/transfer/trial.files $V/ $CSF:scratch/egoexo_pilot/data/trial/        # dry run first
rsync -rlvz    --files-from=$P/transfer/trial.files $V/ $CSF:scratch/egoexo_pilot/data/trial/        # NOTE the "bytes/sec" and seconds it prints
rsync -vz $P/transfer/trial.sha256 $CSF:scratch/egoexo_pilot/lists/trial.sha256
ssh $CSF 'cd ~/scratch/egoexo_pilot && BATCH=trial sbatch stage/slurm/egoexo_batch_verify.sbatch'   # log must end BATCH VERIFIED
python3 -I $R/delete_laptop_batch.py --video-dir $V --names $P/trial_names.txt --batch trial --verified                     # only after BATCH VERIFIED
ssh $CSF 'cd ~/scratch/egoexo_pilot && sbatch code/evaluation/4.2/egoexo/run/slurm/egoexo_trial.sbatch'
```
The trial log (`logs/egoexo_trial.<id>.out`) ends with the counts-only summary. To build the trial manifest too:
`ssh $CSF 'cd ~/scratch/egoexo_pilot && TAG=trial NAMES=lists/trial_names.txt sbatch code/evaluation/4.2/egoexo/run/slurm/egoexo_manifest.sbatch'`.

## E. GO / NO-GO gate (the author decides; the assistant proposes these checks and invents no threshold)
1. All 32 takes DONE (or every failure explained); `summarise_run.py` says `run_info check ... ok` (preset yolov8l-pose-gate0.5 and the D-050 YOLO hash in every take).
2. Verify passed (BATCH VERIFIED) and the laptop copy was deleted; laptop free space is still at least 10 GiB.
3. No frame-bearing file on the CSF outputs: `find ~/scratch/egoexo_pilot/pose \( -name '*.mp4' -o -name '*.png' -o -name '*.jpg' \) | wc -l` is 0.
4. Counts per group in the summary read sensibly: detection share, lock-accepted share, takes where the lock accepted under half the frames, windows found
   vs undetermined (trial manifest). **These are shown, not judged by the assistant**; the Uniandes smoke test lost the climber under the old lock (D-050 is the fix; the trial is its first whole-take test).
5. Timings measured: run `estimate.py` with the trial's frames/s, the mini-batch overhead and the rsync rate (RUNBOOK F0). The GPU-hours range is within what the author accepts.
6. Re-check `partitions`/GPU limits on the live CSF page (the facts in `CSF3_GUIDE.md` were read 2026-11-23 for another project).
**Go** = the author writes "go". Anything else = no-go; fix or stop. Nothing in F is submitted before that.

## F. Full run (after "go" only)
F0. Estimates from the trial:
```bash
python3 -I $R/estimate.py --takes-meta $P/takes_meta.csv --dry-run-json $P/dry/all721.json --cam03-gib <from plan_batches> --trial-fps-lo <a> --trial-fps-hi <b> \
        --overhead-s-per-minibatch <c> --transfer-mb-s-lo <d> --transfer-mb-s-hi <e>
```
F1. For each batch file `$P/batches/batch_NN.txt` (NN = 01...; the trial takes are excluded, they are already run), in turn:
```bash
lab22 download egoexo4d -o $V --parts downscaled_takes/448 --views exo --uid-file $P/batches/batch_NN.txt --dry-run     # size again, then without --dry-run and with -y
python3 -I $R/make_batch_manifest.py --video-dir $V --names $P/batches/batch_NN_names.txt --batch batch_NN --delete-other-cameras
cut -c67- $P/transfer/batch_NN.sha256 > $P/transfer/batch_NN.files
rsync -rlvz --files-from=$P/transfer/batch_NN.files $V/ $CSF:scratch/egoexo_pilot/data/batch_NN/
rsync -vz $P/transfer/batch_NN.sha256 $P/batches/batch_NN_names.txt $CSF:scratch/egoexo_pilot/lists/      # the names file is used as lists/batch_NN_names.txt
ssh $CSF 'cd ~/scratch/egoexo_pilot && BATCH=batch_NN sbatch stage/slurm/egoexo_batch_verify.sbatch'
python3 -I $R/delete_laptop_batch.py --video-dir $V --names $P/batches/batch_NN_names.txt --batch batch_NN --verified
ssh $CSF 'cd ~/scratch/egoexo_pilot && BATCH=batch_NN NCHUNK=8 sbatch --array=1-8%4 code/evaluation/4.2/egoexo/run/slurm/egoexo_run.sbatch'     # K from the trial timing
```
F2. When the array ends: `ssh $CSF 'cd ~/scratch/egoexo_pilot && code/evaluation/4.2/egoexo/run/slurm/resubmit_failed.sh <ARRAY_JOB_ID> batch_NN 8'`
(each task is resubmitted at most twice; the script lists any it will not resubmit; pass e.g. `-t 2-0` after the 3 arguments for a longer limit).
F3. After all batches: `sbatch .../egoexo_manifest.sbatch` (manifest and window status on the CSF, private). Applying D-059 and running `known_groups_eval.py` is NOT part of this runbook.
Re-run any command after an interruption: it resumes (lab22 skips finished files; the job skips takes with a DONE marker).

## G. Deletion
Laptop copies are deleted after every verified copy (D-061). When the licence ends or the dissertation is marked, delete: `rm -rf ~/lab22-data/egoexo4d ~/lab22-data/egoexo4d_video ~/lab22-data/run ~/lab22-data/smoke ~/lab22-data/exp`
(check the folder list first) and on the CSF `rm -rf ~/scratch/egoexo_pilot/{data,pose,lists}` plus the manifests and window status files.
