"""
Four-state motion classifier (ARCHITECTURE.md §4.4, step 4.1). NOTHING here is validated.

States are Boulanger, Seifert, Hérault & Coeurjolly (2015), Section IV-A (immobility, postural regulation, hold
interaction, traction: pelvis moving or not, crossed with at least one limb moving or not). Moving/static per joint is
decided by a within-clip z-score on 2D velocity (Beltrán et al. 2023, Section 4.5, Eq. 9), not Boulanger's cusum.
See DECISIONS.md D-003, D-004 and D-035 (every choice made in this module, with its limits).

Signals: pelvis = hip midpoint (not the CoM); limbs = left/right wrist, left/right ankle.
Input: occlusion_handling.fill_gaps output (D-030), whose per-frame flags are needed.

Per signal and frame t (velocity at t is the step t-1 -> t, as metrics.compute_velocity):
  - A position is usable only on observed and tier2 (Kalman) frames. tier3 frames have no position (D-030); any tier1
    frame (older input, before D-030) is treated as no velocity, reason "tier1_legacy". The pelvis is usable only
    where both hips are.
  - Step provenance: "observed" (both ends observed) or "filled" (both usable, at least one tier2); otherwise no
    velocity, with a reason (first_frame, tier1_legacy, tier3, unavailable, excluded, nonpositive_dt).
  - z = (v - mean) / std, mean and population std (ddof 0) over the steps of provenance "observed" ONLY (author's
    decision); z is then computed for every step with a velocity, filled ones included. Needs at least 2 observed
    steps and std > 0 (no stricter minimum is set; that would be a threshold, D-004).
  - moving = z > threshold_z. None when there is no z or threshold_z is None.
Frame state: pelvis moving (True/False/None) crossed with "at least one limb moving", decided three-valued: any known
limb moving -> True; all four known and static -> False; otherwise None. Any None -> state "unknown" (never a guess).
Unknown reasons have a fixed priority (UNKNOWN_REASON_PRIORITY); the per-signal reasons are kept too.
Minimum-duration smoothing on the final states (smooth_states; placeholder rule, see its docstring).

THRESHOLD_Z and MIN_STATE_DURATION_S are placeholders (CLAUDE.md rule 9): with THRESHOLD_Z None the z-scores are
returned and every state is unknown; with MIN_STATE_DURATION_S None no smoothing is applied.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from metrics import GAP_EXCLUDED, JointSeries, compute_com, compute_velocity
from occlusion_handling import FilledJoint, Flag

THRESHOLD_Z = None            # TBD — DECISIONS.md D-004a (not yet written); to be set from the 4.2–4.4 footage
MIN_STATE_DURATION_S = None   # TBD — DECISIONS.md D-004b (not yet written); swept per D-004
Z_DDOF = 0                    # population std (Beltrán Eq. 9 does not state ddof); D-035
DURATION_TOLERANCE_S = 1e-9   # float tolerance for "run duration equals the minimum" (mechanical, not a threshold)

PELVIS = "pelvis"
HIPS = ("left_hip", "right_hip")
LIMBS = ("left_wrist", "right_wrist", "left_ankle", "right_ankle")
SIGNALS = (PELVIS,) + LIMBS
REQUIRED_JOINTS = HIPS + LIMBS


class State(str, Enum):
    IMMOBILITY = "immobility"
    POSTURAL_REGULATION = "postural_regulation"
    HOLD_INTERACTION = "hold_interaction"
    TRACTION = "traction"
    UNKNOWN = "unknown"


KNOWN_STATES = (State.IMMOBILITY, State.POSTURAL_REGULATION, State.HOLD_INTERACTION, State.TRACTION)

# (pelvis moving, at least one limb moving) -> state (ARCHITECTURE §4.4 table, Boulanger IV-A)
STATE_TABLE = {
    (False, False): State.IMMOBILITY,
    (True, False): State.POSTURAL_REGULATION,
    (False, True): State.HOLD_INTERACTION,
    (True, True): State.TRACTION,
}

# frame-level unknown reasons, highest priority first (author's instruction: threshold_z_not_set first)
UNKNOWN_REASON_PRIORITY = (
    "threshold_z_not_set",
    "excluded",
    "first_frame",
    "pelvis_stats_unusable",
    "pelvis_no_velocity",
    "limbs_undetermined",
)

# per-point unusable reasons, used to pick one reason when several apply (e.g. two hips)
_POINT_REASON_PRIORITY = ("excluded", "tier1_legacy", "tier3", "unavailable")

STATS_OK = "ok"
STATS_TOO_FEW = "too_few_observed_steps"
STATS_ZERO_VARIANCE = "zero_variance"


@dataclass
class SignalZ:
    """One signal's per-frame velocity, z-score and moving flag, and its within-clip statistics."""
    name: str
    velocity: list[float | None]
    step_provenance: list[str | None]       # "observed", "filled" or None (no velocity)
    no_velocity_reason: list[str | None]    # why there is no velocity (None where there is one)
    z: list[float | None]
    moving: list[bool | None]
    reason: list[str | None]                # why moving is None (None where moving is known)
    mean: float | None
    std: float | None
    n_stats: int                            # observed steps used for mean and std
    n_filled_steps: int                     # steps with a velocity resting on a tier2 frame (z computed, not in stats)
    status: str                             # STATS_OK, STATS_TOO_FEW or STATS_ZERO_VARIANCE


@dataclass
class ClassificationResult:
    timestamps: list[float]
    signals: dict[str, SignalZ]
    limb_any: list[bool | None]
    states_raw: list[State]
    states: list[State]
    unknown_reason: list[str | None]
    frame_provenance: list[str | None]      # "observed", "filled" (any signal with a z rests on a filled step), None
    smoothing_changed: list[bool]
    n_short_runs_unmerged: int
    params: dict = field(default_factory=dict)

    def runs(self, smoothed: bool = True) -> list[tuple[State, int, int]]:
        """(state, first, last) runs of the state sequence (for a later tIoU, D-014)."""
        return state_runs(self.states if smoothed else self.states_raw)

    def summary(self) -> dict:
        n = len(self.states)
        counts = {s.value: sum(1 for x in self.states if x == s) for s in State}
        known = n - counts[State.UNKNOWN.value]
        reasons = {r: sum(1 for x in self.unknown_reason if x == r) for r in UNKNOWN_REASON_PRIORITY}
        filled = {s.value: sum(1 for x, p in zip(self.states, self.frame_provenance) if x == s and p == "filled")
                  for s in KNOWN_STATES}
        return {
            "n_frames": n,
            "n_known": known,
            "n_unknown": counts[State.UNKNOWN.value],
            "unknown_by_reason": reasons,
            "counts": counts,
            "fraction_of_known": {s.value: (counts[s.value] / known if known else None) for s in KNOWN_STATES},
            "fraction_of_all": {s.value: (counts[s.value] / n if n else None) for s in State},
            "known_frames_on_filled_data": filled,
            "n_frames_changed_by_smoothing": sum(self.smoothing_changed),
            "n_short_runs_unmerged": self.n_short_runs_unmerged,
            "signals": {k: {"status": v.status, "n_stats": v.n_stats, "n_filled_steps": v.n_filled_steps,
                            "mean": v.mean, "std": v.std} for k, v in self.signals.items()},
            "params": dict(self.params),
        }


# --- per-point usability ------------------------------------------------------------------------------

def _point_status(f: FilledJoint, t: int) -> str:
    """'observed', 'tier2', or the reason the frame has no usable position."""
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


def _worst(statuses) -> str:
    """Combine point statuses of several joints (the pelvis): any unusable -> its reason by priority; else tier2 if
    any is tier2; else observed."""
    bad = [s for s in statuses if s not in ("observed", "tier2")]
    if bad:
        return next(r for r in _POINT_REASON_PRIORITY if r in bad)
    return "tier2" if "tier2" in statuses else "observed"


def _usable_series(f: FilledJoint) -> JointSeries:
    """Positions on observed and tier2 frames only; None elsewhere (tier1 included, author's instruction)."""
    pos = [p if fl in (Flag.OBSERVED, Flag.TIER2) else None for p, fl in zip(f.positions, f.flags)]
    return JointSeries(f.name, pos, list(f.raw.timestamps))


# --- one signal -----------------------------------------------------------------------------------------

def _signal(name: str, series: JointSeries, point: list[str], threshold_z: float | None) -> SignalZ:
    n = len(point)
    vel = compute_velocity(series)
    prov: list[str | None] = [None] * n
    nvr: list[str | None] = [None] * n
    for t in range(n):
        if t == 0:
            nvr[t], vel[t] = "first_frame", None
            continue
        a, b = point[t - 1], point[t]
        if b not in ("observed", "tier2"):
            nvr[t], vel[t] = b, None
        elif a not in ("observed", "tier2"):
            nvr[t], vel[t] = a, None
        elif vel[t] is None:
            nvr[t] = "nonpositive_dt"
        else:
            prov[t] = "observed" if (a == "observed" and b == "observed") else "filled"

    sample = [v for v, p in zip(vel, prov) if p == "observed"]
    mean = std = None
    if len(sample) < 2:
        status = STATS_TOO_FEW
    else:
        arr = np.asarray(sample, dtype=float)
        mean, std = float(arr.mean()), float(arr.std(ddof=Z_DDOF))
        status = STATS_OK if std > 0 else STATS_ZERO_VARIANCE

    z: list[float | None] = [None] * n
    moving: list[bool | None] = [None] * n
    reason: list[str | None] = [None] * n
    for t in range(n):
        if vel[t] is None:
            reason[t] = nvr[t]
        elif status != STATS_OK:
            reason[t] = status
        else:
            z[t] = (vel[t] - mean) / std
            if threshold_z is None:
                reason[t] = "threshold_z_not_set"
            else:
                moving[t] = z[t] > threshold_z
    return SignalZ(name, vel, prov, nvr, z, moving, reason, mean, std, len(sample),
                   sum(1 for p in prov if p == "filled"), status)


# --- smoothing ------------------------------------------------------------------------------------------

def state_runs(states: list[State]) -> list[tuple[State, int, int]]:
    out, start = [], 0
    for t in range(1, len(states) + 1):
        if t == len(states) or states[t] != states[start]:
            out.append((states[start], start, t - 1))
            start = t
    return out


def run_duration(timestamps: list[float], first: int, last: int) -> float:
    """A run of N frames lasts N frame intervals: t[last+1] - t[first]; at the clip end
    t[last] - t[first] + the clip's median frame interval (author's definition, D-035)."""
    if last + 1 < len(timestamps):
        return timestamps[last + 1] - timestamps[first]
    diffs = [b - a for a, b in zip(timestamps, timestamps[1:]) if b - a > 0]
    if not diffs:
        raise ValueError("cannot measure a run at the clip end: no positive frame interval")
    return timestamps[last] - timestamps[first] + statistics.median(diffs)


def smooth_states(states: list[State], timestamps: list[float], min_duration_s: float | None):
    """Minimum-duration smoothing on the final states (author's decision; the "preceding run" rule is a PLACEHOLDER,
    D-035). Returns (smoothed states, changed flags, number of short runs left unmerged).

    A known run is short if its duration (run_duration) is below min_duration_s by more than DURATION_TOLERANCE_S;
    a run exactly equal to the minimum is kept. One left-to-right pass: a short run takes the (already smoothed)
    state of the preceding known run, so chained short runs all take that state. The first known run of a stretch
    (a stretch is bounded by unknown runs and the clip ends) has no preceding run and takes the state of the first
    non-short known run that follows it inside the stretch; if there is none it is left unchanged and counted.
    Unknown runs are never changed. min_duration_s None: no smoothing."""
    out = list(states)
    changed = [False] * len(states)
    if min_duration_s is None:
        return out, changed, 0
    runs = state_runs(states)
    short = [s != State.UNKNOWN and run_duration(timestamps, a, b) < min_duration_s - DURATION_TOLERANCE_S
             for s, a, b in runs]
    unmerged = 0
    prev: State | None = None
    for i, (s, a, b) in enumerate(runs):
        if s == State.UNKNOWN:
            prev = None
            continue
        new = s
        if short[i]:
            if prev is not None:
                new = prev
            else:
                nxt = None
                for j in range(i + 1, len(runs)):
                    if runs[j][0] == State.UNKNOWN:
                        break
                    if not short[j]:
                        nxt = runs[j][0]
                        break
                if nxt is None:
                    unmerged += 1
                else:
                    new = nxt
        prev = new
        if new != s:
            for t in range(a, b + 1):
                out[t], changed[t] = new, True
    return out, changed, unmerged


# --- driver ---------------------------------------------------------------------------------------------

def classify_clip(filled: dict[str, FilledJoint], threshold_z: float | None = THRESHOLD_Z,
                  min_state_duration_s: float | None = MIN_STATE_DURATION_S) -> ClassificationResult:
    """Classify every frame of one clip (see the module docstring). The input is not modified."""
    missing = [j for j in REQUIRED_JOINTS if j not in filled]
    if missing:
        raise KeyError(f"joints not in input: {missing}")
    lengths = {len(filled[j].positions) for j in REQUIRED_JOINTS}
    if len(lengths) != 1:
        raise ValueError("all joints must have the same length")
    n = lengths.pop()
    timestamps = list(filled[HIPS[0]].raw.timestamps)

    hips = {h: _usable_series(filled[h]) for h in HIPS}
    pelvis_series = compute_com(hips, weights={h: 1.0 for h in HIPS})   # hip midpoint; None where either hip is
    pelvis_point = [_worst([_point_status(filled[h], t) for h in HIPS]) for t in range(n)]
    signals = {PELVIS: _signal(PELVIS, pelvis_series, pelvis_point, threshold_z)}
    for limb in LIMBS:
        f = filled[limb]
        signals[limb] = _signal(limb, _usable_series(f), [_point_status(f, t) for t in range(n)], threshold_z)

    limb_any: list[bool | None] = []
    states_raw: list[State] = []
    unknown_reason: list[str | None] = []
    frame_prov: list[str | None] = []
    for t in range(n):
        vals = [signals[l].moving[t] for l in LIMBS]
        la = True if any(v is True for v in vals) else (False if all(v is False for v in vals) else None)
        limb_any.append(la)
        pel = signals[PELVIS].moving[t]
        if threshold_z is not None and pel is not None and la is not None:
            states_raw.append(STATE_TABLE[(pel, la)])
            unknown_reason.append(None)
        else:
            states_raw.append(State.UNKNOWN)
            applicable = set()
            if threshold_z is None:
                applicable.add("threshold_z_not_set")
            if any(signals[s].no_velocity_reason[t] == "excluded" for s in SIGNALS):
                applicable.add("excluded")
            if t == 0:
                applicable.add("first_frame")
            if signals[PELVIS].status != STATS_OK:
                applicable.add("pelvis_stats_unusable")
            if signals[PELVIS].velocity[t] is None:
                applicable.add("pelvis_no_velocity")
            if threshold_z is not None and la is None:
                applicable.add("limbs_undetermined")
            unknown_reason.append(next(r for r in UNKNOWN_REASON_PRIORITY if r in applicable))
        provs = [signals[s].step_provenance[t] for s in SIGNALS if signals[s].z[t] is not None]
        frame_prov.append(None if not provs else ("filled" if "filled" in provs else "observed"))

    states, changed, unmerged = smooth_states(states_raw, timestamps, min_state_duration_s)
    params = {"threshold_z": threshold_z, "min_state_duration_s": min_state_duration_s, "z_ddof": Z_DDOF,
              "duration_tolerance_s": DURATION_TOLERANCE_S, "z_stats_from": "observed steps only",
              "limb_logic": "three-valued"}
    return ClassificationResult(timestamps, signals, limb_any, states_raw, states, unknown_reason, frame_prov,
                                changed, unmerged, params)
