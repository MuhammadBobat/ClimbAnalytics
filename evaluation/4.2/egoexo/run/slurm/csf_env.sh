# Sourced by the Slurm scripts of the Ego-Exo4D run (D-061). Layout under the private scratch folder (mode 700):
#   stage/ (copied from the laptop)  env/venv  code/  weights/  lists/  data/<batch>/takes/<take>/...  pose/<take>/  logs/  site.env
export EGO="$HOME/scratch/egoexo_pilot"
export D050_YOLO_SHA="4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"
# Confirmed on the live CSF with the read-only commands of RUNBOOK H, 2026-12-24 (D-061 item 13): this module's Python is 3.14.9.
export CONDA_MODULE="apps/binapps/conda/miniforge3/26.9.4-0"
# Partitions confirmed with sinfo/scontrol; the ACCOUNTS are not in the repo: they are in $EGO/site.env (CSF only), see csf_submit.sh.
export CPUP="serial" GPUP="gpuL"
[ -f "$EGO/site.env" ] && . "$EGO/site.env"
load_conda() {
  [ "$CONDA_MODULE" = "UNSET" ] && { echo "CONDA_MODULE is UNSET: edit csf_env.sh (RUNBOOK H)"; exit 9; }
  module purge && module load "$CONDA_MODULE" || { echo "module load failed"; exit 9; }
}
umask 077
