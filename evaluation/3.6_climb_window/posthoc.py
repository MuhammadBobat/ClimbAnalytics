"""
Step 3.6 POST HOC (written after seeing compare.py output; not pre-set): (1) floor-iteration history per clip; (2) variant V0 = floor from the first 30 in-frame frames only, no re-estimation.
Same cut-offs. Writes posthoc.csv. Takes only compared with the author's frames (take_1 start 336, take_2 none).
"""
import sys, csv
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule
rows = []
for nm in wlib.ALL:
    w = wlib.load_full(nm); s = rule.find_start(w)
    la, ra, ok = rule.feet_state(w); low = rule.lowest_foot_y(la, ra); idx = np.where(ok)[0]
    fl0 = float(np.median(low[idx[:rule.NREF]])); c = rule.cut()
    s0 = rule.first_stay(rule.off_mask(w, fl0, c["H_OFF"]), int(c["N_STAY"]))
    rows.append(dict(clip=nm, iter_hist=" ".join(f"{i}:{f}:{st}" for i, f, st in s.get("hist", [])), start_iterated=s["start"], start_V0=s0, floor_V0=round(fl0, 1),
                     V0_minus_author_start_frames=(None if nm != "take_1" or s0 is None else s0 - 336)))
    print(rows[-1])
with open(__import__("pathlib").Path(__file__).parent / "posthoc.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(rows[0])); wr.writeheader(); wr.writerows(rows)
