"""Ego-Exo4D whole-take run (D-061): delete a batch's files from the laptop AFTER the verified copy to the CSF.

Usage: python3 -I delete_laptop_batch.py --video-dir ~/lab22-data/egoexo4d_video --names <batch names file> --batch batch_01 --verified
Refuses without --verified (the author's statement that the CSF check passed) and without the batch's transfer manifest. Deletes only
takes/<take>/ folders of THIS batch inside the video folder (never `.lab22/`, never anything outside it, never another batch), then any
`*.part` files. Prints counts only.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-dir", required=True)
    ap.add_argument("--names", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--verified", action="store_true", help="the CSF-side hash check of this batch passed")
    a = ap.parse_args(argv)
    if not a.verified:
        print("refusing: pass --verified only after the CSF check of this batch passed")
        return 1
    root = private.require_private(a.video_dir)
    if not (root.parent / "run" / "transfer" / f"{a.batch}.sha256").exists():
        print("refusing: no transfer manifest for this batch (make_batch_manifest.py was not run)")
        return 1
    n = 0
    for name in open(Path(a.names).expanduser()).read().split():
        d = root / "takes" / name
        if d.is_dir() and root.resolve() in d.resolve().parents:
            shutil.rmtree(d); n += 1
    parts = list(root.rglob("*.part"))
    for p in parts:
        p.unlink()
    print(f"{a.batch}: take folders deleted {n}; .part files deleted {len(parts)}; .lab22/ kept")
    return 0


if __name__ == "__main__":
    sys.exit(main())
