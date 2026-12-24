#!/bin/bash --login
#SBATCH -J egoexo_stage_install
#SBATCH -p UNSET_CPU_PARTITION   # UNCONFIRMED: set with `sbatch -p <name>` after RUNBOOK H
#SBATCH -t 0-2
#SBATCH -o logs/%x.%j.out
# Builds the Python 3.14 venv from the staged wheelhouse (no network, no conda channel), unpacks the code, links the weights.
# Run only after egoexo_stage_verify passed. Does not touch any other environment or the author's other CSF project.
source "$HOME/scratch/egoexo_pilot/stage/csf_env.sh"
load_conda
PYV=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])'); echo "module python: $PYV ($(python3 -V))"
[ "$PYV" = "3.14" ] || { echo "STOP: the wheelhouse is cp314; the module's python is $PYV"; exit 2; }
cd "$EGO" || exit 1
[ -d env/venv ] && { echo "env/venv exists: not overwritten"; exit 1; }
mkdir -p env code weights lists data pose logs
python3 -m venv env/venv && source env/venv/bin/activate
pip install --no-index --find-links stage/wheelhouse -r stage/lock_clean.txt -r stage/linux_extra_requirements.txt || exit 3
pip check; pip freeze > env/pip_freeze.txt; echo "packages: $(wc -l < env/pip_freeze.txt)"
tar -xf stage/code.tar -C code && cp stage/code_commit.txt code/ && echo "code commit: $(cat code/code_commit.txt)"
cp -p stage/csf_env.sh code/evaluation/4.2/egoexo/run/slurm/csf_env.sh 2>/dev/null
cp -p stage/weights/yolov8l-pose.pt weights/ && cp -a stage/weights/hf weights/
mkdir -p code/validation/weights && ln -sfn "$EGO/weights/yolov8l-pose.pt" code/validation/weights/yolov8l-pose.pt
echo "$D050_YOLO_SHA  weights/yolov8l-pose.pt" | (cd "$EGO" && sha256sum -c)
echo "installed."
