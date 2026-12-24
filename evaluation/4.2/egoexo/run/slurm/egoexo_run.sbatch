#!/bin/bash --login
#SBATCH -J egoexo_run
#SBATCH -p gpuL
#SBATCH -G 1
#SBATCH -n 1
#SBATCH -c 8
#SBATCH -t 1-0
#SBATCH -o logs/%x.%A_%a.out
# FULL RUN, one array per batch. Submitted only if EVERY trial gate check passes (the author's pre-authorisation of 2026-12-24, RUNBOOK.md section 0).
# Submit from ~/scratch/egoexo_pilot, K set from the trial timing, at most 4 GPUs at once (the GPU account's QOS limit, sacctmgr 2026-12-24):
#   BATCH=batch_01 NCHUNK=8 bash code/evaluation/4.2/egoexo/run/slurm/csf_submit.sh gpu --array=1-8%4 code/evaluation/4.2/egoexo/run/slurm/egoexo_run.sbatch
# One GPU per task. Resumable: finished takes are skipped. Failed tasks: slurm/resubmit_failed.sh (at most twice per task).
bash "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/run_body.sh"
