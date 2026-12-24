"""Ego-Exo4D whole-take run, tasks 2 and 4 (D-061): per-take sizes from the saved lab22 manifest, and batches that keep 10 GiB free.

Usage: python3 -I plan_batches.py --manifest ~/lab22-data/egoexo4d_video/.lab22/manifest.csv.gz --takes-meta ~/lab22-data/run/takes_meta.csv
        --out-dir ~/lab22-data/run/batches [--exclude ~/lab22-data/run/trial_uids.txt] [--free-gib N]

The manifest is written by `lab22 download ... --dry-run` in the video folder (no dataset file is fetched). Its column names are
not known to the assistant: the script looks for a path column and a size column by name; if it cannot, it prints the column NAMES
only and stops (nothing is guessed). Sizes are those the manifest states, for files under
takes/<take_name>/frame_aligned_videos/downscaled/448/. Prints: totals for cam03 only and for all exo cameras (what is fetched), a
size summary per take, and the batch plan. Writes batch_NN.txt (take uids, the --uid-file format) and batch_NN_names.txt (take names,
for the CSF list) in the private folder. Counts and sizes only are printed.
Batch rule: take uids in sorted order, a new batch when the all-camera download of the batch (the CLI fetches every exo camera, the
filters cannot pick one) would leave less than RESERVE + MARGIN free on the laptop. RESERVE = 10 GiB (the author's rule), MARGIN = 1 GiB.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

GIB = 1024 ** 3
RESERVE, MARGIN = 10 * GIB, 1 * GIB
PATH_COLS = ("path", "relative_path", "rel_path", "file", "filename", "file_path", "name", "key")
SIZE_COLS = ("size", "bytes", "size_bytes", "file_size", "length")
PAT = re.compile(r"takes/([^/]+)/frame_aligned_videos/downscaled/448/([^/]+)\.mp4$")


def read_sizes(manifest: Path):
    op = gzip.open if str(manifest).endswith(".gz") else open
    with op(manifest, "rt", newline="") as f:
        rd = csv.DictReader(l for l in f if not l.startswith('#'))   # the Lab22 manifest starts with a '# vizo-manifest ...' line
        cols = rd.fieldnames or []
        low = {c.lower(): c for c in cols}
        pc = next((low[c] for c in PATH_COLS if c in low), None)
        sc = next((low[c] for c in SIZE_COLS if c in low), None)
        if pc is None or sc is None:
            raise SystemExit(f"cannot find a path and a size column; the manifest's column names are: {cols}")
        sizes = defaultdict(dict)                  # take_name -> camera -> bytes
        for r in rd:
            m = PAT.search(r[pc])
            if m and re.fullmatch(r'cam\d+', m.group(2)):          # exo cameras only (the manifest also lists the ego streams)
                sizes[m.group(1)][m.group(2)] = int(float(r[sc]))
    return sizes


def plan(takes: list[dict], sizes: dict, budget: int) -> list[list[dict]]:
    batches, cur, used = [], [], 0
    for t in sorted(takes, key=lambda r: r["take_uid"]):
        s = sum(sizes[t["take_name"]].values())
        if s > budget:
            raise SystemExit("one take alone exceeds the free-space budget")
        if used + s > budget and cur:
            batches.append(cur); cur, used = [], 0
        cur.append(t); used += s
    if cur:
        batches.append(cur)
    return batches


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--takes-meta", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--exclude", default=None, help="uid file of takes already run (the trial)")
    ap.add_argument("--free-gib", type=float, default=None, help="override the measured free space (GiB)")
    a = ap.parse_args(argv)
    sizes = read_sizes(Path(a.manifest).expanduser())
    with open(Path(a.takes_meta).expanduser(), newline="") as fh:
        takes = list(csv.DictReader(fh))
    missing = [t for t in takes if t["take_name"] not in sizes]
    cam03 = {t["take_name"]: sizes[t["take_name"]].get("cam03") for t in takes if t["take_name"] in sizes}
    allx = {t["take_name"]: sum(sizes[t["take_name"]].values()) for t in takes if t["take_name"] in sizes}
    ncam = sorted({len(sizes[t["take_name"]]) for t in takes if t["take_name"] in sizes})
    print(f"takes in the manifest: {len(allx)} of {len(takes)}; exo files per take: {ncam}; takes with no cam03 file: {sum(v is None for v in cam03.values())}")
    if missing:
        print(f"STOP: {len(missing)} takes have no 448 exo file in the manifest")
        return 1
    tot_c = sum(v for v in cam03.values() if v); tot_a = sum(allx.values())
    per = sorted(allx.values())
    print(f"cam03 only: {tot_c} bytes = {tot_c/GIB:.3f} GiB | all exo cameras (what lab22 fetches): {tot_a} bytes = {tot_a/GIB:.3f} GiB | ratio {tot_a/tot_c:.2f}")
    print(f"all-camera bytes per take: min {per[0]/1e6:.1f} MB, median {per[len(per)//2]/1e6:.1f} MB, max {per[-1]/1e6:.1f} MB")
    if a.exclude:
        ex = set(open(Path(a.exclude).expanduser()).read().split())
        takes = [t for t in takes if t["take_uid"] not in ex]
        print(f"excluded (already run): {len(ex)}; remaining {len(takes)}")
    free = int(a.free_gib * GIB) if a.free_gib else shutil.disk_usage(Path.home()).free
    budget = free - RESERVE - MARGIN
    print(f"free now: {free/GIB:.1f} GiB; budget per batch (free - 10 GiB reserve - 1 GiB margin): {budget/GIB:.1f} GiB")
    if budget <= 0:
        print("STOP: not enough free space to keep 10 GiB free"); return 1
    out = private.private_dir(a.out_dir)
    batches = plan(takes, sizes, budget)
    for i, b in enumerate(batches, 1):
        private.write_private(out / f"batch_{i:02d}.txt", "".join(t["take_uid"] + "\n" for t in b))
        private.write_private(out / f"batch_{i:02d}_names.txt", "".join(t["take_name"] + "\n" for t in b))
        sz = sum(allx[t["take_name"]] for t in b)
        print(f"  batch_{i:02d}: {len(b)} takes, all-camera download {sz/GIB:.3f} GiB, cam03 only {sum(cam03[t['take_name']] for t in b)/GIB:.3f} GiB")
    print(f"batches: {len(batches)} (written to the private folder)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
