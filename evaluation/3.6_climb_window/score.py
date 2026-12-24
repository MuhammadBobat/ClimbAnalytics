"""
Step 3.6 round 3 (exploratory, post hoc): score the frozen rule against the author's observed frames; diagnose take_2 START (walking). Rule and cut-offs unchanged
(fallback run length 20 frames = D-030 limit, post hoc, lower bound). Own clips, take_2 and take_1 only; aggregates and frame numbers. Writes scores.csv, diag_take2_start.csv, diag_end.csv.
"""
import sys, csv
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule
HERE = __import__("pathlib").Path(__file__).parent
AUTH = {"IMG_2412": (0, 696), "IMG_2416": (34, 761), "IMG_2417": (177, 952), "IMG_2419": (41, 670), "take_2": (153, 598), "take_1": (336, 1462)}
rows, dend = [], []
W = {}
for nm, (a_s, a_e) in AUTH.items():
    w = wlib.load_full(nm); W[nm] = w; s = rule.find_start_v2(w); pel, wri = rule.end_a(w, s["start"])
    r = dict(clip=nm, fps=round(w.fps, 2), start_status=s["status"], rule_start=s["start"], author_start=a_s, rule_end=wri, author_end=a_e,
             end_uncertain=rule.wrist_gap_near(w, wri), rule_start_184_fallback=(s["rule_start"] if s["status"] == "fallback" else None))
    for k, a in (("start", a_s), ("end", a_e)):
        v = r[f"rule_{k}"]; g = v - a
        r[f"{k}_gap_frames"] = g; r[f"{k}_gap_s"] = round(g / w.fps, 2); r[f"{k}_sign"] = "late" if g > 0 else ("early" if g < 0 else "exact")
    rows.append(r)
    sep, my = rule.wrist_stats(w); T = w.torso
    dend.append(dict(clip=nm, mean_wrist_y_at_author_end_minus_at_rule_end_torsos=round((my[a_e] - my[wri]) / T, 3), wrist_sep_at_author_end_torsos=round(float(sep[a_e]), 3),
                     wrist_sep_at_rule_end_torsos=round(float(sep[wri]), 3), min_wrist_y_between_frames=f"{min(a_e, wri)}-{max(a_e, wri)}"))
for r in rows: print(r)
for d in dend: print(d)
for fn, data in (("scores.csv", rows), ("diag_end.csv", dend)):
    with open(HERE / fn, "w", newline="") as f:
        wr = csv.DictWriter(f, list(data[0])); wr.writeheader(); wr.writerows(data)
# take_2: why does the rule say 38?
w = W["take_2"]; T = w.torso; la, ra, ok = rule.feet_state(w); low = rule.lowest_foot_y(la, ra); high = np.fmin(la, ra)
floor = rule.find_start_v2(w)["floor"]; hip = rule.pelvis_y(w); hx = (w.pos["left_hip"][:, 0] + w.pos["right_hip"][:, 0]) / 2
c = rule.cut(); print("floor", floor, "T", T, "H_OFF px", c["H_OFF"] * T)
out = []
for t in list(range(0, 200, 10)) + [38, 153]:
    out.append(dict(frame=t, lower_foot_height_px=round(floor - low[t], 1), lower_foot_height_torsos=round((floor - low[t]) / T, 3),
                    higher_foot_height_torsos=round((floor - high[t]) / T, 3), foot_gap_torsos=round((low[t] - high[t]) / T, 3), pelvis_y_px=round(hip[t], 1), pelvis_x_px=round(hx[t], 1)))
out.sort(key=lambda d: d["frame"])
with open(HERE / "diag_take2_start.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(out[0])); wr.writeheader(); wr.writerows(out)
for o in out: print(o)
# pelvis horizontal travel (torsos) before/after the author's start; vertical drift of lower ankle
print("pelvis x travel 0-153 (T):", round(abs(hx[153] - hx[0]) / T, 2), " 153-300:", round(abs(hx[300] - hx[153]) / T, 2))
off = (floor - low) / T
print("jitter: std of lower-foot y over frames 0-29 (px):", round(float(np.nanstd(low[:30])), 2))
# post hoc sensitivity of START to H_OFF (NOT applied; frozen rule is H_OFF = cutoffs.json); iterated floor, N_STAY 184, feet-in-frame start only
sens = []
for nm, (a_s, a_e) in AUTH.items():
    for h in (c["H_OFF"], 0.25, 0.5, 1.0):
        r = rule.find_start(W[nm], h_off=h)["start"]
        sens.append(dict(clip=nm, H_OFF_torsos=round(h, 3), start=r, gap_to_author_frames=None if r is None else r - a_s))
with open(HERE / "sensitivity_h_off_posthoc.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, list(sens[0])); wr.writeheader(); wr.writerows(sens)
for r in sens: print(r)
