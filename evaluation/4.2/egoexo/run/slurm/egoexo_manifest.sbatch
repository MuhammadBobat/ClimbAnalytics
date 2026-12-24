#!/bin/bash --login
#SBATCH -J egoexo_manifest
#SBATCH -p UNSET_CPU_PARTITION   # UNCONFIRMED: set with `sbatch -p <name>` after RUNBOOK H
#SBATCH -t 0-2
#SBATCH -o logs/%x.%j.out
# Builds the private known-groups manifest from the run's whole-take outputs (D-061, D-058). CPU only; run after the run (or the trial,
# with NAMES=lists/trial_names.txt). Output stays on the CSF scratch (mode 600). Nothing here starts the known-groups evaluation.
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
load_conda; source "$EGO/env/venv/bin/activate"
[ "${TAG:-all}" = "trial" ] && { echo "refused: no manifest or group result on trial takes"; exit 1; }
ONLY=(); [ -n "${NAMES:-}" ] && ONLY=(--only-list "$EGO/$NAMES")
python "$EGO/code/evaluation/4.2/egoexo/run/build_manifest.py" --pose-root "$EGO/pose" --takes-meta "$EGO/lists/takes_meta.csv" \
  --out "$EGO/manifest_${TAG:-all}.csv" --status-out "$EGO/window_status_${TAG:-all}.csv" "${ONLY[@]}"
