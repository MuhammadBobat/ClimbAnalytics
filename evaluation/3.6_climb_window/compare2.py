"""
Step 3.6 round 2 (exploratory; changes chosen AFTER seeing round 1, so NOT pre-registered): fallback START, END = highest wrists with (b) as a check, bridging of <=20-frame unknown stretches.
Writes results2.csv, dropout2.csv. Author frames: take_1 start 336, end 1462; take_2 end 598. Own-clip frames and take_2 start: PENDING (given later by the author).
"""
import sys, csv
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule
HERE = __import__("pathlib").Path(__file__).parent
AUTH = {"take_1": dict(start=336, end=1462), "take_2": dict(start=None, end=598)}
def run(w, bridge_gap=rule.BRIDGE_MAX, fallback=True):
    s = rule.find_start_v2(w, bridge_gap, fallback)
    out = dict(clip=w.name, fps=round(w.fps, 2), n=w.n, start=s["start"], status=s["status"], rule_start=s["rule_start"], fallback_start=s["fallback_start"], first_in_frame=s["first_in_frame"])
    if s["start"] is not None:
        pel, wri = rule.end_a(w, s["start"]); bs, be, _ = rule.end_b(w, s["start"])
        out.update(end_wrists=wri, end_wrists_uncertain=rule.wrist_gap_near(w, wri), end_b_check=bs, end_pelvis_info=pel)
    return out
res = []
for nm in wlib.ALL + wlib.EXCLUDED:
    w = wlib.load_full(nm); r = run(w); r["excluded"] = nm in wlib.EXCLUDED
    r0 = run(w, bridge_gap=0, fallback=False); r["start_no_bridge_no_fallback"] = r0["start"]; r["status_no_fallback"] = r0["status"]
    a = AUTH.get(nm, {})
    for k, key in (("start", "start"), ("end_wrists", "end")):
        if a.get(key) is not None and r.get(k) is not None:
            r[f"gap_{k}_frames"] = r[k] - a[key]; r[f"gap_{k}_s"] = round((r[k] - a[key]) / w.fps, 2)
    if nm in wlib.OWN or nm == "take_2" and "gap_start_frames" not in r:
        r["author_check"] = "pending (author frames to follow)"
    res.append(r)
keys = []
for r in res: [keys.append(k) for k in r if k not in keys]
with open(HERE / "results2.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, keys); wr.writeheader(); wr.writerows(res)
for r in res: print(r)

base = {r["clip"]: r for r in res}
drows = []
J = ["left_hip", "right_hip", "left_ankle", "right_ankle", "left_wrist", "right_wrist"]
for nm in wlib.ALL:
    b = base[nm]
    if b["start"] is None: continue
    end = b["end_wrists"]
    places = {"at_start": b["start"], "inside_first_run": b["start"] + 60, "mid_window": (b["start"] + end) // 2}
    for L in (10, 20, 30):
        for pl, f0 in places.items():
            w = wlib.load_full(nm, drop=(J, f0, L))
            for br in (0, rule.BRIDGE_MAX):
                r = run(w, bridge_gap=br)
                drows.append(dict(clip=nm, gap_len=L, place=pl, gap_first=f0, bridge=br, start_base=b["start"], start_new=r["start"], status_new=r["status"],
                                  start_shift=None if r["start"] is None else r["start"] - b["start"], end_wrists_base=end, end_wrists_new=r.get("end_wrists"),
                                  end_shift=None if r.get("end_wrists") is None else r["end_wrists"] - end, end_uncertain=r.get("end_wrists_uncertain")))
with open(HERE / "dropout2.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(drows[0])); wr.writeheader(); wr.writerows(drows)
