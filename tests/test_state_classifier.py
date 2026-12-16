"""Tests for state_classifier.py (step 4.1, DECISIONS.md D-003, D-004, D-035). unittest style.

Synthetic, deterministic. TEST_THRESHOLD_Z and the durations below are TEST-ONLY values chosen to make the synthetic
signals separable; they are NOT project values (THRESHOLD_Z and MIN_STATE_DURATION_S stay None, CLAUDE.md rule 9).
"""

from __future__ import annotations

import copy
import math
import unittest
from pathlib import Path

import numpy as np

import state_classifier as sc
from metrics import GAP_EXCLUDED, GAP_LOW_CONFIDENCE, JointSeries, load_keypoints_csv
from occlusion_handling import FilledJoint, Flag, fill_gaps
from state_classifier import State

TEST_THRESHOLD_Z = 0.0  # TEST-ONLY: the synthetic signals are 50/50 bimodal, so moving frames have z near +1
FPS = 30.0
BLOCK = 60
FIXTURE = Path(__file__).parent / "fixtures" / "IMG_2412_first100_keypoints.csv"

I, P, H, T, U = State.IMMOBILITY, State.POSTURAL_REGULATION, State.HOLD_INTERACTION, State.TRACTION, State.UNKNOWN
TS = [t / FPS for t in range(200)]
TEST_MIN_3 = 3 / FPS   # TEST-ONLY: three frame intervals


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


def _with_gap(tracks, joint, first, last):
    series = {}
    for k, v in tracks.items():
        pos = [None if (k == joint and first <= t <= last) else p for t, p in enumerate(v)]
        rs = [GAP_LOW_CONFIDENCE if p is None else None for p in pos]
        series[k] = JointSeries(k, pos, [t / FPS for t in range(len(v))], rs, [0.9] * len(v))
    return fill_gaps(series)


def seq(*parts):
    out = []
    for s, k in parts:
        out += [s] * k
    return out


class ClassifierTestCase(unittest.TestCase):
    def assertClose(self, a, b, rel=1e-6, abs_tol=1e-12, msg=None):
        """Same tolerance as pytest.approx's default (rel 1e-6, abs 1e-12), which these tests used before."""
        self.assertTrue(math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol), msg or f"{a!r} != {b!r} (approx)")


# --- 1. the four states -------------------------------------------------------------------------------

class TestFourStates(ClassifierTestCase):
    def test_each_of_the_four_states(self):
        r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z)
        expected = [State.IMMOBILITY, State.POSTURAL_REGULATION, State.HOLD_INTERACTION, State.TRACTION]
        for b, s in enumerate(expected):
            self.assertTrue(all(r.states[t] == s for t in interior(b)), (b, s))
        self.assertEqual(r.states[0], State.UNKNOWN)
        self.assertEqual(r.unknown_reason[0], "first_frame")
        self.assertTrue(all(sig.status == sc.STATS_OK for sig in r.signals.values()))

    def test_state_table_matches_architecture(self):
        self.assertEqual(sc.STATE_TABLE, {(False, False): State.IMMOBILITY, (True, False): State.POSTURAL_REGULATION,
                                          (False, True): State.HOLD_INTERACTION, (True, True): State.TRACTION})


# --- 2. z correctness and invariance -------------------------------------------------------------------

class TestZScore(ClassifierTestCase):
    def test_z_matches_hand_computation_population_std(self):
        tr = four_block_tracks()
        r = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
        p = tr["left_wrist"]
        v = [math.hypot(p[t][0] - p[t - 1][0], p[t][1] - p[t - 1][1]) * FPS for t in range(1, len(p))]
        mean, std = np.mean(v), np.std(v, ddof=0)
        sig = r.signals["left_wrist"]
        self.assertEqual(sig.n_stats, len(v))
        self.assertClose(sig.mean, mean)
        self.assertClose(sig.std, std)
        for t in range(1, len(p)):
            self.assertClose(sig.z[t], (v[t - 1] - mean) / std)
        # pelvis is the hip midpoint
        hm = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(tr["left_hip"], tr["right_hip"])]
        vp = [math.hypot(hm[t][0] - hm[t - 1][0], hm[t][1] - hm[t - 1][1]) * FPS for t in range(1, len(hm))]
        self.assertClose(r.signals["pelvis"].mean, np.mean(vp))

    def test_z_invariant_to_pixel_scale_and_translation(self):
        tr = four_block_tracks()
        moved = {k: [(3.0 * x + 50, 3.0 * y - 20) for x, y in v] for k, v in tr.items()}
        a = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
        b = sc.classify_clip(filled_from_tracks(moved), threshold_z=TEST_THRESHOLD_Z)
        for s in sc.SIGNALS:
            for za, zb in zip(a.signals[s].z, b.signals[s].z):
                self.assertEqual(za is None, zb is None)
                if za is not None:
                    self.assertClose(za, zb, abs_tol=1e-9)
        self.assertEqual(a.states, b.states)


# --- 3. gaps --------------------------------------------------------------------------------------------

class TestGaps(ClassifierTestCase):
    def test_limb_tier3_gap_three_valued(self):
        tr = four_block_tracks()
        # 25-frame gap (tier3, no position, D-030) in left_ankle: in block 0 (other limbs static) and block 2 (they move)
        f0 = _with_gap(tr, "left_ankle", 20, 44)
        self.assertEqual(f0["left_ankle"].flags[30], Flag.TIER3)
        self.assertIsNone(f0["left_ankle"].positions[30])
        r0 = sc.classify_clip(f0, threshold_z=TEST_THRESHOLD_Z)
        for t in range(21, 45):
            self.assertEqual(r0.states[t], State.UNKNOWN)
            self.assertEqual(r0.unknown_reason[t], "limbs_undetermined")
            self.assertEqual(r0.signals["left_ankle"].reason[t], "tier3")
        self.assertIn(r0.states[46], (State.UNKNOWN, State.IMMOBILITY))
        self.assertTrue(all(r0.states[t] == State.IMMOBILITY for t in range(5, 19)))

        f2 = _with_gap(tr, "left_ankle", 2 * BLOCK + 10, 2 * BLOCK + 34)
        r2 = sc.classify_clip(f2, threshold_z=TEST_THRESHOLD_Z)
        for t in range(2 * BLOCK + 11, 2 * BLOCK + 35):
            self.assertIsNone(r2.signals["left_ankle"].moving[t])
            self.assertEqual(r2.states[t], State.HOLD_INTERACTION)   # another limb moving decides it

    def test_hip_gap_over_20_makes_pelvis_unknown(self):
        tr = four_block_tracks()
        f = _with_gap(tr, "left_hip", 70, 95)
        self.assertEqual(f["left_hip"].flags[80], Flag.UNAVAILABLE)    # trunk joints are never tier3 (D-028 item 9)
        r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        for t in range(70, 97):
            self.assertEqual(r.states[t], State.UNKNOWN)
            self.assertEqual(r.unknown_reason[t], "pelvis_no_velocity")
        self.assertEqual(r.signals["pelvis"].reason[80], "unavailable")
        self.assertEqual(r.states[96], State.UNKNOWN)          # the frame after a gap has no velocity
        self.assertEqual(r.states[98], State.POSTURAL_REGULATION)

    def test_tier2_gap_is_known_filled_and_not_in_stats(self):
        tr = four_block_tracks()
        f = _with_gap(tr, "right_wrist", 2 * BLOCK + 20, 2 * BLOCK + 25)   # 6 frames, Kalman
        self.assertTrue(all(fl == Flag.TIER2 for fl in f["right_wrist"].flags[2 * BLOCK + 20: 2 * BLOCK + 26]))
        r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        for t in range(2 * BLOCK + 20, 2 * BLOCK + 27):
            self.assertEqual(r.states[t], State.HOLD_INTERACTION)
            self.assertEqual(r.frame_provenance[t], "filled")
            self.assertEqual(r.signals["right_wrist"].step_provenance[t], "filled")
        self.assertEqual(r.frame_provenance[2 * BLOCK + 40], "observed")
        self.assertEqual(r.signals["right_wrist"].n_filled_steps, 7)
        self.assertEqual(r.summary()["known_frames_on_filled_data"]["hold_interaction"], 7)

    def test_filled_positions_do_not_change_stats(self):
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
        self.assertEqual(ra.mean, rb.mean)
        self.assertEqual(ra.std, rb.std)
        self.assertEqual(ra.n_stats, rb.n_stats)
        self.assertEqual(ra.n_stats, len(pos) - 1 - 7)
        # z still computed on filled steps (entry, exit)
        self.assertNotEqual(ra.z[100], rb.z[100])
        self.assertNotEqual(ra.z[106], rb.z[106])

    def test_tier1_legacy_frame_gives_no_velocity(self):
        tr = four_block_tracks()
        f = filled_from_tracks(tr)
        flags = [Flag.TIER1 if t == 50 else Flag.OBSERVED for t in range(len(tr["left_wrist"]))]
        f["left_wrist"] = filled_joint("left_wrist", tr["left_wrist"], flags)
        r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        sig = r.signals["left_wrist"]
        self.assertIsNone(sig.velocity[50])
        self.assertIsNone(sig.velocity[51])
        self.assertEqual(sig.no_velocity_reason[50], "tier1_legacy")
        self.assertEqual(sig.reason[51], "tier1_legacy")

    def test_excluded_frame_and_reason_priority(self):
        tr = four_block_tracks()
        f = {}
        for k, v in tr.items():
            pos = [None if t == 30 else p for t, p in enumerate(v)]
            rs = [GAP_EXCLUDED if t == 30 else None for t in range(len(v))]
            fl = [Flag.UNAVAILABLE if t == 30 else Flag.OBSERVED for t in range(len(v))]
            f[k] = filled_joint(k, pos, fl, rs)
        r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        self.assertEqual(r.unknown_reason[30], "excluded")
        self.assertEqual(r.signals["pelvis"].reason[30], "excluded")
        self.assertEqual(r.unknown_reason[31], "excluded")   # step 30 -> 31 touches the excluded frame
        rn = sc.classify_clip(f)                             # threshold None outranks every other reason
        self.assertEqual(rn.unknown_reason[30], "threshold_z_not_set")
        self.assertEqual(rn.unknown_reason[0], "threshold_z_not_set")
        self.assertEqual(rn.signals["pelvis"].reason[30], "excluded")      # per-signal reason kept
        self.assertEqual(sc.UNKNOWN_REASON_PRIORITY[0], "threshold_z_not_set")


# --- 4. placeholders None -------------------------------------------------------------------------------

class TestPlaceholders(ClassifierTestCase):
    def test_placeholders_are_none(self):
        self.assertIsNone(sc.THRESHOLD_Z)
        self.assertIsNone(sc.MIN_STATE_DURATION_S)

    def test_default_call_returns_z_and_no_states(self):
        r = sc.classify_clip(filled_from_tracks(four_block_tracks()))
        self.assertTrue(all(s == State.UNKNOWN for s in r.states))
        self.assertTrue(all(x == "threshold_z_not_set" for x in r.unknown_reason))
        for s in sc.SIGNALS:
            zs = [z for z in r.signals[s].z if z is not None]
            self.assertEqual(len(zs), len(r.states) - 1)
            self.assertTrue(all(math.isfinite(z) for z in zs))
            self.assertTrue(all(m is None for m in r.signals[s].moving))
        self.assertIsNone(r.params["threshold_z"])
        self.assertIsNone(r.params["min_state_duration_s"])
        self.assertIsNone(r.summary()["fraction_of_known"]["immobility"])

    def test_no_duration_means_no_smoothing(self):
        r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z)
        self.assertEqual(r.states, r.states_raw)
        self.assertFalse(any(r.smoothing_changed))


# --- 5. few frames --------------------------------------------------------------------------------------

class TestFewFrames(ClassifierTestCase):
    def test_too_few_observed_steps(self):
        tr = four_block_tracks(n=40)
        f = filled_from_tracks(tr)
        pos = [p if t in (10, 11) else None for t, p in enumerate(tr["right_ankle"])]
        f["right_ankle"] = filled_joint("right_ankle", pos)          # one observed step only
        r = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        sig = r.signals["right_ankle"]
        self.assertEqual(sig.status, sc.STATS_TOO_FEW)
        self.assertEqual(sig.n_stats, 1)
        self.assertIsNone(sig.mean)
        self.assertEqual(sig.reason[11], sc.STATS_TOO_FEW)
        self.assertIsNone(sig.moving[11])

    def test_zero_variance_pelvis_makes_every_frame_unknown(self):
        tr = four_block_tracks()
        tr["left_hip"] = [(100.0, 300.0)] * len(tr["left_hip"])
        tr["right_hip"] = [(140.0, 300.0)] * len(tr["right_hip"])
        r = sc.classify_clip(filled_from_tracks(tr), threshold_z=TEST_THRESHOLD_Z)
        self.assertEqual(r.signals["pelvis"].status, sc.STATS_ZERO_VARIANCE)
        self.assertTrue(all(s == State.UNKNOWN for s in r.states))
        self.assertTrue(all(x in ("first_frame", "pelvis_stats_unusable") for x in r.unknown_reason))
        self.assertEqual(r.unknown_reason[5], "pelvis_stats_unusable")


# --- 6. smoothing ---------------------------------------------------------------------------------------

class TestSmoothing(ClassifierTestCase):
    def test_run_equal_to_minimum_is_kept_and_shorter_is_merged(self):
        kept, ch, un = sc.smooth_states(seq((I, 10), (P, 3), (I, 10)), TS[:23], TEST_MIN_3)
        self.assertEqual(kept, seq((I, 10), (P, 3), (I, 10)))
        self.assertFalse(any(ch))
        self.assertEqual(un, 0)
        merged, ch, _ = sc.smooth_states(seq((I, 10), (P, 2), (I, 10)), TS[:22], TEST_MIN_3)
        self.assertEqual(merged, [I] * 22)
        self.assertEqual(sum(ch), 2)

    def test_run_duration_is_n_intervals_including_clip_end(self):
        self.assertClose(sc.run_duration(TS[:10], 2, 4), 3 / FPS)
        self.assertClose(sc.run_duration(TS[:10], 7, 9), 3 / FPS)   # last run: median interval added
        states = seq((I, 10), (P, 3))                                 # last run of 3 frames is kept
        self.assertEqual(sc.smooth_states(states, TS[:13], TEST_MIN_3)[0], states)

    def test_chained_short_runs_take_preceding_state(self):
        out, ch, un = sc.smooth_states(seq((I, 10), (P, 2), (H, 2), (T, 10)), TS[:24], TEST_MIN_3)
        self.assertEqual(out, seq((I, 14), (T, 10)))
        self.assertEqual(sum(ch), 4)
        self.assertEqual(un, 0)

    def test_first_short_run_takes_following_and_unknown_is_a_wall(self):
        out, _, _ = sc.smooth_states(seq((P, 2), (T, 10)), TS[:12], TEST_MIN_3)
        self.assertEqual(out, [T] * 12)
        out, ch, _ = sc.smooth_states(seq((I, 10), (U, 2), (P, 2), (T, 10)), TS[:24], TEST_MIN_3)
        self.assertEqual(out, seq((I, 10), (U, 2), (T, 12)))
        self.assertFalse(any(ch[10:12]))

    def test_isolated_short_run_is_kept_and_counted(self):
        out, ch, un = sc.smooth_states(seq((U, 5), (P, 2), (U, 5)), TS[:12], TEST_MIN_3)
        self.assertEqual(out, seq((U, 5), (P, 2), (U, 5)))
        self.assertFalse(any(ch))
        self.assertEqual(un, 1)

    def test_smoothing_through_classify_clip(self):
        r = sc.classify_clip(filled_from_tracks(four_block_tracks()), threshold_z=TEST_THRESHOLD_Z,
                             min_state_duration_s=TEST_MIN_3)
        self.assertEqual(r.params["min_state_duration_s"], TEST_MIN_3)
        self.assertEqual(r.summary()["n_frames_changed_by_smoothing"], sum(r.smoothing_changed))
        self.assertEqual([s for s, _, _ in r.runs()].count(U), 1)     # only frame 0


# --- 7. integrity ---------------------------------------------------------------------------------------

class TestIntegrity(ClassifierTestCase):
    def test_input_not_modified_and_deterministic(self):
        f = filled_from_tracks(four_block_tracks())
        before = copy.deepcopy({k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()})
        a = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        b = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z)
        self.assertEqual({k: (v.positions, v.flags, v.raw.positions) for k, v in f.items()}, before)
        self.assertEqual(a.states, b.states)
        self.assertEqual(a.unknown_reason, b.unknown_reason)

    def test_summary_counts_add_up(self):
        f = _with_gap(four_block_tracks(), "left_ankle", 20, 44)
        s = sc.classify_clip(f, threshold_z=TEST_THRESHOLD_Z).summary()
        self.assertEqual(sum(s["counts"].values()), s["n_frames"])
        self.assertEqual(sum(s["unknown_by_reason"].values()), s["n_unknown"])
        self.assertClose(sum(s["fraction_of_known"].values()), 1.0)
        self.assertClose(sum(s["fraction_of_all"].values()), 1.0)

    def test_missing_joint_raises(self):
        f = filled_from_tracks(four_block_tracks())
        del f["right_ankle"]
        with self.assertRaises(KeyError):
            sc.classify_clip(f)


# --- 8. smoke test on the committed real fixture (no number is a result) ---------------------------------

class TestSmoke(ClassifierTestCase):
    def test_smoke_real_fixture_defaults(self):
        filled = fill_gaps(load_keypoints_csv(FIXTURE))
        r = sc.classify_clip(filled)
        self.assertTrue(all(s == State.UNKNOWN for s in r.states))
        self.assertEqual(set(r.unknown_reason), {"threshold_z_not_set"})
        self.assertEqual(r.signals["pelvis"].status, sc.STATS_OK)
        self.assertTrue(any(z is not None for z in r.signals["pelvis"].z))


if __name__ == "__main__":
    unittest.main()
