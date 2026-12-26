#!/usr/bin/env bash
# Plan step 6.3 (robustness), exploratory, not pre-registered. Makes the degraded copies of four own clips
# in a scratch folder OUTSIDE the repo. The copies are deleted at the end of the job (they are never committed).
# Settings and why: README.md in this folder and DECISIONS.md D-069 (proposed; no literature source).
#
# usage: make_copies.sh <footage_dir> <scratch_dir>
set -euo pipefail
SRC="$1"; OUT="$2"
CLIPS="IMG_2412 IMG_2416 IMG_2417 IMG_2419"
# Same encoder for every copy, the control included: H.264, CRF 18, 8-bit 4:2:0, no sound, original timestamps kept.
ENC=(-c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -an -fps_mode passthrough -threads 4)
vf() {
  case "$1" in
    reencode)     echo "null" ;;                                                # control: re-encode only, nothing degraded
    half_res)     echo "scale=trunc(iw/4)*2:trunc(ih/4)*2" ;;                   # half width and height
    darker_1stop) echo "colorchannelmixer=rr=0.7071:gg=0.7071:bb=0.7071" ;;     # code values x 2^-0.5 (see README)
    blur)         echo "gblur=sigma=3" ;;                                       # Gaussian blur, sigma 3 px at full size
    half_fps)     echo "select='not(mod(n\,2))'" ;;                            # every second frame, timestamps kept
    crop85)       echo "crop=trunc(iw*0.85/2)*2:trunc(ih*0.85/2)*2" ;;          # centre 85% of width and height, not rescaled
  esac
}
for cond in reencode half_res darker_1stop blur half_fps crop85; do
  mkdir -p "$OUT/$cond"
  for c in $CLIPS; do
    o="$OUT/$cond/$c.mp4"
    [ -s "$o" ] && continue
    ffmpeg -nostdin -v error -y -i "$SRC/$c.MOV" -vf "$(vf $cond)" "${ENC[@]}" "$o"
    echo "$cond $c $(stat -f %z "$o")"
  done
done
