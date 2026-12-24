#!/bin/bash
# D-061 laptop driver for the Ego-Exo4D run. The AUTHOR starts it once, under caffeinate, with an SSH session to the CSF already open:
#     caffeinate -i bash run_laptop_driver.sh
# It is resumable (markers), pausable (stop file) and never authenticates to the CSF.
#
# What it does: (1) the size dry runs (parse_dry_run.py, plan_batches.py; stops if less than 10 GiB would stay free), then for the
# trial batch FIRST and then every planned batch: (2) lab22 fetch of the named part only, (3) at once delete the 3 other cameras and hash
# cam03, (4) rsync cam03 to the CSF, (5) the CSF-side hash check, (6) delete the laptop copy. Nothing else.
#
# Rules kept here: lab22 is only called with --parts downscaled_takes/448 --views exo --uid-file ... (never default/all/--delete/--force/
# --refresh-manifest). The Lab22 key is read by this script into one subshell's environment only; it is never printed, there is no `set -x`,
# the environment is never dumped. The CSF is reached only through the already-open ControlMaster socket (ssh -O check first;
# PreferredAuthentications=none so a missing session can only fail, never prompt). Logs hold counts and batch names only: lab22 and rsync
# output (which can hold take names) goes to private per-step files that nobody reads. All state is in ~/lab22-data/run/driver (mode 700),
# outside the repo.
#
# Pause:  touch ~/lab22-data/run/driver/STOP      (it stops at the next step boundary; delete the file and start it again to resume)
set +x
set -u -o pipefail
umask 077

HERE="$(cd "$(dirname "$0")" && pwd)"
P="$HOME/lab22-data/run"                 # private run folder (lists, plans, transfer manifests)
V="$HOME/lab22-data/egoexo4d_video"      # the one video folder (a different folder from the metadata folder egoexo4d)
ST="$P/driver"                           # markers, progress log, private step logs
KEY="$HOME/.lab22-key"
HOST="${CSF_HOST:-csf3}"                 # the ssh alias with ControlMaster (staging/ssh_config_snippet.txt)
EGO_R="scratch/egoexo_pilot"             # relative to the CSF home
RESERVE_GIB=10                           # at least 10 GiB must stay free on the laptop
LOG="$ST/progress.log"

mkdir -p "$ST" "$P/dry" "$P/transfer" "$V"; chmod 700 "$ST"
case "$P" in "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Library"*|*iCloud*|*"Mobile Documents"*) echo "refusing: private folder in a forbidden place"; exit 1;; esac

ts()  { date '+%Y-%m-%d %H:%M:%S'; }
log() { echo "$(ts) $*" | tee -a "$LOG"; }
die() { log "STOPPED: $*"; exit 1; }
free_gib() { df -k "$HOME" | awk 'NR==2 {printf "%.1f", $4/1048576}'; }
stopfile() { [ -e "$ST/STOP" ] && { log "PAUSED: stop file found; remove $ST/STOP and start the driver again to resume"; exit 0; }; return 0; }
SSHO=(-o BatchMode=yes -o ControlMaster=no -o PreferredAuthentications=none -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no)
need_ssh() { ssh -o BatchMode=yes -O check "$HOST" >/dev/null 2>&1 || die "no open SSH session to $HOST. Open one yourself (ssh $HOST, log in once, leave it open) and start the driver again. The driver never logs in."; }
cssh() { need_ssh; ssh "${SSHO[@]}" "$HOST" "$@"; }
crsync() { need_ssh; rsync -e "ssh ${SSHO[*]}" "$@"; }
# the key is read into this subshell only, passed to lab22 through its environment, never printed
lab22q() { ( export LAB22_API_KEY="$(cat "$KEY")"; . "$HOME/lab22-venv/bin/activate"; exec lab22 "$@" ); }
py() { python3 -I "$@"; }

# ---------------------------------------------------------------- preflight
log "driver start; laptop free ${RESERVE_GIB}+ GiB rule; free now $(free_gib) GiB"
stopfile
need_ssh
[ -r "$KEY" ]                         || die "the Lab22 key file is not readable (it is not read here, only tested)"
[ -x "$HOME/lab22-venv/bin/lab22" ]   || die "lab22 not found in ~/lab22-venv"
for f in takes_721.txt takes_meta.csv trial_uids.txt trial_run_uids.txt trial_names.txt reference_name.txt; do [ -s "$P/$f" ] || die "missing list $f"; done
cssh "test -d ~/$EGO_R/code/evaluation/4.2/egoexo/run && test -x ~/$EGO_R/code/evaluation/4.2/egoexo/run/slurm/csf_submit.sh && test -f ~/$EGO_R/env/venv/bin/activate" \
  || die "the CSF is not staged yet (code/env missing under ~/$EGO_R); the assistant stages it first"
cssh "umask 077; mkdir -p ~/$EGO_R/lists ~/$EGO_R/data ~/$EGO_R/logs" || die "cannot create CSF folders"
[ "$(echo "$(free_gib) >= $RESERVE_GIB + 2" | bc)" = 1 ] || die "less than $((RESERVE_GIB + 2)) GiB free on the laptop"

# ---------------------------------------------------------------- 1. size dry runs
if [ ! -e "$ST/size_check.done" ]; then
  log "size check: lab22 dry runs (nothing fetched)"
  lab22q download egoexo4d -o "$V" --parts downscaled_takes/448 --views exo --uid-file "$P/takes_721.txt" --dry-run --json \
        > "$P/dry/all721.json" 2> "$P/dry/all721.txt" || die "lab22 dry run (all 721) failed; see the private file $P/dry/all721.txt"
  lab22q download egoexo4d -o "$V" --parts downscaled_takes/448 --views exo --uid-file "$P/trial_run_uids.txt" --dry-run --json \
        > "$P/dry/trial.json" 2> "$P/dry/trial.txt" || die "lab22 dry run (trial) failed; see the private file $P/dry/trial.txt"
  py "$HERE/parse_dry_run.py" "$P/dry/trial.json" --stderr "$P/dry/trial.txt" --expect-takes 33 --cams 4 > "$ST/parse_trial.out" 2>&1 \
        || { tail -3 "$ST/parse_trial.out" | sed -E 's/takes\/[^ ]+/<path>/g' >> "$LOG"; die "parse_dry_run STOP on the trial list"; }
  py "$HERE/parse_dry_run.py" "$P/dry/all721.json" --stderr "$P/dry/all721.txt" --expect-takes 721 --cams 4 > "$ST/parse_all.out" 2>&1
  # the only acceptable STOP reason for the whole set is "would leave less than 10 GiB if fetched at once" (that is what batches are for)
  V_LINE=$(grep '^VERDICT:' "$ST/parse_all.out" | head -1)
  case "$V_LINE" in
    *"VERDICT: OK"*) ;;
    *) REST=$(echo "$V_LINE" | sed -E 's/^VERDICT: STOP: //; s/fetching this at once would leave less than 10 GiB free: plan batches \(plan_batches\.py\)//; s/[; ]//g')
       [ -z "$REST" ] || die "parse_dry_run STOP on the full list for a reason other than batching: $V_LINE" ;;
  esac
  grep -E 'files|bytes|GiB|takes' "$ST/parse_all.out" | grep -v -i 'take_uid' | head -12 | sed -E 's/^/    all721: /' >> "$LOG"
  [ -s "$V/.lab22/manifest.csv.gz" ] || die "the dry run did not leave .lab22/manifest.csv.gz; plan_batches needs it"
  py "$HERE/plan_batches.py" --manifest "$V/.lab22/manifest.csv.gz" --takes-meta "$P/takes_meta.csv" --out-dir "$P/batches" \
        --exclude "$P/trial_run_uids.txt" > "$ST/plan.out" 2>&1 || { sed -n 1,12p "$ST/plan.out" >> "$LOG"; die "plan_batches stopped (see lines above; column names, if listed, are not data)"; }
  sed -E 's/^/    plan: /' "$ST/plan.out" >> "$LOG"
  touch "$ST/size_check.done"; log "size check done"
fi
stopfile

# ---------------------------------------------------------------- 2. one batch
# args: <batch name> <uid file> <names file> <expected number of takes>
do_batch() {
  local name="$1" uids="$2" names="$3" n="$4" try m
  m="$ST/$name"
  [ -e "$m.deleted" ] && { log "$name: already finished, skipped"; return 0; }
  # --- fetch + delete the three other cameras at once + hash cam03
  if [ ! -e "$m.fetched" ]; then
    stopfile
    lab22q download egoexo4d -o "$V" --parts downscaled_takes/448 --views exo --uid-file "$uids" --dry-run --json \
          > "$ST/${name}_dry.json" 2> "$ST/${name}_dry.txt" || die "$name: lab22 dry run failed"
    py "$HERE/parse_dry_run.py" "$ST/${name}_dry.json" --stderr "$ST/${name}_dry.txt" --expect-takes "$n" --cams 4 > "$ST/${name}_parse.out" 2>&1 \
          || die "$name: parse_dry_run STOP (size, part or headroom under $RESERVE_GIB GiB): $(grep '^VERDICT:' "$ST/${name}_parse.out" | head -1)"
    log "$name: fetching $n takes (free $(free_gib) GiB)"
    for try in 1 2 3; do
      lab22q download egoexo4d -o "$V" --parts downscaled_takes/448 --views exo --uid-file "$uids" -y > "$ST/${name}_fetch.log" 2>&1 && break
      log "$name: fetch attempt $try failed"; [ "$try" = 3 ] && die "$name: lab22 fetch failed three times (private log $ST/${name}_fetch.log); run the driver again to resume"
      sleep 60; stopfile
    done
    py "$HERE/make_batch_manifest.py" --video-dir "$V" --names "$names" --batch "$name" --delete-other-cameras > "$ST/${name}_manifest.out" 2>&1 \
          || die "$name: make_batch_manifest stopped (see $ST/${name}_manifest.out)"
    log "$name: $(tail -1 "$ST/${name}_manifest.out") free now $(free_gib) GiB"
    touch "$m.fetched"
  fi
  # --- copy cam03 only
  if [ ! -e "$m.copied" ]; then
    stopfile
    cut -c67- "$P/transfer/$name.sha256" > "$P/transfer/$name.files"
    [ "$(wc -l < "$P/transfer/$name.files" | tr -d ' ')" = "$n" ] || die "$name: the transfer list does not hold $n files"
    cssh "umask 077; mkdir -p ~/$EGO_R/data/$name ~/$EGO_R/lists" || die "$name: cannot create the CSF folder"
    log "$name: rsync cam03 to the CSF"
    crsync -rlz --partial --stats --files-from="$P/transfer/$name.files" "$V/" "$HOST:$EGO_R/data/$name/" > "$ST/${name}_rsync.log" 2>&1 \
          || die "$name: rsync failed (private log $ST/${name}_rsync.log); start the driver again to resume"
    crsync -z "$P/transfer/$name.sha256" "$names" "$HOST:$EGO_R/lists/" >> "$ST/${name}_rsync.log" 2>&1 || die "$name: rsync of the lists failed"
    # the names file must be lists/<batch>_names.txt on the CSF
    [ "$(basename "$names")" = "${name}_names.txt" ] || cssh "cd ~/$EGO_R/lists && cp -f $(basename "$names") ${name}_names.txt" || die "$name: names file copy failed"
    grep -E 'Total transferred file size|bytes/sec|Number of files transferred|Number of regular files transferred' "$ST/${name}_rsync.log" | sed -E 's/^/    rsync: /' >> "$LOG"
    touch "$m.copied"
  fi
  # --- CSF-side hash check (a batch job; hashing only)
  if [ ! -e "$m.verified" ]; then
    stopfile
    local jid st i
    jid=$(cssh "cd ~/$EGO_R && BATCH=$name bash code/evaluation/4.2/egoexo/run/slurm/csf_submit.sh cpu --parsable code/evaluation/4.2/egoexo/run/slurm/egoexo_batch_verify.sbatch" | tr -d '[:space:]' | cut -d';' -f1)
    case "$jid" in ''|*[!0-9]*) die "$name: could not submit the verify job (got: '$jid')";; esac
    log "$name: CSF verify job $jid submitted"
    for i in $(seq 1 360); do   # up to 2 h
      st=$(cssh "sacct -j $jid -X -n -P -o State" 2>/dev/null | head -1 | tr -d '[:space:]')
      case "$st" in COMPLETED|FAILED|CANCELLED*|TIMEOUT*|OUT_OF_MEMORY|NODE_FAIL) break;; esac
      sleep 20; stopfile
    done
    cssh "tail -1 ~/$EGO_R/logs/egoexo_batch_verify.$jid.out" 2>/dev/null | grep -q 'BATCH VERIFIED' \
          || die "$name: the CSF hash check did NOT say BATCH VERIFIED (job $jid, state '$st'); the laptop copy is kept"
    log "$name: BATCH VERIFIED on the CSF (job $jid)"
    touch "$m.verified"
  fi
  # --- delete the laptop copy (only after verification)
  if [ ! -e "$m.deleted" ]; then
    py "$HERE/delete_laptop_batch.py" --video-dir "$V" --names "$names" --batch "$name" --verified > "$ST/${name}_delete.out" 2>&1 \
          || die "$name: delete_laptop_batch refused (see $ST/${name}_delete.out)"
    log "$name: laptop copy deleted; free $(free_gib) GiB"
    touch "$m.deleted"
  fi
}

# trial first (33 takes: the 32 seeded + the reference take), then the planned batches
do_batch trial "$P/trial_run_uids.txt" "$P/trial_names.txt" 33
touch "$ST/trial_on_csf.done"; log "TRIAL BATCH IS ON THE CSF AND VERIFIED (the assistant can submit the trial job)"
for b in "$P"/batches/batch_[0-9][0-9].txt; do
  [ -e "$b" ] || die "no planned batches found in $P/batches"
  name=$(basename "$b" .txt)
  n=$(wc -l < "$b" | tr -d ' ')
  do_batch "$name" "$b" "$P/batches/${name}_names.txt" "$n"
done
touch "$ST/ALL_BATCHES_DONE"
log "ALL BATCHES COPIED AND VERIFIED; laptop free $(free_gib) GiB. Driver finished."
