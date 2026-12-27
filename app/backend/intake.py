"""Upload intake (CONTRACT.md 0.1.3): limits, a quick probe of a file, and the processing-time estimate.

Limits are in app/config/limits.json (provisional). The estimate is in app/config/estimate.json, fitted from the
phase 0 timing runs on one laptop (Apple M2, plugged in). It is a range, always labelled "estimate", and it applies
to that laptop only. Nothing here is a pipeline setting.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import paths

MB = 1_000_000


def limits() -> dict:
    return paths.load_json(paths.CONFIG_DIR / "limits.json")


def fmt_mb(n_bytes: int) -> str:
    mb = n_bytes / MB
    if mb < 1:
        return f"{n_bytes / 1000:.0f} kB"
    if mb >= 1000:
        return f"{mb / 1000:.1f} GB"
    return f"{mb:.0f} MB" if mb >= 10 else f"{mb:.1f} MB"


def fmt_duration(s: float) -> str:
    s = int(round(s))
    m, sec = divmod(s, 60)
    if m == 0:
        return f"{sec} s"
    return f"{m} min" if sec == 0 else f"{m} min {sec} s"


def size_problem(n_bytes: int) -> dict | None:
    lim = limits()["max_file_mb"] * MB
    if n_bytes > lim:
        return {"code": "file_too_large",
                "message": f"This file is {fmt_mb(n_bytes)}. The largest file the app takes is {fmt_mb(lim)}. "
                           f"Trim the clip, or save it at a lower quality, then choose it again."}
    if n_bytes == 0:
        return {"code": "empty_file", "message": "This file is empty (0 bytes). Choose a video file."}
    return None


def disk_problem(root, need_bytes: int) -> dict | None:
    """Low disk (overnight phase 9): refuse when free space minus need_bytes would fall below min_free_disk_mb."""
    import shutil
    floor = limits().get("min_free_disk_mb", 2000) * MB
    free = shutil.disk_usage(root).free
    if free - need_bytes < floor:
        return {"code": "low_disk", "message": f"There is not enough free disk space to process this clip ({fmt_mb(free)} free; the app keeps "
                f"at least {fmt_mb(floor)} free). Delete clips in Settings or free space on this computer, then try again."}
    return None


def duration_problem(duration_s: float | None) -> dict | None:
    lim = limits()["max_duration_s"]
    if duration_s is not None and duration_s > lim:
        return {"code": "clip_too_long",
                "message": f"This clip is {fmt_duration(duration_s)} long. The longest clip the app takes is {fmt_duration(lim)}. "
                           f"Trim it to {fmt_duration(lim)} or less (for example in your phone's photo app), then choose it again."}
    return None


def probe(path: Path) -> dict | None:
    """Container facts by ffprobe (fast; no frame decoded). None if ffprobe cannot read a video stream.
    width/height are upright (rotation applied). n_frames: the container count, else duration x rate."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,width,height,nb_frames,avg_frame_rate,r_frame_rate:stream_side_data=rotation:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        j = json.loads(r.stdout)
        st = j["streams"][0]
    except (KeyError, IndexError, json.JSONDecodeError):
        return None
    w, h = st.get("width"), st.get("height")
    if not w or not h:
        return None
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    if rot % 180 != 0:
        w, h = h, w

    def rate(x):
        try:
            a, b = str(x).split("/")
            return float(a) / float(b) if float(b) else None
        except (ValueError, ZeroDivisionError):
            return None
    fps = rate(st.get("avg_frame_rate")) or rate(st.get("r_frame_rate"))
    try:
        dur = float(j.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        dur = None
    try:
        n = int(st.get("nb_frames"))
    except (TypeError, ValueError):
        n = round(dur * fps) if dur and fps else None
    return {"width": int(w), "height": int(h), "fps": round(fps, 4) if fps else None, "duration_s": round(dur, 3) if dur else None,
            "n_frames": n, "codec": st.get("codec_name")}


def estimate(n_frames: int | None, width: int | None, height: int | None) -> dict | None:
    """Processing-time range for this laptop from app/config/estimate.json: low/high = fixed + per_frame x n_frames,
    with the fastest and the slowest of the timed runs. None if the estimate is not set or the frame count is unknown."""
    p = paths.CONFIG_DIR / "estimate.json"
    if not n_frames or not p.exists():
        return None
    e = paths.load_json(p)
    if not e.get("fixed_s") or not e.get("per_frame_s"):
        return None
    import math
    lo = math.floor((e["fixed_s"][0] + e["per_frame_s"][0] * n_frames) / 10) * 10      # shown to the nearest 10 s,
    hi = math.ceil((e["fixed_s"][1] + e["per_frame_s"][1] * n_frames) / 10) * 10       # rounded outwards
    measured = e.get("measured_resolution") or []
    same = bool(width and height and sorted(measured) == sorted([width, height]))
    note = e.get("applies_to", "This laptop only.")
    if not same:
        note += f" Only {measured[0]} x {measured[1]} clips were timed; this clip is {width} x {height}, so the estimate is less sure."
    return {"low_s": round(lo), "high_s": round(hi), "label": "estimate", "text": f"{fmt_duration(lo)} to {fmt_duration(hi)}",
            "same_resolution_as_timed": same, "note": note}
