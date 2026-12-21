"""
Static audit for the NumPy 2.2.6 / Python 3.14 temporary-elision fault (tests/test_numpy_temporary_elision.py;
PROTOCOL.md addendum B5). Finds the kind of operation that failed: a binary arithmetic or bitwise operator inside a
function whose operand is a bare local name (or parameter) that is READ AGAIN later in the same function.
Only such operands can be overwritten while still needed. `x = x + y` (the result replaces x) is not flagged.

This is a SUPERSET, not a verdict: it cannot know array sizes (the fault needs >= 256 KiB), types, or whether the
operand holds the only reference. A flagged site is a candidate; the re-run comparison (rerun_compare.py output)
is the evidence. Code outside tracked project .py files (NumPy, SciPy, OpenCV, Matplotlib, torch, ultralytics,
transformers internals) is not scanned.

usage: python3.14 evaluation/env_numpy_fix/scan_elision_patterns.py   -> writes scan_elision_sites.csv, scan_summary.md
"""
from __future__ import annotations

import ast
import csv
import subprocess
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.BitAnd, ast.BitOr, ast.BitXor,
       ast.LShift, ast.RShift)
OPNAME = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
          ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>"}


def tracked_py() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [REPO / p for p in out.split() if not p.startswith("tests/")]


def functions(tree):
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield n


def own_nodes(fn):
    """Nodes of fn's own body, not of nested functions/lambdas/classes (their locals are separate)."""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                stack.append(c)


def scan_file(path: Path):
    src = path.read_text()
    lines = src.splitlines()
    tree = ast.parse(src)
    rows = []
    for fn in functions(tree):
        nodes = list(own_nodes(fn))
        loads = defaultdict(list)  # name -> lines of Load
        for n in nodes:
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                loads[n.id].append(n.lineno)
        loops = [(n.lineno, n.end_lineno) for n in nodes if isinstance(n, (ast.For, ast.While, ast.AsyncFor))]
        for n in nodes:
            if not (isinstance(n, ast.BinOp) and isinstance(n.op, OPS)):
                continue
            for side, operand in (("left", n.left), ("right", n.right)):
                if not isinstance(operand, ast.Name):
                    continue
                later = [ln for ln in loads[operand.id] if ln > n.end_lineno]
                in_loop = any(a <= n.lineno <= b and a < n.lineno for a, b in loops) or any(
                    a <= n.lineno <= b for a, b in loops)
                # `x = x OP y`: the new value replaces x
                replaced = False
                for p in nodes:
                    if isinstance(p, ast.Assign) and p.value is n and any(
                            isinstance(t, ast.Name) and t.id == operand.id for t in p.targets):
                        replaced = True
                if replaced:
                    continue
                if later or in_loop:
                    rows.append(dict(file=str(path.relative_to(REPO)), line=n.lineno, function=fn.name,
                                     op=OPNAME[type(n.op)], operand=operand.id, side=side,
                                     reused_later_lines=len(later), inside_loop=int(in_loop),
                                     code=lines[n.lineno - 1].strip()[:110]))
    return rows


def local_imports(path: Path, modules: dict[str, Path]) -> set[Path]:
    tree = ast.parse(path.read_text())
    found = set()
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Import):
            names = [a.name.split(".")[0] for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module:
            names = [n.module.split(".")[0]]
        found |= {modules[x] for x in names if x in modules}
    return found


def main() -> None:
    files = tracked_py()
    sites = [r for f in files for r in scan_file(f)]
    with open(HERE / "scan_elision_sites.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sites[0]))
        w.writeheader()
        w.writerows(sites)
    by_file = defaultdict(list)
    for r in sites:
        by_file[r["file"]].append(r)
    modules = {p.stem: p for p in files}
    result_dirs = ["evaluation/0.5.4", "evaluation/0.5.4a", "evaluation/0.5.4b", "evaluation/0.5.5", "evaluation/2.2",
                   "evaluation/2.2b", "evaluation/2.2c", "evaluation/3.1", "evaluation/3.2", "evaluation/3.3",
                   "evaluation/5.1a", "evaluation/lock_rule", "validation", "training"]
    md = ["# Static scan for the elision pattern (scan_elision_patterns.py)", "",
          "Candidate sites: a binary arithmetic/bitwise operator in a function whose operand is a bare local name that is "
          "read again later (or sits in a loop). A superset: array size and reference count are unknown statically. "
          "Per result folder, counting the folder's own scripts plus the project modules they import (transitively). "
          "Full list: `scan_elision_sites.csv`.", "",
          "| result folder | own scripts | scripts incl. imported project modules | candidate sites in own scripts | "
          "candidate sites incl. imports | modules carrying most sites (incl. imports) |", "|---|---|---|---|---|---|"]
    for d in result_dirs:
        own = [p for p in files if str(p.relative_to(REPO)).startswith(d + "/")]
        seen, todo = set(own), list(own)
        while todo:
            for q in local_imports(todo.pop(), modules):
                if q not in seen:
                    seen.add(q)
                    todo.append(q)
        n_own = sum(len(by_file[str(p.relative_to(REPO))]) for p in own)
        per = sorted(((len(by_file[str(p.relative_to(REPO))]), p.name) for p in seen), reverse=True)
        md.append(f"| {d} | {len(own)} | {len(seen)} | {n_own} | {sum(n for n, _ in per)} | "
                  + ", ".join(f"{nm} ({n})" for n, nm in per[:4] if n) + " |")
    md += ["", "Sites per file (files with at least one):", "", "| file | sites |", "|---|---|"]
    md += [f"| {k} | {len(v)} |" for k, v in sorted(by_file.items(), key=lambda kv: -len(kv[1]))]
    (HERE / "scan_summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:22]))
    print(len(sites), "candidate sites in", len(by_file), "files")


if __name__ == "__main__":
    main()
