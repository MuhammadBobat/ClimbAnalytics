#!/usr/bin/env bash
# Back up the app's data folder before an update: copies it, whole and read-only on the source, to a new dated folder
# OUTSIDE the repo, then checks the copy (same file count and byte total). It never deletes or overwrites anything.
#   app/backup.sh                     # copies app/data (or $CLIMB_APP_DATA) to ~/ClimbAnalytics-backups/app-data-<date-time>/
#   app/backup.sh /Volumes/Disk/bk    # a different parent folder (must be outside the repo)
# Refuses when: the data folder is missing; the target is inside the repo; the target folder already exists; or the free
# space on the target's disk would fall below the data size plus a floor (BACKUP_MIN_FREE_GB, default 10, the floor this
# project's runs use; provisional, no literature source). Settings: CLIMB_APP_DATA, BACKUP_MIN_FREE_GB.
set -euo pipefail
CALLER="$(pwd)"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
REPO="$(pwd -P)"
SRC="${CLIMB_APP_DATA:-app/data}"
case "$SRC" in /*|app/data) ;; *) SRC="$CALLER/$SRC" ;; esac
PARENT="${1:-$HOME/ClimbAnalytics-backups}"
FLOOR_GB="${BACKUP_MIN_FREE_GB:-10}"

fail() { echo "backup.sh: $1" >&2; exit 1; }
[ -d "$SRC" ] || fail "no data folder at $SRC. Nothing to back up."
SRC="$(cd "$SRC" && pwd -P)"
case "$PARENT" in /*) ;; *) PARENT="$CALLER/$PARENT" ;; esac
p="$PARENT"; while [ ! -d "$p" ]; do p="$(dirname "$p")"; done          # resolve links before anything is created
rest="${PARENT#"$p"}"; PARENT="$(cd "$p" && pwd -P)${rest}"
case "$PARENT/" in "$REPO"/*) fail "the backup folder $PARENT is inside the repo. Choose a folder outside $REPO." ;; esac
case "$PARENT/" in "$SRC"/*) fail "the backup folder $PARENT is inside the data folder. Choose another folder." ;; esac
mkdir -p "$PARENT"
DEST="$PARENT/app-data-$(date +%Y-%m-%d_%H%M%S)"
[ -e "$DEST" ] && fail "$DEST already exists. Wait a second and run it again."

need_kb=$(du -sk "$SRC" | awk '{print $1}')
free_kb=$(df -Pk "$PARENT" | awk 'NR==2 {print $4}')
floor_kb=$((FLOOR_GB * 1024 * 1024))
if [ $((free_kb - need_kb)) -lt "$floor_kb" ]; then
  fail "not enough free disk. The data is $((need_kb / 1024)) MB, $((free_kb / 1024)) MB is free on the target disk, and at least ${FLOOR_GB} GB must stay free afterwards. Free some space or give a folder on another disk: app/backup.sh /path/to/folder"
fi

echo "Copying $SRC ($((need_kb / 1024)) MB) to $DEST ..."
cp -Rp "$SRC" "$DEST"
n_src=$(find "$SRC" -type f | wc -l | tr -d ' ');   n_dst=$(find "$DEST" -type f | wc -l | tr -d ' ')
bytes() { if stat -f %z / >/dev/null 2>&1; then find "$1" -type f -exec stat -f %z {} +; else find "$1" -type f -exec stat -c %s {} +; fi | awk '{s+=$1} END {print s+0}'; }   # macOS, Linux
b_src=$(bytes "$SRC"); b_dst=$(bytes "$DEST")
[ "$n_src" = "$n_dst" ] && [ "$b_src" = "$b_dst" ] || fail "the copy does not match ($n_dst of $n_src files, $b_dst of $b_src bytes). Keep the original; the partial copy is at $DEST."
echo "Done: $n_dst files, $((b_dst / 1048576)) MB in $DEST"
echo "To restore: stop the app, move app/data aside, then copy this folder back to app/data."
