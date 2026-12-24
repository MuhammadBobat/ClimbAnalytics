"""Ego-Exo4D whole-take run: the TRIAL GATE checks (RUNBOOK section E; D-061). Counts and verdicts only; no identifier is printed.

Usage (on the CSF, after the trial job):
  python trial_gate.py --pose-root ~/scratch/egoexo_pilot/pose --names lists/trial_names.txt --reference-name <take name> \
      --reference-csv lists/reference_laptop_keypoints.csv --transfer-sha lists/trial.sha256 [--weights-dir ~/scratch/egoexo_pilot/weights]

Pass checks, FIXED BEFORE THE TRIAL (committed first). Every number below is an engineering choice with no literature source unless a
report is named; the author may overrule any of them, but not after seeing the trial result without marking it 'not pre-registered'.
 (a) every trial take has all output files, and the per-frame files have one row per video frame.
 (b) the REFERENCE take (processed on the laptop with the D-050 configuration, E1 'A_vit', 1,521 frames) re-run on the CSF agrees:
     same number of video frames; boxes present on the same frames within 1 per cent of frames (15 of 1,521); over frames and joints where both
     runs have confidence >= 0.5, the distance between the two keypoints in units of the laptop box height has MEDIAN <= 0.010 and
     95th PERCENTILE <= 0.050. Basis for the size: D-050's own-clip comparison of two runs of the same configuration (different library
     versions, same hardware) gave a median hip-midpoint distance of 0.002 to 0.003 and a 95th percentile of at most 0.0094 box heights
     (evaluation/1.5/frozen_own_clips_comparison.csv); the tolerance is about 3 times that median and 5 times that 95th percentile because
     this comparison is across hardware (Apple MPS against an NVIDIA GPU) and uses all 17 joints.
 (c) not worse than the earlier results (numbers from the reports), pooled over the trial takes, on WHOLE takes:
     untracked frames (no accepted box) share <= 0.020 (evaluation/1.5/REPORT.md: tracked share 0.980 on the Uniandes climb window; whole-take
     laptop value for the reference take 25/1,521 = 0.0164); no take with an untracked run longer than 20 frames (E1's pre-registered gap
     mark; the report: 0 gaps over 20 on both takes) -- the number of such takes is printed; lock rejections (rows of *_lock.csv) per frame
     <= 0.0164 (my choice: the own clips of D-050 had 0 of 5,866 frames, but they have no other person in view, so the worst earlier whole-take
     untracked share is used as the bound). Identity switches cannot be counted without labels and are NOT checked.
 (d) hashes: every take's video hash equals the laptop's list; the reference video hash equals the laptop file's; meta.json of every take has
     the D-050 preset, the YOLO hash and the ViTPose-L hash-list hash of the staged list; (with --weights-dir) the weight files re-hashed
     here equal expected_hashes.json (the YOLO file = D-050, the three ViTPose-L files = the values logged in D-061 before the trial).
No group measure is computed here or anywhere on trial takes (no per-group breakdown is printed). Exit code 0 only if all four pass.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FILES = ["keypoints.csv", "flags.csv", "lock.csv", "lock_frames.csv", "perframe.csv", "meta.json", "DONE"]
B_BOX_FRAMES_FRAC, B_MEDIAN, B_P95 = 0.01, 0.010, 0.050
C_UNTRACKED, C_GAP, C_REJECT = 0.020, 20, 0.0164


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def longest_run(flags) -> int:
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def check_a(root: Path, names: list[str]) -> tuple[bool, str]:
    bad = 0
    for n in names:
        d = root / n
        if not all((d / f).exists() for f in FILES):
            bad += 1
            continue
        nv = json.load(open(d / "meta.json"))["n_video_frames"]
        pf = sum(1 for _ in open(d / "perframe.csv")) - 1
        lf = sum(1 for _ in open(d / "lock_frames.csv")) - 1
        if pf != nv or lf != nv:
            bad += 1
    return bad == 0, f"takes {len(names)}, takes with a missing file or a per-frame row count different from the video's: {bad}"


def load_laptop(path: Path) -> dict:
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        t = int(r["frame"])
        if r["bx"] == "":
            out[t] = None
            continue
        out[t] = {"box": [float(r[k]) for k in ("bx", "by", "bw", "bh")],
                  "kp": {k: (float(r[f"x{k}"]), float(r[f"y{k}"]), float(r[f"c{k}"])) for k in range(17)}}
    return out


def load_csf(path: Path) -> dict:
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        t = int(r["frame_idx"])
        e = out.setdefault(t, {"box": [float(r[k]) for k in ("bbox_x", "bbox_y", "bbox_w", "bbox_h")], "kp": {}})
        e["kp"][int(r["keypoint_id"])] = (float(r["x"]), float(r["y"]), float(r["confidence"]))
    return out


def check_b(root: Path, ref: str, ref_csv: Path) -> tuple[bool, str]:
    lap, csf = load_laptop(ref_csv), load_csf(root / ref / "keypoints.csv")
    nv = json.load(open(root / ref / "meta.json"))["n_video_frames"]
    same_frames = nv == len(lap)
    lap_box = {t for t, v in lap.items() if v}
    csf_box = set(csf)
    diff = len(lap_box ^ csf_box)
    d = []
    for t in lap_box & csf_box:
        h = lap[t]["box"][3]
        for k, (x, y, c) in lap[t]["kp"].items():
            x2, y2, c2 = csf[t]["kp"][k]
            if c >= 0.5 and c2 >= 0.5:
                d.append(np.hypot(x - x2, y - y2) / h)
    med, p95 = (float(np.median(d)), float(np.percentile(d, 95))) if d else (float("nan"), float("nan"))
    ok = same_frames and diff <= B_BOX_FRAMES_FRAC * len(lap) and med <= B_MEDIAN and p95 <= B_P95
    return ok, (f"video frames equal: {same_frames} ({nv} vs {len(lap)}); frames where only one run has a box: {diff} (limit {B_BOX_FRAMES_FRAC * len(lap):.0f}); "
                f"joint pairs compared {len(d)}; distance in laptop box heights: median {med:.4f} (limit {B_MEDIAN}), 95th percentile {p95:.4f} (limit {B_P95})")


def check_c(root: Path, names: list[str]) -> tuple[bool, str]:
    frames = untracked = rej = 0
    long_gap_takes = 0
    for n in names:
        lf = list(csv.DictReader(open(root / n / "lock_frames.csv", newline="")))
        un = [r["reason"] != "accepted" for r in lf]
        frames += len(lf); untracked += sum(un)
        long_gap_takes += longest_run(un) > C_GAP
        rej += sum(1 for _ in open(root / n / "lock.csv")) - 1
    u, r = untracked / frames, rej / frames
    ok = u <= C_UNTRACKED and long_gap_takes == 0 and r <= C_REJECT
    return ok, (f"frames {frames}; untracked share {u:.4f} (limit {C_UNTRACKED}); takes with an untracked run over {C_GAP} frames: {long_gap_takes} (limit 0); "
                f"lock-rejection rows per frame {r:.4f} (limit {C_REJECT})")


def check_d(root: Path, names: list[str], ref: str, transfer_sha: Path, weights_dir: Path | None) -> tuple[bool, str]:
    exp = json.load(open(HERE / "expected_hashes.json"))
    listed = {}
    for line in open(transfer_sha):
        h, p = line.rstrip("\n").split("  ", 1)
        listed[p.split("/")[1]] = h
    bad_video = bad_meta = 0
    for n in names:
        m = json.load(open(root / n / "meta.json"))
        bad_video += m["video_sha256"] != listed.get(n)
        bad_meta += not (m.get("preset") == "yolov8l-pose-gate0.5" and m.get("yolo_weights_sha256") == exp["yolov8l-pose.pt"]
                         and m.get("vitpose_files") == {k: v for k, v in exp["vitpose_files"].items()})
    ref_ok = json.load(open(root / ref / "meta.json"))["video_sha256"] == exp["reference_take_cam03_video_sha256"]
    w_ok, w_txt = True, "weights not re-hashed (no --weights-dir)"
    if weights_dir:
        got = {"yolo": sha(weights_dir / "yolov8l-pose.pt")}
        snap = weights_dir / "hf" / "hub" / "models--usyd-community--vitpose-plus-large" / "snapshots" / exp["vitpose_revision"]
        vit = {f: sha(snap / f) for f in exp["vitpose_files"]}
        w_ok = got["yolo"] == exp["yolov8l-pose.pt"] and vit == exp["vitpose_files"]
        w_txt = f"weight files re-hashed on the CSF match the pinned values: {w_ok}"
    ok = bad_video == 0 and bad_meta == 0 and ref_ok and w_ok
    return ok, (f"takes whose video hash differs from the laptop list: {bad_video}; takes whose meta.json lacks the D-050 preset / YOLO hash / ViTPose-L hashes: {bad_meta}; "
                f"reference video hash equals the laptop file's: {ref_ok}; {w_txt}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose-root", required=True)
    ap.add_argument("--names", required=True)
    ap.add_argument("--reference-name", required=True)
    ap.add_argument("--reference-csv", required=True)
    ap.add_argument("--transfer-sha", required=True)
    ap.add_argument("--weights-dir", default=None)
    a = ap.parse_args(argv)
    root = Path(a.pose_root).expanduser()
    names = open(Path(a.names).expanduser()).read().split()
    ref = Path(a.reference_name).read_text().split()[0] if Path(a.reference_name).exists() else a.reference_name
    res = {}
    res["a"] = check_a(root, names)
    if res["a"][0]:
        res["b"] = check_b(root, ref, Path(a.reference_csv).expanduser())
        res["c"] = check_c(root, names)
        res["d"] = check_d(root, names, ref, Path(a.transfer_sha).expanduser(), Path(a.weights_dir).expanduser() if a.weights_dir else None)
    for k in "abcd":
        print(f"({k}) {'PASS' if k in res and res[k][0] else 'FAIL' if k in res else 'NOT RUN (a failed)'}: {res[k][1] if k in res else ''}")
    ok = len(res) == 4 and all(v[0] for v in res.values())
    print("GATE:", "all four checks pass (the go decision is still the author's)" if ok else "NOT PASSED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
