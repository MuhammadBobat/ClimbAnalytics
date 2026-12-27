#!/usr/bin/env bash
# Plan step 6.3: frozen pose stage (validate_vitpose.py, preset yolov8l-pose-gate0.5, D-050) on every degraded copy,
# clip by clip (all conditions of one clip before the next), so a stop by the time cap leaves whole clips.
# Cap: the brief's 3 hours for part 3, counted from START_EPOCH (when the copies were started). Before starting a new
# clip the script checks the clock; the clip in progress is always finished.
# usage: run_pose.sh <copies_dir> <pose_out_dir> <start_epoch> <cap_seconds>
set -uo pipefail
COPIES="$1"; OUT="$2"; START="$3"; CAP="$4"
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"
PY=~/venvs/climbanalytics-np232/bin/python
for c in IMG_2412 IMG_2416 IMG_2417 IMG_2419; do
  now=$(date +%s)
  if [ $((now - START)) -gt "$CAP" ]; then echo "CAP REACHED before $c at $(date)"; break; fi
  for cond in reencode half_res darker_1stop blur half_fps crop85; do
    in="$OUT/_in/$cond/$c"; o="$OUT/$cond/$c"
    [ -s "$o/summary.csv" ] && continue
    mkdir -p "$in" "$o"; ln -sf "$COPIES/$cond/$c.mp4" "$in/$c.mp4"
    t=$(date +%s)
    (cd "$REPO" && $PY validation/validate_vitpose.py --input-dir "$in" --output-dir "$o" --preset yolov8l-pose-gate0.5 \
        --no-overlay --force > "$o/log.txt" 2>&1)
    echo "$c $cond exit $? $(( $(date +%s) - t ))s $(date +%H:%M:%S)"
  done
done
echo "END $(date)"
