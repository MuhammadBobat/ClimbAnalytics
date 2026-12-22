"""
Contact timeline (task 0.5.7, D-018, D-046) and route by start hold (task 0.5.9, D-019, D-045, D-047).

Exploratory, nothing validated. Every tunable value is a placeholder constant set to None (CLAUDE.md rule 9); the
functions take it as an explicit argument and refuse None, so no default number is ever assumed. The values are set
only by the sweep on the reviewed clips (evaluation/0.5.7_0.5.9/PROTOCOL.md section 3).

Pure functions on plain data (no model, no file access) except where an image is passed in (Lab colour of a hold).
The runner is evaluation/0.5.7_0.5.9/run_clip.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np

import hold_detection as hd
from occlusion_handling import Flag, FilledJoint

# ---- placeholders, TBD from the sweep (DECISIONS.md D-046, D-047); never filled with a guessed number ----
CONTACT_MARGIN_SQRT_AREA = None   # margin around a polygon, in multiples of the layout's median hold sqrt-area
MIN_CONTACT_DURATION_S = None     # shorter contact runs are dropped (counted)
SECOND_START_WINDOW_S = None      # the other hand's first contact counts as a start hold within this many seconds
COLOUR_CUTOFF_DELTA_E = None      # CIELAB distance to the start holds' colour
CLUSTER_RADIUS_K = None           # single-link radius = k x median hold sqrt-area

LIMBS = {"left_wrist": 9, "right_wrist": 10, "left_ankle": 15, "right_ankle": 16}  # COCO-17 ids (D-012)
HAND_LIMBS = ("left_wrist", "right_wrist")
CONTACT_CLASSES = ("hold", "volume")  # descent_hold is ignored (D-022); volume contacts are logged, never route


def _need(value, name: str):
    if value is None:
        raise ValueError(f"{name} is a placeholder (None); set it explicitly (D-046/D-047, protocol section 3)")
    return value


# ------------------------------------------------------------------ layout

@dataclass
class Hold:
    hold_id: int
    class_name: str
    polygon: list[tuple[float, float]]
    conf: float
    source_frame: int | None          # None for a reference frame given as an image
    centroid: tuple[float, float]
    area: float
    lab: tuple[float, float, float] | None = None   # median CIELAB over the 5 px eroded mask in the source frame


def polygon_area_centroid(poly) -> tuple[float, tuple[float, float]]:
    p = np.asarray(poly, dtype=float)
    x, y = p[:, 0], p[:, 1]
    cross = x * np.roll(y, -1) - np.roll(x, -1) * y
    a2 = cross.sum()
    if abs(a2) < 1e-9:
        return 0.0, (float(x.mean()), float(y.mean()))
    cx = ((x + np.roll(x, -1)) * cross).sum() / (3 * a2)
    cy = ((y + np.roll(y, -1)) * cross).sum() / (3 * a2)
    return abs(a2) / 2.0, (float(cx), float(cy))


def point_in_box(pt, box) -> bool:
    x, y, w, h = box
    return x <= pt[0] <= x + w and y <= pt[1] <= y + h


def read_climber_boxes(rows: list[dict]) -> dict[int, tuple[float, float, float, float]]:
    """frame_idx -> (x, y, w, h) of the tracked climber, from the pose CSV rows (bbox_x/y/w/h, same on every
    keypoint row of a frame)."""
    out: dict[int, tuple[float, float, float, float]] = {}
    for r in rows:
        f = int(r["frame_idx"])
        if f not in out:
            out[f] = (float(r["bbox_x"]), float(r["bbox_y"]), float(r["bbox_w"]), float(r["bbox_h"]))
    return out


def filter_climber(dets: list, boxes: dict) -> tuple[list, int]:
    """Exploratory climber filter (D-046): drop a detection whose polygon centroid lies inside the tracked climber's
    box in its own source frame. Detections are (class_id, polygon, bbox_xyxy, conf, source_frame). A frame with no
    box keeps its detections. Returns (kept, number dropped)."""
    kept = []
    for d in dets:
        box = boxes.get(d[4])
        if box is not None and point_in_box(polygon_area_centroid(d[1])[1], box):
            continue
        kept.append(d)
    return kept, len(dets) - len(kept)


def hold_lab(frame_bgr: np.ndarray, polygon, erode_px: int = hd.DEFAULT_MASK_ERODE_PX):
    """Median CIELAB (OpenCV, float sRGB 0-1, D65, as in stage 1) over the eroded mask (same pixel set as
    hd.match_colour). None if the polygon has no pixels."""
    n, _, _, _, sample = hd.compute_mask_pixel_counts(frame_bgr.shape, polygon, erode_px)
    if n == 0:
        return None
    px = frame_bgr[sample].astype(np.float32) / 255.0
    lab = cv2.cvtColor(px.reshape(1, -1, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3)
    return tuple(float(v) for v in np.median(lab, axis=0))


def build_layout(merged: list, class_names: dict[int, str], frames_by_idx: dict[int, np.ndarray],
                 erode_px: int = hd.DEFAULT_MASK_ERODE_PX) -> list[Hold]:
    """merged: (class_id, polygon, bbox_xyxy, conf, source_frame) tuples (already class-aware merged). IDs are
    deterministic: sorted by centroid y, then x (D-046). Lab is computed for `hold` class only, from the frame the
    detection came from."""
    holds = []
    for class_id, poly, _bbox, conf, src in merged:
        area, cen = polygon_area_centroid(poly)
        name = class_names.get(class_id, f"unknown_class_{class_id}")
        lab = None
        if name == "hold" and src in frames_by_idx:
            lab = hold_lab(frames_by_idx[src], poly, erode_px)
        holds.append(Hold(-1, name, [tuple(p) for p in poly], float(conf), src, cen, area, lab))
    holds.sort(key=lambda h: (round(h.centroid[1], 6), round(h.centroid[0], 6)))
    for i, h in enumerate(holds):
        h.hold_id = i
    return holds


def median_hold_sqrt_area(layout: list[Hold]) -> float:
    a = [math.sqrt(h.area) for h in layout if h.class_name == "hold" and h.area > 0]
    if not a:
        raise ValueError("layout has no hold-class polygon")
    return float(np.median(a))


def first_person_free_frame(person_free: list[bool]) -> int | None:
    """Index of the first frame with no person detected (person_free[i] True), else None (merge path)."""
    for i, f in enumerate(person_free):
        if f:
            return i
    return None


# ------------------------------------------------------------------ contact timeline

@dataclass
class FrameContact:
    hold_id: int | None
    provenance: str            # "observed", "filled" (tier-2 Kalman), or "unknown"
    unknown_reason: str | None = None   # "tier3", "unavailable", "tier1_legacy" when provenance is unknown


def contact_timeline(layout: list[Hold], joints: dict[str, FilledJoint], margin_sqrt_area_multiple: float | None
                     ) -> dict[str, list[FrameContact]]:
    """Per limb, per frame: which polygon (hold or volume) the keypoint is in or within the margin of; the smallest
    polygon wins (D-022 addendum). descent_hold is ignored. A position exists only on observed and tier-2 frames; on
    tier-3 or unavailable frames the contact is UNKNOWN, never guessed (D-018). Input not modified."""
    margin = _need(margin_sqrt_area_multiple, "contact margin") * median_hold_sqrt_area(layout)
    cands = [(h, np.asarray(h.polygon, dtype=np.float32).reshape(-1, 1, 2)) for h in layout
             if h.class_name in CONTACT_CLASSES and len(h.polygon) >= 3]
    out: dict[str, list[FrameContact]] = {}
    for limb in LIMBS:
        fj = joints[limb]
        frames: list[FrameContact] = []
        for pos, flag in zip(fj.positions, fj.flags):
            if flag in (Flag.OBSERVED, Flag.TIER2) and pos is not None:
                best, best_area = None, None
                for h, cnt in cands:
                    d = cv2.pointPolygonTest(cnt, (float(pos[0]), float(pos[1])), True)  # + inside, - outside
                    if d >= -margin and (best is None or h.area < best_area):
                        best, best_area = h.hold_id, h.area
                frames.append(FrameContact(best, "observed" if flag == Flag.OBSERVED else "filled"))
            else:
                reason = {Flag.TIER3: "tier3", Flag.UNAVAILABLE: "unavailable", Flag.TIER1: "tier1_legacy"}.get(flag, str(flag))
                frames.append(FrameContact(None, "unknown", reason))
        out[limb] = frames
    return out


@dataclass
class ContactEvent:
    hold_id: int
    limb: str
    class_name: str
    start_frame: int
    end_frame: int
    start_s: float
    duration_s: float
    provenance: str            # "filled" if any frame rests on a tier-2 fill, else "observed"


def events_from_timeline(layout: list[Hold], timeline: dict[str, list[FrameContact]], timestamps: list[float],
                         min_duration_s: float | None) -> tuple[list[ContactEvent], dict]:
    """Consecutive frames of one limb on one hold become an event; unknown frames and frames on no hold break it.
    A run of N frames lasts t[last+1]-t[first] (clip end: t[last]-t[first] plus the median interval), the D-035
    convention. Events shorter than min_duration_s are dropped and counted. Returns (events sorted by start,
    stats with the unknown share per limb)."""
    min_d = _need(min_duration_s, "minimum contact duration")
    cls = {h.hold_id: h.class_name for h in layout}
    ts = list(timestamps)
    dts = [b - a for a, b in zip(ts[:-1], ts[1:]) if b > a]
    med_dt = float(np.median(dts)) if dts else 0.0
    events, dropped = [], 0
    stats = {"unknown_share": {}, "short_dropped": 0}
    for limb, frames in timeline.items():
        n = len(frames)
        stats["unknown_share"][limb] = sum(f.provenance == "unknown" for f in frames) / n if n else 0.0
        i = 0
        while i < n:
            f = frames[i]
            if f.hold_id is None or f.provenance == "unknown":
                i += 1
                continue
            j = i
            while j + 1 < n and frames[j + 1].hold_id == f.hold_id and frames[j + 1].provenance != "unknown":
                j += 1
            end_t = ts[j + 1] if j + 1 < n else ts[j] + med_dt
            dur = end_t - ts[i]
            if dur + 1e-9 >= min_d:
                prov = "filled" if any(frames[k].provenance == "filled" for k in range(i, j + 1)) else "observed"
                events.append(ContactEvent(f.hold_id, limb, cls[f.hold_id], i, j, ts[i], dur, prov))
            else:
                dropped += 1
            i = j + 1
    stats["short_dropped"] = dropped
    events.sort(key=lambda e: (e.start_frame, e.limb))
    return events, stats


# ------------------------------------------------------------------ route by start hold

def find_start_holds(events: list[ContactEvent], timeline: dict[str, list[FrameContact]], window_s: float | None
                     ) -> dict:
    """D-019 addendum rule: the first hand contact on a `hold`-class polygon, plus the other hand's first such
    contact if it starts within the window and is on another hold (one hold if both share it). Feet excluded;
    volume contacts never start a route. If a hand has tier-3 frames before the first event starts, the start is
    reported as unknown_before_start with no start hold (never guessed); `unavailable` frames (climber not in
    frame) do not block."""
    win = _need(window_s, "second-start window")
    hand = [e for e in events if e.limb in HAND_LIMBS and e.class_name == "hold"]
    if not hand:
        return dict(status="no_hand_contact_on_a_hold", start_holds=[], first_event=None)
    first = min(hand, key=lambda e: (e.start_frame, e.limb))
    for limb in HAND_LIMBS:
        for fc in timeline[limb][: first.start_frame]:
            if fc.provenance == "unknown" and fc.unknown_reason == "tier3":
                return dict(status="unknown_before_start", start_holds=[], first_event=first)
    other_limb = "right_wrist" if first.limb == "left_wrist" else "left_wrist"
    others = [e for e in hand if e.limb == other_limb and e.start_s <= first.start_s + win + 1e-9]
    ids = [first.hold_id]
    if others:
        second = min(others, key=lambda e: e.start_frame)
        if second.hold_id != first.hold_id:
            ids.append(second.hold_id)
    return dict(status="ok", start_holds=ids, first_event=first)


def delta_e(a, b) -> float:
    return float(math.dist(a, b))


def colour_matched(layout: list[Hold], start_ids: list[int], cutoff_delta_e: float | None) -> dict[int, float]:
    """hold_id -> CIELAB distance to the nearest start hold, for `hold`-class holds with a colour within the cut-off
    (D-047: one continuous distance, no chromatic/achromatic split). Start holds are included (distance 0)."""
    cut = _need(cutoff_delta_e, "colour cut-off")
    by_id = {h.hold_id: h for h in layout}
    refs = [by_id[i].lab for i in start_ids if by_id[i].lab is not None]
    if not refs:
        return {}
    out = {}
    for h in layout:
        if h.class_name != "hold" or h.lab is None:
            continue
        d = min(delta_e(h.lab, r) for r in refs)
        if d <= cut + 1e-9:
            out[h.hold_id] = d
    return out


def single_link_clusters(points: list[tuple[float, float]], radius: float) -> list[int]:
    """Cluster label per point: single link, points within `radius` are joined (union-find, NumPy only)."""
    n = len(points)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    p = np.asarray(points, dtype=float).reshape(-1, 2)
    for i in range(n):
        for j in range(i + 1, n):
            if math.dist(p[i], p[j]) <= radius + 1e-9:
                parent[find(i)] = find(j)
    roots = {}
    return [roots.setdefault(find(i), len(roots)) for i in range(n)]


def route_from_start_holds(layout: list[Hold], events: list[ContactEvent], timeline: dict[str, list[FrameContact]],
                           window_s: float | None, cutoff_delta_e: float | None, radius_k: float | None) -> dict:
    """D-047. Returns a dict: status, start_holds, route_hold_ids, colour distances, finish, progress. If no usable
    start hold the route is "no route" with the reason (absolute colour classes are not wired, D-044)."""
    k = _need(radius_k, "clustering radius k")
    start = find_start_holds(events, timeline, window_s)
    res = dict(status=start["status"], start_holds=start["start_holds"], route_hold_ids=[], colour_distance={},
               finish_hold=None, progress_holds=[], furthest_hold=None)
    if not start["start_holds"]:
        return res
    matched = colour_matched(layout, start["start_holds"], cutoff_delta_e)
    if not matched:
        res["status"] = "start_hold_has_no_colour"
        return res
    ids = sorted(matched)
    by_id = {h.hold_id: h for h in layout}
    labels = single_link_clusters([by_id[i].centroid for i in ids], k * median_hold_sqrt_area(layout))
    start_clusters = {labels[ids.index(s)] for s in start["start_holds"] if s in ids}
    route = [i for i, lab in zip(ids, labels) if lab in start_clusters]
    res["route_hold_ids"] = route
    res["colour_distance"] = {i: matched[i] for i in route}
    touched = sorted({e.hold_id for e in events if e.limb in HAND_LIMBS and e.hold_id in route
                      and e.class_name == "hold"}, key=lambda i: by_id[i].centroid[1])
    res["progress_holds"] = touched
    if touched:
        res["finish_hold"] = touched[0]        # topmost route hold touched by a hand (smallest y), assuming completion
        res["furthest_hold"] = touched[0]       # ordering by height; fails on traverses (D-019, stated)
    return res
