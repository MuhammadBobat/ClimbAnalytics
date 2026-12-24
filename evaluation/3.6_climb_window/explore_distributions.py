"""Exploratory: coarse per-bin traces of feet / pelvis / wrist height (px, y down) per clip. No author frame numbers are used or shown here."""
import sys; sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib
B = int(sys.argv[1]) if len(sys.argv) > 1 else 30
for nm in wlib.ALL:
    w = wlib.load_full(nm)
    print(f"== {nm} n={w.n} fps={w.fps:.2f} torso={w.torso:.1f}px")
    la, ra = w.pos["left_ankle"][:, 1], w.pos["right_ankle"][:, 1]
    hip = (w.pos["left_hip"][:, 1] + w.pos["right_hip"][:, 1]) / 2
    wr = np.nanmin(np.c_[w.pos["left_wrist"][:, 1], w.pos["right_wrist"][:, 1]], axis=1) if False else None
    for s in range(0, w.n, B):
        sl = slice(s, s + B)
        nm_ = lambda a: np.nanmedian(a[sl]) if np.isfinite(a[sl]).any() else float("nan")
        lw, rw = w.pos["left_wrist"][:, 1], w.pos["right_wrist"][:, 1]
        print(f"{s:5d} L_ank {nm_(la):7.1f} R_ank {nm_(ra):7.1f} hip {nm_(hip):7.1f} Lwr {nm_(lw):7.1f} Rwr {nm_(rw):7.1f}  feet_vis {np.mean(np.isfinite(la[sl]) & np.isfinite(ra[sl])):.2f}")
