"""POST HOC, NOT PRE-REGISTERED, counts only (D-061 item 14). Reason codes of the lock rejections in frame windows of trial takes, by LIST NUMBER (no names).
For each window of frames: rows of lock.csv (one per rejected frame: the box the legacy rule would have picked, which the D-027/D-050 gate refused),
which check failed, and what the box did relative to the reference box (median height of the last 10 accepted boxes, h_ref):
  moved     = gate failed (centre farther than 0.5 h_ref from the last accepted centre; allowance does not grow with the gap, gate_v = 0) and size ok
  shrunk    = size failed with box height / h_ref < 1/1.75      enlarged = size failed with ratio > 1.75 (merging with another person cannot be
  told from other enlargement without frames); 'moved+shrunk' / 'moved+enlarged' when both failed.
Frames in the window with no lock row: 'accepted' (a box was followed) or 'absent' (reason no_box: no detector box at conf >= 0.1 at all).
Also: how many detector boxes at conf >= 0.5 there were (lock_frames n_boxes_main), and what the rule did instead (rule_outcome).
Usage: python trial_reason_codes.py --pose-root P --names N --take 15 --win 240-280 --win 530-545 ...   (repeat --take/--win groups with ':' : 15:240-280,530-545 22:60-80)
"""
import argparse, csv, collections, statistics, sys
from pathlib import Path


def classify(r):
    gate, size = r["check_failed"].startswith("gate"), "size" in r["check_failed"]
    ratio = float(r["h_ratio_to_ref"])
    if gate and not size: return "moved"
    if size and not gate: return "shrunk" if ratio < 1 else "enlarged"
    return "moved+" + ("shrunk" if ratio < 1 else "enlarged")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--pose-root", required=True); ap.add_argument("--names", required=True)
    ap.add_argument("spec", nargs="+", help="LISTNO:a-b,c-d,...")
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser(); names = [l.strip() for l in open(Path(a.names).expanduser()) if l.strip()]
    for sp in a.spec:
        no, wins = sp.split(":"); no = int(no); d = root / names[no - 1]
        lock = list(csv.DictReader(open(d / "lock.csv", newline="")))
        lf = list(csv.DictReader(open(d / "lock_frames.csv", newline="")))
        by = {int(r["frame_idx"]): r for r in lock}
        for w in wins.split(","):
            lo, hi = (int(x) for x in w.split("-")); hi = min(hi, len(lf) - 1)
            fr = range(lo, hi + 1); n = len(fr)
            rows = [by[f] for f in fr if f in by]
            acc = sum(1 for f in fr if lf[f]["reason"] == "accepted"); absent = sum(1 for f in fr if lf[f]["reason"] == "no_box")
            nb = [int(lf[f]["n_boxes_main"]) for f in fr]
            cls = collections.Counter(classify(r) for r in rows)
            out = collections.Counter(r["rule_outcome"] for r in rows)
            s = f"take {no} frames {lo}-{hi} ({n}): followed {acc}, rejected-box rows {len(rows)}, absent {absent}"
            if rows:
                dist = [float(r["dist_over_h_ref"]) for r in rows]; hr = [float(r["h_ratio_to_ref"]) for r in rows]; gp = [int(r["gap_before"]) for r in rows]
                s += (f" | codes {dict(collections.Counter(r['check_failed'] for r in rows))} | box did {dict(cls)}"
                      f" | centre distance / h_ref median {statistics.median(dist):.2f} (min {min(dist):.2f}, max {max(dist):.2f}; allowance {rows[0]['allowance_over_h_ref']})"
                      f" | height ratio median {statistics.median(hr):.2f} (min {min(hr):.2f}, max {max(hr):.2f}; limits 0.57 to 1.75)"
                      f" | frames since last followed box {min(gp)} to {max(gp)} | rule did instead {dict(out)}")
            s += f" | detector boxes at conf>=0.5 per frame: median {statistics.median(nb)}, max {max(nb)}"
            print(s)


if __name__ == "__main__":
    main()
