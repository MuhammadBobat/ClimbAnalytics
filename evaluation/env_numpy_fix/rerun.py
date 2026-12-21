"""
Runs the items in items.json inside a throwaway git worktree with one Python (old or new environment) and records
exit code and wall time per command. Never touches the committed tree: the worktree is a separate checkout of HEAD
with read-only inputs linked in (see README in the notes, DISSERTATION_NOTES item 27).

usage: python rerun.py <python> <worktree_root> <log_dir> [item-name-substring ...]
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

py, root, logs = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
only = sys.argv[4:]
logs.mkdir(parents=True, exist_ok=True)
items = json.loads((Path(__file__).resolve().parent / "items.json").read_text())
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
status = []
for n, item in enumerate(items):
    if only and not any(o in item["name"] for o in only):
        continue
    for rel in item.get("pre_remove", []):
        shutil.rmtree(root / rel, ignore_errors=True)
    for k, cmd in enumerate(item["cmds"]):
        t0 = time.time()
        log = logs / f"{n:02d}_{k}.log"
        with open(log, "w") as fh:
            p = subprocess.run([py] + cmd, cwd=root, env=env, stdout=fh, stderr=subprocess.STDOUT)
        row = dict(item=item["name"], cmd=" ".join(cmd), exit=p.returncode, seconds=round(time.time() - t0, 1), log=str(log))
        status.append(row)
        print(json.dumps(row), flush=True)
(logs / "status.json").write_text(json.dumps(status, indent=1))
