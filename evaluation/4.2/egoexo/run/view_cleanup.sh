#!/bin/bash
# Deletes what view_takes.sh created: the clips folder ~/lab22-data/view, its private logs, the transfer list. By default it KEEPS the private
# moments/boxes files of the second viewing set (view_moments2.csv, view_boxes2.csv, view_nums2.txt) and the tick sheet, so that set can still be run.
#   bash view_cleanup.sh        clips + logs (the first-set moments/boxes files are removed too)
#   bash view_cleanup.sh all    everything, including the second set's files and the tick sheet (do this when you are completely done)
# Does not touch the CSF, the driver state, the trial lists or any other Ego-Exo4D folder.
set -u
V="$HOME/lab22-data/view"; P="$HOME/lab22-data/run"
[ -d "$V" ] && { echo "deleting $V ($(du -sh "$V" | cut -f1))"; rm -rf "$V"; }
rm -rf "$P/view_logs" "$P/view_moments.csv" "$P/view_boxes.csv" "$P/transfer/view.sha256" "$P/transfer/view.files"
[ "${1:-}" = all ] && rm -f "$P"/view_moments2.csv "$P"/view_boxes2.csv "$P"/view_nums2.txt "$P"/view_tick_sheet.csv
echo "view files deleted${1:+ ($1)}."
