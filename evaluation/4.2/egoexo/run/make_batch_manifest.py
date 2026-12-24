"""Ego-Exo4D whole-take run (D-061): after a batch download, keep only cam03, write the batch's transfer manifest.

Usage: python3 -I make_batch_manifest.py --video-dir ~/lab22-data/egoexo4d_video --names ~/lab22-data/run/batches/batch_01_names.txt
        --batch batch_01 [--delete-other-cameras]

Checks that every take of the batch has its cam03 file (a missing one stops the script). With --delete-other-cameras it deletes the
other exo cameras' files of THESE takes only (cam01, cam02, cam04, ...), inside the video folder, to free the laptop disk before the
copy. Writes, in the private folder next to the video folder's parent (~/lab22-data/run/transfer/<batch>.sha256), one line per cam03 file:
"<sha256>  takes/<take>/frame_aligned_videos/downscaled/448/cam03.mp4" (the `sha256sum -c` format, run from the data root on the CSF).
Prints counts and bytes only.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

REL = "frame_aligned_videos/downscaled/448"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-dir", required=True)
    ap.add_argument("--names", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--delete-other-cameras", action="store_true")
    a = ap.parse_args(argv)
    root = private.require_private(a.video_dir)
    names = open(Path(a.names).expanduser()).read().split()
    lines, nbytes, deleted, dbytes, missing = [], 0, 0, 0, 0
    for n in names:
        d = root / "takes" / n / REL
        c3 = d / "cam03.mp4"
        if not c3.exists():
            missing += 1
            continue
        if a.delete_other_cameras:
            for f in d.glob("*.mp4"):
                if f.name != "cam03.mp4":
                    dbytes += f.stat().st_size; f.unlink(); deleted += 1
        lines.append(f"{sha256_file(c3)}  takes/{n}/{REL}/cam03.mp4\n")
        nbytes += c3.stat().st_size
    if missing:
        print(f"STOP: {missing} takes of the batch have no cam03 file; nothing written")
        return 1
    out = private.private_dir(root.parent / "run" / "transfer")
    private.write_private(out / f"{a.batch}.sha256", "".join(lines))
    print(f"{a.batch}: {len(lines)} cam03 files, {nbytes} bytes ({nbytes/1024**3:.3f} GiB); other-camera files deleted: {deleted} ({dbytes/1024**3:.3f} GiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
