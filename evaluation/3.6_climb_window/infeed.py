"""Exploratory info: run structure of 'both feet in frame' on take_1 (counts and frame numbers only), to explain the fallback START."""
import sys; sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
import numpy as np, wlib, rule, csv
w = wlib.load_full("take_1"); la, ra, ok = rule.feet_state(w)
rs = rule.runs(ok); rows = [dict(first=s, last=e, length=e - s + 1) for s, e in rs]
b = rule.bridge(ok, ok, 20)
rows2 = [dict(first=s, last=e, length=e - s + 1) for s, e in rule.runs(b)]
with open(__import__("pathlib").Path(__file__).parent / "take_1_in_frame_runs.csv", "w", newline="") as f:
    wr = csv.writer(f); wr.writerow(["kind", "first", "last", "length"])
    for r in rows: wr.writerow(["in_frame", *r.values()])
    for r in rows2: wr.writerow(["in_frame_bridged_20", *r.values()])
print("runs>=30:", [r for r in rows if r["length"] >= 30]); print("bridged>=30:", [r for r in rows2 if r["length"] >= 30]); print("n runs", len(rows))
