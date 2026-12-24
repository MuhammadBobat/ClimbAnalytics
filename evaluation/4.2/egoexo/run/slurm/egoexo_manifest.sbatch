#!/bin/bash --login
#SBATCH -J egoexo_manifest
#SBATCH -p serial
#SBATCH -t 0-2
#SBATCH -o logs/%x.%j.out
# Builds the private known-groups manifest from the run's whole-take outputs (D-061, D-058). CPU only; run after the run (or the trial,
# with NAMES=lists/trial_names.txt). Output stays on the CSF scratch (mode 600). Nothing here starts the known-groups evaluation.
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
module purge; module load "$CONDA_MODULE"; source "$EGO/env/venv/bin/activate"
ONLY=(); [ -n "${NAMES:-}" ] && ONLY=(--only-list "$EGO/$NAMES")
python "$EGO/code/evaluation/4.2/egoexo/run/build_manifest.py" --pose-root "$EGO/pose" --takes-meta "$EGO/lists/takes_meta.csv" \
  --out "$EGO/manifest_${TAG:-all}.csv" --status-out "$EGO/window_status_${TAG:-all}.csv" "${ONLY[@]}"
