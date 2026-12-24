#!/bin/bash
# The one place that submits Ego-Exo4D jobs (D-061). Usage (login node):  csf_submit.sh cpu|gpu [sbatch args] script.sbatch
# Adds the partition and the Slurm ACCOUNT from $EGO/site.env (CSF only, not in the repo: CPU_ACCT and GPU_ACCT). The GPU account is
# the one whose QOS holds the user's GPU limits (sacctmgr, RUNBOOK H). Nothing else is submitted from here; no other project is touched.
source "$HOME/scratch/egoexo_pilot/stage/csf_env.sh" 2>/dev/null || source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
kind=${1:?cpu or gpu}; shift
case "$kind" in
  cpu) : "${CPU_ACCT:?CPU_ACCT missing in site.env}"; exec sbatch -p "$CPUP" -A "$CPU_ACCT" "$@" ;;
  gpu) : "${GPU_ACCT:?GPU_ACCT missing in site.env}"; exec sbatch -p "$GPUP" -A "$GPU_ACCT" "$@" ;;
  *) echo "cpu or gpu"; exit 2 ;;
esac
