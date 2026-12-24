#!/bin/bash --login
#SBATCH -J egoexo_trial
#SBATCH -p gpuL
#SBATCH -G 1
#SBATCH -n 1
#SBATCH -c 8
#SBATCH -t 0-6
#SBATCH -o logs/%x.%j.out
# TRIAL: the 32 takes of the fixed-seed list (D-061), one task, one GPU, the same frozen pipeline as the full run.
# Submit from ~/scratch/egoexo_pilot:  sbatch code/evaluation/4.2/egoexo/run/slurm/egoexo_trial.sbatch
# Prints timings and counts only. Resubmitting it resumes (done takes are skipped).
export BATCH=trial NCHUNK=1
bash "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/run_body.sh"; rc=$?
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
module purge; module load "$CONDA_MODULE"; source "$EGO/env/venv/bin/activate"
python "$EGO/code/evaluation/4.2/egoexo/run/summarise_run.py" --pose-root "$EGO/pose" --takes-meta "$EGO/lists/takes_meta.csv" --names "$EGO/lists/trial_names.txt"
exit $rc
