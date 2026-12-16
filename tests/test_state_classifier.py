"""Tests for state_classifier.py (step 4.1, DECISIONS.md D-003, D-004, D-035).

Synthetic, deterministic. TEST_THRESHOLD_Z and the durations below are TEST-ONLY values chosen to make the synthetic
signals separable; they are NOT project values (THRESHOLD_Z and MIN_STATE_DURATION_S stay None, CLAUDE.md rule 9).
"""

from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import pytest

import state_classifier as sc
from metrics import GAP_EXCLUDED, GAP_LOW_CONFIDENCE, JointSeries, load_keypoints_csv
from occlusion_handling import FilledJoint, Flag, fill_gaps
from state_classifier import State

TEST_THRESHOLD_Z = 0.0  # TEST-ONLY: the synthetic signals are 50/50 bimodal, so moving frames have z near +1
FPS = 30.0
BLOCK = 60
FIXTURE = Path(__file__).parent / "fixtures" / "IMG_2412_first100_keypoints.csv"


def jitter(t: int, k: float) -> float:
    return 0.01 * math.sin(1.7 * t + k)


def track(n: int, moving_blocks: set[int], base: tuple[float, float], k: float, step: float = 5.0):
    """Position track: moves `step` px per frame in x during the listed 60-frame blocks, tiny jitter elsewhere."""
    out, x = [], base[0]
    for t in range(n):
        if t > 0 and (t // BLOCK) in moving_blocks:
            x += step
        out.append((x + jitter(t, k), base[1] + jitter(t, k + 0.5)))
    return out


def four_block_tracks(n: int = 4 * BLOCK):
    """Block 0 all static; block 1 pelvis moves; block 2 limbs move; block 3 both move."""
    pel, lim = {1, 3}, {2, 3}
    return {
        "left_hip": track(n, pel, (100, 300), 0.1), "right_hip": track(n, pel, (140, 300), 0.2),
        "left_wrist": track(n, lim, (80, 100), 0.3), "right_wrist": track(n, lim, (160, 100), 0.4),
        "left_ankle": track(n, lim, (90, 450), 0.5), "right_ankle": track(n, lim, (150, 450), 0.6),
    }


def filled_joint(name, positions, flags=None, reasons=None):
    n = len(positions)
    ts = [t / FPS for t in range(n)]
    if flags is None:
        flags = [Flag.OBSERVED if p is not None else Flag.UNAVAILABLE for p in positions]
    raw_pos = [p if fl == Flag.OBSERVED else None for p, fl in zip(positions, flags)]
    if reasons is None:
        reasons = [None if p is not None else GAP_LOW_CONFIDENCE for p in raw_pos]
    raw = JointSeries(name, raw_pos, ts, reasons, [0.9 if p is not None else 0.1 for p in raw_pos])
    return FilledJoint(name, raw, list(positions), list(flags), [None] * n, [None] * n)


def filled_from_tracks(tracks):
    return {k: filled_joint(k, v) for k, v in tracks.items()}


def interior(block: int, margin: int = 2):
    return range(block * BLOCK + margin, (block + 1) * BLOCK - margin)


# --- 1. the four states -------------------------------------------------------------------------------

def test_each_of_the_four_states():
    r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z)
    expected = [State.IMMOBILITY, State.POSTURAL_REGULATION, State.HOLD_INTERACTION, State.TRACTION]
    for b, s in enumerate(expected):
        assert all(r.states[t] == s for t in interior(b)), (b, s)
    assert r.states[0] == State.UNKNOWN and r.unknown_reason[0] == "first_frame"
    assert all(sig.status == sc.STATS_OK for sig in r.signals.values())


def test_state_table_matches_architecture():
    assert sc.STATE_TABLE == {(False, False): State.IMMOBILITY, (True, False): State.POSTURAL_REGULATION,
                              (False, True): State.HOLD_INTERACTION, (True, True): State.TRACTION}


# --- 2. z correctness and invariance -------------------------------------------------------------------

def test_z_matches_hand_computation_population_std():
    tr = four_block_tracks()
    r = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
    p = tr["left_wrist"]
    v = [math.hypot(p[t][0] - p[t - 1][0], p[t][1] - p[t - 1][1]) * FPS for t in range(1, len(p))]
    mean, std = np.mean(v), np.std(v, ddof=0)
    sig = r.signals["left_wrist"]
    assert sig.n_stats == len(v)
    assert sig.mean == pytest.approx(mean) and sig.std == pytest.approx(std)
    for t in range(1, len(p)):
        assert sig.z[t] == pytest.approx((v[t - 1] - mean) / std)
    # pelvis is the hip midpoint
    hm = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(tr["left_hip"], tr["right_hip"])]
    vp = [math.hypot(hm[t][0] - hm[t - 1][0], hm[t][1] - hm[t - 1][1]) * FPS for t in range(1, len(hm))]
    assert r.signals["pelvis"].mean == pytest.approx(np.mean(vp))


def test_z_invariant_to_pixel_scale_and_translation():
    tr = four_block_tracks()
    moved = {k: [(3.0 * x + 50, 3.0 * y - 20) for x, y in v] for k, v in tr.items()}
    a = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
    b = sc.classify_clip(filled_from_tracks(moved), threshold_z=TEST_THRESHOLD_Z)
    for s in sc.SIGNALS:
        for za, zb in zip(a.signals[s].z, b.signals[s].z):
            assert (za is None) == (zb is None)
            if za is not None:
                assert za == pytest.approx(zb, abs=1e-9)
    assert a.states == b.states


# --- 3. gaps --------------------------------------------------------------------------------------------

def _with_gap(tracks, joint, first, last):
    series = {}
    for k, v in tracks.items():
        pos = [None if (k == joint and first <= t <= last) else p for t, p in enumerate(v)]
        rs = [GAP_LOW_CONFIDENCE if p is None else None for p in pos]
        series[k] = JointSeries(k, pos, [t / FPS for t in range(len(v))], rs, [0.9] * len(v))
    return fill_gaps(series)


def test_limb_tier3_gap_three_valued():
    tr = four_block_tracks()
    # 25-frame gap (tier3, no position, D-030) in left_ankle: inside block 0 (other limbs static) and block 2 (others move)
    f0 = _with_gap(tr, "left_ankle", 20, 44)
    assert f0["left_ankle"].flags[30] == Flag.TIER3 and f0["left_ankle"].positions[30] is None
    r0 = sc.classify_clip(f0, threshold_z=TEST_THRESHOLD_Z)
    for t in range(21, 45):
        assert r0.states[t] == State.UNKNOWN and r0.unknown_reason[t] == "limbs_undetermined"
        assert r0.signals["left_ankle"].reason[t] == "tier3"
    assert r0.states[46] == State.UNKNOWN or r0.states[46] == State.IMMOBILITY
    assert all(r0.states[t] == State.IMMOBILITY for t in range(5, 19))

    f2 = _with_gap(tr, "left_ankle", 2 * BLOCK + 10, 2 * BLOCK + 34)
    r2 = sc.classify_clip(f2, threshold_z=TEST_THRESHOLD_Z)
    for t in range(2 * BLOCK + 11, 2 * BLOCK + 35):
        assert r2.signals["left_ankle"].moving[t] is None
        assert r2.states[t] == State.HOLD_INTERACTION   # another limb moving decides it


def test_hip_gap_over_20_makes_pelvis_unknown():
    tr = four_block_tracks()
    f = _with_gap(tr, "left_hip", 70, 95)
    assert f["left_hip"].flags[80] == Flag.UNAVAILABLE    # trunk joints are never tier3 (D-028 item 9)
    r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    for t in range(70, 97):
        assert r.states[t] == State.UNKNOWN and r.unknown_reason[t] == "pelvis_no_velocity"
    assert r.signals["pelvis"].reason[80] == "unavailable"
    assert r.states[96] == State.UNKNOWN          # the frame after a gap has no velocity
    assert r.states[98] == State.POSTURAL_REGULATION


def test_tier2_gap_is_known_filled_and_not_in_stats():
    tr = four_block_tracks()
    f = _with_gap(tr, "right_wrist", 2 * BLOCK + 20, 2 * BLOCK + 25)   # 6 frames, Kalman
    assert all(fl == Flag.TIER2 for fl in f["right_wrist"].flags[2 * BLOCK + 20: 2 * BLOCK + 26])
    r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    for t in range(2 * BLOCK + 20, 2 * BLOCK + 27):
        assert r.states[t] == State.HOLD_INTERACTION
        assert r.frame_provenance[t] == "filled"
        assert r.signals["right_wrist"].step_provenance[t] == "filled"
    assert r.frame_provenance[2 * BLOCK + 40] == "observed"
    assert r.signals["right_wrist"].n_filled_steps == 7
    assert r.summary()["known_frames_on_filled_data"]["hold_interaction"] == 7


def test_filled_positions_do_not_change_stats():
    tr = four_block_tracks()
    pos = list(tr["right_wrist"])
    flags = [Flag.TIER2 if 100 <= t <= 105 else Flag.OBSERVED for t in range(len(pos))]
    a = filled_from_tracks(tr)
    a["right_wrist"] = filled_joint("right_wrist", pos, flags)
    pos_b = [(x + 40.0, y - 30.0) if 100 <= t <= 105 else (x, y) for t, (x, y) in enumerate(pos)]
    b = dict(a)
    b["right_wrist"] = filled_joint("right_wrist", pos_b, flags)
    ra = sc.classify_clip(a, threshold_z=TEST_THRESHOLD_Z).signals["right_wrist"]
    rb = sc.classify_clip(b, threshold_z=TEST_THRESHOLD_Z).signals["right_wrist"]
    assert ra.mean == rb.mean and ra.std == rb.std and ra.n_stats == rb.n_stats == len(pos) - 1 - 7
    assert ra.z[100] != rb.z[100] and ra.z[106] != rb.z[106]   # z still computed on filled steps (entry, exit)


def test_tier1_legacy_frame_gives_no_velocity():
    tr = four_block_tracks()
    f = filled_from_tracks(tr)
    flags = [Flag.TIER1 if t == 50 else Flag.OBSERVED for t in range(len(tr["left_wrist"]))]
    f["left_wrist"] = filled_joint("left_wrist", tr["left_wrist"], flags)
    r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    sig = r.signals["left_wrist"]
    assert sig.velocity[50] is None and sig.velocity[51] is None
    assert sig.no_velocity_reason[50] == "tier1_legacy" and sig.reason[51] == "tier1_legacy"


def test_excluded_frame_and_reason_priority():
    tr = four_block_tracks()
    f = {}
    for k, v in tr.items():
        pos = [None if t == 30 else p for t, p in enumerate(v)]
        rs = [GAP_EXCLUDED if t == 30 else None for t in range(len(v))]
        fl = [Flag.UNAVAILABLE if t == 30 else Flag.OBSERVED for t in range(len(v))]
        f[k] = filled_joint(k, pos, fl, rs)
    r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    assert r.unknown_reason[30] == "excluded" and r.signals["pelvis"].reason[30] == "excluded"
    assert r.unknown_reason[31] == "excluded"   # step 30 -> 31 touches the excluded frame
    rn = sc.classify_clip(f)                    # threshold None outranks every other reason
    assert rn.unknown_reason[30] == "threshold_z_not_set" and rn.unknown_reason[0] == "threshold_z_not_set"
    assert rn.signals["pelvis"].reason[30] == "excluded"      # per-signal reason kept
    assert sc.UNKNOWN_REASON_PRIORITY[0] == "threshold_z_not_set"


# --- 4. placeholders None -------------------------------------------------------------------------------

def test_placeholders_are_none():
    assert sc.THRESHOLD_Z is None
    assert sc.MIN_STATE_DURATION_S is None


def test_default_call_returns_z_and_no_states():
    r = sc.classify_clip(filled_from_tracks(four_block_tracks()))
    assert all(s == State.UNKNOWN for s in r.states)
    assert all(x == "threshold_z_not_set" for x in r.unknown_reason)
    for s in sc.SIGNALS:
        zs = [z for z in r.signals[s].z if z is not None]
        assert len(zs) == len(r.states) - 1 and all(math.isfinite(z) for z in zs)
        assert all(m is None for m in r.signals[s].moving)
    assert r.params["threshold_z"] is None and r.params["min_state_duration_s"] is None
    assert r.summary()["fraction_of_known"]["immobility"] is None


def test_no_duration_means_no_smoothing():
    r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z)
    assert r.states == r.states_raw and not any(r.smoothing_changed)


# --- 5. few frames --------------------------------------------------------------------------------------

def test_too_few_observed_steps():
    tr = four_block_tracks(n=40)
    f = filled_from_tracks(tr)
    pos = [p if t in (10, 11) else None for t, p in enumerate(tr["right_ankle"])]
    f["right_ankle"] = filled_joint("right_ankle", pos)          # one observed step only
    r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    sig = r.signals["right_ankle"]
    assert sig.status == sc.STATS_TOO_FEW and sig.n_stats == 1 and sig.mean is None
    assert sig.reason[11] == sc.STATS_TOO_FEW and sig.moving[11] is None


def test_zero_variance_pelvis_makes_every_frame_unknown():
    tr = four_block_tracks()
    tr["left_hip"] = [(100.0, 300.0)] * len(tr["left_hip"])
    tr["right_hip"] = [(140.0, 300.0)] * len(tr["right_hip"])
    r = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
    assert r.signals["pelvis"].status == sc.STATS_ZERO_VARIANCE
    assert all(s == State.UNKNOWN for s in r.states)
    assert all(x in ("first_frame", "pelvis_stats_unusable") for x in r.unknown_reason)
    assert r.unknown_reason[5] == "pelvis_stats_unusable"


# --- 6. smoothing ---------------------------------------------------------------------------------------

I, P, H, T, U = State.IMMOBILITY, State.POSTURAL_REGULATION, State.HOLD_INTERACTION, State.TRACTION, State.UNKNOWN
TS = [t / FPS for t in range(200)]
TEST_MIN_3 = 3 / FPS   # TEST-ONLY: three frame intervals


def seq(*parts):
    out = []
    for s, k in parts:
        out += [s] * k
    return out


def test_run_equal_to_minimum_is_kept_and_shorter_is_merged():
    kept, ch, un = sc.smooth_states(seq((I, 10), (P, 3), (I, 10)), TS[:23], TEST_MIN_3)
    assert kept == seq((I, 10), (P, 3), (I, 10)) and not any(ch) and un == 0
    merged, ch, _ = sc.smooth_states(seq((I, 10), (P, 2), (I, 10)), TS[:22], TEST_MIN_3)
    assert merged == [I] * 22 and sum(ch) == 2


def test_run_duration_is_n_intervals_including_clip_end():
    assert sc.run_duration(TS[:10], 2, 4) == pytest.approx(3 / FPS)
    assert sc.run_duration(TS[:10], 7, 9) == pytest.approx(3 / FPS)   # last run: median interval added
    states = seq((I, 10), (P, 3))                                      # last run of 3 frames is kept
    assert sc.smooth_states(states, TS[:13], TEST_MIN_3)[0] == states


def test_chained_short_runs_take_preceding_state():
    out, ch, un = sc.smooth_states(seq((I, 10), (P, 2), (H, 2), (T, 10)), TS[:24], TEST_MIN_3)
    assert out == seq((I, 14), (T, 10)) and sum(ch) == 4 and un == 0


def test_first_short_run_takes_following_and_unknown_is_a_wall():
    out, _, _ = sc.smooth_states(seq((P, 2), (T, 10)), TS[:12], TEST_MIN_3)
    assert out == [T] * 12
    out, ch, _ = sc.smooth_states(seq((I, 10), (U, 2), (P, 2), (T, 10)), TS[:24], TEST_MIN_3)
    assert out == seq((I, 10), (U, 2), (T, 12))
    assert not any(ch[10:12])


def test_isolated_short_run_is_kept_and_counted():
    out, ch, un = sc.smooth_states(seq((U, 5), (P, 2), (U, 5)), TS[:12], TEST_MIN_3)
    assert out == seq((U, 5), (P, 2), (U, 5)) and not any(ch) and un == 1


def test_smoothing_through_classify_clip():
    r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z,
                         min_state_duration_s=TEST_MIN_3)
    assert r.params["min_state_duration_s"] == TEST_MIN_3
    assert r.summary()["n_frames_changed_by_smoothing"] == sum(r.smoothing_changed)
    assert [s for s, _, _ in r.runs()].count(U) == 1     # only frame 0


# --- 7. integrity ---------------------------------------------------------------------------------------

def test_input_not_modified_and_deterministic():
    f = filled_from_tracks(four_block_tracks())
    before = copy.deepcopy({k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()})
    a = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    b = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
    assert {k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()} == before
    assert a.states == b.states and a.unknown_reason == b.unknown_reason


def test_summary_counts_add_up():
    f = _with_gap(four_block_tracks(), "left_ankle", 20, 44)
    s = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z).summary()
    assert sum(s["counts"].values()) == s["n_frames"]
    assert sum(s["unknown_by_reason"].values()) == s["n_unknown"]
    assert sum(s["fraction_of_known"].values()) == pytest.approx(1.0)
    assert sum(s["fraction_of_all"].values()) == pytest.approx(1.0)


def test_missing_joint_raises():
    f = filled_from_tracks(four_block_tracks())
    del f["right_ankle"]
    with pytest.raises(KeyError):
        sc.classify_clip(f)


# --- 8. smoke test on the committed real fixture (no number is a result) ---------------------------------

def test_smoke_real_fixture_defaults():
    filled = fill_gaps(load_keypoints_csv(FIXTURE))
    r = sc.classify_clip(filled)
    assert all(s == State.UNKNOWN for s in r.states)
    assert set(r.unknown_reason) == {"threshold_z_not_set"}
    assert r.signals["pelvis"].status == sc.STATS_OK
    assert any(z is not None for z in r.signals["pelvis"].z)
