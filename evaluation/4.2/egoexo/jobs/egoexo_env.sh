#!/bin/bash --login
#SBATCH -p serial
#SBATCH -t 0-1
#SBATCH -J egoexo_env
#SBATCH -o /mnt/iusers01/fse-ugpgt01/compsci01/p04283mb/scratch/egoexo_pilot/logs/%x.%j.out
# Phase A (D-037): environment with ego4d (>=1.7.1) and awscli. No dataset access, no credentials touched.
module purge
module load apps/binapps/conda/miniforge3/26.9.4-0
set -x
conda create -y -n egoexo python=3.11
conda activate egoexo
pip install "ego4d>=1.7.1" awscli
set +x
echo "== versions =="
python --version
pip --version
pip show ego4d awscli boto3 botocore 2>/dev/null | grep -E "^(Name|Version):"
pip check
which egoexo
echo "== egoexo --help =="
egoexo --help
