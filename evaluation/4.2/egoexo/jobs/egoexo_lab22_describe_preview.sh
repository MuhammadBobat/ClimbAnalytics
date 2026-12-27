#!/bin/bash --login
#SBATCH -p serial
#SBATCH -t 0-1
#SBATCH -J egoexo_describe
#SBATCH -o /mnt/iusers01/fse-ugpgt01/compsci01/p04283mb/scratch/egoexo_pilot/logs/%x.%j.out
# NOT SUBMITTED. Phase B steps 0-1 (D-037, lab22 route): entitlement, release description, size preview.
# Needs outbound network from the compute node (blocked until at least 2027-01-04, author's statement).
# Prints only part names, counts and sizes. Downloads no dataset file (--dry-run).
module purge
module load apps/binapps/conda/miniforge3/26.9.4-0
conda activate egoexo
export LAB22_API_KEY="$(cat ~/.lab22-key)"   # never echoed; do not add set -x
D=~/scratch/egoexo_pilot/data
OUT=~/scratch/egoexo_pilot/out
mkdir -p "$D" "$OUT"; chmod 700 "$OUT"
lab22 --version
lab22 datasets --json > "$OUT/datasets.json"; echo "datasets exit: $?"
lab22 describe egoexo4d --json > "$OUT/describe.json"; echo "describe exit: $?"
lab22 download egoexo4d -o "$D" --parts metadata annotations --dry-run --json > "$OUT/preview_meta_annot.json"; echo "dry-run exit: $?"
python - <<'PY'
import json, os
out = os.path.expanduser("~/scratch/egoexo_pilot/out")
d = json.load(open(f"{out}/datasets.json"))
print("datasets:", [(x["id"], x["entitled"], x["license_status"], x["release"]) for x in d["datasets"]])
p = json.load(open(f"{out}/preview_meta_annot.json"))
print("release:", p["release"], "selected:", p["selected"]["files"], "files,", p["selected"]["bytes"], "bytes")
print("to_fetch:", p["to_fetch"], "already_complete:", p["already_complete"])
for part in p["selected"].get("parts", []): print(part)
PY
