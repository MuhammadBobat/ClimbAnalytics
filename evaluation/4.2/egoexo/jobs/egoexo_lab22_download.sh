#!/bin/bash --login
#SBATCH -p serial
#SBATCH -t 0-6
#SBATCH -J egoexo_download
#SBATCH -o /mnt/iusers01/fse-ugpgt01/compsci01/p04283mb/scratch/egoexo_pilot/logs/%x.%j.out
# NOT SUBMITTED. Phase B step 2 (D-037, lab22 route): metadata + annotations only, same selection as the preview.
# Submit only after the preview size was reported to and accepted by the author.
# Never: --parts default / all, --delete, --force, --refresh-manifest, any video part.
module purge
module load apps/binapps/conda/miniforge3/26.9.4-0
conda activate egoexo
export LAB22_API_KEY="$(cat ~/.lab22-key)"   # never echoed; do not add set -x
D=~/scratch/egoexo_pilot/data
lab22 download egoexo4d -o "$D" --parts metadata annotations -y; echo "download exit: $?"
lab22 verify "$D" --json | python -c "import json,sys; j=json.load(sys.stdin); print({k:(len(v) if isinstance(v,list) else v) for k,v in j.items()})"
du -sh "$D"
