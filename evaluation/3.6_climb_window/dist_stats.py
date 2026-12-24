"""Exploratory: distributions used to set the cut-offs (no author frame numbers used). Prints aggregates only."""
import sys; sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib
IMGH = {"IMG_2412":1920,"IMG_2416":1920,"IMG_2417":1920,"IMG_2419":1920,"IMG_2420":1920,"take_1":448,"take_2":448}
NREF=30
for nm in wlib.ALL:
    w = wlib.load_full(nm); H=IMGH[nm]
    la,ra = w.pos["left_ankle"][:,1], w.pos["right_ankle"][:,1]
    edge = (w.box[:,1]+w.box[:,3]) >= H*0.99
    feet = np.isfinite(la)&np.isfinite(ra)&~edge
    idx = np.where(feet)[0]
    ref = idx[:NREF]
    low = np.maximum(la,ra)
    floor = np.median(low[ref])
    T=w.torso
    print(f"{nm}: feet_in_frame frames {feet.sum()}/{w.n}, first {idx[0]}, edge-clipped box frames {edge.sum()}, ref frames {ref[0]}-{ref[-1]}, floor {floor:.0f}, T {T:.0f}")
    r=(floor-low[ref])/T
    print(f"   ref lowest-foot height/T: min {r.min():.3f} p95 {np.percentile(r,95):.3f} max {r.max():.3f}  range of y {np.ptp(low[ref])/T:.3f}T")
    hl=(floor-la)/T; hr=(floor-ra)/T
    lowfoot=np.fmin(hl,hr); lowfoot[~feet]=np.nan
    for th in (0.1,0.2,0.3,0.5,0.75,1.0):
        off=np.where(np.isfinite(lowfoot), lowfoot>th, False)
        # runs
        d=np.diff(np.r_[0,off.astype(int),0]); s=np.where(d==1)[0]; e=np.where(d==-1)[0]
        L=e-s
        print(f"   H_OFF {th}: off frames {off.sum()}, runs {len(L)}, first run start {s[0] if len(s) else None}, run lens {sorted(L.tolist())[:12]}")
