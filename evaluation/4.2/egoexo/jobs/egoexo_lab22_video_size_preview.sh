#!/bin/bash --login
#SBATCH -p serial
#SBATCH -t 0-1
#SBATCH -J egoexo_vidsize
#SBATCH -o /mnt/iusers01/fse-ugpgt01/compsci01/p04283mb/scratch/egoexo_pilot/logs/%x.%j.out
# NOT SUBMITTED. Phase B step 4 (D-037, lab22 route): SIZE PREVIEW ONLY (--dry-run), no video downloaded.
# Reads uid lists from files on the CSF (written by the step 3 counting job, never shown or copied):
#   $OUT/uids_all_bouldering.txt   all bouldering take uids
#   $OUT/uids_labelled_bouldering.txt   bouldering take uids that carry the proficiency label
# and, per university, $OUT/uids_<kind>_<university>.txt. Prints only file counts and sizes.
module purge
module load apps/binapps/conda/miniforge3/26.9.4-0
conda activate egoexo
export LAB22_API_KEY="$(cat ~/.lab22-key)"   # never echoed; do not add set -x
D=~/scratch/egoexo_pilot/data
OUT=~/scratch/egoexo_pilot/out
preview () {  # $1 = label, $2 = uid file
  [ -s "$2" ] || { echo "$1: uid file missing or empty"; return; }
  xargs -a "$2" lab22 download egoexo4d -o "$D" --parts downscaled_takes/448 --views exo --dry-run --json \
    --uids > "$OUT/vidsize_$1.json" 2>"$OUT/vidsize_$1.err"
  echo "$1 exit: $?"
  python -c "import json,sys; p=json.load(open('$OUT/vidsize_$1.json')); print('$1', p['selected']['files'], 'files', p['selected']['bytes'], 'bytes')"
}
for kind in all labelled; do
  preview "$kind" "$OUT/uids_${kind}_bouldering.txt"
  for f in "$OUT"/uids_${kind}_bouldering_*.txt; do
    [ -e "$f" ] || continue
    u=${f##*_bouldering_}; u=${u%.txt}
    preview "${kind}_${u}" "$f"
  done
done
