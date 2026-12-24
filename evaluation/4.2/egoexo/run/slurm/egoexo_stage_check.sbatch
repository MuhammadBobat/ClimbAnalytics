#!/bin/bash --login
#SBATCH -J egoexo_stage_check
#SBATCH -p gpuL
#SBATCH -G 1
#SBATCH -n 1
#SBATCH -c 4
#SBATCH -t 0-1
#SBATCH -o logs/%x.%j.out
# One short GPU job that runs pipeline code on a SYNTHETIC image only (no Ego-Exo4D data): versions, the NumPy fault test
# (D-038, on the CSF's Python), CUDA, and an offline load + one forward pass of YOLOv8l-pose and ViTPose-L.
source "$HOME/scratch/egoexo_pilot/code/evaluation/4.2/egoexo/run/slurm/csf_env.sh"
load_conda; source "$EGO/env/venv/bin/activate"
export HF_HOME="$EGO/weights/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 YOLO_OFFLINE=1 YOLO_CONFIG_DIR="$EGO/env/ultralytics" MPLCONFIGDIR="$EGO/env/mpl"
cd "$EGO/code" || exit 1
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
python - <<'PY'
import sys, numpy, scipy, torch, transformers, ultralytics, cv2
print("python", sys.version.split()[0], "| numpy", numpy.__version__, "| torch", torch.__version__, "| cuda available", torch.cuda.is_available(),
      "| transformers", transformers.__version__, "| ultralytics", ultralytics.__version__, "| opencv", cv2.__version__)
assert numpy.__version__ == "2.3.2", "NumPy must be 2.3.2 (D-038)"
assert torch.cuda.is_available(), "no CUDA"
PY
[ $? = 0 ] || exit 1
python -m unittest discover -s tests -p 'test_numpy_temporary_elision.py' -v 2>&1 | tail -6    # (a top-level 'tests' package in site-packages hides tests.<name>; discover by path)
python - <<'PY'
import sys, numpy as np, torch
from pathlib import Path
sys.path.insert(0, "validation")
import validate_vitpose as v
det, proc, model = v.load_models("cuda", "yolov8l-pose.pt")
img = (np.random.default_rng(0).random((448, 796, 3)) * 255).astype("uint8")       # noise, not data
boxes = v.detect_person_boxes(det, img, 0.25, "cuda")
from PIL import Image
kp, sc = v.run_pose(proc, model, Image.fromarray(img), v.PersonBox(100, 100, 200, 300, 0.9), "cuda")
print("detector boxes on noise:", len(boxes), "| pose output:", tuple(np.asarray(kp).shape), tuple(np.asarray(sc).shape), "| OK")
PY
