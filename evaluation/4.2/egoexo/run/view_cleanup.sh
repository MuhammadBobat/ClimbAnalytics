#!/bin/bash
# Deletes everything view_takes.sh created: the numbered cam03 files and the view folder, its private logs/lists, and the moments file.
# Does not touch the CSF, the driver state, the trial lists or any other Ego-Exo4D folder.
set -u
V="$HOME/lab22-data/view"; P="$HOME/lab22-data/run"
[ -d "$V" ] && { echo "deleting $V ($(du -sh "$V" | cut -f1))"; rm -rf "$V"; }
rm -rf "$P/view_logs" "$P"/view_moments*.csv "$P"/view_boxes*.csv "$P/transfer/view.sha256" "$P/transfer/view.files"
echo "view files deleted."
