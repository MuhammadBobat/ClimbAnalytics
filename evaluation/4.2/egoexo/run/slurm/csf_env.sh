# Sourced by the Slurm scripts of the Ego-Exo4D run (D-061). Layout under the private scratch folder (mode 700):
#   stage/ (copied from the laptop)  env/venv  code/  weights/  lists/  data/<batch>/takes/<take>/...  pose/<take>/  logs/
export EGO="$HOME/scratch/egoexo_pilot"
export D050_YOLO_SHA="4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"
# UNCONFIRMED: the Python/conda module name is NOT assumed. Set it after running the read-only commands of RUNBOOK section H on the live CSF.
export CONDA_MODULE="UNSET"
load_conda() {
  [ "$CONDA_MODULE" = "UNSET" ] && { echo "CONDA_MODULE is UNSET: edit csf_env.sh (RUNBOOK H)"; exit 9; }
  module purge && module load "$CONDA_MODULE" || { echo "module load failed"; exit 9; }
}
umask 077
