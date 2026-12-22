#!/bin/bash --login
# Test arm B3 once (training/evaluate_arms.py --arms B3) on the author's own test photos, on CPU. D-048.
set -e
R=$HOME/scratch/hold_054a
export YOLO_CONFIG_DIR=$R/yolo_cfg YOLO_OFFLINE=true YOLO_AUTOINSTALL=false MPLCONFIGDIR=$R/mpl
export OMP_NUM_THREADS=$SLURM_NTASKS
tar -xf $R/data/hold_054a.tar -C $TMPDIR
$R/env/bin/python -u $R/jobs/evaluate_arms.py --data $TMPDIR/combined/data_a.yaml --runs $R/runs \
    --imgsz $1 --out $R/results_b3 --arms B3
