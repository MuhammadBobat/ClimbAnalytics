"""
E1 stage B driver (exploratory, post hoc, not pre-registered): writes the tracks of the chosen combinations, then runs
pose_run.py per run as a subprocess with the same watchdog as run_stage_a.py (20 min without a log line or 90 min wall
-> kill, note, go on; finished runs are skipped). Notes: ledger_stageB_runs.csv.
Tracks: A = yolov8lpose_640 + T1 gated (cm=0.25 g0=0.5 s=1.75 c=0.1); B = rtdetrx_640 + T1 gated (cm=0.5 g0=0.5 s=1.75
c=0.1 acq=tall); C = yolov8mpose_640 + T1 gated (cm=0.25 g0=0.5 s=1.75 c=0.1); BASE = yolov8n_640 + the D-027 values.
"""
import csv
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = Path.home() / "lab22-data/exp"
E1 = str(Path.home() / "venvs/e1-detectors/bin/python")
NP = str(Path.home() / "venvs/climbanalytics-np232/bin/python")
TRACKS = {
    "A": ("yolov8lpose_640", "T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf"),
    "B": ("rtdetrx_640", "T1 gated cm=0.5 g0=0.5 s=1.75 c=0.1 N=None acq=tall"),
    "C": ("yolov8mpose_640", "T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf"),
    "BASE": ("yolov8n_640", "T1 gated cm=0.5 g0=0.25 s=1.75 c=0.1 N=None acq=conf"),
}
RUNS = [  # name, pose, tracks, skbox
    ("A_vit", "vitpose", "A", False), ("A_rtm", "rtmpose", "A", False), ("A_yp", "yolopose", "A", False),
    ("B_vit", "vitpose", "B", False), ("C_vit", "vitpose", "C", False), ("BASE_vit", "vitpose", "BASE", False),
    ("B_rtm", "rtmpose", "B", False), ("C_rtm", "rtmpose", "C", False),
    ("A_vit_sk", "vitpose", "A", True), ("A_rtm_sk", "rtmpose", "A", True),
]
STALE, WALL = 20 * 60, 90 * 60


def note(name, outcome, text):
    p = HERE / "ledger_stageB_runs.csv"
    new = not p.exists()
    with open(p, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run", "outcome", "note"])
        w.writerow([name, outcome, text])
    print(name, outcome, text, flush=True)


def main():
    for slug, (det, label) in TRACKS.items():
        if not (EXP / "tracks" / slug / "minnesota.csv").exists():
            subprocess.run([E1, str(HERE / "make_tracks.py"), det, label, slug], check=True)
    only = set(sys.argv[1:])
    for name, pose, trk, sk in RUNS:
        if only and name not in only:
            continue
        out = EXP / "pose" / name
        if (out / "uniandes.done").exists() and (out / "minnesota.done").exists():
            continue
        py = NP if pose == "vitpose" else E1
        cmd = [py, str(HERE / "pose_run.py"), "--pose", pose, "--tracks", trk, "--out", name,
               "--yolo-weights", "yolov8l-pose.pt"] + (["--skbox"] if sk else [])
        env = {**__import__("os").environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
        logf = EXP / "logs" / f"pose_{name}.log"
        err = open(EXP / "logs" / f"pose_{name}.err", "w")
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=EXP / "weights", stdout=err, stderr=subprocess.STDOUT, env=env)
        out_o = None
        while p.poll() is None:
            time.sleep(15)
            last = logf.stat().st_mtime if logf.exists() else t0
            if time.time() - last > STALE or time.time() - t0 > WALL:
                p.kill()
                out_o = ("killed", "killed: no progress (stale 20 min or over 90 min wall)")
        if out_o is None:
            out_o = ("ok", f"{time.time() - t0:.0f}s") if p.returncode == 0 else ("failed", f"exit {p.returncode}; logs/pose_{name}.err")
        note(name, *out_o)


if __name__ == "__main__":
    main()
