#!/usr/bin/env bash
# Runs chain.py on every finished pose output under pose/<condition>/<clip>/ into results/<condition>__<clip>.json.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; PY=~/venvs/climbanalytics-np232/bin/python
mkdir -p "$HERE/results"
for d in "$HERE"/pose/*/IMG_*; do
  [ -s "$d/summary.csv" ] || continue
  cond=$(basename "$(dirname "$d")"); clip=$(basename "$d")
  [ "$cond" = "_in" ] && continue
  $PY "$HERE/chain.py" "$d" "$HERE/pose/_in/$cond/$clip" "$HERE/results/${cond}__${clip}.json" --ext .mp4 > /dev/null
  echo "$cond $clip"
done
