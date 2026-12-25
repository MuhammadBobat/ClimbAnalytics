"""Input warnings (second overnight run, phase 4; CONTRACT.md 0.3.0, section 6). They never block a clip.

Five checks, written after the pose step from the clip's facts and its frames.csv:
  upright       the torso's direction in the pose data (hip midpoint to shoulder midpoint, observed frames only), with the
                file's rotation tag and the picture shape reported beside it. A circular mean more than
                `upright_max_deg` from straight up means the picture is probably sideways or upside down.
  frame_rate    frames per second below `min_fps`.
  picture_size  short side of the upright picture below `min_short_side_px`.
  clip_length   duration below `min_duration_s`.
  climber_size  median over frames with a climber of the climber box's longer side as a share of the picture's longer
                side, below `min_climber_share`.
Cut-offs: app/config/checks.json "input_warnings", provisional, set from the five own clips and rotated copies of one of
them (OVERNIGHT_REPORT_2.md, phase 4). No literature source: engineering heuristics, to be checked on more footage.
Nothing here changes a measure; the checks only describe the input.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

TRUNK = ("left_shoulder", "right_shoulder", "left_hip", "right_hip")


def _f(v):
    return float(v) if v not in (None, "") else None


def frame_stats(frames_csv: Path) -> dict:
    """Torso angles (degrees from straight up, image y down; observed trunk joints only) and climber box sizes."""
    angles, longs = [], []
    n = 0
    with Path(frames_csv).open(newline="") as f:
        for row in csv.DictReader(f):
            n += 1
            if row.get("climber_found") == "1":
                x1, y1, x2, y2 = (_f(row.get(k)) for k in ("box_x1", "box_y1", "box_x2", "box_y2"))
                if None not in (x1, y1, x2, y2):
                    longs.append(max(x2 - x1, y2 - y1))
            if all(row.get(f"{j}_tier") == "0" for j in TRUNK):
                p = {j: (_f(row[f"{j}_x"]), _f(row[f"{j}_y"])) for j in TRUNK}
                if any(None in v for v in p.values()):
                    continue
                sx, sy = (p["left_shoulder"][0] + p["right_shoulder"][0]) / 2, (p["left_shoulder"][1] + p["right_shoulder"][1]) / 2
                hx, hy = (p["left_hip"][0] + p["right_hip"][0]) / 2, (p["left_hip"][1] + p["right_hip"][1]) / 2
                dx, dy = sx - hx, sy - hy
                if dx or dy:
                    angles.append(math.degrees(math.atan2(dx, -dy)))     # 0 = shoulders straight above hips
    out = {"n_frames": n, "n_trunk": len(angles), "n_box": len(longs), "torso_mean_deg": None, "torso_consistency": None,
           "box_long_median_px": None}
    if angles:
        c = sum(math.cos(math.radians(a)) for a in angles) / len(angles)
        s = sum(math.sin(math.radians(a)) for a in angles) / len(angles)
        out["torso_mean_deg"] = round(math.degrees(math.atan2(s, c)), 1)
        out["torso_consistency"] = round(math.hypot(c, s), 3)          # 1 = all frames point the same way
    if longs:
        longs.sort()
        k = len(longs)
        out["box_long_median_px"] = round(longs[k // 2] if k % 2 else (longs[k // 2 - 1] + longs[k // 2]) / 2, 1)
    return out


def _row(cid, label, result, value, detail):
    return {"id": cid, "label": label, "result": result, "value": value, "detail": detail}


def checks(video: dict, frames_csv: Path | None, cfg: dict) -> list[dict]:
    """The five input-warning rows for a clip. `video` is clip.json "video"; `cfg` is checks.json "input_warnings"."""
    w, h = video.get("width"), video.get("height")
    fps, dur, rot = video.get("fps"), video.get("duration_s"), video.get("rotation_deg_applied") or 0
    st = frame_stats(frames_csv) if frames_csv and Path(frames_csv).exists() else None
    rows = []

    # upright: from the body; the tag and the shape are reported beside it
    shape = f"The picture is {w} x {h} pixels" + (" (taller than wide)" if h and w and h > w else " (wider than tall)" if h and w and w > h else "")
    tag = f"the file's rotation tag ({rot}°) was applied" if rot else "the file has no rotation tag"
    need = cfg.get("upright_min_frames", 30)
    if not st or st["n_trunk"] < need:
        rows.append(_row("upright", "Picture upright", "unknown", None,
                         f"Could not check: the shoulders and hips were seen in too few frames ({st['n_trunk'] if st else 0}). {shape}; {tag}."))
    else:
        dev = abs(st["torso_mean_deg"])
        side = "upside down" if dev > 135 else "sideways"
        if dev > cfg["upright_max_deg"]:
            rows.append(_row("upright", "Picture upright", "warn", st["torso_mean_deg"],
                             f"The climber's body points {side} in the picture (about {round(dev)}° from upright, over {st['n_trunk']} frames). "
                             f"{shape}; {tag}. The video may have been filmed or saved {side}. The app was tried only on upright clips, "
                             f"so the results for this clip are less certain. Rotate the video so the climber is upright "
                             f"(for example in your phone's photo app), then upload it again."))
        else:
            rows.append(_row("upright", "Picture upright", "ok", st["torso_mean_deg"],
                             f"The climber's body points up the picture (about {round(dev)}° from upright, over {st['n_trunk']} frames). {shape}; {tag}."))

    tried_fps, tried_side = cfg.get("tried_fps", "about 30"), cfg.get("tried_short_side_px", 1080)
    if fps is None:
        rows.append(_row("frame_rate", "Frame rate", "unknown", None, "The frame rate could not be read."))
    elif fps < cfg["min_fps"]:
        rows.append(_row("frame_rate", "Frame rate", "warn", fps,
                         f"The video has {fps:.0f} frames per second. The app was tried only on clips with {tried_fps}, "
                         f"so the results for this clip are less certain. Film at 30 frames per second or more if you can."))
    else:
        rows.append(_row("frame_rate", "Frame rate", "ok", fps, f"{fps:.0f} frames per second."))

    short = min(w, h) if w and h else None
    if short is None:
        rows.append(_row("picture_size", "Picture size", "unknown", None, "The picture size could not be read."))
    elif short < cfg["min_short_side_px"]:
        rows.append(_row("picture_size", "Picture size", "warn", short,
                         f"The picture is {short} pixels on its short side. The app was tried only on clips of {tried_side}, "
                         f"so the results for this clip are less certain. Film at 1080p if you can."))
    else:
        rows.append(_row("picture_size", "Picture size", "ok", short, f"{short} pixels on the short side."))

    if dur is None:
        rows.append(_row("clip_length", "Clip length", "unknown", None, "The length could not be read."))
    elif dur < cfg["min_duration_s"]:
        rows.append(_row("clip_length", "Clip length", "warn", dur,
                         f"The clip is {dur:.1f} s long. The filming guide asks for {cfg['min_duration_s']:g} s of empty wall before the climb, "
                         f"so this clip is probably too short to show a whole climb. The pause measures need at least 3 s of stillness."))
    else:
        rows.append(_row("clip_length", "Clip length", "ok", dur, f"{dur:.1f} s."))

    long_side = max(w, h) if w and h else None
    if not st or not st["box_long_median_px"] or not long_side:
        rows.append(_row("climber_size", "Climber size", "unknown", None, "Could not check: no climber was found."))
    else:
        share = st["box_long_median_px"] / long_side
        tried = cfg.get("tried_climber_share")
        if share < cfg["min_climber_share"]:
            rows.append(_row("climber_size", "Climber size", "warn", round(share, 3),
                             f"The climber is small in the picture: about {round(100 * share)}% of its long side (middle value over the clip)"
                             f"{f'; in the clips the app was tried on it was {tried}' if tried else ''}. The results for this clip are less "
                             f"certain. Film closer, with the whole climb still in the picture, if you can."))
        else:
            rows.append(_row("climber_size", "Climber size", "ok", round(share, 3),
                             f"The climber takes up about {round(100 * share)}% of the picture's long side (middle value over the clip)."))
    return rows
