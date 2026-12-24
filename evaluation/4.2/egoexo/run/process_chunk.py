"""Ego-Exo4D whole-take run (D-061): process one chunk of a batch's takes on one GPU, resumable, on the CSF.

Usage (from egoexo_run.sbatch):
  python process_chunk.py --repo <code root> --data-dir <batch data dir> --list <take-name list> --pose-root <output root>
                          --chunk <0-based> --nchunks K [--minibatch 10] [--vitpose-hash-file F]

Frozen pipeline, unchanged (D-050): validation/validate_vitpose.py --preset yolov8l-pose-gate0.5 --no-overlay on the WHOLE take
(every frame). The mini-batch's run_info.txt must show that preset and the D-050 detector hash or the chunk stops (exit 3).
Per take, in <pose-root>/<take>/: keypoints.csv, flags.csv, lock.csv, lock_frames.csv (from validate_vitpose.py), perframe.csv and
meta.json (postprocess_take.py), then DONE (written last). A take with DONE is skipped on a re-run (resumable from cache);
a take without it is deleted and redone. Exit code 1 if any take failed this run (so Slurm shows it and resubmit_failed.sh acts).
No frame, id or commentary is printed: take keys appear only in private files on the cluster.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

D050_PRESET = "yolov8l-pose-gate0.5"
D050_YOLO_SHA256 = "4be6ab6c6eca601cb1b7356751cd93af42990abde92cab02c79652159f1dcf42"
VIDEO_REL = "frame_aligned_videos/downscaled/448/cam03.mp4"
TAKE_FILES = {"keypoints": "keypoints.csv", "flags": "flags.csv", "lock": "lock.csv", "lock_frames": "lock_frames.csv"}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def select_chunk(names: list[str], chunk: int, nchunks: int) -> list[str]:
    """Deterministic split: sorted names, every nchunks-th starting at chunk (0-based). Same list + K -> same split on every re-run."""
    if not (0 <= chunk < nchunks):
        raise ValueError("chunk out of range")
    return sorted(set(names))[chunk::nchunks]


def pending(names: list[str], pose_root: Path) -> list[str]:
    return [n for n in names if not (pose_root / n / "DONE").exists()]


def check_run_info(text: str) -> None:
    if f"preset: {D050_PRESET}" not in text or D050_YOLO_SHA256 not in text:
        raise SystemExit(3)


def load_expected() -> dict:
    return json.load(open(Path(__file__).resolve().parent / "expected_hashes.json"))


def vitpose_hashes(hash_file: Path, expected: dict) -> dict:
    """The ViTPose-L file hashes recorded at staging (weights.sha256, lines under hf/hub/.../snapshots/<revision>/); must equal expected_hashes.json."""
    got = {}
    for line in open(hash_file):
        h, p = line.rstrip("\n").split("  ", 1)
        if f"/snapshots/{expected['vitpose_revision']}/" in p and not p.endswith("/"):
            got[p.rsplit("/", 1)[1]] = h
    if got != expected["vitpose_files"]:
        raise SystemExit(3)
    return got


def video_meta(path: Path) -> dict:
    import cv2
    cap = cv2.VideoCapture(str(path))
    m = {"fps": float(cap.get(cv2.CAP_PROP_FPS) or 30.0), "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
         "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), "n_video_frames_header": int(cap.get(cv2.CAP_PROP_FRAME_COUNT))}
    cap.release()
    return m


def run_minibatch(args, takes: list[str], work: Path, log) -> dict[str, dict]:
    """Run validate_vitpose.py on these takes; return {take: summary row} for takes that produced a summary row without error."""
    shutil.rmtree(work, ignore_errors=True)
    (work / "in").mkdir(parents=True)
    for t in takes:
        os.symlink(Path(args.data_dir) / "takes" / t / VIDEO_REL, work / "in" / f"{t}.mp4")
    cmd = [sys.executable, str(Path(args.repo) / "validation" / "validate_vitpose.py"), "--input-dir", str(work / "in"),
           "--output-dir", str(work / "out"), "--preset", D050_PRESET, "--no-overlay"]
    t0 = time.time()
    r = subprocess.run(cmd, stdout=open(work / "run.log", "w"), stderr=subprocess.STDOUT)
    wall = time.time() - t0
    log(f"mini-batch of {len(takes)}: exit {r.returncode}, wall {wall:.0f} s")
    if r.returncode != 0 or not (work / "out" / "summary.csv").exists():
        return {}
    check_run_info((work / "out" / "run_info.txt").read_text())
    rows = {Path(x["video"]).stem: x for x in csv.DictReader(open(work / "out" / "summary.csv", newline=""))}
    for x in rows.values():
        x["_batch_wall_s"] = wall
        x["_batch_size"] = len(takes)
    return {t: rows[t] for t in takes if t in rows and not rows[t].get("error")}


def finish_take(args, take: str, work: Path, row: dict, extra: dict) -> None:
    import postprocess_take as pp
    dest = Path(args.pose_root) / take
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for key, name in TAKE_FILES.items():
        src = work / "out" / f"{take}_{key}.csv"
        if src.exists():
            shutil.copy2(src, dest / name)
    vpath = Path(args.data_dir) / "takes" / take / VIDEO_REL
    vm = video_meta(vpath)
    vm["n_video_frames"] = int(row["total_frames"]) if row.get("total_frames") else vm["n_video_frames_header"]
    counts = pp.postprocess(dest / "keypoints.csv", dest / "lock_frames.csv", vm, dest) if (dest / "keypoints.csv").exists() else None
    meta = {"take_key": take, "video_sha256": sha256_file(vpath), "keypoints_sha256": sha256_file(dest / "keypoints.csv"),
            **vm, "validate_summary": {k: row[k] for k in ("total_frames", "missing_detection_frames", "flagged_frames", "mean_confidence", "processing_seconds")},
            "postprocess": counts, **extra}
    (dest / "meta.json").write_text(json.dumps(meta, indent=1))
    (dest / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")      # written last


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--pose-root", required=True)
    ap.add_argument("--chunk", type=int, required=True)
    ap.add_argument("--nchunks", type=int, required=True)
    ap.add_argument("--minibatch", type=int, default=10)
    ap.add_argument("--vitpose-hash-file", default=None)
    args = ap.parse_args(argv)
    sys.path.insert(0, str(Path(args.repo)))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    for var in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        if os.environ.get(var) != "1":
            print(f"stop: {var} must be 1 (models are read from the staged copy, no network)", file=sys.stderr)
            return 3
    pose_root = Path(args.pose_root)
    for sub in ("_work", "_timing", "_failed"):
        (pose_root / sub).mkdir(parents=True, exist_ok=True)
    tag = f"{os.environ.get('SLURM_ARRAY_JOB_ID', 'local')}_{args.chunk}"
    logf = open(pose_root / "_timing" / f"{tag}.log", "a")
    log = lambda s: (print(s, flush=True), logf.write(s + "\n"), logf.flush())
    names = [x.strip() for x in open(args.list) if x.strip()]
    mine = select_chunk(names, args.chunk, args.nchunks)
    todo = pending(mine, pose_root)
    log(f"chunk {args.chunk}/{args.nchunks}: {len(mine)} takes, {len(mine) - len(todo)} already done, {len(todo)} to do")
    for t in todo:      # a take without DONE is partial: remove it before redoing
        shutil.rmtree(pose_root / t, ignore_errors=True)
    expected = load_expected()
    vit = vitpose_hashes(Path(args.vitpose_hash_file), expected) if args.vitpose_hash_file else None
    if vit is None:
        print("stop: --vitpose-hash-file is required (the ViTPose-L hashes go into the run record)", file=sys.stderr)
        return 3
    extra = {"vitpose_files": vit, "vitpose_revision": expected["vitpose_revision"], "job_id": os.environ.get("SLURM_JOB_ID"), "array_job_id": os.environ.get("SLURM_ARRAY_JOB_ID"),
             "vitpose_snapshot_hashes_file_sha256": sha256_file(Path(args.vitpose_hash_file)) if args.vitpose_hash_file else None,
             "preset": D050_PRESET, "yolo_weights_sha256": D050_YOLO_SHA256}
    record = pose_root / "_timing" / f"{tag}.run_record.txt"      # the run record: preset, weights hashes, versions
    record.write_text("preset: %s\nyolov8l-pose.pt sha256: %s\nViTPose-L revision: %s\n%s\njob: %s array: %s node: %s\npython: %s\n" % (
        D050_PRESET, D050_YOLO_SHA256, expected["vitpose_revision"], "".join(f"ViTPose-L {k} sha256: {v}\n" for k, v in vit.items()),
        extra["job_id"], extra["array_job_id"], os.uname().nodename, sys.version.split()[0]))
    failed, done_now = [], 0
    timing = open(pose_root / "_timing" / f"{tag}.csv", "a", newline="")
    tw = csv.writer(timing)
    if timing.tell() == 0:
        tw.writerow(["take_key", "total_frames", "processing_seconds", "batch_wall_seconds", "batch_size"])
    work = pose_root / "_work" / f"chunk_{args.chunk}"

    def commit(rows: dict[str, dict]) -> None:
        """Post-process and mark done every take of a finished run NOW (the next run reuses and wipes the work folder)."""
        nonlocal done_now
        for t, row in rows.items():
            try:
                finish_take(args, t, work, row, extra)
                done_now += 1
                tw.writerow([t, row["total_frames"], row["processing_seconds"], "%.1f" % row["_batch_wall_s"], row["_batch_size"]])
                timing.flush()
            except Exception as e:                           # type only: no identifier in the log
                log(f"postprocess failed: {type(e).__name__}")
                shutil.rmtree(pose_root / t, ignore_errors=True)
                failed.append(t)

    for i in range(0, len(todo), args.minibatch):
        group = todo[i:i + args.minibatch]
        rows = run_minibatch(args, group, work, log)
        commit(rows)
        left = [t for t in group if t not in rows]
        if left and len(group) > 1:                          # isolate a failing take: redo the missing ones alone
            for t in left:
                r1 = run_minibatch(args, [t], work, log)
                commit(r1)
                if t not in r1:
                    failed.append(t)
        else:
            failed.extend(left)
        shutil.rmtree(work, ignore_errors=True)
    (pose_root / "_failed" / f"{tag}.txt").write_text("".join(t + "\n" for t in failed))
    log(f"chunk {args.chunk}: done now {done_now}, failed {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
