"""Tests for the Ego-Exo4D whole-take run scripts (D-061), evaluation/4.2/egoexo/run/. SYNTHETIC data only; no real footage or
Ego-Exo4D file is read. The window test builds a fake keypoints CSV in validate_vitpose.py's format."""
from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
RUN = REPO / "evaluation" / "4.2" / "egoexo" / "run"
sys.path.insert(0, str(RUN)); sys.path.insert(0, str(REPO))
import build_manifest as bm  # noqa: E402
import choose_trial as ct  # noqa: E402
import parse_dry_run as pdr  # noqa: E402
import private  # noqa: E402
import process_chunk as pc  # noqa: E402

NAMES = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
         "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle"]


def write_keypoints(path: Path, n: int, floor_frames: int, top_frame: int):
    """A climber 80 px of torso: feet on the floor for floor_frames, then off it; wrists rise until top_frame, then stay."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["video", "frame_idx", "timestamp_s", "keypoint_id", "keypoint_name", "x", "y", "confidence", "bbox_x", "bbox_y", "bbox_w", "bbox_h", "n_person_boxes"])
        for t in range(n):
            lift = 0 if t < floor_frames else 70
            wr_y = 300 - 2 * min(t, top_frame)
            pos = {"left_shoulder": (190, 200), "right_shoulder": (210, 200), "left_hip": (192, 280), "right_hip": (208, 280),
                   "left_ankle": (190, 420 - lift), "right_ankle": (210, 420 - lift), "left_wrist": (185, wr_y), "right_wrist": (215, wr_y)}
            for k, nm in enumerate(NAMES):
                x, y = pos.get(nm, (200, 250))
                w.writerow(["x.mp4", t, "%.3f" % (t / 30), k, nm, x, y, 0.9, 100, 100, 200, 330, 1])


class TestTrial(unittest.TestCase):
    def test_trial_is_deterministic_and_balanced(self):
        rows = [{"take_uid": f"u{i:04d}", "group": ct.LEVELS[i % 4], "climber": f"c{i % 9}"} for i in range(200)]
        a, b = ct.choose(rows), ct.choose(list(reversed(rows)))
        self.assertEqual(a, b)
        self.assertEqual(len(a), 32)
        self.assertEqual({g: sum(r["group"] == g for r in a) for g in ct.LEVELS}, {g: 8 for g in ct.LEVELS})
        self.assertEqual(ct.SEED, 20261224)


class TestGuards(unittest.TestCase):
    def test_private_paths_refused(self):
        for p in (REPO / "x.csv", Path.home() / "Desktop" / "x.csv", Path.home() / "Documents" / "x", Path.home() / "Library" / "x"):
            with self.assertRaises(SystemExit):
                private.require_private(p)
        private.require_private(Path.home() / "lab22-data" / "run" / "x")


class TestChunks(unittest.TestCase):
    def test_chunks_partition_the_list(self):
        names = [f"t{i}" for i in range(23)]
        parts = [pc.select_chunk(names, i, 4) for i in range(4)]
        self.assertEqual(sorted(sum(parts, [])), sorted(names))
        self.assertEqual(len({x for p in parts for x in p}), 23)
        with self.assertRaises(ValueError):
            pc.select_chunk(names, 4, 4)

    def test_pending_skips_done_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a").mkdir(); (root / "a" / "DONE").write_text("x")
            (root / "b").mkdir()                       # partial: no DONE
            self.assertEqual(pc.pending(["a", "b", "c"], root), ["b", "c"])

    def test_run_info_guard(self):
        ok = f"preset: {pc.D050_PRESET}\ndetector weights: yolov8l-pose.pt sha256 {pc.D050_YOLO_SHA256}\n"
        pc.check_run_info(ok)
        with self.assertRaises(SystemExit):
            pc.check_run_info(ok.replace("gate0.5", "gate0.25"))
        with self.assertRaises(SystemExit):
            pc.check_run_info(ok.replace(pc.D050_YOLO_SHA256, "0" * 64))


class TestDryRun(unittest.TestCase):
    def j(self, files=2884, nbytes=5 * 1024 ** 3, parts=("downscaled_takes/448",)):
        return {"release": "v2", "manifest": "saved", "selected": {"files": files, "bytes": nbytes, "parts": {p: {} for p in parts}},
                "to_fetch": {"files": files, "bytes": nbytes}, "already_complete": 0, "to_check": {"files": 0, "bytes": 0}}

    def test_ok_and_stops(self):
        _, stops = pdr.verdict(self.j(), 721, 4, 100 * 1024 ** 3)
        self.assertEqual(stops, [])
        self.assertTrue(pdr.verdict(self.j(files=2000), 721, 4, 100 * 1024 ** 3)[1])
        self.assertTrue(pdr.verdict(self.j(parts=("downscaled_takes/448", "takes")), 721, 4, 100 * 1024 ** 3)[1])
        self.assertTrue(pdr.verdict(self.j(), 721, 4, 12 * 1024 ** 3)[1])          # would leave under 10 GiB
        self.assertTrue(pdr.verdict(self.j(), 721, 4, 100 * 1024 ** 3, "warning: --uids x: on no file")[1])


class TestWindow(unittest.TestCase):
    def test_window_found_on_synthetic_climb(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "k.csv"
            write_keypoints(p, n=700, floor_frames=40, top_frame=300)
            w = bm.load_w(p, img_h=480, fps=30.0)
            win = bm.window(w)
            self.assertEqual(win["start_status"], "rule")
            self.assertEqual(win["start"], 40)
            self.assertEqual(win["end"], 300)                  # first frame of the highest wrists
            self.assertGreaterEqual(win["end"], win["start"])

    def test_manifest_excludes_takes_without_window_and_counts_them(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "pose"
            meta = []
            for name, floor, group in (("tA", 40, "Novice"), ("tB", 10 ** 6, "Late Expert")):     # tB never leaves the floor
                (root / name).mkdir(parents=True)
                write_keypoints(root / name / "keypoints.csv", 700, floor, 300)
                (root / name / "meta.json").write_text(json.dumps({"height": 480, "fps": 30.0, "postprocess": {"status": "ok"}}))
                (root / name / "DONE").write_text("x")
                meta.append({"take_uid": "u" + name, "take_name": name, "climber": "c" + name, "group": group, "split": "train", "duration_sec": "20"})
            (root / "tC").mkdir(); (root / "tC" / "meta.json").write_text("{}")                # no DONE
            meta.append({"take_uid": "uC", "take_name": "tC", "climber": "cC", "group": "Novice", "split": "train", "duration_sec": "20"})
            tm = Path(d) / "takes_meta.csv"
            with open(tm, "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=list(meta[0].keys())); wr.writeheader(); wr.writerows(meta)
            out, st = Path.home() / "lab22-data" / "run_test_manifest.csv", Path.home() / "lab22-data" / "run_test_status.csv"
            try:
                self.assertEqual(bm.main(["--pose-root", str(root), "--takes-meta", str(tm), "--out", str(out), "--status-out", str(st)]), 0)
                rows = list(csv.DictReader(open(out)))
                self.assertEqual([r["climber"] for r in rows], ["ctA"])
                self.assertEqual((rows[0]["first_frame"], rows[0]["last_frame"]), ("40", "300"))
                stat = {r["take_name"]: r["status"] for r in csv.DictReader(open(st))}
                self.assertEqual(stat, {"tA": "window", "tB": "undetermined", "tC": "not_done"})
            finally:
                out.unlink(missing_ok=True); st.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()


STUB = '''
import csv, sys, argparse
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--input-dir"); ap.add_argument("--output-dir"); ap.add_argument("--preset"); ap.add_argument("--no-overlay", action="store_true")
a = ap.parse_args()
import cv2
out = Path(a.output_dir); out.mkdir(parents=True)
(out / "run_info.txt").write_text("lock rule: gated\\npreset: @PRESET@\\ndetector weights: yolov8l-pose.pt sha256 @SHA@\\n")
rows = []
for v in sorted(Path(a.input_dir).glob("*.mp4")):
    if "poison" in v.name:
        sys.exit(1)
    cap = cv2.VideoCapture(str(v)); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); cap.release()
    with open(out / (v.stem + "_keypoints.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["video","frame_idx","timestamp_s","keypoint_id","keypoint_name","x","y","confidence","bbox_x","bbox_y","bbox_w","bbox_h","n_person_boxes"])
        for t in range(n - 5):                       # the climber is lost for the last 5 frames
            for k, nm in enumerate(NAMES):
                w.writerow([v.name, t, "%.3f" % (t / 10), k, nm, 200 + k, 100 + 10 * k, 0.9, 100, 100, 200, 330, 1])
    with open(out / (v.stem + "_lock_frames.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["video","frame_idx","tier","gap_before","n_boxes_main","n_boxes_rescue","reason"])
        for t in range(n):
            w.writerow([v.name, t, "main" if t < n - 5 else "none", 0, 1, 0, "accepted" if t < n - 5 else "no_box"])
    for suffix, head in (("_flags.csv", ["video"]), ("_lock.csv", ["video"])):
        (out / (v.stem + suffix)).write_text(",".join(head) + "\\n")
    rows.append([v.name, n, 0, 0, 0.9, 1.5, ""])
with open(out / "summary.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["video","total_frames","missing_detection_frames","flagged_frames","mean_confidence","processing_seconds","error"]); w.writerows(rows)
'''


class TestChunkRunnerWithStub(unittest.TestCase):
    """process_chunk.py end to end with a stub in place of validate_vitpose.py (no model, no real video): resume, partial takes, failure."""

    def setUp(self):
        import os
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.repo, self.data, self.pose = t / "repo", t / "data", t / "pose"
        (self.repo / "validation").mkdir(parents=True)
        for m in ("metrics.py", "occlusion_handling.py"):
            (self.repo / m).symlink_to(REPO / m)
        (self.repo / "validation" / "validate_vitpose.py").write_text(
            "NAMES = %r\n" % (NAMES,) + STUB.replace("@PRESET@", pc.D050_PRESET).replace("@SHA@", pc.D050_YOLO_SHA256))
        import cv2
        self.names = ["tA", "tB", "tC_poison", "tD"]
        for n in self.names:
            d = self.data / "takes" / n / "frame_aligned_videos" / "downscaled" / "448"
            d.mkdir(parents=True)
            wr = cv2.VideoWriter(str(d / "cam03.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (64, 48))
            for _ in range(40):
                wr.write((np.random.default_rng(0).random((48, 64, 3)) * 255).astype("uint8"))      # noise: synthetic
            wr.release()
        (t / "list.txt").write_text("\n".join(self.names) + "\n")
        self.env = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
        os.environ.update(self.env)

    def tearDown(self):
        self.tmp.cleanup()

    def run_chunk(self, nchunks=1, chunk=0, minibatch=4):
        return pc.main(["--repo", str(self.repo), "--data-dir", str(self.data), "--list", str(Path(self.tmp.name) / "list.txt"),
                        "--pose-root", str(self.pose), "--chunk", str(chunk), "--nchunks", str(nchunks), "--minibatch", str(minibatch)])

    def test_failure_isolated_then_resume_skips_done(self):
        self.assertEqual(self.run_chunk(), 1)                                   # the poisoned take fails; the others finish
        done = sorted(p.parent.name for p in self.pose.glob("*/DONE"))
        self.assertEqual(done, ["tA", "tB", "tD"])
        self.assertFalse((self.pose / "tC_poison" / "DONE").exists())
        pf = list(csv.DictReader(open(self.pose / "tA" / "perframe.csv")))
        self.assertEqual(len(pf), 40)                                           # every video frame
        self.assertEqual(pf[0]["flag_left_shoulder"], "observed"); self.assertEqual(pf[-1]["flag_left_shoulder"], "")   # blank after the last detection
        self.assertEqual(pf[-1]["lock_reason"], "no_box")
        meta = json.load(open(self.pose / "tA" / "meta.json"))
        self.assertEqual((meta["preset"], meta["yolo_weights_sha256"]), (pc.D050_PRESET, pc.D050_YOLO_SHA256))
        self.assertEqual(meta["postprocess"]["n_series_frames"], 35)
        stamp = (self.pose / "tA" / "DONE").stat().st_mtime_ns
        self.assertEqual(self.run_chunk(), 1)                                   # re-run: done takes untouched, poison fails again
        self.assertEqual((self.pose / "tA" / "DONE").stat().st_mtime_ns, stamp)
        failed = [x for f in (self.pose / "_failed").glob("*.txt") for x in f.read_text().split()]
        self.assertIn("tC_poison", failed)

    def test_partial_take_is_redone(self):
        (self.pose / "tA").mkdir(parents=True)
        (self.pose / "tA" / "keypoints.csv").write_text("partial")              # no DONE: a killed job's leftover
        self.run_chunk()
        self.assertTrue((self.pose / "tA" / "DONE").exists())
        self.assertNotEqual((self.pose / "tA" / "keypoints.csv").read_text(), "partial")

    def test_requires_offline_env(self):
        import os
        os.environ["HF_HUB_OFFLINE"] = "0"
        self.assertEqual(self.run_chunk(), 3)

    def test_summarise_counts_only(self):
        import io, contextlib, summarise_run as sr
        self.run_chunk()
        meta = Path(self.tmp.name) / "meta.csv"
        meta.write_text("take_uid,take_name,climber,group,split,duration_sec\n" + "".join(f"u{n},{n},c,Novice,train,4\n" for n in self.names))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sr.main(["--pose-root", str(self.pose), "--takes-meta", str(meta)])
        out = buf.getvalue()
        self.assertIn("done 3, not done 1", out)
        self.assertNotIn("tA", out)                                              # no take key is printed
        self.assertIn("run_info check", out)
