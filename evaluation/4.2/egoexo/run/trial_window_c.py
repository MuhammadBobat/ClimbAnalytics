"""POST HOC, NOT PRE-REGISTERED (D-061 item 14, author's option b of 2026-12-24): gate check (c) re-run INSIDE the D-058 climb window of the
trial takes, with the bounds of trial_gate.py UNCHANGED (untracked share <= 0.020, no untracked run over 20 frames, lock-rejection rows per
frame <= 0.0164). It does not replace the gate: the gate (whole takes) stays NOT PASSED. Counts only: takes are numbered 1..N in list order,
no name or id is printed; no group measure (no group is read); no manifest is written.
Window = the D-058 rule exactly as build_manifest.py applies it (find_start_v2, end_a) to the take's own keypoints; a take with no determined
window is counted and left out of the pooled figures. Untracked = lock_frames reason != 'accepted' (as in the gate); rejections = rows of
lock.csv whose frame_idx lies in the window.
Usage: python trial_window_c.py --pose-root ~/scratch/egoexo_pilot/pose --names lists/trial_names.txt
"""
import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_manifest as bm  # noqa: E402
from trial_gate import C_UNTRACKED, C_GAP, C_REJECT, longest_run  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose-root", required=True)
    ap.add_argument("--names", required=True)
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser()
    names = [l.strip() for l in open(Path(a.names).expanduser()) if l.strip()]
    print("POST HOC, NOT PRE-REGISTERED: check (c) inside the D-058 window of the trial takes; bounds unchanged "
          f"(untracked <= {C_UNTRACKED}, longest run <= {C_GAP}, rejections/frame <= {C_REJECT}). The whole-take gate is unchanged: NOT PASSED.")
    print("take# | window frames | untracked | share | longest untracked run | rejection rows | rej/frame | window status")
    tot_f = tot_u = tot_r = long_takes = n_win = n_none = 0
    for i, n in enumerate(names, 1):
        d = root / n
        vm = json.load(open(d / "meta.json"))
        w = bm.load_w(d / "keypoints.csv", int(vm["height"]), float(vm["fps"]))
        win = bm.window(w)
        if win["start"] is None or win["end"] is None or win["end"] < win["start"]:
            n_none += 1
            print(f"{i:2d} | no window ({win['start_status']})")
            continue
        s, e = int(win["start"]), int(win["end"])
        lf = list(csv.DictReader(open(d / "lock_frames.csv", newline="")))
        un = [r["reason"] != "accepted" for r in lf[s:e + 1]]
        rej = sum(1 for r in csv.DictReader(open(d / "lock.csv", newline="")) if s <= int(r["frame_idx"]) <= e)
        nf, nu, lr = len(un), sum(un), longest_run(un)
        n_win += 1; tot_f += nf; tot_u += nu; tot_r += rej; long_takes += lr > C_GAP
        print(f"{i:2d} | {nf} | {nu} | {nu/nf:.3f} | {lr} | {rej} | {rej/nf:.3f} | {win['start_status']}")
    print(f"takes with a window: {n_win} of {len(names)}; without: {n_none}; window frames pooled: {tot_f}")
    if tot_f:
        u, r = tot_u / tot_f, tot_r / tot_f
        print(f"POOLED IN WINDOW: untracked share {u:.4f} (bound {C_UNTRACKED}) {'ok' if u <= C_UNTRACKED else 'ABOVE'}; "
              f"takes with an untracked run over {C_GAP} frames: {long_takes} (bound 0) {'ok' if long_takes == 0 else 'ABOVE'}; "
              f"lock-rejection rows per frame {r:.4f} (bound {C_REJECT}) {'ok' if r <= C_REJECT else 'ABOVE'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
