"""
Move builder (job 5): reads the hold layer's OUTPUT and builds moves, timing, pauses and route segments.

Input is exactly what hold_contact.py produces; that module is not changed and nothing here re-computes contact:
  - events:     list[hold_contact.ContactEvent] (events_from_timeline)
  - timeline:   dict[limb, list[hold_contact.FrameContact]] (contact_timeline), for the unknown frames
  - timestamps: frame times in seconds, one per timeline frame
  - layout:     list[hold_contact.Hold] and the route dict of route_from_start_holds (for the finish and segments)

Library only: no app code, no sentences, no screens. Exploratory, proposed, unvalidated. NOTHING it produces is to be
shown anywhere until the hold check passes (separate protocol file; its pass levels are not in this module):
every result carries display_allowed=False.

Definitions are the author's (DECISIONS.md D-072); the implementation choices are the assistant's (D-073).
Settings with no agreed value are None and the functions refuse None (CLAUDE.md rule 9).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from hold_contact import HAND_LIMBS, LIMBS, ContactEvent, FrameContact, Hold

# ---- settings (D-072, D-073) ----
MIN_CONTACT_S = 0.5          # contacts shorter than this are discarded. BORROWED, UNVALIDATED: the 0.5 s hold-usage
                             # duration of Maschek & Schedl (2025), not checked on our footage (D-072)
REGRIP_MAX_GAP_S = None      # same hand off and back on the same hold within this gap = re-grip, not a move. Not
                             # given by anyone; the assistant's proposal (0.5 s) is in D-073 for the author to choose
FOOT_RESET_MAX_GAP_S = 2.0   # same foot off and back on the same hold within this gap = foot re-set. Starting value,
                             # no literature source (D-072)
PAUSE_MIN_S = 3.0            # pause: at least this long with no hold change ... (D-060 primary, D-072)
PAUSE_HIP_BOX_TORSO = 0.35   # ... and the hip centre inside a box of this side, in torso lengths (D-060, D-036 box)
PEAK_SMOOTHING_S = None      # speed-peak smoothing window; from the noise floor later (D-072)
PEAK_MIN_HEIGHT = None       # minimum speed-peak height; from the noise floor later (D-072)

TOL = 1e-9                   # float tolerance on time comparisons (mechanical, as D-035 item 8)
FOOT_LIMBS = tuple(l for l in LIMBS if l not in HAND_LIMBS)

# row kinds
MOVE, FOOT_RESET, UNKNOWN_GAP = "move", "foot_reset", "unknown_gap"
# row flags
MATCH = "match"
BOTH_HANDS_OFF = "both_hands_off"
SAME_HOLD = "same_hold"                       # a move back onto the hold it left (gap above the re-grip/re-set limit)
UNKNOWN_IN_FLIGHT = "unknown_in_flight"       # unknown frames (tier 3, unavailable) between release and next grasp
BEFORE_CLIMB_START = "before_climb_start"     # the move completes at or before the climb start (not numbered)
LOWER_RELIABILITY = "lower_reliability_ankle_point"   # every foot row: the foot point is the ankle (D-016)
FILLED = "filled_keypoints"                   # either contact rests partly on tier-2 (Kalman) frames


def _need(value, name: str):
    if value is None:
        raise ValueError(f"{name} is a placeholder (None); set it explicitly (DECISIONS.md D-072/D-073)")
    return value


# ------------------------------------------------------------------ contacts

@dataclass
class Contact:
    """One limb on one hold, after the 0.5 s rule and (hands) re-grip merging. Time interval [grasp_s, release_s)."""
    limb: str
    hold_id: int
    class_name: str
    grasp_s: float
    release_s: float
    start_frame: int
    end_frame: int
    provenance: str                     # "filled" if any merged part rests on tier-2 frames, else "observed"
    open_end: bool                      # runs to the last frame: the release is not seen
    regrip_times_s: list[float] = field(default_factory=list)   # release times of the merged re-grips

    def on_at(self, t: float) -> bool:
        return self.grasp_s - TOL <= t < self.release_s - TOL


def _unknown_between(frames: list[FrameContact], a: int, b: int) -> bool:
    """Any unknown frame strictly between frame a and frame b."""
    return any(f.provenance == "unknown" for f in frames[a + 1:b])


def _clean_contacts(limb: str, evs: list[ContactEvent], frames: list[FrameContact], n: int,
                    min_contact_s: float, regrip_max_gap_s: float | None) -> tuple[list[Contact], int]:
    """D-073 item 1: (hands) merge re-grips, drop contacts shorter than min_contact_s, repeat until stable, so a brief
    touch elsewhere between two contacts on one hold cannot hide a re-grip. Feet are never merged."""
    cs = [Contact(limb, e.hold_id, e.class_name, e.start_s, e.start_s + e.duration_s, e.start_frame, e.end_frame,
                  e.provenance, e.end_frame >= n - 1) for e in sorted(evs, key=lambda e: e.start_frame)]
    dropped = 0
    while True:
        changed = False
        if regrip_max_gap_s is not None:
            merged: list[Contact] = []
            for c in cs:
                p = merged[-1] if merged else None
                if (p is not None and p.hold_id == c.hold_id and not p.open_end
                        and c.grasp_s - p.release_s <= regrip_max_gap_s + TOL
                        and not _unknown_between(frames, p.end_frame, c.start_frame)):
                    p.regrip_times_s += [p.release_s] + c.regrip_times_s
                    p.release_s, p.end_frame, p.open_end = c.release_s, c.end_frame, c.open_end
                    if c.provenance == "filled":
                        p.provenance = "filled"
                    changed = True
                else:
                    merged.append(c)
            cs = merged
        kept = [c for c in cs if c.release_s - c.grasp_s >= min_contact_s - TOL]
        if len(kept) != len(cs):
            dropped += len(cs) - len(kept)
            changed = True
        cs = kept
        if not changed or regrip_max_gap_s is None:
            return cs, dropped


# ------------------------------------------------------------------ move list

@dataclass
class MoveRow:
    limb: str
    kind: str                           # "move", "foot_reset" (feet only) or "unknown_gap" (same hold across unknown)
    number: int | None                  # hand moves only, in time order, from the climb start; feet never numbered
    from_hold: int
    to_hold: int
    from_class: str
    to_class: str
    grasp_s: float                      # grasp of the hold left
    release_s: float
    next_grasp_s: float
    dwell_s: float                      # grasp to release (time on the hold left)
    flight_s: float                     # release to next grasp (reach time)
    flags: tuple[str, ...] = ()


@dataclass
class MoveList:
    rows: list[MoveRow]                 # one list, time order (release time), limb column
    contacts: dict[str, list[Contact]]
    climb_start: dict
    first_movement: dict
    stats: dict
    settings: dict
    display_allowed: bool = False       # until the hold check passes (separate protocol)

    def hands_only(self) -> list[MoveRow]:
        return hands_only(self.rows)

    def hands_and_feet(self) -> list[MoveRow]:
        return hands_and_feet(self.rows)


def hands_only(rows: list[MoveRow]) -> list[MoveRow]:
    return [r for r in rows if r.limb in HAND_LIMBS]


def hands_and_feet(rows: list[MoveRow]) -> list[MoveRow]:
    return list(rows)


def _row(prev: Contact, nxt: Contact, frames: list[FrameContact], foot_reset_max_gap_s: float) -> MoveRow:
    gap = nxt.grasp_s - prev.release_s
    unknown = _unknown_between(frames, prev.end_frame, nxt.start_frame)
    flags = []
    same = prev.hold_id == nxt.hold_id
    if same and unknown:
        kind = UNKNOWN_GAP          # never guessed: whether it let go is not known (D-018 rule, D-073 item 2)
    elif same and prev.limb in FOOT_LIMBS and gap <= foot_reset_max_gap_s + TOL:
        kind = FOOT_RESET
    else:
        kind = MOVE
        if same:
            flags.append(SAME_HOLD)
        if unknown:
            flags.append(UNKNOWN_IN_FLIGHT)
    if prev.limb in FOOT_LIMBS:
        flags.append(LOWER_RELIABILITY)
    if "filled" in (prev.provenance, nxt.provenance):
        flags.append(FILLED)
    return MoveRow(prev.limb, kind, None, prev.hold_id, nxt.hold_id, prev.class_name, nxt.class_name, prev.grasp_s,
                   prev.release_s, nxt.grasp_s, prev.release_s - prev.grasp_s, gap, tuple(flags))


def _add_flag(r: MoveRow, flag: str):
    if flag not in r.flags:
        r.flags = r.flags + (flag,)


def climb_start(contacts: dict[str, list[Contact]]) -> dict:
    """D-072: the first moment both hands and both feet are on holds (any contact class, D-073 item 4)."""
    cand = sorted({c.grasp_s for cs in contacts.values() for c in cs})
    for t in cand:
        if all(any(c.on_at(t) for c in contacts.get(l, [])) for l in LIMBS):
            return dict(status="ok", time_s=t)
    return dict(status="no_frame_with_hands_and_feet_on_holds", time_s=None)


def first_movement(rows: list[MoveRow], start: dict) -> dict:
    """D-072: the first time, at or after the climb start, any limb leaves for a NEW hold (a move to a different hold;
    re-grips, foot re-sets, unknown gaps and same-hold moves do not count). Release time; the grasp is given too."""
    if start["time_s"] is None:
        return dict(status="no_climb_start", release_s=None, grasp_s=None, limb=None, gap_from_start_s=None)
    for r in rows:
        if r.kind == MOVE and r.to_hold != r.from_hold and r.release_s >= start["time_s"] - TOL:
            return dict(status="ok", release_s=r.release_s, grasp_s=r.next_grasp_s, limb=r.limb,
                        gap_from_start_s=r.release_s - start["time_s"])
    return dict(status="no_move_to_a_new_hold", release_s=None, grasp_s=None, limb=None, gap_from_start_s=None)


def build_moves(events: list[ContactEvent], timeline: dict[str, list[FrameContact]], timestamps: list[float], *,
                regrip_max_gap_s: float | None = REGRIP_MAX_GAP_S, min_contact_s: float | None = MIN_CONTACT_S,
                foot_reset_max_gap_s: float | None = FOOT_RESET_MAX_GAP_S) -> MoveList:
    """Moves from the hold layer's events (D-072). A move is one limb's release from a hold to its next grasp; hand
    rows are numbered, foot rows are not and carry LOWER_RELIABILITY. A hand match is a move (flag MATCH). A re-grip
    (same hand, same hold, gap <= regrip_max_gap_s, no unknown frame in the gap) is no move and the time on the hold
    keeps running. Both hands off before either lands: two moves, both flagged BOTH_HANDS_OFF. Same foot back on the
    same hold within foot_reset_max_gap_s: a FOOT_RESET row. Inputs are not modified."""
    regrip = _need(regrip_max_gap_s, "REGRIP_MAX_GAP_S")
    min_c = _need(min_contact_s, "MIN_CONTACT_S")
    reset = _need(foot_reset_max_gap_s, "FOOT_RESET_MAX_GAP_S")
    n = len(timestamps)
    for limb in LIMBS:
        if limb not in timeline or len(timeline[limb]) != n:
            raise ValueError(f"timeline for {limb} missing or not {n} frames long")
    contacts, dropped = {}, 0
    for limb in LIMBS:
        cs, d = _clean_contacts(limb, [e for e in events if e.limb == limb], timeline[limb], n, min_c,
                                regrip if limb in HAND_LIMBS else None)
        contacts[limb], dropped = cs, dropped + d
    rows = []
    for limb in LIMBS:
        cs = contacts[limb]
        rows += [_row(a, b, timeline[limb], reset) for a, b in zip(cs[:-1], cs[1:])]
    rows.sort(key=lambda r: (r.release_s, list(LIMBS).index(r.limb)))
    hand_moves = [r for r in rows if r.limb in HAND_LIMBS and r.kind == MOVE]
    for r in hand_moves:                                    # match: the other hand is on the hold at the grasp
        other = HAND_LIMBS[1] if r.limb == HAND_LIMBS[0] else HAND_LIMBS[0]
        if any(c.hold_id == r.to_hold and c.on_at(r.next_grasp_s) for c in contacts[other]):
            _add_flag(r, MATCH)
    for a in hand_moves:                                    # both hands in the air at once
        for b in hand_moves:
            if a.limb != b.limb and a.release_s < b.next_grasp_s - TOL and b.release_s < a.next_grasp_s - TOL:
                _add_flag(a, BOTH_HANDS_OFF)
    start = climb_start(contacts)
    k = 0
    for r in hand_moves:
        if start["time_s"] is not None and r.next_grasp_s <= start["time_s"] + TOL:
            _add_flag(r, BEFORE_CLIMB_START)
            continue
        k += 1
        r.number = k
    stats = dict(short_contacts_dropped=dropped,
                 regrips={l: sum(len(c.regrip_times_s) for c in contacts[l]) for l in HAND_LIMBS},
                 releases_without_next_grasp={l: int(bool(contacts[l]) and not contacts[l][-1].open_end)
                                              for l in LIMBS},
                 hand_moves=len(hand_moves), foot_moves=sum(r.kind == MOVE for r in rows if r.limb in FOOT_LIMBS),
                 foot_resets=sum(r.kind == FOOT_RESET for r in rows),
                 unknown_gaps=sum(r.kind == UNKNOWN_GAP for r in rows))
    settings = dict(min_contact_s=min_c, min_contact_source="borrowed, unvalidated (Maschek & Schedl 2025)",
                    regrip_max_gap_s=regrip, foot_reset_max_gap_s=reset,
                    foot_reset_source="starting value, no literature source")
    return MoveList(rows, contacts, start, first_movement(rows, start), stats, settings)


# ------------------------------------------------------------------ finish

def top_route_hold(layout: list[Hold], route_hold_ids: list[int]) -> int | None:
    """The highest route hold in the image (smallest centroid y; hold class only, D-019)."""
    by_id = {h.hold_id: h for h in layout}
    ids = [i for i in route_hold_ids if i in by_id and by_id[i].class_name == "hold"]
    return min(ids, key=lambda i: (by_id[i].centroid[1], by_id[i].centroid[0])) if ids else None


def reached_the_top_hold(moves: MoveList, layout: list[Hold], route_hold_ids: list[int]) -> dict:
    """D-072 finish: both hands on the highest route hold. Named "reached the top hold" until validated."""
    top = top_route_hold(layout, route_hold_ids)
    if top is None:
        return dict(status="no_route", hold_id=None, time_s=None)
    hands = [c for l in HAND_LIMBS for c in moves.contacts[l] if c.hold_id == top]
    for t in sorted(c.grasp_s for c in hands):
        if all(any(c.limb == l and c.on_at(t) for c in hands) for l in HAND_LIMBS):
            return dict(status="reached_the_top_hold", hold_id=top, time_s=t)
    return dict(status="not_reached", hold_id=top, time_s=None)


# ------------------------------------------------------------------ pauses

def _run_duration(ts: list[float], first: int, last: int) -> float:
    """N frames last N frame intervals (D-035 item 8): t[last+1]-t[first]; clip end: plus the median interval."""
    if last + 1 < len(ts):
        return ts[last + 1] - ts[first]
    dts = [b - a for a, b in zip(ts[:-1], ts[1:]) if b > a]
    return ts[last] - ts[first] + (float(np.median(dts)) if dts else 0.0)


def pauses(moves: MoveList, timeline: dict[str, list[FrameContact]], timestamps: list[float],
           pelvis: list[tuple[float, float] | None], torso_length_px: float, *, end_s: float | None = None,
           min_duration_s: float | None = PAUSE_MIN_S, hip_box_torso: float | None = PAUSE_HIP_BOX_TORSO) -> dict:
    """D-072 pause: at least min_duration_s with no hold change and the hip centre inside an axis-aligned box of side
    hip_box_torso torso lengths on both image axes (the D-036 plateau box, D-060 values). D-073 item 5: a hold change
    is the release or the next grasp of any MOVE row (hand or foot); re-grips and foot re-sets are not; a frame where
    a HAND is unknown ends a pause, a FOOT that is unknown does not ("a leg that flags does not end the pause"); a frame
    without a hip position ends it; only frames from the climb start (to end_s, if given) count. Greedy left to right,
    as absolute_immobility.plateau_stops."""
    min_d = _need(min_duration_s, "PAUSE_MIN_S")
    box = _need(hip_box_torso, "PAUSE_HIP_BOX_TORSO")
    start = moves.climb_start["time_s"]
    if start is None:
        return dict(status="no_climb_start", pauses=[])
    if not torso_length_px or torso_length_px <= 0:
        return dict(status="no_torso_length", pauses=[])
    ts = list(timestamps)
    n = len(ts)
    changes = sorted(t for r in moves.rows if r.kind == MOVE for t in (r.release_s, r.next_grasp_s))
    ok = []
    for i in range(n):
        hand_unknown = any(timeline[l][i].provenance == "unknown" for l in HAND_LIMBS)
        ok.append(ts[i] >= start - TOL and (end_s is None or ts[i] < end_s - TOL) and pelvis[i] is not None
                  and not hand_unknown)
    brk = [False] * n                                       # a hold change between frame i-1 and frame i
    for tc in changes:
        for i in range(1, n):
            if ts[i - 1] + TOL < tc <= ts[i] + TOL:
                brk[i] = True
                break
    pos = [None if p is None else (p[0] / torso_length_px, p[1] / torso_length_px) for p in pelvis]
    found, a = [], 0
    while a < n:
        if not ok[a]:
            a += 1
            continue
        x0 = x1 = pos[a][0]
        y0 = y1 = pos[a][1]
        b = a
        while b + 1 < n and ok[b + 1] and not brk[b + 1]:
            x, y = pos[b + 1]
            nx0, nx1, ny0, ny1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            if nx1 - nx0 > box or ny1 - ny0 > box:
                break
            x0, x1, y0, y1 = nx0, nx1, ny0, ny1
            b += 1
        d = _run_duration(ts, a, b)
        if d >= min_d - TOL:
            found.append(dict(first_frame=a, last_frame=b, start_s=ts[a], duration_s=d))
            a = b + 1
        else:
            a += 1
    return dict(status="ok", pauses=found, settings=dict(min_duration_s=min_d, hip_box_torso=box))


# ------------------------------------------------------------------ route segments

def route_segments(moves: MoveList, route_hold_ids: list[int]) -> dict:
    """D-072: segment k runs from a hand's first arrival at route hold k to a hand's first arrival at route hold k+1,
    whatever matches, re-grips or foot changes happen between; the unit for comparing attempts. D-073 item 6: route
    holds are ordered by their first hand arrival in this attempt, and each segment carries both hold ids so attempts
    can be aligned by hold identity (D-020)."""
    route = set(route_hold_ids)
    first: dict[int, tuple[float, str]] = {}
    for l in HAND_LIMBS:
        for c in moves.contacts[l]:
            if c.hold_id in route and c.class_name == "hold":
                if c.hold_id not in first or c.grasp_s < first[c.hold_id][0]:
                    first[c.hold_id] = (c.grasp_s, l)
    order = sorted(first, key=lambda h: (first[h][0], h))
    segs = []
    for k, (h0, h1) in enumerate(zip(order[:-1], order[1:])):
        t0, t1 = first[h0][0], first[h1][0]
        inside = [r for r in moves.rows if t0 - TOL <= r.release_s < t1 - TOL]
        regrips = sum(t0 - TOL <= t < t1 - TOL for l in HAND_LIMBS for c in moves.contacts[l] for t in c.regrip_times_s)
        segs.append(dict(index=k, from_hold=h0, to_hold=h1, start_s=t0, end_s=t1, duration_s=t1 - t0,
                         arriving_hand=first[h1][1],
                         hand_moves=sum(r.kind == MOVE for r in hands_only(inside)),
                         matches=sum(MATCH in r.flags for r in inside), regrips=regrips,
                         foot_moves=sum(r.kind == MOVE and r.limb in FOOT_LIMBS for r in inside),
                         foot_resets=sum(r.kind == FOOT_RESET for r in inside),
                         unknown_gaps=sum(r.kind == UNKNOWN_GAP for r in inside)))
    return dict(order=order, segments=segs, not_reached=sorted(route - set(first)),
                order_rule="first hand arrival in this attempt")


# ------------------------------------------------------------------ balance offset

def balance_offset(moves: MoveList, limb_positions: dict[str, list[tuple[float, float] | None]],
                   timestamps: list[float], pelvis: list[tuple[float, float] | None], torso_length_px: float
                   ) -> list[float | None]:
    """D-072: per frame, sideways (image x) offset of the hip centre from the midpoint of the contact points, in torso
    lengths; positive = hip centre to the right in the image. A timeline pattern only, NEVER a score. D-073 item 7:
    contact points = the keypoints (wrist, ankle) of limbs in a contact at that frame that have a position; midpoint =
    their mean x; at least two points, else None."""
    if not torso_length_px or torso_length_px <= 0:
        return [None] * len(timestamps)
    out = []
    for i, t in enumerate(timestamps):
        xs = [limb_positions[l][i][0] for l in LIMBS
              if limb_positions[l][i] is not None and any(c.on_at(t) for c in moves.contacts[l])]
        if pelvis[i] is None or len(xs) < 2:
            out.append(None)
        else:
            out.append((pelvis[i][0] - float(np.mean(xs))) / torso_length_px)
    return out


# ------------------------------------------------------------------ speed peaks

def speed_peaks_per_segment(times: list[float], speeds: list[float | None], segments: list[dict], *,
                            smoothing_s: float | None = PEAK_SMOOTHING_S,
                            min_height: float | None = PEAK_MIN_HEIGHT) -> list[dict]:
    """Speed peaks inside each route segment [start_s, end_s). Smoothing: centred moving average over smoothing_s
    seconds within each run of known speeds (a None breaks a run; nothing is bridged); peaks: local maxima of the
    smoothed series at or above min_height (scipy.signal.find_peaks). Both settings are None until set from the noise
    floor (D-072) and are refused. Units are those of `speeds`."""
    from scipy.signal import find_peaks
    w = _need(smoothing_s, "PEAK_SMOOTHING_S")
    h = _need(min_height, "PEAK_MIN_HEIGHT")
    ts = np.asarray(times, dtype=float)
    out = []
    for s in segments:
        idx = [i for i in range(len(ts)) if s["start_s"] - TOL <= ts[i] < s["end_s"] - TOL]
        runs, cur = [], []
        for i in idx:
            if speeds[i] is None:
                if cur:
                    runs.append(cur)
                cur = []
            elif cur and i != cur[-1] + 1:
                runs.append(cur)
                cur = [i]
            else:
                cur.append(i)
        if cur:
            runs.append(cur)
        peaks = []
        for run in runs:
            v = np.array([speeds[i] for i in run], dtype=float)
            t = ts[run]
            sm = np.array([v[np.abs(t - tj) <= w / 2 + TOL].mean() for tj in t])
            p, _ = find_peaks(sm, height=h)
            peaks += [dict(time_s=float(t[j]), value=float(sm[j])) for j in p]
        out.append(dict(index=s.get("index"), peaks=peaks))
    return out
