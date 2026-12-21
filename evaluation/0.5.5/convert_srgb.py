"""
Step 0.5.5 (PROTOCOL.md addendum A2): convert upright full-size decodes (PNG from decode_photos.swift, embedded ICC
profile kept) to sRGB IEC61966-2.1, 8 bits per channel, RGB (alpha dropped), with LittleCMS through Pillow ImageCms,
rendering intent relative colorimetric. A file without an embedded profile is accepted only if the original is
recorded as sRGB in photo_props.txt (the black JPGs); it is then copied through unchanged.

For the first converted photo the script also converts with the perceptual intent and reports whether the two
results are identical (for matrix/TRC profiles they should be: LittleCMS has no perceptual table for them).

usage: python3.14 convert_srgb.py <props.txt> <out_dir> <decoded.png> [...]
       output: <out_dir>/<photo_id>.png ; one log line per photo on stdout
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms

SRGB = ImageCms.createProfile("sRGB")
INTENT = ImageCms.Intent.RELATIVE_COLORIMETRIC


def load_props(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        rel, _, _, prof, _, _ = line.split("|")
        p = Path(rel)
        out[f"{p.parent.name}__{p.stem}"] = prof
    return out


def to_srgb(im: Image.Image, intent=INTENT) -> Image.Image:
    icc = im.info.get("icc_profile")
    rgb = im.convert("RGB")
    src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
    return ImageCms.profileToProfile(rgb, src, SRGB, renderingIntent=intent, outputMode="RGB")


def main() -> None:
    props = load_props(Path(sys.argv[1]))
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    intent_checked = False
    for f in map(Path, sys.argv[3:]):
        pid = f.stem
        im = Image.open(f)
        icc = im.info.get("icc_profile")
        if im.mode == "RGBA":
            alpha = np.asarray(im)[..., 3]
            if alpha.min() != 255:
                sys.exit(f"{pid}: alpha channel is not fully opaque; not dropping it silently")
        if icc:
            desc = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()
            res = to_srgb(im)
            if not intent_checked:
                same = np.array_equal(np.asarray(res), np.asarray(to_srgb(im, ImageCms.Intent.PERCEPTUAL)))
                print(f"INTENT CHECK {pid}: relative colorimetric == perceptual: {same}")
                intent_checked = True
            how = f"converted {desc} -> sRGB (LittleCMS {ImageCms.core.littlecms_version}, relative colorimetric)"
        else:
            if "sRGB" not in props[pid]:
                sys.exit(f"{pid}: no embedded profile and the original is not recorded as sRGB ({props[pid]})")
            res = im.convert("RGB")
            how = f"no embedded profile in decode; original recorded as {props[pid]}; copied unchanged"
        res.save(out / f"{pid}.png")
        print(f"{pid}|{res.size[0]}x{res.size[1]}|{how}")


if __name__ == "__main__":
    main()
