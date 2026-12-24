"""Moments and boxes for the viewing aid (D-061 item 14), from the CSF outputs; list numbers only, no names. Run on the CSF.
  python view_moments_gen.py moments|boxes <pose-root> <names file> <list numbers ...>
moments: list_no,fps,n_frames,length_s,last_accepted_frame,first_rejected_frame,t_last_s,t_first_s,frame_10s_before,t_10s_before_s,jump_times_s
  first_rejected = first frame of the LONGEST run of consecutive frames that have a rejected-box row (lock.csv); last_accepted = the last frame before it
  where a box was followed; with no rejected rows both are the middle frame (nothing to look at but the whole clip). jump_times_s: 0, 25, 50, 75 % of the
  take, the 10-s-before point, the last accepted and the first rejected time (seconds, sorted, ';'-separated).
boxes: list_no,frame,kind,x,y,w,h  (acc = box followed, rej = box the gate refused)."""
import csv, json, sys
from pathlib import Path

what, root, names_f, nums = sys.argv[1], Path(sys.argv[2]).expanduser(), sys.argv[3], [int(x) for x in sys.argv[4:]]
names = [l.strip() for l in open(Path(names_f).expanduser()) if l.strip()]
if what == "moments":
    print("list_no,fps,n_frames,length_s,last_accepted_frame,first_rejected_after,t_last_accepted_s,t_first_rejected_s,frame_10s_before,t_10s_before_s,jump_times_s")
else:
    print("list_no,frame,kind,x,y,w,h")
for i in nums:
    d = root / names[i - 1]
    if what == "moments":
        vm = json.load(open(d / "meta.json")); fps = float(vm["fps"]); N = int(vm["n_video_frames"])
        lf = list(csv.DictReader(open(d / "lock_frames.csv"))); acc = [r["reason"] == "accepted" for r in lf]
        rej = sorted({int(r["frame_idx"]) for r in csv.DictReader(open(d / "lock.csv"))})
        if rej:
            best, bs, cur, st = 0, 0, 0, None
            for k, f in enumerate(rej):
                if k and f == rej[k - 1] + 1: cur += 1
                else: cur, st = 1, f
                if cur > best: best, bs = cur, st
            first = bs
            last = next((f for f in range(first - 1, -1, -1) if acc[f]), 0)
        else:
            first = last = N // 2
        b10 = max(0, last - int(round(10 * fps)))
        jumps = sorted({0.0, round(N / fps * .25, 1), round(N / fps * .5, 1), round(N / fps * .75, 1), round(b10 / fps, 1), round(last / fps, 1), round(first / fps, 1)})
        print(f"{i},{fps:.3f},{N},{N / fps:.1f},{last},{first},{last / fps:.2f},{first / fps:.2f},{b10},{b10 / fps:.2f},{';'.join(f'{t:g}' for t in jumps)}")
    else:
        seen = set()
        for r in csv.DictReader(open(d / "keypoints.csv")):
            f = int(r["frame_idx"])
            if f in seen or r["bbox_w"] in ("", None): continue
            seen.add(f); print(f"{i},{f},acc,{r['bbox_x']},{r['bbox_y']},{r['bbox_w']},{r['bbox_h']}")
        for r in csv.DictReader(open(d / "lock.csv")):
            print(f"{i},{r['frame_idx']},rej,{r['rejected_x']},{r['rejected_y']},{r['rejected_w']},{r['rejected_h']}")
