#!/bin/bash --login
#SBATCH -J egoexo_stage_verify
#SBATCH -p UNSET_CPU_PARTITION   # UNCONFIRMED: set with `sbatch -p <name>` after RUNBOOK H
#SBATCH -t 0-1
#SBATCH -o logs/%x.%j.out
# Checks the staged copy against the hash lists made on the laptop, and the YOLO weights against D-050. Hashing only; no pipeline code.
# Submit from ~/scratch/egoexo_pilot:  sbatch slurm/egoexo_stage_verify.sbatch   (not on the login node: it reads GBs)
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh" 2>/dev/null || source "$HOME/scratch/egoexo_pilot/stage/csf_env.sh"
cd "$EGO/stage" || exit 1
rc=0
echo "== code";       sha256sum -c code.tar.sha256 || rc=1
echo "== wheelhouse"; (cd wheelhouse && sha256sum -c ../wheelhouse.sha256 --quiet && echo "wheelhouse OK: $(ls | wc -l) files") || rc=1
echo "== weights";    (cd weights && sha256sum -c ../weights.sha256 --quiet && echo "weights OK: $(wc -l < ../weights.sha256) files") || rc=1
echo "== D-050 pin";  echo "$D050_YOLO_SHA  weights/yolov8l-pose.pt" | sha256sum -c || rc=1
echo "overall: $([ $rc = 0 ] && echo PASS || echo FAIL)"; exit $rc
