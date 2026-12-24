"""
Step 3.6 (exploratory): derive the cut-off values of rule.py from the clips' own signals. Run BEFORE any comparison with the author's frames
(this script never reads the author's frame numbers). IMG_2420 is excluded (camera pans). Writes cutoffs.json and cutoffs_log.csv (aggregates only).
Quantile levels (0.95, 0.10, 0.75, 0.10) are conventions with no literature source; the VALUES come from the data.
"""
import sys, json, csv
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule

H, rows = [], []
pool_flicker, pool_sep, pool_together = [], [], []
W = {nm: wlib.load_full(nm) for nm in wlib.ALL}
# 1. H_OFF: median over clips of the per-clip p95 of the lowest-foot height in the first NREF in-frame frames (on-floor noise band, in torsos)
ref_floor = {}
for nm, w in W.items():
    la, ra, ok = rule.feet_state(w); low = rule.lowest_foot_y(la, ra); idx = np.where(ok)[0]; ref = idx[:rule.NREF]
    fl = float(np.median(low[ref])); ref_floor[nm] = fl
    p95 = float(np.percentile((fl - low[ref]) / w.torso, 95)); H.append(p95)
    rows.append(dict(clip=nm, item="ref_p95_lowest_foot_height_torsos", value=round(p95, 4)))
H_OFF = float(np.median(H))
# 2. N_STAY: p95 of the lengths of off-floor runs other than each clip's longest (the flicker), initial floor, H_OFF
for nm, w in W.items():
    rs = rule.runs(rule.off_mask(w, ref_floor[nm], H_OFF)); L = sorted(e - s + 1 for s, e in rs)
    pool_flicker += L[:-1]
    rows.append(dict(clip=nm, item="off_runs_lengths", value=" ".join(map(str, L))))
N_STAY = int(np.ceil(np.percentile(pool_flicker, 95))) if pool_flicker else 1
# 3. wrist separation (D_PAIR) and together-run lengths (N_HOLD), over each clip's longest off-floor run
for nm, w in W.items():
    rs = rule.runs(rule.off_mask(w, ref_floor[nm], H_OFF)); s, e = max(rs, key=lambda r: r[1] - r[0])
    sep, my = rule.wrist_stats(w); seg = np.arange(w.n); seg = (seg >= s) & (seg <= e)
    pool_sep += list(sep[seg & np.isfinite(sep)])
D_PAIR = float(np.percentile(pool_sep, 10))
for nm, w in W.items():
    rs = rule.runs(rule.off_mask(w, ref_floor[nm], H_OFF)); s, e = max(rs, key=lambda r: r[1] - r[0])
    sep, my = rule.wrist_stats(w); seg = (np.arange(w.n) >= s) & (np.arange(w.n) <= e)
    tr = [b - a + 1 for a, b in rule.runs(seg & np.isfinite(sep) & (sep <= D_PAIR))]
    pool_together += tr
    rows.append(dict(clip=nm, item="together_run_lengths", value=" ".join(map(str, sorted(tr)))))
N_HOLD = int(np.ceil(np.percentile(pool_together, 75))) if pool_together else 1
out = dict(H_OFF=H_OFF, N_STAY=N_STAY, D_PAIR=D_PAIR, Q_TOP=0.10, N_HOLD=N_HOLD, EDGE_FRAC=rule.EDGE_FRAC, NREF=rule.NREF,
           derivation=dict(H_OFF="median over the 6 clips of the per-clip p95 of lowest-foot height (torsos) in the first 30 in-frame frames",
                           N_STAY="p95 of off-floor run lengths other than each clip's longest, pooled",
                           D_PAIR="p10 of wrist-wrist distance (torsos) over each clip's longest off-floor run, pooled",
                           Q_TOP="per-clip level = p10 of mean-wrist y over the window (top decile of height); quantile is a convention",
                           N_HOLD="p75 of the lengths of runs with wrist distance <= D_PAIR inside the longest off-floor run, pooled"),
           n_flicker_runs=len(pool_flicker), n_sep_frames=len(pool_sep), n_together_runs=len(pool_together))
json.dump(out, open(__import__("pathlib").Path(__file__).parent / "cutoffs.json", "w"), indent=1)
with open(__import__("pathlib").Path(__file__).parent / "cutoffs_log.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, ["clip", "item", "value"]); wr.writeheader(); wr.writerows(rows)
print(json.dumps(out, indent=1)); [print(r) for r in rows]
