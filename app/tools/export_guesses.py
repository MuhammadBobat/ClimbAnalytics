"""Write the app's output (the system's guess, labelling job 6, D-095) for every done clip of a data folder, one JSON file
per clip, for validation/score_own_labels.py. Read only: nothing in the data folder is changed.

Usage (app venv, from the repo root):
  python -m app.tools.export_guesses --data <app data folder> --out <folder outside app/data>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.backend import labelling, paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.resolve().is_relative_to(a.data.resolve()):
        ap.error("--out must not be inside the data folder")
    a.out.mkdir(parents=True, exist_ok=True)
    seen = {}
    for d in sorted((a.data / "clips").glob("c_*")):
        clip = paths.load_json(d / "clip.json")
        if clip.get("state") != "done":
            continue
        name = clip["original_filename"]
        if name in seen:
            print(f"warning: {name} is in the data folder twice ({seen[name]}, {clip['id']}); the scorer keeps the last")
        seen[name] = clip["id"]
        g = labelling.system_guess(clip, d)
        (a.out / f"{Path(name).stem}__{clip['id']}.json").write_text(json.dumps(g, indent=1))
        print(f"{name} ({clip['id']}): contacts {g['contacts']['status']}, start {g['start']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
