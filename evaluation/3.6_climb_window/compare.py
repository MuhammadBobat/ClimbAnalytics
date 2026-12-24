"""
Step 3.6 (exploratory): run the draft rule (rule.py, cut-offs frozen in cutoffs.json) on the clips; compare with the author's frames (takes only); dropout check.
Writes results.csv, dropout.csv, gaps_in_window.csv (frame numbers and counts only). Author frames: take_1 start 336 end 1462; take_2 end 598 (start unknown).
Own clips: the author's definition (first wall interaction; both hands on the finish hold) needs hold contact, which is not built; not observable from keypoints.
"""
import sys, csv
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule
HERE = __import__("pathlib").Path(__file__).parent
AUTH = {"take_1": dict(start=336, end=1462), "take_2": dict(start=None, end=598)}
res = []
def run(w):
    s = rule.find_start(w)
    out = dict(clip=w.name, n=w.n, fps=round(w.fps, 2), start=s["start"], floor=None if s["floor"] is None else round(s["floor"], 1),
               iters=s["iters"], first_in_frame=s.get("first_feet_in_frame"), note=s["note"])
    if s["start"] is not None:
        pel, wri = rule.end_a(w, s["start"]); bs, be, lvl = rule.end_b(w, s["start"])
        out.update(end_a_pelvis=pel, end_a_wrists=wri, end_b=bs, end_b_run_last=be, end_c=w.n - 1)
    return out
for nm in wlib.ALL + wlib.EXCLUDED:
    w = wlib.load_full(nm); r = run(w); r["excluded"] = nm in wlib.EXCLUDED; a = AUTH.get(nm, {})
    for k, key in (("start", "start"), ("end_a_pelvis", "end"), ("end_a_wrists", "end"), ("end_b", "end"), ("end_c", "end")):
        if a.get(key) is not None and r.get(k) is not None:
            r[f"gap_{k}_frames"] = r[k] - a[key]; r[f"gap_{k}_s"] = round((r[k] - a[key]) / w.fps, 2)
    res.append(r)
keys = []
for r in res:
    [keys.append(k) for k in r if k not in keys]
with open(HERE / "results.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, keys); wr.writeheader(); wr.writerows(res)
for r in res: print(r)

# gaps inside the window [start, end_b] (or [start, end_c] if END (b) not found)
rows = []
for r in res:
    if r.get("start") is None: continue
    w = wlib.load_full(r["clip"]); lo = r["start"]; hi = r["end_b"] if r.get("end_b") is not None else w.n - 1
    for grp, js in (("pelvis(hips)", ("left_hip", "right_hip")), ("feet(ankles)", ("left_ankle", "right_ankle")), ("wrists", ("left_wrist", "right_wrist"))):
        fl = np.array([[w.flag[j][t] for j in js] for t in range(lo, hi + 1)])
        anyflag = lambda v: (fl == v).any(axis=1)
        t3 = anyflag("tier3") | anyflag("unavailable")
        rows.append(dict(clip=r["clip"], window=f"{lo}-{hi}", group=grp, frames=hi - lo + 1, tier2_frames=int(anyflag("tier2").sum()),
                         tier3_or_unavailable_frames=int(t3.sum()), tier3_runs=len(rule.runs(t3)),
                         longest_tier3_run=max([e - s + 1 for s, e in rule.runs(t3)], default=0),
                         edge_clipped_box_frames=int(((w.box[lo:hi + 1, 1] + w.box[lo:hi + 1, 3]) >= w.img_h * rule.EDGE_FRAC).sum())))
with open(HERE / "gaps_in_window.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(rows[0])); wr.writeheader(); wr.writerows(rows)

# synthetic dropout: hips+ankles+wrists removed for L frames at four places; shift of START / END (a pelvis) / END (b) vs baseline
base = {r["clip"]: r for r in res}
drows = []
for nm in wlib.ALL:
    b = base[nm]
    if b.get("start") is None: continue
    hi = b["end_b"] if b.get("end_b") is not None else b["n"] - 1
    places = {"before_start": b["start"] - 40, "at_start": b["start"], "mid_window": (b["start"] + hi) // 2, "at_end_b": (hi - 5) if b.get("end_b") is not None else hi - 20}
    for L in (10, 30):
        for pl, f0 in places.items():
            f0 = max(0, f0)
            w = wlib.load_full(nm, drop=(["left_hip", "right_hip", "left_ankle", "right_ankle", "left_wrist", "right_wrist"], f0, L))
            r = run(w)
            d = dict(clip=nm, gap_len=L, place=pl, gap_first=f0)
            for k in ("start", "end_a_pelvis", "end_b"):
                d[f"{k}_base"] = b.get(k); d[f"{k}_new"] = r.get(k)
                d[f"{k}_shift"] = None if (b.get(k) is None or r.get(k) is None) else r[k] - b[k]
            drows.append(d)
with open(HERE / "dropout.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(drows[0])); wr.writeheader(); wr.writerows(drows)
for d in drows: print(d)
