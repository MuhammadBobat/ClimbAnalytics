"""Synthetic checks of label_climber.Session / check_out_dir and of score_labels (no Ego-Exo4D data, no window).
Run: e1-detectors/bin/python test_label_tools.py   (temp files go to $E1_TMP or the system temp folder)"""
import csv
import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import label_climber as LC  # noqa: E402
import score_labels as SL  # noqa: E402

with tempfile.TemporaryDirectory(dir=os.environ.get("E1_TMP")) as td:
    td = Path(td)
    # 1. synthetic video: 100 frames, a grey square moving right (no real footage)
    vid = td / "synthetic.mp4"
    wr = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"mp4v"), 30, (320, 180))
    for i in range(100):
        fr = np.full((180, 320, 3), 40, np.uint8)
        cv2.rectangle(fr, (10 + i, 60), (50 + i, 140), (200, 200, 200), -1)
        wr.write(fr)
    wr.release()
    cap = cv2.VideoCapture(str(vid))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 100
    # 2. session: frames 0,30,60,90
    p = td / "labels" / "synth_A.csv"
    s = LC.Session(list(range(0, 91, 30)), p)
    s.click(30.04, 100.0)          # frame 0
    s.skip()                        # frame 30
    s.start_sitter(); s.click(5, 5) # sitter, stays on frame 60
    assert s.frame == 60 and s.sitter == (60, 5, 5), (s.frame, s.sitter)
    s.click(70.0, 90.0)             # frame 60
    s.back(); s.click(71.0, 91.0)   # replace frame 60
    assert s.frame == 90
    s.back(); s.back(); s.skip()    # replace frame 30 by skip again, then at 60
    rows = list(csv.DictReader(open(p)))
    assert [(r["frame"], r["status"]) for r in rows] == [("0", "click"), ("30", "skip"), ("60", "click"), ("60", "sitter")], rows
    assert rows[0]["x"] == "30.0"
    # 3. resume: a new Session on the same file continues at the first unlabelled frame (90)
    s2 = LC.Session(list(range(0, 91, 30)), p)
    assert s2.frame == 90 and s2.sitter == (60, 5.0, 5.0) and len(s2.labels) == 3
    s2.click(80, 90)
    assert s2.done
    # 4. forbidden output folders
    for bad in (LC.REPO / "labels", Path.home() / "Desktop/x", Path.home() / "Documents/x", Path.home() / "Library/x",
                Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/x"):
        try:
            LC.check_out_dir(bad)
        except SystemExit:
            continue
        raise AssertionError(f"not refused: {bad}")
    LC.check_out_dir(Path.home() / "lab22-data/labels")
    # 5. scorer on synthetic labels and synthetic pose runs (box columns + 51 keypoint columns)
    ld, ed = td / "lab", td / "exp"
    ld.mkdir()
    for alias in SL.TAKES.values():
        with open(ld / f"{alias}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["frame", "status", "x", "y"])
            w.writerow([0, "click", 100, 100]); w.writerow([30, "click", 100, 100]); w.writerow([60, "click", 100, 100])
            w.writerow([90, "click", 100, 100]); w.writerow([120, "skip", "", ""]); w.writerow([60, "sitter", 300, 300])
    def pose_run(name, take, spec):   # spec: frame -> box (x,y,w,h) or None; joints all conf 0.9
        d = ed / "pose" / name
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{take}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["frame", "bx", "by", "bw", "bh"] + [f"{c}{k}" for k in range(17) for c in "xyc"])
            for f, b in spec.items():
                w.writerow([f] + ([*b] + [0, 0, 0.9] * 17 if b else [""] * 4 + [""] * 51))
    for take in SL.TAKES:
        for run in SL.RUNS:
            pose_run(run, take, {0: (50, 50, 100, 100),      # climber inside
                                 30: None,                    # missing
                                 60: (250, 250, 100, 100),    # sitter only
                                 90: (500, 500, 10, 10),      # neither
                                 120: (50, 50, 100, 100)})    # box on a skip frame
    SL.sys.argv = ["score_labels.py", "--labels-dir", str(ld), "--exp-dir", str(ed), "--out-prefix", str(td / "out")]
    SL.main()
    r = list(csv.DictReader(open(td / "out_scores.csv")))[0]
    assert (r["n_click_frames"], r["missing"], r["on_climber"], r["on_sitter"], r["neither"], r["both"], r["skip_with_box"]) == \
           ("4", "1", "1", "1", "1", "0", "1"), r
    assert abs(float(r["dist_median"]) - 2.8284) < 0.01, r   # distances 0, 2.83, 57.2 box heights
    assert (td / "out.md").exists()
    assert "nothing scored" in str(__import__("subprocess").run(
        [sys.executable, str(HERE / "score_labels.py"), "--labels-dir", str(td / "none")], capture_output=True, text=True).stderr)
print("all label-tool checks passed")
