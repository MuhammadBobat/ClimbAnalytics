#!/bin/bash
# D-061: fetch ONLY trial takes 22, 16, 20 and 15 (list numbers = line numbers of trial_run_uids.txt) so the AUTHOR can look at where the lock lost the
# climber. Same safe pattern as run_laptop_driver.sh: dry run first, named part only (downscaled_takes/448, exo view), fetch, delete the other three
# cameras at once, keep cam03. Start it once:  bash view_takes.sh      Delete everything afterwards:  bash view_cleanup.sh
# The Lab22 key is read into one subshell only and never printed; no set -x; no environment dump. lab22 output goes to private log files.
# Output: list numbers, lengths and times only (no take names or ids). Files: ~/lab22-data/view/take_<list no>_cam03.mp4 and take_<list no>_labelled.mp4 (frame number and time burned in) (folder mode 700).
set +x; set -u -o pipefail; umask 077
HERE="$(cd "$(dirname "$0")" && pwd)"
P="$HOME/lab22-data/run"; VIEW="$HOME/lab22-data/view"; KEY="$HOME/.lab22-key"; LOGD="$P/view_logs"
SET="${1:-}"      # no argument: the first four takes (22 16 20 15); 'set2': the seeded viewing set (list numbers in $P/view_nums2.txt)
case "$SET" in
  "")   NUMS="22 16 20 15"; MOM="$P/view_moments.csv";  BOX="$P/view_boxes.csv" ;;
  set2) NUMS="$(cat "$P/view_nums2.txt" 2>/dev/null)"; MOM="$P/view_moments2.csv"; BOX="$P/view_boxes2.csv" ;;
  *)    echo "usage: bash view_takes.sh [set2]"; exit 1 ;;
esac
NT=$(echo $NUMS | wc -w | tr -d ' ')
REL="frame_aligned_videos/downscaled/448"
die() { echo "STOPPED: $*"; exit 1; }
case "$VIEW" in "$HOME/lab22-data/view") ;; *) die "unexpected view folder";; esac
[ -r "$KEY" ] || die "the Lab22 key file is not readable"
[ -x "$HOME/lab22-venv/bin/lab22" ] || die "lab22 not found in ~/lab22-venv"
[ -s "$MOM" ] && [ -s "$BOX" ] && [ "$NT" -ge 1 ] && [ -s "$P/trial_run_uids.txt" ] && [ -s "$P/trial_names.txt" ] || die "missing private lists in $P"
mkdir -p "$VIEW" "$LOGD" "$P/transfer"; chmod 700 "$VIEW" "$LOGD"
lab22q() { ( export LAB22_API_KEY="$(cat "$KEY")"; . "$HOME/lab22-venv/bin/activate"; exec lab22 "$@" ); }
: > "$LOGD/uids.txt"; : > "$LOGD/names.txt"
for n in $NUMS; do sed -n "${n}p" "$P/trial_run_uids.txt" >> "$LOGD/uids.txt"; sed -n "${n}p" "$P/trial_names.txt" >> "$LOGD/names.txt"; done
[ "$(wc -l < "$LOGD/uids.txt" | tr -d ' ')" = "$NT" ] && [ "$(wc -l < "$LOGD/names.txt" | tr -d ' ')" = "$NT" ] || die "could not pick the takes"
echo "free on the laptop: $(df -k "$HOME" | awk 'NR==2 {printf "%.1f", $4/1048576}') GiB"
echo "dry run (nothing fetched) ..."
lab22q download egoexo4d -o "$VIEW" --parts downscaled_takes/448 --views exo --uid-file "$LOGD/uids.txt" --dry-run --json > "$LOGD/dry.json" 2> "$LOGD/dry.txt" || die "dry run failed (private log $LOGD/dry.txt)"
python3 -I "$HERE/parse_dry_run.py" "$LOGD/dry.json" --stderr "$LOGD/dry.txt" --expect-takes "$NT" --cams 4 --out-dir "$HOME" > "$LOGD/parse.out" 2>&1 \
  || die "the dry run is not as expected: $(grep '^VERDICT:' "$LOGD/parse.out" | head -1)"
echo "dry run OK: $(grep -E '^to fetch' "$LOGD/parse.out" | sed -E 's/\|.*//')"
echo "fetching $NT takes ..."
lab22q download egoexo4d -o "$VIEW" --parts downscaled_takes/448 --views exo --uid-file "$LOGD/uids.txt" -y > "$LOGD/fetch.log" 2>&1 || die "fetch failed (private log $LOGD/fetch.log); run it again to resume"
python3 -I "$HERE/make_batch_manifest.py" --video-dir "$VIEW" --names "$LOGD/names.txt" --batch view --delete-other-cameras > "$LOGD/manifest.out" 2>&1 || die "cam03 missing or manifest failed (see $LOGD/manifest.out)"
echo "$(tail -1 "$LOGD/manifest.out" | sed -E 's/^view: //')"
for n in $NUMS; do
  name=$(sed -n "${n}p" "$P/trial_names.txt")
  f="$VIEW/takes/$name/$REL/cam03.mp4"
  [ -f "$f" ] || die "cam03 of take $n is missing"
  ln -f "$f" "$VIEW/take_${n}_cam03.mp4" 2>/dev/null || cp -f "$f" "$VIEW/take_${n}_cam03.mp4"
done
rm -rf "$VIEW/takes"        # the nested folders carry the take names; the numbered files remain
PY="$HOME/venvs/climbanalytics-np232/bin/python"
# labelled copies: frame number and time burned in, the two frames of interest marked (view_label.py; needs ffmpeg)
while IFS=, read -r no fps nfr len last first tl tf b10 tb jumps; do
  [ "$no" = list_no ] && continue
  "$PY" "$HERE/view_label.py" "$VIEW/take_${no}_cam03.mp4" "$VIEW/take_${no}_labelled.mp4" "$last" "$first" "$BOX" "$no" < /dev/null > /dev/null 2>&1 \
    && echo "take $no: labelled copy written" || echo "take $no: labelling failed (the unlabelled file is still there; times in the table below)"
done < "$MOM"
echo
echo "Files in $VIEW:"; ls -1 "$VIEW" | grep -v '^\.' | sed 's/^/  /'
echo
echo "list no | length s | LAST frame where the box was accepted (frame, s) | FIRST frame after it where a box was rejected (frame, s) | 10 s before the last accepted (frame, s)"
tail -n +2 "$MOM" | awk -F, '{printf "  take %s | %s s | %s, %s s | %s, %s s | %s, %s s", $1,$4,$5,$7,$6,$8,$9,$10; if ($11 != "") printf " | jump to (s): %s", $11; printf "\n"}'
echo
echo "(If the last-accepted and first-rejected frames are the same, no box was rejected in that take: judge the whole clip; jump-to times are 0, 25, 50, 75 % of the take and the marked moments.)"
echo "Open the LABELLED copies in QuickTime (frame number and time are on the picture; green border = last accepted frame, red border = first rejected frame, red bar from then on):"
echo "  open -a 'QuickTime Player' $VIEW/take_$(echo $NUMS | cut -d' ' -f1)_labelled.mp4   (same for the other numbers listed above)"
echo "Delete when done:   bash $HERE/view_cleanup.sh"
