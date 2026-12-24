#!/bin/bash
# D-061 cluster staging, step 1 (LAPTOP, the author runs it; needs the network for PyPI, NOT the Lab22 key).
# Builds, outside the repo, ~/lab22-data/run/stage/ with: a Linux x86_64 / Python 3.14 wheelhouse for the locked environment (the macOS
# venv itself cannot run on the CSF), the committed code as code.tar, and SHA-256 lists for the wheels, the code and the weights.
# It does not touch ~/venvs/climbanalytics-np232 (pip download only reads it) and reads no credential.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../../../../.." && pwd)"
OUT="$HOME/lab22-data/run/stage"
PIP_PY="${PIP_PY:-$HOME/venvs/climbanalytics-np232/bin/python}"      # used only for `pip download`
YOLO="$REPO/validation/weights/yolov8l-pose.pt"
D050_YOLO_SHA="4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"
HFDIR="$HOME/.cache/huggingface/hub/models--usyd-community--vitpose-plus-large"
umask 077; mkdir -p "$OUT/wheelhouse" "$OUT/weights/hf/hub"
case "$OUT" in "$REPO"*|"$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Library"*) echo "refusing: stage folder in a forbidden place"; exit 1;; esac

echo "== 0. the committed code must be clean for the files that go to the CSF"
PATHS="person_lock.py metrics.py occlusion_handling.py validation/validate_vitpose.py evaluation/3.6_climb_window/rule.py evaluation/3.6_climb_window/cutoffs.json evaluation/4.2/egoexo/run tests/test_numpy_temporary_elision.py"
cd "$REPO"
if [ -n "$(git status --porcelain -- $PATHS)" ]; then echo "STOP: uncommitted changes in the files to ship; commit them first"; git status --short -- $PATHS; exit 1; fi
git rev-parse HEAD > "$OUT/code_commit.txt"
git archive --format=tar -o "$OUT/code.tar" HEAD -- $PATHS
( cd "$OUT" && shasum -a 256 code.tar > code.tar.sha256 )

echo "== 0b. Slurm scripts (so the first jobs can be submitted before the code is unpacked on the CSF)"
mkdir -p "$OUT/slurm"; cp "$REPO"/evaluation/4.2/egoexo/run/slurm/* "$OUT/slurm/"; cp "$REPO/evaluation/4.2/egoexo/run/slurm/csf_env.sh" "$OUT/csf_env.sh"

echo "== 1. wheelhouse: Linux x86_64, Python 3.14 (cp314), manylinux tags 2_17..2_39"
PLAT=(); for v in $(seq 17 39); do PLAT+=(--platform "manylinux_2_${v}_x86_64"); done
PLAT+=(--platform manylinux2014_x86_64 --platform manylinux2010_x86_64 --platform manylinux1_x86_64 --platform linux_x86_64 --platform any)
TGT=(--only-binary=:all: --python-version 3.14 --implementation cp --abi cp314 --abi abi3 --abi none)
grep -v '^#' "$REPO/evaluation/env_numpy_fix/requirements.lock.txt" | grep -v '^$' > "$OUT/lock_clean.txt"
cp "$REPO/evaluation/4.2/egoexo/run/staging/linux_extra_requirements.txt" "$OUT/"
"$PIP_PY" -m pip download "${TGT[@]}" "${PLAT[@]}" --no-deps -d "$OUT/wheelhouse" -r "$OUT/lock_clean.txt"
"$PIP_PY" -m pip download "${TGT[@]}" "${PLAT[@]}" -d "$OUT/wheelhouse" -c "$OUT/lock_clean.txt" -r "$OUT/linux_extra_requirements.txt"
( cd "$OUT/wheelhouse" && shasum -a 256 *.whl > ../wheelhouse.sha256 )
echo "wheel files: $(ls "$OUT/wheelhouse" | wc -l); size: $(du -sh "$OUT/wheelhouse" | cut -f1)"

echo "== 2. weights"
H=$(shasum -a 256 "$YOLO" | cut -d' ' -f1)
[ "$H" = "$D050_YOLO_SHA" ] || { echo "STOP: yolov8l-pose.pt hash differs from D-050"; exit 1; }
echo "yolov8l-pose.pt SHA-256 matches D-050"
cp -p "$YOLO" "$OUT/weights/yolov8l-pose.pt"
[ -d "$HFDIR" ] || { echo "STOP: ViTPose-L is not in the Hugging Face cache on this laptop"; exit 1; }
rsync -a "$HFDIR" "$OUT/weights/hf/hub/"                       # symlinks kept (snapshots -> blobs)
( cd "$OUT/weights" && { shasum -a 256 yolov8l-pose.pt; find hf -type f -o -type l | sort | while read -r f; do shasum -a 256 "$f"; done; } > ../weights.sha256 )
python3 -I - "$OUT" "$REPO/evaluation/4.2/egoexo/run/expected_hashes.json" <<'PY' || { echo "STOP: staged weights differ from expected_hashes.json (D-050 / D-061)"; exit 1; }
import json, sys
out, exp = sys.argv[1], json.load(open(sys.argv[2]))
got = {}
for l in open(out + "/weights.sha256"):
    h, p = l.rstrip("\n").split("  ", 1)
    if p == "yolov8l-pose.pt": got["yolo"] = h
    if f"/snapshots/{exp['vitpose_revision']}/" in p: got[p.rsplit("/", 1)[1]] = h
assert got.pop("yolo") == exp["yolov8l-pose.pt"] and got == exp["vitpose_files"]
print("staged YOLO and ViTPose-L hashes equal expected_hashes.json")
PY
echo "weights.sha256 lines: $(wc -l < "$OUT/weights.sha256")  (the ViTPose-L hashes are RECORDED NOW; D-050 holds only the YOLO hash)"

echo "== done. Copy with the commands in RUNBOOK.md step C2. Nothing was run on the CSF."
