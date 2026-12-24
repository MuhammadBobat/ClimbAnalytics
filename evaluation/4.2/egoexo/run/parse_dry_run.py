"""Ego-Exo4D whole-take run, task 2 (D-061): read a `lab22 download ... --dry-run --json` output and print the size and count.

Usage: python3 -I parse_dry_run.py <dry-run json file> [--stderr <text file>] [--expect-takes 721] [--cams 4] [--out-dir <folder whose free space counts>]

Prints: release, parts, selected files and bytes (GiB, binary, as the CLI counts), to-fetch files and bytes, already complete,
files expected (takes x exo cameras), free space and the headroom after keeping 10 GiB free. Counts and sizes only.
Verdict STOP if: a part other than downscaled_takes/448 is in the plan; the file count differs from takes x cams; the
download would leave less than 10 GiB free (then batches are planned with plan_batches.py instead).
Stdout of `--dry-run --json` is the JSON; the text goes to stderr (guide, "What --json prints"): pass that file with --stderr to
count warnings (e.g. 'on no file in the manifest').
"""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

GIB = 1024 ** 3
RESERVE = 10 * GIB
ONLY_PART = "downscaled_takes/448"


def verdict(j: dict, expect_takes: int, cams: int, free_bytes: int, stderr_text: str = "") -> tuple[list[str], list[str]]:
    lines, stops = [], []
    sel, fetch = j["selected"], j["to_fetch"]
    parts = sel.get("parts")
    names = sorted(parts.keys()) if isinstance(parts, dict) else [p.get("name", str(p)) if isinstance(p, dict) else str(p) for p in (parts or [])]
    lines.append(f"release: {j.get('release')} | manifest: {j.get('manifest')}")
    lines.append(f"parts in the plan: {names}")
    lines.append(f"selected: {sel['files']} files, {sel['bytes']} bytes = {sel['bytes']/GIB:.3f} GiB")
    lines.append(f"to fetch: {fetch['files']} files, {fetch['bytes']} bytes = {fetch['bytes']/GIB:.3f} GiB | already complete: {j.get('already_complete')} | to check: {j.get('to_check')}")
    exp = expect_takes * cams
    lines.append(f"files expected ({expect_takes} takes x {cams} exo cameras): {exp}")
    lines.append(f"free space at the output volume: {free_bytes/GIB:.1f} GiB; after fetching and keeping 10 GiB free: {(free_bytes - fetch['bytes'] - RESERVE)/GIB:.1f} GiB")
    lines.append(f"estimated seconds at 10 Mbit/s (the CLI's worst case): {j.get('estimated_seconds')} | key expires: {j.get('key_expires_at')}")
    warns = len(re.findall(r"warning", stderr_text, flags=re.I))
    if stderr_text:
        lines.append(f"'warning' lines in the text output: {warns}")
    if names and set(names) != {ONLY_PART}:
        stops.append(f"a part other than {ONLY_PART} is in the plan")
    if sel["files"] != exp:
        stops.append(f"file count {sel['files']} differs from {exp}")
    if fetch["bytes"] + RESERVE > free_bytes:
        stops.append("fetching this at once would leave less than 10 GiB free: plan batches (plan_batches.py)")
    if warns:
        stops.append("warnings in the text output: read them (a value that matches no file selects nothing)")
    return lines, stops


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("json_file")
    ap.add_argument("--stderr")
    ap.add_argument("--expect-takes", type=int, default=721)
    ap.add_argument("--cams", type=int, default=4)
    ap.add_argument("--out-dir", default="~/lab22-data")
    a = ap.parse_args(argv)
    j = json.load(open(os.path.expanduser(a.json_file)))
    err = open(os.path.expanduser(a.stderr)).read() if a.stderr else ""
    free = shutil.disk_usage(os.path.expanduser(a.out_dir)).free
    lines, stops = verdict(j, a.expect_takes, a.cams, free, err)
    print("\n".join(lines))
    print("VERDICT:", "STOP: " + "; ".join(stops) if stops else "OK, within the checks above (the size is still the author's call)")
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main())
