#!/bin/bash --login
# Test each finished arm once (training/evaluate_arms.py), on CPU.
# Usage: sbatch [options] csf_eval.sh <imgsz> [data_yaml_path] [runs_dir] [out_dir]
#SBATCH -p multicore_small
#SBATCH -n 4
#SBATCH -t 0-1
#SBATCH -J hold_eval
#SBATCH -o logs/%x.%j.out
set -e
R=$HOME/scratch/hold_054a
export YOLO_CONFIG_DIR=$R/yolo_cfg YOLO_OFFLINE=true YOLO_AUTOINSTALL=false MPLCONFIGDIR=$R/mpl
export OMP_NUM_THREADS=$SLURM_NTASKS
tar -xf $R/data/hold_054a.tar -C $TMPDIR
$R/env/bin/python -u $R/jobs/evaluate_arms.py --data ${2:-$TMPDIR/combined/data_a.yaml} --runs ${3:-$R/runs} \
    --imgsz $1 --out ${4:-$R/results}
