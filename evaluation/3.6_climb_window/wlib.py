"""
Step 3.6 (exploratory, not pre-registered): shared loader for the climb-window prototype.
Loads the FULL clip (the clips.py loader trims the Ego-Exo4D takes to the E1 window, which is the author's observed window and so must not be used here).
Keypoints: frozen pipeline (D-050: YOLOv8l-pose boxes + gated lock 0.5 + ViTPose-L), per-frame CSVs under ~/lab22-data/exp/pose/ (outside the repo).
Gap handling: occlusion_handling.fill_gaps (D-030): positions on 'observed' and 'tier2' frames, none on 'tier3'/'unavailable'.
Ego-Exo4D takes are called take_1 (uniandes) and take_2 (minnesota) everywhere that is written to the repo.
"""
from __future__ import annotations
import csv, sys
from dataclasses import dataclass
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evaluation/3.3_d030_artificial_gaps"))
import clips as C  # noqa: E402
import occlusion_handling as oh  # noqa: E402
from metrics import JointSeries  # noqa: E402

OWN = ["IMG_2412", "IMG_2416", "IMG_2417", "IMG_2419"]
EXCLUDED = ["IMG_2420"]          # camera pans (D-008, 6.2/6.3): never used for a threshold
TAKES = {"take_1": "uniandes", "take_2": "minnesota"}
ALL = OWN + list(TAKES)
EXP = C.EXP


@dataclass
class W:
    name: str
    n: int
    fps: float
    pos: dict      # joint -> (n,2) NaN where no usable position (observed or tier2 only)
    flag: dict     # joint -> (n,) str flag
    obs: dict      # joint -> (n,) bool, observed only (conf >= 0.5)
    box: np.ndarray
    torso: float   # clip median shoulder-mid to hip-mid distance, px (observed trunk frames)
    img_h: int = 0


def load_full(name: str, drop=None) -> W:
    """drop = (joint_names, first, length): artificial dropout (conf set to NaN) before gap filling, for the 3.6 sensitivity check only."""
    if name in OWN or name in EXCLUDED:
        csvp = EXP / "pose/OWN_A_vitpose" / f"{name}.csv"
        vid = REPO / "footage/test" / f"{name}.MOV"
        fps = C._fps(vid)
    else:
        priv = TAKES[name]
        csvp = EXP / "pose/A_vit" / f"{priv}.csv"
        vid = Path.home() / f"lab22-data/smoke/in_{priv}/cam03.mp4"
        fps = C._fps(vid)
    rows = list(csv.DictReader(open(csvp)))
    n = len(rows)
    assert [int(r["frame"]) for r in rows] == list(range(n))
    pos = {j: np.full((n, 2), np.nan) for j in C.COCO}
    conf = {j: np.full(n, np.nan) for j in C.COCO}
    box = np.full((n, 4), np.nan)
    f = lambda s: float(s) if s not in ("", None) else np.nan
    for i, r in enumerate(rows):
        box[i] = [f(r["bx"]), f(r["by"]), f(r["bw"]), f(r["bh"])]
        for k, j in enumerate(C.COCO):
            pos[j][i] = [f(r[f"x{k}"]), f(r[f"y{k}"])]
            conf[j][i] = f(r[f"c{k}"])
    if drop:
        for j in drop[0]:
            conf[j][drop[1]:drop[1] + drop[2]] = np.nan
    import cv2
    cap = cv2.VideoCapture(str(vid)); img_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)); cap.release()
    clip = C.Clip(name, n, fps, pos, conf, box, np.arange(n) / fps)
    filled = oh.fill_gaps(clip.joints())
    P, F, O = {}, {}, {}
    for j in C.BODY12:
        fj = filled[j]
        P[j] = np.array([p if p is not None else (np.nan, np.nan) for p in fj.positions], float)
        F[j] = np.array([fl.value for fl in fj.flags])
        O[j] = clip.observed(j)
    return W(name, n, fps, P, F, O, box, clip.torso, img_h)
