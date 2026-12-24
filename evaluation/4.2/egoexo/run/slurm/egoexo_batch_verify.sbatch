#!/bin/bash --login
#SBATCH -J egoexo_batch_verify
#SBATCH -p UNSET_CPU_PARTITION   # UNCONFIRMED: set with `sbatch -p <name>` after RUNBOOK H
#SBATCH -t 0-1
#SBATCH -o logs/%x.%j.out
# Checks one copied batch against the laptop's SHA-256 list (hashing only). BATCH=batch_01 sbatch .../egoexo_batch_verify.sbatch
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
: "${BATCH:?set BATCH}"
cd "$EGO/data/$BATCH" || exit 1
n_files=$(find takes -name cam03.mp4 | wc -l); n_list=$(wc -l < "$EGO/lists/${BATCH}.sha256"); n_other=$(find takes -type f ! -name cam03.mp4 | wc -l)
echo "cam03 files on the CSF: $n_files | in the laptop's list: $n_list | other files: $n_other"
sha256sum -c "$EGO/lists/${BATCH}.sha256" --quiet && [ "$n_files" = "$n_list" ] && [ "$n_other" = 0 ] && echo "BATCH VERIFIED" || { echo "BATCH NOT VERIFIED"; exit 1; }
