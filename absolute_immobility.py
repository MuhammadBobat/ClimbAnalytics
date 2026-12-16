"""
Absolute, scale-normalised pelvis-movement measures for comparing clips and groups (DECISIONS.md D-036, proposed).
NOTHING here is validated and nothing has been run on footage.

Why a second measure: the four-state classifier (state_classifier.py, D-035) uses a z-score within each clip, so its
"moving" shares depend on the shape of each clip's speed distribution, not on how much the climber moves (D-035
limit (a)). The z-score classifier stays for segmenting states inside a clip; the measures here are for comparing
clips and groups (D-015). Pelvis = hip midpoint, as in D-035 (not the CoM).

Units: pixels are divided by the clip's torso length (clip median of the hip-midpoint to shoulder-midpoint distance,
torso_length). PROVISIONAL: whether to normalise by a per-frame torso length, the clip median, or something else is
still open under plan step 2.3; the clip median is used here until that is decided.

Input: occlusion_handling.fill_gaps output (D-030), as for state_classifier.classify_clip. A pelvis position is usable
only where both hips are observed or tier2 (Kalman); tier1 (older input), tier3, unavailable and excluded frames have
none. Speeds and the threshold-free summary use OBSERVED steps only (both ends observed for both hips); steps resting
on a tier2 frame are flagged "filled" and carry no speed; nothing is bridged across a frame without a position.

Plateaus (plateau_stops) use two placeholders, PLATEAU_DISPLACEMENT_TORSO and PLATEAU_MIN_DURATION_S, both None until
set from data per D-004 (CLAUDE.md rule 9).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

import numpy as np

from metrics import GAP_EXCLUDED, JointSeries, compute_com
from occlusion_handling import FilledJoint, Flag

# TBD, set from data per D-004; literature precedent Seifert et al. 2013a uses 0.15 m and 5 s (as reported by the
# Orth et al. 2017 review; original not opened), not adopted here.
PLATEAU_DISPLACEMENT_TORSO = None
# TBD, set from data per D-004; literature precedent Seifert et al. 2013a uses 0.15 m and 5 s (as reported by the
# Orth et al. 2017 review; original not opened), not adopted here.
PLATEAU_MIN_DURATION_S = None

DURATION_TOLERANCE_S = 1e-9          # float tolerance for "duration equals the minimum" (mechanical, as D-035 item 8)
SUMMARY_PERCENTILES = (25, 75, 90)   # numpy default (linear) interpolation; choice of percentiles: D-036

HIPS = ("left_hip", "right_hip")
SHOULDERS = ("left_shoulder", "right_shoulder")
TRUNK = SHOULDERS + HIPS

TORSO_OK = "ok"
TORSO_TOO_FEW = "too_few_frames"


@dataclass
class TorsoLength:
    status: str                    # TORSO_OK or TORSO_TOO_FEW
    median_px: float | None
    n_frames: int                  # frames with all four trunk joints observed
    q25_px: float | None
    q75_px: float | None
    iqr_fraction: float | None     # (q75 - q25) / median


@dataclass
class PelvisSpeed:
    torso: TorsoLength
    speed: list[float | None]          # torso lengths per second, observed steps only
    step_provenance: list[str | None]  # "observed", "filled", or None
    reason: list[str | None]           # why speed is None (None where there is a speed)
    step_dist: list[float | None]      # step length in torso lengths (observed steps only)
    step_dt: list[float | None]        # step duration in s (observed steps only)


@dataclass
class PlateauResult:
    status: str                         # "ok", "placeholders_not_set" or "torso_too_few_frames"
    reason: str | None
    plateaus: list[tuple[int, int, float]]   # (first frame, last frame, duration s)
    total_s: float | None
    share_of_clip: float | None
    params: dict


# --- usability ------------------------------------------------------------------------------------------

def _point_status(f: FilledJoint, t: int) -> str:
    fl = f.flags[t]
    if fl == Flag.OBSERVED:
        return "observed"
    if fl == Flag.TIER2:
        return "tier2"
    if fl == Flag.TIER1:
        return "tier1_legacy"
    if fl == Flag.TIER3:
        return "tier3"
    return "excluded" if f.raw.gap_reasons[t] == GAP_EXCLUDED else "unavailable"


def _pelvis_status(filled: dict[str, FilledJoint], t: int) -> str:
    st = [_point_status(filled[h], t) for h in HIPS]
    for r in ("excluded", "tier1_legacy", "tier3", "unavailable"):
        if r in st:
            return r
    return "tier2" if "tier2" in st else "observed"


def _pelvis_positions(filled: dict[str, FilledJoint]) -> list[tuple[float, float] | None]:
    """Hip midpoint on frames where both hips are observed or tier2; None elsewhere."""
    hips = {}
    for h in HIPS:
        f = filled[h]
        pos = [p if fl in (Flag.OBSERVED, Flag.TIER2) else None for p, fl in zip(f.positions, f.flags)]
        hips[h] = JointSeries(h, pos, list(f.raw.timestamps))
    return compute_com(hips, weights={h: 1.0 for h in HIPS}).positions


def _check(filled: dict[str, FilledJoint], joints) -> int:
    missing = [j for j in joints if j not in filled]
    if missing:
        raise KeyError(f"joints not in input: {missing}")
    lengths = {len(filled[j].positions) for j in joints}
    if len(lengths) != 1:
        raise ValueError("all joints must have the same length")
    return lengths.pop()


# --- (a) torso length -----------------------------------------------------------------------------------

def torso_length(filled: dict[str, FilledJoint]) -> TorsoLength:
    """Clip torso length: the median, over frames where all four trunk joints are OBSERVED, of the distance from the
    hip midpoint to the shoulder midpoint (pixels). Spread: 25th and 75th percentiles (numpy linear interpolation)
    and the interquartile range as a fraction of the median. Fewer than 2 such frames: status too_few_frames and no
    values. PROVISIONAL normalisation (per-frame torso, clip median or other is open under plan step 2.3; D-036)."""
    n = _check(filled, TRUNK)
    lengths = []
    for t in range(n):
        if all(filled[j].flags[t] == Flag.OBSERVED for j in TRUNK):
            ls, rs, lh, rh = (filled[j].positions[t] for j in TRUNK)
            sm = ((ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2)
            hm = ((lh[0] + rh[0]) / 2, (lh[1] + rh[1]) / 2)
            lengths.append(math.hypot(sm[0] - hm[0], sm[1] - hm[1]))
    if len(lengths) < 2:
        return TorsoLength(TORSO_TOO_FEW, None, len(lengths), None, None, None)
    arr = np.asarray(lengths)
    med = float(np.median(arr))
    q25, q75 = (float(v) for v in np.percentile(arr, [25, 75]))
    return TorsoLength(TORSO_OK, med, len(lengths), q25, q75, (q75 - q25) / med if med > 0 else None)


# --- (b) pelvis speed -----------------------------------------------------------------------------------

def pelvis_speed(filled: dict[str, FilledJoint]) -> PelvisSpeed:
    """Pelvis (hip midpoint) speed in torso lengths per second, per frame; the speed at t is the step t-1 -> t.
    Only observed steps (both hips observed at both ends) get a speed; a step touching a tier2 frame is flagged
    "filled" and gets none; a step touching a frame with no pelvis position gets none (never bridged)."""
    n = _check(filled, TRUNK)
    torso = torso_length(filled)
    ts = list(filled[HIPS[0]].raw.timestamps)
    pos = _pelvis_positions(filled)
    status = [_pelvis_status(filled, t) for t in range(n)]
    speed: list[float | None] = [None] * n
    prov: list[str | None] = [None] * n
    reason: list[str | None] = [None] * n
    dist: list[float | None] = [None] * n
    dts: list[float | None] = [None] * n
    for t in range(n):
        if t == 0:
            reason[t] = "first_frame"
            continue
        a, b = status[t - 1], status[t]
        usable = ("observed", "tier2")
        if b not in usable:
            reason[t] = b
            continue
        if a not in usable:
            reason[t] = a
            continue
        if a == "tier2" or b == "tier2":
            prov[t], reason[t] = "filled", "filled"
            continue
        prov[t] = "observed"
        dt = ts[t] - ts[t - 1]
        if dt <= 0:
            reason[t] = "nonpositive_dt"
            continue
        if torso.status != TORSO_OK:
            reason[t] = "torso_" + torso.status
            continue
        d = math.hypot(pos[t][0] - pos[t - 1][0], pos[t][1] - pos[t - 1][1]) / torso.median_px
        dist[t], dts[t], speed[t] = d, dt, d / dt
    return PelvisSpeed(torso, speed, prov, reason, dist, dts)


# --- (c) threshold-free summary -------------------------------------------------------------------------

def speed_summary(filled: dict[str, FilledJoint]) -> dict:
    """Per-clip, threshold-free summary of the pelvis speed (torso lengths per second, observed steps only): median,
    mean, 25th / 75th / 90th percentiles (numpy linear interpolation), path length over duration (sum of observed
    step lengths divided by the sum of their durations), the number of observed steps, the share of steps with a
    usable pelvis at both ends that rest on filled (tier2) data, and the torso status. No cut-off is used."""
    ps = pelvis_speed(filled)
    v = [s for s in ps.speed if s is not None]
    n_obs = sum(1 for p in ps.step_provenance if p == "observed")
    n_filled = sum(1 for p in ps.step_provenance if p == "filled")
    out = {
        "torso_status": ps.torso.status, "torso_median_px": ps.torso.median_px, "torso_n_frames": ps.torso.n_frames,
        "torso_iqr_fraction": ps.torso.iqr_fraction,
        "n_observed_steps": n_obs, "n_filled_steps": n_filled,
        "share_steps_filled": (n_filled / (n_obs + n_filled)) if (n_obs + n_filled) else None,
        "n_speed_values": len(v),
        "median": None, "mean": None, "p25": None, "p75": None, "p90": None, "path_over_duration": None,
    }
    if v:
        arr = np.asarray(v)
        out["median"], out["mean"] = float(np.median(arr)), float(arr.mean())
        for p, q in zip(SUMMARY_PERCENTILES, np.percentile(arr, SUMMARY_PERCENTILES)):
            out[f"p{p}"] = float(q)
        tot_d = sum(d for d in ps.step_dist if d is not None)
        tot_t = sum(d for d in ps.step_dt if d is not None)
        out["path_over_duration"] = tot_d / tot_t if tot_t > 0 else None
    return out


# --- (d) plateau-style stops ----------------------------------------------------------------------------

def _duration(ts: list[float], first: int, last: int) -> float:
    """A run of N frames lasts N frame intervals: t[last+1] - t[first]; at the clip end t[last] - t[first] plus the
    clip's median frame interval (same convention as D-035 item 8)."""
    if last + 1 < len(ts):
        return ts[last + 1] - ts[first]
    diffs = [b - a for a, b in zip(ts, ts[1:]) if b - a > 0]
    if not diffs:
        raise ValueError("no positive frame interval")
    return ts[last] - ts[first] + statistics.median(diffs)


def plateau_stops(filled: dict[str, FilledJoint], displacement_torso: float | None = PLATEAU_DISPLACEMENT_TORSO,
                  min_duration_s: float | None = PLATEAU_MIN_DURATION_S) -> PlateauResult:
    """Plateau-style stops of the pelvis (definition, D-036):

    A plateau is a run of consecutive frames [a, b] on which the pelvis (hip midpoint, observed or tier2) has a
    position on every frame, and the positions, divided by the clip torso length, stay inside an axis-aligned box of
    side `displacement_torso`: max x - min x <= displacement_torso AND max y - min y <= displacement_torso over the
    run. Its duration (N frames = N frame intervals, see _duration) must be at least min_duration_s (a run exactly
    equal is kept, 1e-9 s tolerance). A frame with no pelvis position (unavailable, excluded, tier1, tier3) ends any
    plateau. Plateaus are found left to right, each extended as far as the box allows; a found plateau is not
    re-used, and the search restarts at the frame after it; a start that gives no plateau moves on by one frame.

    Unlike Seifert et al. (2013a) as reported by Orth et al. (2017), which uses vertical displacement only, this box
    bounds both image axes, and it is in torso lengths, not metres. Placeholders None: no stops, status
    "placeholders_not_set". Torso status not ok: no stops, status "torso_too_few_frames"."""
    n = _check(filled, TRUNK)
    params = {"displacement_torso": displacement_torso, "min_duration_s": min_duration_s,
              "duration_tolerance_s": DURATION_TOLERANCE_S, "box": "axis-aligned, both image axes"}
    if displacement_torso is None or min_duration_s is None:
        unset = [k for k, v in (("PLATEAU_DISPLACEMENT_TORSO", displacement_torso),
                                ("PLATEAU_MIN_DURATION_S", min_duration_s)) if v is None]
        return PlateauResult("placeholders_not_set", f"not set: {', '.join(unset)} (TBD per D-004)", [], None, None,
                             params)
    torso = torso_length(filled)
    if torso.status != TORSO_OK:
        return PlateauResult("torso_too_few_frames", "torso length not available (fewer than 2 frames)", [], None,
                             None, params)
    ts = list(filled[HIPS[0]].raw.timestamps)
    pos = [None if p is None else (p[0] / torso.median_px, p[1] / torso.median_px) for p in _pelvis_positions(filled)]
    plateaus = []
    a = 0
    while a < n:
        if pos[a] is None:
            a += 1
            continue
        xmin = xmax = pos[a][0]
        ymin = ymax = pos[a][1]
        b = a
        while b + 1 < n and pos[b + 1] is not None:
            x, y = pos[b + 1]
            nx0, nx1, ny0, ny1 = min(xmin, x), max(xmax, x), min(ymin, y), max(ymax, y)
            if nx1 - nx0 > displacement_torso or ny1 - ny0 > displacement_torso:
                break
            xmin, xmax, ymin, ymax = nx0, nx1, ny0, ny1
            b += 1
        dur = _duration(ts, a, b)
        if dur >= min_duration_s - DURATION_TOLERANCE_S:
            plateaus.append((a, b, dur))
            a = b + 1
        else:
            a += 1
    total = sum(d for _, _, d in plateaus)
    clip = _duration(ts, 0, n - 1)
    return PlateauResult("ok", None, plateaus, total, total / clip if clip > 0 else None, params)
