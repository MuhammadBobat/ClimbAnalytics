"""
E1 stage A driver: runs cache_detector.py once per detector config as a subprocess with a watchdog
(no new log line for 20 min, or 90 min wall time -> kill, note it, go on). Finished units are skipped
(resume rule, PLAN.md). Notes go to evaluation/1.5/ledger_stageA_runs.csv (name, outcome, note).
Run with the e1-detectors python, in the background.
"""
import csv
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = Path.home() / "lab22-data/exp"
SW = Path.home() / "lab22-data/smoke/weights"
VW = HERE.parents[1] / "validation/weights"
LOCAL = {"yolov8n": VW / "yolov8n.pt", "yolov8s": SW / "yolov8s.pt", "yolov8m": SW / "yolov8m.pt", "yolov8l": SW / "yolov8l.pt"}
STALE, WALL = 20 * 60, 90 * 60

def configs():
    c = []
    for fam, sizes in [("yolov8", "nsml"), ("yolo11", "nsml"), ("yolo12", "nsml")]:
        for s in sizes:
            for sz in (640, 1280):
                key = f"{fam}{s}"
                c.append((f"{key}_{sz}", str(LOCAL.get(key, f"{key}.pt")), sz))
    for s in "nsml":
        for sz in (640, 1280):
            c.append((f"yolov8{s}pose_{sz}", f"yolov8{s}-pose.pt", sz))
    c += [("rtdetrl_640", "rtdetr-l.pt", 640), ("rtdetrx_640", "rtdetr-x.pt", 640),
          ("yoloxm_640", "yolox:m", 640), ("yoloxx_640", "yolox:x", 640)]
    return c

def free_gb():
    return shutil.disk_usage(Path.home()).free / 1e9

def main():
    runs = HERE / "ledger_stageA_runs.csv"
    (EXP / "weights").mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for name, weights, sz in configs():
        if only and name not in only:
            continue
        cdir = EXP / "cache" / name
        if (cdir / "uniandes.done").exists() and (cdir / "minnesota.done").exists():
            continue
        if free_gb() < 12:
            note(runs, name, "skipped", f"free disk {free_gb():.1f} GB < 12")
            continue
        logf = EXP / "logs" / f"stageA_{name}.log"
        cmd = [str(Path.home() / "venvs/e1-detectors/bin/python"), str(HERE / "cache_detector.py"),
               "--name", name, "--weights", weights, "--imgsz", str(sz)]
        errf = open(EXP / "logs" / f"stageA_{name}.err", "w")
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=EXP / "weights", stdout=errf, stderr=subprocess.STDOUT)
        outcome = None
        while p.poll() is None:
            time.sleep(15)
            last = logf.stat().st_mtime if logf.exists() else t0
            if time.time() - last > STALE or time.time() - t0 > WALL:
                p.kill()
                outcome = ("killed", "killed: no progress (stale 20 min or over 90 min wall)")
        if outcome is None:
            outcome = ("ok", f"{time.time() - t0:.0f}s") if p.returncode == 0 else ("failed", f"exit {p.returncode}; see logs/stageA_{name}.err")
        note(runs, name, *outcome)

def note(runs, name, outcome, text):
    new = not runs.exists()
    with open(runs, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["name", "outcome", "note"])
        w.writerow([name, outcome, text])
    print(name, outcome, text, flush=True)

if __name__ == "__main__":
    main()
