# Sourced by the Slurm scripts of the Ego-Exo4D run (D-061). Layout under the private scratch folder (mode 700):
#   stage/ (copied from the laptop)  env/venv  code/  weights/  lists/  data/<batch>/takes/<take>/...  pose/<take>/  logs/
export EGO="$HOME/scratch/egoexo_pilot"
export D050_YOLO_SHA="4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"
export CONDA_MODULE="apps/binapps/conda/miniforge3/26.9.4-0"     # from CSF3_GUIDE.md (a note, read 2026-11-23); re-check: module avail
umask 077
