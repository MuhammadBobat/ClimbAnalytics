"""Tests for validation/known_groups_eval.py (step 4.3). SYNTHETIC data only; no real footage or group result is used.
Group effects below are built into the synthetic signals to check that the code finds them and nothing else."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "validation"))
import known_groups_eval as kg  # noqa: E402
import occlusion_handling as oh  # noqa: E402
from metrics import JointSeries  # noqa: E402

FPS = 30.0
GRID = {"threshold_z": [0.5, 1.0], "min_state_duration_s": [None, 0.2]}
PGRID = {"displacement_torso": [0.5], "min_duration_s": [1.0]}
CFG = {"grid": GRID, "plateau_grid": {**PGRID, "primary": {"displacement_torso": 0.5, "min_duration_s": 1.0}},
       "primary": {"threshold_z": 1.0, "min_state_duration_s": 0.2}}


def synth_joints(seed: int, speed: float, n: int = 600):
    """12 body joints; the whole body drifts as a random walk whose step size is `speed` px per frame; limbs add their own steps."""
    rng = np.random.default_rng(seed)
    base = {"left_shoulder": (-40, -200), "right_shoulder": (40, -200), "left_hip": (-30, 0), "right_hip": (30, 0),
            "left_elbow": (-60, -120), "right_elbow": (60, -120), "left_wrist": (-70, -50), "right_wrist": (70, -50),
            "left_knee": (-30, 100), "right_knee": (30, 100), "left_ankle": (-30, 200), "right_ankle": (30, 200)}
    burst = (rng.random(n) < 0.7) * 1.0
    body = np.cumsum(rng.normal(0, 1, (n, 2)) * speed * burst[:, None], axis=0)
    out = {}
    for j, (x, y) in base.items():
        limb = np.cumsum(rng.normal(0, 1, (n, 2)) * speed * 2 * (rng.random(n) < 0.1)[:, None], axis=0) if "wrist" in j or "ankle" in j else 0
        p = np.array([x, y]) + body + limb + rng.normal(0, 0.3, (n, 2))
        out[j] = JointSeries(j, [tuple(q) for q in p], [i / FPS for i in range(n)], [None] * n, [0.9] * n)
    return out


def make_takes(per_group=(4, 4, 4, 4), slope=0.0, takes_each=2):
    takes, k = [], 0
    for gi, ng in enumerate(per_group):
        for c in range(ng):
            for t in range(takes_each):
                k += 1
                filled = oh.fill_gaps(synth_joints(k, 1.0 + slope * gi))
                takes.append({"climber": f"c{gi}_{c}", "group": kg.LEVELS[gi], "measures": kg.take_measures(filled, GRID, PGRID)})
    return takes


class TestPipeline(unittest.TestCase):
    def test_measures_have_every_cell_and_are_in_range(self):
        m = make_takes((1, 0, 0, 0), takes_each=1)[0]["measures"]
        self.assertEqual(len([k for k in m if k[0] == "state"]), 4)
        for k, v in m.items():
            if k[0] == "state":
                self.assertTrue(0 <= v["hold_interaction"] <= v["pelvis_immobile"] <= 1)

    def test_unit_is_the_climber_median_over_takes(self):
        takes = [{"climber": "a", "group": "Novice", "measures": {("speed",): {"m": v}}} for v in (1.0, 2.0, 9.0)]
        self.assertEqual(kg.climber_values(takes)[(("speed",), "m")]["a"][1], 2.0)
        self.assertEqual(kg.climber_values(takes, min_takes=4)[(("speed",), "m")], {})

    def test_built_in_speed_trend_is_found_and_no_trend_is_not(self):
        rows = kg.evaluate(make_takes((6, 8, 11, 6), slope=1.5), CFG)
        sp = [r for r in rows if r["measure"] == "median_pelvis_speed"][0]
        self.assertGreater(sp["spearman_rho"], 0.5); self.assertLess(sp["spearman_p"], 0.01)
        self.assertEqual(sp["group_sizes"], [6, 8, 11, 6])
        null = [r for r in kg.evaluate(make_takes((6, 8, 11, 6), slope=0.0), CFG) if r["measure"] == "median_pelvis_speed"][0]
        self.assertGreater(null["kw_p"], 0.01)

    def test_every_cell_is_reported_and_exactly_the_configured_cell_is_primary(self):
        rows = kg.evaluate(make_takes((3, 3, 3, 3), slope=0.5), CFG)
        st = [r for r in rows if r["measure"] == "pelvis_immobile"]
        self.assertEqual(len(st), 4)
        self.assertEqual([r["cell"] for r in st if r["primary"]], ["state/1.0/0.2"])

    def test_degenerate_input_gives_nan_not_a_crash(self):
        r = kg.group_tests({"a": (0, 1.0), "b": (1, 1.0), "c": (2, 1.0)})
        self.assertTrue(np.isnan(r["spearman_rho"]))


SWAY = {"measure_name": "lateral_com_sway_torso", "detrend": {"method": kg.SWAY_DETREND}, "min_frames_with_com": 3, "sex_table_for_com": "male"}
BASE_JOINTS = {"left_shoulder": (-40, -200), "right_shoulder": (40, -200), "left_hip": (-30, 0), "right_hip": (30, 0),
               "left_elbow": (-60, -120), "right_elbow": (60, -120), "left_wrist": (-70, -50), "right_wrist": (70, -50),
               "left_knee": (-30, 100), "right_knee": (30, 100), "left_ankle": (-30, 200), "right_ankle": (30, 200)}


def body_joints(xs, scale=1.0, ys=None):
    """The whole body rigidly follows the horizontal path xs (px per frame) (and optionally ys); torso length = 200 * scale px."""
    n = len(xs); ys = np.zeros(n) if ys is None else ys
    return {j: JointSeries(j, [(x0 * scale + x, y0 * scale + y) for x, y in zip(xs, ys)], [i / FPS for i in range(n)], [None] * n, [0.9] * n)
            for j, (x0, y0) in BASE_JOINTS.items()}


def sway_of(xs, **kw):
    return kg.lateral_sway(oh.fill_gaps(body_joints(xs, **kw)), SWAY)


class TestLateralSway(unittest.TestCase):
    """D-062: lateral CoM sway about the climber's own straight-line path, torso lengths; synthetic data only."""
    t = np.arange(600) / FPS                                    # 20 s, 10 whole periods of a 0.5 Hz sine

    def test_known_amplitude_gives_known_value(self):
        # sine of amplitude A px about a straight path: RMS = A / sqrt(2); torso = 200 px
        self.assertAlmostEqual(sway_of(20 * np.sin(2 * np.pi * 0.5 * self.t)), 20 / np.sqrt(2) / 200, delta=0.002)

    def test_overall_drift_is_removed(self):
        s = 20 * np.sin(2 * np.pi * 0.5 * self.t)
        self.assertAlmostEqual(sway_of(s + 300 * self.t), sway_of(s), delta=0.002)       # 300 px/s drift: same sway
        self.assertLess(sway_of(300 * self.t + 50), 1e-6)                                # a pure straight drift: none

    def test_a_curved_path_is_not_removed_stated_limit(self):
        # a path out and back (a parabola) is NOT removed by a straight-line fit: it counts as sway (D-062 limit)
        self.assertGreater(sway_of(100 * (self.t / 20 - 0.5) ** 2 * 4), 0.02)

    def test_torso_normalised_so_image_scale_cancels(self):
        s = 20 * np.sin(2 * np.pi * 0.5 * self.t)
        self.assertAlmostEqual(sway_of(2 * s, scale=2.0), sway_of(s), delta=1e-6)

    def test_vertical_movement_is_ignored(self):
        s = 20 * np.sin(2 * np.pi * 0.5 * self.t)
        self.assertAlmostEqual(sway_of(0 * s, scale=1.0), 0.0, delta=1e-9)
        j = body_joints(0 * s, ys=40 * np.sin(2 * np.pi * 0.3 * self.t))
        self.assertLess(kg.lateral_sway(oh.fill_gaps(j), SWAY), 1e-6)

    def test_too_few_frames_or_unknown_torso_gives_nan(self):
        self.assertTrue(np.isnan(sway_of(np.array([0.0, 1.0]))))
        j = body_joints(np.zeros(50))
        for n in ("left_shoulder", "right_shoulder"):
            j[n] = JointSeries(n, [None] * 50, j[n].timestamps, ["lost"] * 50, [0.0] * 50)
        self.assertTrue(np.isnan(kg.lateral_sway(oh.fill_gaps(j), SWAY)))

    def test_unknown_detrend_method_is_refused(self):
        with self.assertRaises(ValueError):
            kg.lateral_sway(oh.fill_gaps(body_joints(self.t)), {**SWAY, "detrend": {"method": "spline"}})

    def test_block_is_separate_secondary_never_primary_and_counted(self):
        takes, k = [], 0
        for gi, ng in enumerate((6, 8, 11, 6)):
            for c in range(ng):
                k += 1
                amp = 10 + 8 * gi + (c % 3)                     # sway rises with level: built in (the direction is open; the test only checks the code finds a built-in trend)
                filled = oh.fill_gaps(body_joints(amp * np.sin(2 * np.pi * 0.5 * self.t)))
                takes.append({"climber": f"c{gi}_{c}", "group": kg.LEVELS[gi], "measures": kg.take_measures(filled, GRID, PGRID, SWAY)})
        rows = kg.evaluate(takes, {**CFG, "secondary_lateral_sway": SWAY})
        sec = [r for r in rows if r["block"] == "secondary_exploratory"]
        self.assertEqual(len(sec), 1)
        self.assertEqual(sec[0]["measure"], "lateral_com_sway_torso")
        self.assertFalse(sec[0]["primary"])
        self.assertGreater(sec[0]["spearman_rho"], 0.8); self.assertLess(sec[0]["spearman_p"], 0.001)
        self.assertEqual(sec[0]["group_sizes"], [6, 8, 11, 6])
        self.assertTrue(all(r["block"] == "main" for r in rows if r is not sec[0]))
        self.assertEqual(sum(bool(r["primary"]) for r in rows), 5)       # unchanged: 2 state + 2 plateau + 1 speed; sway adds none

    def test_no_trend_is_not_found(self):
        rng = np.random.default_rng(3)
        takes = []
        for gi, ng in enumerate((6, 8, 11, 6)):
            for c in range(ng):
                filled = oh.fill_gaps(body_joints(rng.uniform(20, 40) * np.sin(2 * np.pi * 0.5 * self.t)))
                takes.append({"climber": f"c{gi}_{c}", "group": kg.LEVELS[gi], "measures": kg.take_measures(filled, GRID, PGRID, SWAY)})
        sec = [r for r in kg.evaluate(takes, CFG) if r["block"] == "secondary_exploratory"][0]
        self.assertGreater(sec["kw_p"], 0.01)


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True)


class TestGate(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        git(self.d, "init", "-q")
        git(self.d, "config", "user.email", "t@t"); git(self.d, "config", "user.name", "t"); git(self.d, "config", "core.hooksPath", "/dev/null")
        self.cfg = self.d / "cfg.json"
        base = json.loads((REPO / "validation/known_groups_config.json").read_text())
        self.base = base
        self.cfg.write_text(json.dumps(base))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def commit(self):
        git(self.d, "add", "cfg.json"); git(self.d, "commit", "-q", "-m", "c")

    def test_refuses_when_not_tracked(self):
        with self.assertRaises(kg.NotPreregistered):
            kg.check_config(self.cfg, self.d)

    def test_refuses_when_modified_after_commit(self):
        self.commit()
        self.cfg.write_text(json.dumps({**self.base, "primary": {**self.base["primary"], "threshold_z": 1.5}}))
        with self.assertRaises(kg.NotPreregistered):
            kg.check_config(self.cfg, self.d)

    def test_refuses_when_primary_not_in_grid_or_1s_in_grid(self):
        bad = {**self.base, "primary": {**self.base["primary"], "threshold_z": 9.0}}
        self.cfg.write_text(json.dumps(bad)); self.commit()
        with self.assertRaises(kg.NotPreregistered):
            kg.check_config(self.cfg, self.d)
        bad2 = {**self.base, "grid": {**self.base["grid"], "min_state_duration_s": [None, 0.2, 1.0]}}
        self.cfg.write_text(json.dumps(bad2)); self.commit()
        with self.assertRaises(kg.NotPreregistered):
            kg.check_config(self.cfg, self.d)

    def test_accepts_committed_unmodified_config(self):
        self.commit()
        cfg = kg.check_config(self.cfg, self.d)
        self.assertEqual((cfg["primary"]["threshold_z"], cfg["primary"]["min_state_duration_s"]), (1.0, 0.2))

    def test_refuses_without_a_valid_sway_block(self):
        for bad in ({k: v for k, v in self.base.items() if k != "secondary_lateral_sway"},
                    {**self.base, "secondary_lateral_sway": {**self.base["secondary_lateral_sway"], "detrend": {"method": "spline"}}}):
            self.cfg.write_text(json.dumps(bad)); self.commit()
            with self.assertRaises(kg.NotPreregistered):
                kg.check_config(self.cfg, self.d)

    def test_committed_sway_block_states_the_definition(self):
        self.commit()
        sw = kg.check_config(self.cfg, self.d)["secondary_lateral_sway"]
        self.assertEqual(sw["detrend"]["method"], "linear_least_squares_on_time")
        self.assertIn("hypothesis only", sw["direction_hypothesis"])
        self.assertTrue(sw["direction_hypothesis"].startswith("higher sway with higher level, as in Zampagni"))
        self.assertIn("the direction is open", sw["direction_hypothesis"])
        self.assertNotIn("lower sway with higher level (", sw["direction_hypothesis"])
        self.assertIn("2 tests", sw["tests"])

    def test_refuses_without_config_file(self):
        with self.assertRaises(kg.NotPreregistered):
            kg.check_config(self.d / "none.json", self.d)

    def test_main_refuses_when_repo_config_is_dirty_or_manifest_inside_repo(self):
        # the real config is committed and clean in the repo: main must still refuse a manifest inside the repo
        with self.assertRaises(SystemExit):
            kg.main(["--manifest", str(REPO / "x.csv"), "--out", "/tmp/known_groups_test_out.csv"])


if __name__ == "__main__":
    unittest.main()
