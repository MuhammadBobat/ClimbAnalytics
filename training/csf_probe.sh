#!/bin/bash --login
#SBATCH -p gpuA_test
#SBATCH -G 1
#SBATCH -n 12
#SBATCH -t 30
#SBATCH -J hold_probe
#SBATCH -o logs/%x.%j.out
R=$HOME/scratch/hold_054a
export YOLO_CONFIG_DIR=$R/yolo_cfg YOLO_OFFLINE=true YOLO_AUTOINSTALL=false MPLCONFIGDIR=$R/mpl
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
echo "internet from compute node: $(curl -s -o /dev/null -m 8 -w '%{http_code}' https://github.com || echo none)"
cd $R/weights   # ultralytics' AMP check looks for yolo26n.pt in the working directory
tar -xf $R/data/hold_054a.tar -C $TMPDIR   # node-local disk: scratch image reads were slow
$R/env/bin/python $R/jobs/csf_probe.py $TMPDIR/combined $R/weights/yolov8n-seg.pt $R/runs
