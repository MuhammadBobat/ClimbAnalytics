#!/bin/bash --login
# Test arm BV once (training/evaluate_arms.py --arms BV) on the author's own test photos, on CPU. D-040.
# Usage: sbatch csf_eval_bv.sh <imgsz>   
set -e
R=$HOME/scratch/hold_054a
export YOLO_CONFIG_DIR=$R/yolo_cfg YOLO_OFFLINE=true YOLO_AUTOINSTALL=false MPLCONFIGDIR=$R/mpl
export OMP_NUM_THREADS=$SLURM_NTASKS
tar -xf $R/data/hold_054a.tar -C $TMPDIR
rm -rf $TMPDIR/combined/own/train; tar -xf $R/data/hold_bv_delta.tar -C $TMPDIR
$R/env/bin/python -u $R/jobs/evaluate_arms.py --data $TMPDIR/combined/data_bv.yaml --runs $R/runs \
    --imgsz $1 --out $R/results_bv --arms BV
