"""POST HOC, NOT PRE-REGISTERED, counts only (D-061 item 14, author's option a of 2026-12-24). Takes are numbered 1..N in list order; no name or id
is printed; no group is read; no frame is viewed. Changes nothing in the gate.
Part 1: for takes with no D-058 window, which condition of rule.find_start_v2 failed (mutually exclusive, in this order):
  A  fewer than NREF frames with both feet seen (ok) -> 'undetermined' at once;
  B  feet not seen before first_in_frame > 0 (floor reference invalid) AND no run of FALLBACK_N frames with both feet in frame;
  C  feet seen from frame 0 but the rule's floor/off-floor test never finds N_STAY consecutive frames off the floor.
Part 2: lock rejection rows (lock.csv) per take: rows, distinct frames, runs of consecutive frames, longest run, position (thirds of the take;
  inside/outside the D-058 window), most rows on one frame (a count of boxes rejected at the same moment), and the reason column counts.
"""
import argparse, csv, json, sys, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_manifest as bm  # noqa: E402
import rule  # noqa: E402


def runs(frames):
    fr = sorted(set(frames)); out = []; cur = 0; prev = None
    for f in fr:
        cur = cur + 1 if prev is not None and f == prev + 1 else 1
        if prev is None or f != prev + 1: out.append(0)
        out[-1] = cur; prev = f
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--pose-root", required=True); ap.add_argument("--names", required=True)
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser()
    names = [l.strip() for l in open(Path(a.names).expanduser()) if l.strip()]
    cond = collections.Counter(); wininfo = {}
    print("PART 1: takes without a D-058 window; take# | frames | first both-feet frame | both-feet frames (NREF=%d) | longest both-feet run | condition | untracked share | first accepted frame" % rule.NREF)
    for i, n in enumerate(names, 1):
        d = root / n; vm = json.load(open(d / "meta.json"))
        w = bm.load_w(d / "keypoints.csv", int(vm["height"]), float(vm["fps"])); win = bm.window(w)
        has = win["start"] is not None and win["end"] is not None and win["end"] >= win["start"]
        wininfo[i] = (int(win["start"]), int(win["end"])) if has else None
        if has: continue
        la, ra, ok = rule.feet_state(w); import numpy as np; idx = np.where(ok)[0]
        s = rule.find_start_v2(w)
        if len(idx) < rule.NREF: c = "A"
        elif idx[0] > 0 and s["fallback_start"] is None: c = "B"
        elif idx[0] == 0 and s["rule_start"] is None: c = "C"
        else: c = "other"
        cond[c] += 1
        lf = list(csv.DictReader(open(d / "lock_frames.csv", newline="")))
        un = [r["reason"] != "accepted" for r in lf]; acc = [k for k, x in enumerate(un) if not x]
        lr = 0; cur = 0
        for x in ok: cur = cur + 1 if x else 0; lr = max(lr, cur)
        print(f"{i:2d} | {w.n} | {int(idx[0]) if len(idx) else -1} | {len(idx)} | {lr} | {c} | {sum(un)/len(un):.2f} | {acc[0] if acc else -1}")
    print("CONDITION COUNTS:", dict(cond), "of", sum(cond.values()), "takes without a window")
    print("PART 2: rejection rows per take: take# | rows | distinct frames | runs of consecutive frames | longest run | thirds (first/mid/last) | in window / outside | max rows on one frame | check_failed counts")
    for i, n in enumerate(names, 1):
        d = root / n; rows = list(csv.DictReader(open(d / "lock.csv", newline="")))
        if not rows: continue
        N = int(json.load(open(d / "meta.json"))["n_video_frames"]); fr = [int(r["frame_idx"]) for r in rows]
        th = [sum(1 for f in fr if f * 3 // N == k) for k in range(3)]
        rr = runs(fr); per = collections.Counter(fr)
        w_ = wininfo.get(i); inw = sum(1 for f in fr if w_ and w_[0] <= f <= w_[1]) if w_ else None
        print(f"{i:2d} | {len(rows)} | {len(set(fr))} | {len(rr)} | {max(rr)} | {th} | {('%d / %d' % (inw, len(fr) - inw)) if w_ else 'no window'} | {max(per.values())} | {dict(collections.Counter(r['check_failed'] for r in rows))}")


if __name__ == "__main__":
    main()
