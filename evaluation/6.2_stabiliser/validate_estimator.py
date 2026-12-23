"""
Step 6.2: accuracy check of the camera-motion estimator with KNOWN injected shake (own clip only; frames in memory, nothing written).
Frames 200 to 399 of IMG_2416 are re-estimated after each frame is shifted by an independent random offset (SD 1.0 px per axis at full
resolution) and rotated by an independent random angle (SD 0.05 deg) about the image centre. The estimate of the injected motion is
(estimated displacement with injection) minus (estimated displacement of the same frames without injection); it is compared with the truth.
Output: estimator_validation.csv (one row).
"""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import estimate_motion as E  # noqa: E402
import shake_lib as S  # noqa: E402

NAME, FIRST, LAST = "IMG_2416", 200, 399
rng = np.random.default_rng(7)
n = LAST - FIRST + 1
off = rng.normal(0, 1.0, (n, 2)); ang = rng.normal(0, 0.05, n)


def inject(t, fr):
    h, w = fr.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), float(ang[t]), 1.0)
    M[:, 2] += off[t]
    return cv2.warpAffine(fr, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


tmp = Path.home() / "lab22-data/exp/occl/shake"
E.run(NAME, FIRST, LAST, None, tmp / "_val_plain.npz")
E.run(NAME, FIRST, LAST, inject, tmp / "_val_inj.npz")
res = []
q = np.array([540.0, 1000.0])   # a point near the pelvis of this clip
d = {}
for k in ("plain", "inj"):
    z = np.load(tmp / f"_val_{k}.npz")
    d[k] = S.camera_displacement(S.cumulative(z["M"][0], z["ok"]), q)
est = d["inj"] - d["plain"]
# truth: image displacement of q caused by the injected similarity (relative to frame 0 of the window), same convention
def disp(i):
    M = cv2.getRotationMatrix2D((540.0, 960.0), float(ang[i]), 1.0)
    p = M[:, :2] @ q + M[:, 2] + off[i]
    return p - q
truth = np.array([disp(i) for i in range(n)])
truth = truth - truth[0]
est = est - est[0]
W = S.window_frames(30.0)
e_hp = S.highpass(est - truth, W)
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
row = dict(clip=NAME, frames=n, injected_hp_rms_px=rms(S.highpass(truth, W)), error_hp_rms_px=rms(e_hp),
           error_raw_rms_px=rms(est - truth), error_max_px=float(np.abs(est - truth).max()),
           injected_rot_deg_sd=0.05, injected_offset_px_sd=1.0)
with open(HERE / "estimator_validation.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n"); w.writeheader(); w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in row.items()})
for k in ("plain", "inj"):
    (tmp / f"_val_{k}.npz").unlink()
print(row)
