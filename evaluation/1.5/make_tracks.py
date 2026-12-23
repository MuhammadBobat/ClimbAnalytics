"""
E1: write the tracked box per frame for one (detector, rule label) as CSV outside the repo, for the pose runs.
  e1-detectors/bin/python make_tracks.py <detector> "<rule label>" <slug>
Output: ~/lab22-data/exp/tracks/<slug>/<take>.csv with frame,x,y,w,h,conf (empty fields when no box).
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e1lib as L  # noqa: E402

det, label, slug = sys.argv[1:4]
for t in L.WINDOWS:
    fr = L.load_cache(L.EXP / "cache" / det / f"{t}.csv", L.N_FRAMES[t])
    tr = L.track_from_label(fr, label)
    out = L.EXP / "tracks" / slug
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{t}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "x", "y", "w", "h", "conf"])
        for i, b in enumerate(tr):
            w.writerow([i] + ([b.x, b.y, b.w, b.h, b.conf] if b else ["", "", "", "", ""]))
print("wrote", slug)
