#!/bin/bash --login
#SBATCH -J egoexo_run
#SBATCH -p UNSET_GPU_PARTITION   # UNCONFIRMED: set with `sbatch -p <name>` after RUNBOOK H
#SBATCH -G 1
#SBATCH -n 1
#SBATCH -c 8
#SBATCH -t 1-0
#SBATCH -o logs/%x.%A_%a.out
# FULL RUN, one array per batch. NOT SUBMITTED until the author says go after the trial passed (RUNBOOK.md).
# Submit from ~/scratch/egoexo_pilot, K set from the trial timing, at most 4 GPUs at once (CSF3_GUIDE.md, a note: re-check):
#   BATCH=batch_01 NCHUNK=8 sbatch --array=1-8%4 code/evaluation/4.2/egoexo/run/slurm/egoexo_run.sbatch
# One GPU per task. Resumable: finished takes are skipped. Failed tasks: slurm/resubmit_failed.sh (at most twice per task).
bash "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/run_body.sh"
