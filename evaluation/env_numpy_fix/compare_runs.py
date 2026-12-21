"""
NumPy 2.2.6 -> 2.3.2 re-run comparison (DECISIONS.md environment entry; PROTOCOL.md addendum B5).

Compares three copies of the same output files:
  ref = the committed results (the working tree, read only)
  old = a re-run of the current scripts in the OLD environment (Python 3.14.7, NumPy 2.2.6), in a throwaway worktree
  new = the same re-run in the NEW environment (Python 3.14.7, NumPy 2.3.2)
The column that isolates the NumPy change is old-vs-new (same machine, same code, same inputs, one package changed).
ref-vs-old shows whether the committed result could be reproduced at all in the old environment (differences there
come from script changes since the result was made, timestamps, other hardware, or the fault itself) and
ref-vs-new likewise.

Comparison per file: identical bytes -> "same". Otherwise CSV: every cell, numeric cells compared as numbers (count of
differing cells, largest absolute difference); JSON/NPZ: every number; text/Markdown: differing lines; images:
decoded pixels (differing pixels, largest difference). Nothing is judged "close enough": any difference is reported.

usage: python3.14 evaluation/env_numpy_fix/compare_runs.py <ref_root> <old_root> <new_root> <items.json> <out_prefix>
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

import numpy as np

TIMING_COLUMNS = ("seconds", "elapsed", "wall", "runtime")


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cmp_csv(a: Path, b: Path) -> str:
    ra, rb = list(csv.reader(io.StringIO(a.read_text()))), list(csv.reader(io.StringIO(b.read_text())))
    if len(ra) != len(rb):
        return f"differs: {len(ra)} vs {len(rb)} rows"
    n = diff = 0
    mx = 0.0
    first = ""
    for i, (x, y) in enumerate(zip(ra, rb)):
        if len(x) != len(y):
            return f"differs: row {i + 1} has {len(x)} vs {len(y)} cells"
        for j, (p, q) in enumerate(zip(x, y)):
            n += 1
            if p == q:
                continue
            fp, fq = num(p), num(q)
            diff += 1
            if fp is not None and fq is not None:
                mx = max(mx, abs(fp - fq))
            if not first:
                first = f"row {i + 1} col {j + 1}: {p[:30]!r} vs {q[:30]!r}"
    return "same" if not diff else f"differs: {diff} of {n} cells, max |diff| {mx:.3g}; first {first}"


def leaves(o, path=""):
    if isinstance(o, dict):
        for k in sorted(o):
            yield from leaves(o[k], f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, o


def cmp_json(a: Path, b: Path) -> str:
    la, lb = dict(leaves(json.loads(a.read_text()))), dict(leaves(json.loads(b.read_text())))
    if la.keys() != lb.keys():
        return f"differs: structure ({len(la)} vs {len(lb)} values)"
    diff = [k for k in la if la[k] != lb[k]]
    mx = max((abs(la[k] - lb[k]) for k in diff if isinstance(la[k], (int, float)) and isinstance(lb[k], (int, float))),
             default=0.0)
    return "same" if not diff else f"differs: {len(diff)} of {len(la)} values, max |diff| {mx:.3g}; first {diff[0]}"


def cmp_text(a: Path, b: Path) -> str:
    la, lb = a.read_text().splitlines(), b.read_text().splitlines()
    d = [(i + 1, x, y) for i, (x, y) in enumerate(zip(la, lb)) if x != y]
    d_n = len(d) + abs(len(la) - len(lb))
    return "same" if not d_n else f"differs: {d_n} lines; first line {d[0][0] if d else min(len(la), len(lb)) + 1}: {(d[0][1] if d else '')[:60]!r} vs {(d[0][2] if d else '')[:60]!r}"


def cmp_image(a: Path, b: Path) -> str:
    from PIL import Image
    x, y = np.asarray(Image.open(a).convert("RGB")), np.asarray(Image.open(b).convert("RGB"))
    if x.shape != y.shape:
        return f"differs: size {x.shape} vs {y.shape}"
    d = np.abs(x.astype(int) - y.astype(int))
    n = int((d.max(axis=-1) > 0).sum())
    return "same pixels (bytes differ)" if n == 0 else f"differs: {n} pixels, max |diff| {int(d.max())}"


def cmp_npz(a: Path, b: Path) -> str:
    x, y = np.load(a, allow_pickle=False), np.load(b, allow_pickle=False)
    if set(x.files) != set(y.files):
        return "differs: arrays differ"
    bad = [k for k in x.files if x[k].shape != y[k].shape or not np.array_equal(x[k], y[k], equal_nan=True)]
    return "same" if not bad else f"differs: arrays {bad}"


def compare_files(a: Path, b: Path) -> str:
    if not a.exists() or not b.exists():
        return "missing: " + ("ref" if not a.exists() else "re-run")
    if a.read_bytes() == b.read_bytes():
        return "same"
    ext = a.suffix.lower()
    try:
        if ext == ".csv":
            return cmp_csv(a, b)
        if ext == ".json":
            return cmp_json(a, b)
        if ext in (".md", ".txt", ".yaml", ".out", ".log"):
            return cmp_text(a, b)
        if ext in (".png", ".jpg", ".jpeg"):
            return cmp_image(a, b)
        if ext == ".npz":
            return cmp_npz(a, b)
    except Exception as e:  # report, never hide
        return f"differs (could not parse: {type(e).__name__})"
    return "differs: bytes"


def expand(root: Path, spec: str) -> list[str]:
    p = root / spec
    if p.is_dir():
        return sorted(str(q.relative_to(root)) for q in p.rglob("*") if q.is_file() and q.name != ".DS_Store")
    return [spec]


def main() -> None:
    ref, old, new = (Path(x) for x in sys.argv[1:4])
    items = json.loads(Path(sys.argv[4]).read_text())
    prefix = Path(sys.argv[5])
    rows = []
    for item in items:
        for spec in item["outputs"]:
            files = sorted(set(expand(ref, spec)) | set(expand(old, spec)) | set(expand(new, spec)))
            for f in files:
                kind = "manifest/provenance" if Path(f).name in ("manifest.txt", "run_info.json", "run_manifest.txt") else ""
                rows.append(dict(item=item["name"], file=f, kind=kind,
                                 ref_vs_old=compare_files(ref / f, old / f),
                                 ref_vs_new=compare_files(ref / f, new / f),
                                 old_vs_new=compare_files(old / f, new / f)))
    with open(str(prefix) + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    s = lambda v: v == "same" or v.startswith("same pixels")
    md = ["# Re-run comparison, NumPy 2.2.6 (old) against 2.3.2 (new)", "",
          "ref = committed results; old/new = re-run of the current scripts in the old / new environment "
          "(`compare_runs.py` docstring). **old-vs-new isolates the NumPy change.** Every file is in "
          "`rerun_comparison.csv`; below, per item, the counts of files.", "",
          "| item | files | old = new | old != new | ref = old | ref = new | missing in a run |", "|---|---|---|---|---|---|---|"]
    for item in items:
        rs = [r for r in rows if r["item"] == item["name"]]
        miss = sum(1 for r in rs if r["old_vs_new"].startswith("missing"))
        md.append(f"| {item['name']} | {len(rs)} | {sum(s(r['old_vs_new']) for r in rs)} | "
                  f"{sum((not s(r['old_vs_new'])) and not r['old_vs_new'].startswith('missing') for r in rs)} | "
                  f"{sum(s(r['ref_vs_old']) for r in rs)} | {sum(s(r['ref_vs_new']) for r in rs)} | {miss} |")
    md += ["", "## Files where old and new differ (NumPy effect)", ""]
    d = [r for r in rows if not s(r["old_vs_new"])]
    md += ["none"] if not d else ["| item | file | old vs new |", "|---|---|---|"] + [
        f"| {r['item']} | {r['file']} | {r['old_vs_new']} |" for r in d]
    md += ["", "## Files where the committed result differs from the old-environment re-run (not caused by the NumPy change)", ""]
    d = [r for r in rows if not s(r["ref_vs_old"])]
    md += ["none"] if not d else ["| item | file | kind | ref vs old |", "|---|---|---|---|"] + [
        f"| {r['item']} | {r['file']} | {r['kind']} | {r['ref_vs_old']} |" for r in d]
    Path(str(prefix) + ".md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:6 + len(items)]))


if __name__ == "__main__":
    main()
