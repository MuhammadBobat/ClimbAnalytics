#!/bin/bash
# Body of the Ego-Exo4D run jobs (D-061): one chunk of one batch on one GPU. Called by egoexo_run.sbatch and egoexo_trial.sbatch.
# Needs BATCH (e.g. batch_01 or trial) and NCHUNK; the chunk is SLURM_ARRAY_TASK_ID-1 (0 when not an array).
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
: "${BATCH:?set BATCH}"; : "${NCHUNK:?set NCHUNK}"
module purge; module load "$CONDA_MODULE"; source "$EGO/env/venv/bin/activate"
export HF_HOME="$EGO/weights/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 YOLO_OFFLINE=1 YOLO_CONFIG_DIR="$EGO/env/ultralytics" MPLCONFIGDIR="$EGO/env/mpl"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-4}"
# the frozen configuration (D-050): the detector weights must be the pinned file, or nothing runs
echo "$D050_YOLO_SHA  $EGO/weights/yolov8l-pose.pt" | sha256sum -c --quiet || { echo "weights hash differs from D-050"; exit 3; }
echo "job ${SLURM_JOB_ID:-local} task ${SLURM_ARRAY_TASK_ID:-0} batch $BATCH chunks $NCHUNK node $(hostname) gpu: $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"
python "$EGO/code/evaluation/4.2/egoexo/run/process_chunk.py" --repo "$EGO/code" --data-dir "$EGO/data/$BATCH" \
  --list "$EGO/lists/${BATCH}_names.txt" --pose-root "$EGO/pose" --chunk $(( ${SLURM_ARRAY_TASK_ID:-1} - 1 )) --nchunks "$NCHUNK" \
  --minibatch 10 --vitpose-hash-file "$EGO/stage/weights.sha256"
