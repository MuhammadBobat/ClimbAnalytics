#!/bin/bash
# Resubmit the failed tasks of an array job, AT MOST TWICE per task (D-061). Run on the login node (sacct and sbatch only).
# Usage: slurm/resubmit_failed.sh <ARRAY_JOB_ID> <BATCH> <NCHUNK> [extra sbatch flags, e.g. -t 2-0]
# A task counts as failed if its final state is not COMPLETED (our chunk runner exits 1 when any take failed, so TIMEOUT, OUT_OF_MEMORY,
# NODE_FAIL and 'a take failed' are all caught). Counts are kept in pose/_retries/<BATCH>.txt ("task count"). A third failure is not
# resubmitted: it is listed for the author. Finished takes are never redone (resumable from the DONE markers).
set -euo pipefail
JID=${1:?array job id}; BATCH=${2:?batch}; NCHUNK=${3:?nchunk}; shift 3
EGO="$HOME/scratch/egoexo_pilot"; MAXRETRY=2
mkdir -p "$EGO/pose/_retries"; R="$EGO/pose/_retries/$BATCH.txt"; touch "$R"
STATES=$(sacct -j "$JID" -X -n -P -o JobID,State)
if echo "$STATES" | awk -F'|' '{print $2}' | grep -Eq 'PENDING|RUNNING|REQUEUED|COMPLETING|SUSPENDED'; then echo "tasks of $JID are still queued or running: not resubmitting"; exit 1; fi
BAD=$(echo "$STATES" | awk -F'|' '$2 !~ /^COMPLETED/ {split($1,a,"_"); print a[2]}' | grep -E '^[0-9]+$' | sort -n | uniq || true)
[ -z "$BAD" ] && { echo "no failed tasks in $JID"; exit 0; }
RE=(); GIVEUP=()
for t in $BAD; do
  c=$(awk -v t="$t" '$1==t {print $2}' "$R" | tail -1); c=${c:-0}
  if [ "$c" -ge "$MAXRETRY" ]; then GIVEUP+=("$t"); else RE+=("$t"); grep -v "^$t " "$R" > "$R.tmp" || true; echo "$t $((c+1))" >> "$R.tmp"; mv "$R.tmp" "$R"; fi
done
[ ${#GIVEUP[@]} -gt 0 ] && echo "NOT resubmitted (already retried $MAXRETRY times): ${GIVEUP[*]}"
if [ ${#RE[@]} -gt 0 ]; then
  LIST=$(IFS=,; echo "${RE[*]}")
  cd "$EGO" && BATCH="$BATCH" NCHUNK="$NCHUNK" bash code/evaluation/4.2/egoexo/run/slurm/csf_submit.sh gpu --parsable --array="$LIST" "$@" code/evaluation/4.2/egoexo/run/slurm/egoexo_run.sbatch
  echo "resubmitted tasks: $LIST"
fi
