#!/bin/bash --login
#SBATCH -p serial
#SBATCH -t 0-1
#SBATCH -J egoexo_lab22_install
#SBATCH -o /mnt/iusers01/fse-ugpgt01/compsci01/p04283mb/scratch/egoexo_pilot/logs/%x.%j.out
# D-037: add the lab22 CLI to the egoexo environment. Installs only; no key is read, no dataset access.
module purge
module load apps/binapps/conda/miniforge3/26.9.4-0
conda activate egoexo
pip install lab22
echo "== versions =="
pip show lab22 | grep -E "^(Name|Version):"
python --version
pip check
echo "== lab22 download --help =="
lab22 download --help
