"""One entry point for the app back end: process_clip(video_path, out_dir, sex).

Chains the existing pipeline stages, unedited, and writes the files of CONTRACT.md section 2:
clip.json, checks.json, measures.json, frames.csv, thumb.jpg, play.mp4 (and original.<ext>).

Chain (the order of validation/ and evaluation/env_numpy_fix scripts, the settings from the decisions named):
  pose        validation/validate_vitpose.py as a subprocess, preset yolov8l-pose-gate0.5 (D-050), no overlay
  fill        occlusion_handling.fill_gaps, default parameters (D-030; trunk mirror off, D-051)
  states      state_classifier.classify_clip, threshold_z and minimum duration from validation/known_groups_config.json
              "primary" (D-004a, D-035)
  CoM         metrics.compute_com_working for the sex given (D-026)
  speed       absolute_immobility.pelvis_speed / speed_summary (D-036)
  plateaus    absolute_immobility.plateau_stops, the "plateau_grid" primary of the same config (D-036, D-060)
The camera-motion warning cut-off is provisional: net drift as a share of the video height (app/config/checks.json).
Hold layer (contract 0.2.0): holds_route stage, switched off while any of the five parameters in app/config/hold_layer.json
is unset (holds_route.py). Not built: attempt alignment, written feedback.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import numpy as np

from . import cancel, holds_route, input_warnings, paths

REPO = paths.REPO
sys.path.insert(0, str(REPO))
import absolute_immobility as ai  # noqa: E402
import metrics  # noqa: E402
import occlusion_handling as oh  # noqa: E402
import state_classifier as sc  # noqa: E402

SCHEMA_VERSION = "0.1"
POSE_PRESET = "yolov8l-pose-gate0.5"   # D-050 (proposed): the pipeline default, passed explicitly
STAGES = [("uploaded", "Uploaded"), ("checks", "Checks"), ("pose", "Pose"), ("measures", "Measures"),
          ("holds_route", "Holds and route")]
# progress at the start of each stage (pose fills its own span from per-frame lines)
PROGRESS_AT = {"uploaded": 0.0, "checks": 0.02, "pose": 0.12, "measures": 0.88}
COCO17 = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow",
          "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle",
          "right_ankle"]
TIER_CODE = {oh.Flag.OBSERVED: 0, oh.Flag.TIER1: 1, oh.Flag.TIER2: 2, oh.Flag.TIER3: 3, oh.Flag.UNAVAILABLE: 4}
STATE_NAMES = [s.value for s in sc.State]
THUMB_WIDTH = 360
CANCELLED = "Cancelled."


class StageError(Exception):
    def __init__(self, stage: str, message: str):
        super().__init__(message)
        self.stage, self.message = stage, message


def frames_columns() -> list[str]:
    cols = ["frame_idx", "t_s", "climber_found", "n_person_boxes", "box_x1", "box_y1", "box_x2", "box_y2"]
    for j in COCO17:
        cols += [f"{j}_x", f"{j}_y", f"{j}_conf", f"{j}_tier"]
    return cols + ["com_x", "com_y", "pelvis_x", "pelvis_y", "pelvis_speed_torso_per_s", "state", "state_raw",
                   "state_unknown_reason", "plateau"]


# --------------------------------------------------------------------------------------------- clip.json

def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_record(clip_id: str, original_filename: str, source: str = "upload", created_at: str | None = None) -> dict:
    return {
        "schema_version": SCHEMA_VERSION, "id": clip_id, "source": source, "original_filename": original_filename,
        "created_at": created_at or now_iso(), "state": "queued", "stage": None, "progress": 0.0,
        "stages": [{"id": i, "label": l, "status": "skipped" if i == "holds_route" else "wait", "seconds": None}
                   for i, l in STAGES],
        "failure": None, "video": None, "settings_used": None,
        "attempt": {"route_id": None, "outcome": None, "note": ""}, "software": None, "timings_s": {},
    }


def reset_for_run(clip: dict) -> None:
    for s in clip["stages"]:
        s["status"] = "skipped" if s["id"] == "holds_route" else "wait"
        s["seconds"] = None
    clip.update(state="queued", stage=None, progress=0.0, failure=None, timings_s={})


class Recorder:
    """Keeps clip.json in step with the run (atomic writes; a reader never sees half a file)."""

    def __init__(self, out_dir: Path, clip: dict):
        self.dir, self.clip, self._last_save = Path(out_dir), clip, 0.0

    def save(self) -> None:
        paths.write_json_atomic(self.dir / "clip.json", self.clip)
        self._last_save = time.time()

    def _stage(self, sid: str) -> dict:
        return next(s for s in self.clip["stages"] if s["id"] == sid)

    def begin(self, sid: str) -> None:
        self._stage(sid)["status"] = "run"
        self.clip.update(state="running", stage=sid, progress=max(self.clip["progress"], PROGRESS_AT.get(sid, 0.0)))
        self.save()

    def done(self, sid: str, seconds: float) -> None:
        st = self._stage(sid)
        st["status"], st["seconds"] = "done", round(seconds, 2)
        self.clip["timings_s"][sid] = round(seconds, 2)
        self.save()

    def progress(self, p: float, force: bool = False) -> None:
        self.clip["progress"] = round(min(max(p, self.clip["progress"]), 0.999), 4)
        if force or time.time() - self._last_save > 1.0:
            self.save()

    def fail(self, sid: str, message: str, seconds: float | None = None) -> None:
        st = self._stage(sid)
        st["status"], st["seconds"] = "failed", None if seconds is None else round(seconds, 2)
        self.clip.update(state="failed", stage=sid, failure={"stage": sid, "message": message})
        self.save()

    def finish(self) -> None:
        self.clip.update(state="done", stage=None, progress=1.0, failure=None)
        self.save()


def software_info() -> dict:
    def ver(p):
        try:
            return metadata.version(p)
        except metadata.PackageNotFoundError:
            return None
    from .version import git_commit          # same text as GET /api/version: short hash, "+changes" if app/ is edited
    return {"git_commit": git_commit(), "python": sys.version.split()[0],
            "packages": {p: ver(p) for p in ("numpy", "torch", "ultralytics", "transformers")}}


def load_settings_used(sex: str) -> dict:
    """Settings of the run, all read from the committed files (nothing typed here)."""
    cfg = paths.load_json(paths.KNOWN_GROUPS_CONFIG)
    prim, plat = cfg["primary"], cfg["plateau_grid"]["primary"]
    return {
        "sex": sex, "preset": POSE_PRESET, "threshold_z": prim["threshold_z"],
        "min_state_duration_s": prim["min_state_duration_s"], "tier2_mirror": oh.OcclusionParams().tier2_mirror,
        "pelvis_plateau": {"displacement_torso": plat["displacement_torso"], "min_duration_s": plat["min_duration_s"]},
        "decisions": ["D-004a", "D-026", "D-035", "D-036", "D-050", "D-051", "D-060"],
    }


# --------------------------------------------------------------------------------------------- video

def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """Every subprocess goes through cancel.run, so a cancel can stop it (cancel.py)."""
    return cancel.run(cmd, **kw)


def probe_video(path: Path) -> dict:
    """Facts about the upright video. Raises StageError('checks', 'The file could not be read.') if it cannot be decoded."""
    import cv2
    unreadable = StageError("checks", UNREADABLE)
    r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=codec_name,width,height:stream_side_data=rotation", "-of", "json", str(path)])
    if r.returncode != 0:
        raise unreadable
    try:
        stream = json.loads(r.stdout)["streams"][0]
    except (KeyError, IndexError, json.JSONDecodeError):
        raise unreadable
    rotation = 0
    for sd in stream.get("side_data_list", []):
        if "rotation" in sd:
            rotation = int(sd["rotation"])
    cap = cv2.VideoCapture(str(path))
    try:
        ok, frame = cap.read()
        if not ok or frame is None:
            raise unreadable
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    if fps <= 0 or n <= 0:
        raise unreadable
    h, w = frame.shape[:2]       # OpenCV applies the rotation tag: upright pixels (BACKEND_NOTES.md, B1)
    return {"width": int(w), "height": int(h), "fps": round(float(fps), 4), "n_frames": n,
            "duration_s": round(n / fps, 3), "rotation_deg_applied": (-rotation) % 360,
            "codec_in": stream.get("codec_name"), "coordinate_space": "upright_pixels", "_first_frame": frame}


def make_thumb(frame: np.ndarray, path: Path) -> None:
    import cv2
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (THUMB_WIDTH, max(1, round(h * THUMB_WIDTH / w))), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), small, [cv2.IMWRITE_JPEG_QUALITY, 80])


def make_play(src: Path, dst: Path) -> None:
    """Browser-playable copy: H.264, yuv420p, rotation applied by ffmpeg, no audio. Never mp4v (contract section 9)."""
    tmp = dst.with_name("play.tmp.mp4")
    r = _run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-map", "0:v:0", "-an", "-vf",
              "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
              "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)])
    if r.returncode != 0 or not tmp.exists():
        raise StageError("checks", UNREADABLE)
    tmp.replace(dst)


# --------------------------------------------------------------------------------------------- stages with seams
# (tests replace these three; the real run uses them as written)

def scan_empty_wall(video: Path) -> dict:
    return _helper("scan_empty_wall.py", [str(video)])


def camera_motion(video: Path, boxes: np.ndarray, pelvis: np.ndarray, work: Path) -> dict:
    np.save(work / "boxes.npy", boxes)
    np.save(work / "pelvis.npy", pelvis)
    return _helper("camera_motion.py", [str(video), str(work / "boxes.npy"), str(work / "pelvis.npy"), str(work)])


def _helper(script: str, args: list[str]) -> dict:
    r = _run([str(paths.PIPELINE_PYTHON), "-u", str(Path(__file__).parent / "helpers" / script), *args], cwd=str(REPO))
    for line in reversed(r.stdout.strip().splitlines()):
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                break
    return {"error": f"helper {script} gave no result (exit {r.returncode}): {r.stderr.strip()[-300:]}"}


_FRAME_LINE = re.compile(r"frame (\d+) \(")


INTERRUPTED = "The app was stopped while this clip was processing. Retry to process it again."   # overnight phase 9: plain words
UNREADABLE = ("The file could not be read as a video. It may be damaged, or saved in a format the app cannot open. "
              "Delete the clip, then upload an MP4 or MOV file.")
POSE_FAILED = ("The pose step could not finish on this video. Press Retry once; if it fails again, delete the clip. "
               "(Details: work/pose.log in the clip folder.)")


def run_pose(video: Path, work: Path, n_frames: int, progress=None) -> Path:
    """validation/validate_vitpose.py, unedited, as a subprocess of the pipeline python. Returns the pose output folder."""
    weights = REPO / "validation" / "weights" / "yolov8l-pose.pt"     # overnight phase 9: a setup problem, not the video
    if not weights.exists():
        raise StageError("pose", "The pose model file is missing (validation/weights/yolov8l-pose.pt), so no clip can be "
                                 "processed. Link it as app/README.md says (section Needs), then press Retry.")
    import os
    in_dir, out_dir = work / "pose_in", work / "pose"
    in_dir.mkdir(parents=True, exist_ok=True)
    link = in_dir / "clip.mov"        # the script reads a folder of files with a known video extension
    if link.exists() or link.is_symlink():
        link.unlink()
    os.symlink(video.resolve(), link)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    cmd = [str(paths.PIPELINE_PYTHON), "-u", str(REPO / "validation" / "validate_vitpose.py"), "--input-dir", str(in_dir),
           "--output-dir", str(out_dir), "--preset", POSE_PRESET, "--no-overlay"]
    env = dict(os.environ, HF_HUB_OFFLINE="1", PYTHONUNBUFFERED="1")
    with open(work / "pose.log", "w") as log:
        p = cancel.popen(cmd, cwd=str(REPO), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for line in p.stdout:
                log.write(line)
                log.flush()
                m = _FRAME_LINE.search(line)
                if m and progress:
                    progress(min(int(m.group(1)) / max(n_frames, 1), 1.0))
            code = p.wait()
        finally:
            cancel.forget(p)
    cancel.check()          # a stopped pose process is a cancel, not a pose failure
    if code < 0:            # killed by a signal (the app or the computer stopped it): not a pose failure (overnight phase 9)
        raise StageError("pose", INTERRUPTED)
    if code != 0 or not (out_dir / "summary.csv").exists():
        raise StageError("pose", POSE_FAILED)
    return out_dir


# --------------------------------------------------------------------------------------------- reading pose output

def read_pose(pose_dir: Path) -> dict:
    """Per-frame facts from the pose script's CSVs. n_frames from its summary."""
    with open(pose_dir / "summary.csv", newline="") as f:
        summ = next(csv.DictReader(f))
    if summ.get("error"):
        raise StageError("pose", UNREADABLE)
    n = int(summ["total_frames"])
    boxes = np.full((n, 4), np.nan)           # bx, by, bw, bh (top-left corner, size)
    n_boxes = np.zeros(n, int)
    found = np.zeros(n, bool)
    kp = pose_dir / "clip_keypoints.csv"
    with open(kp, newline="") as f:
        for r in csv.DictReader(f):
            t = int(r["frame_idx"])
            if t >= n:
                continue
            found[t] = True
            n_boxes[t] = int(r["n_person_boxes"])
            if r["keypoint_id"] == "0":
                boxes[t] = [float(r["bbox_x"]), float(r["bbox_y"]), float(r["bbox_w"]), float(r["bbox_h"])]
    with open(pose_dir / "clip_flags.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["reason"] == "missing_detection" and int(r["frame_idx"]) < n:
                n_boxes[int(r["frame_idx"])] = int(r["n_person_boxes"])
    lock_rows = 0                      # rows of the person-lock log: boxes the lock refused (validate_vitpose.py <clip>_lock.csv)
    lock_csv = pose_dir / "clip_lock.csv"
    if lock_csv.exists():
        with open(lock_csv, newline="") as f:
            lock_rows = sum(1 for _ in csv.DictReader(f))
    return {"n_frames": n, "boxes": boxes, "n_boxes": n_boxes, "found": found, "keypoints_csv": kp, "lock_rows": lock_rows}


def pad_joints(joints: dict, n: int, fps: float) -> dict:
    """The pose CSV ends at the last frame with a detection; pad to the video's frame count with missing detections."""
    out = {}
    for name, js in joints.items():
        k = len(js.positions)
        if k >= n:
            out[name] = metrics.JointSeries(name, js.positions[:n], js.timestamps[:n], js.gap_reasons[:n], js.confidences[:n])
            continue
        add = n - k
        out[name] = metrics.JointSeries(
            name, js.positions + [None] * add, js.timestamps + [(k + i) / fps for i in range(add)],
            js.gap_reasons + [metrics.GAP_MISSING_DETECTION] * add, js.confidences + [None] * add)
    return out


# --------------------------------------------------------------------------------------------- measures

def _g(d: dict, *keys):
    for k in keys:
        if d is None:
            return None
        d = d.get(k)
    return d


def build_measures(cls_summary: dict | None, speed: dict | None, plateau, plateau_params: dict) -> list[dict]:
    """One measure per value of ClassificationResult.summary(), speed_summary() and plateau_stops() that the app shows.
    Labels from app/config/measure_labels.json, status from the 'status' field of measure_catalogue.json (default exploratory). A value that could
    not be computed is null with status not_available (CONTRACT.md section 5). Nothing is invented."""
    labels = paths.load_json(paths.CONFIG_DIR / "measure_labels.json")
    status_map = {m["id"]: m.get("status", "exploratory")
                  for m in paths.load_json(paths.CONFIG_DIR / "measure_catalogue.json")["measures"]}
    CS = "state_classifier.ClassificationResult.summary"
    SS = "absolute_immobility.speed_summary"
    PS = "absolute_immobility.plateau_stops"
    rows = []
    for st in ("immobility", "postural_regulation", "hold_interaction", "traction"):
        rows.append((f"state_share_{st}", _g(cls_summary, "fraction_of_known", st), ["D-004a", "D-035"], CS))
    rows.append(("state_share_unknown", _g(cls_summary, "fraction_of_all", "unknown"), ["D-004a", "D-035"], CS))
    for mid, key in (("median", "median"), ("mean", "mean"), ("p25", "p25"), ("p75", "p75"), ("p90", "p90"),
                     ("path_over_duration", "path_over_duration")):
        rows.append((f"pelvis_speed_{mid}", _g(speed, key), ["D-036"], SS))
    ok = plateau is not None and plateau.status == "ok"
    rows.append(("plateau_count", len(plateau.plateaus) if ok else None, ["D-036", "D-060"], PS))
    rows.append(("plateau_total_s", plateau.total_s if ok else None, ["D-036", "D-060"], PS))
    rows.append(("plateau_share_of_clip", plateau.share_of_clip if ok else None, ["D-036", "D-060"], PS))
    out = []
    for mid, value, refs, source in rows:
        v = None if value is None else (int(value) if mid == "plateau_count" else float(value))
        out.append({"id": mid, "label": labels[mid]["label"], "value": v, "unit": labels[mid]["unit"],
                    "status": "not_available" if v is None else status_map.get(mid, "exploratory"),
                    "decision_refs": refs, "source": source,
                    "note": "" if not (mid.startswith("plateau") and plateau is not None and plateau.status != "ok")
                    else f"Not computed: {plateau.status}."})
    return out


def _fmt(v, nd: int) -> str:
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{nd}f}"


def compute_and_write(out_dir: Path, work: Path, pose: dict, fps: float, sex: str, log) -> dict:
    """fill -> states -> CoM -> speed -> plateaus; writes frames.csv. Returns what the checks and measures need."""
    n = pose["n_frames"]
    cfg = paths.load_json(paths.KNOWN_GROUPS_CONFIG)
    z, dur = cfg["primary"]["threshold_z"], cfg["primary"]["min_state_duration_s"]
    pd_, pm = cfg["plateau_grid"]["primary"]["displacement_torso"], cfg["plateau_grid"]["primary"]["min_duration_s"]
    res = {"cls": None, "speed": None, "plateau": None, "pelvis": np.full((n, 2), np.nan)}
    joints = filled = js = com = None
    if pose["found"].any():
        try:
            joints = pad_joints(metrics.load_keypoints_csv(pose["keypoints_csv"]), n, fps)
            filled = oh.fill_gaps(joints)                      # default OcclusionParams: D-030, D-051
            js = oh.as_joint_series(filled, joints)
        except Exception as exc:                               # noqa: BLE001  (logged; measures become not_available)
            log(f"fill_gaps failed: {type(exc).__name__}: {exc}")
            filled = None
    cls = speed_list = None
    if filled is not None:
        for what, fn in (("classify", lambda: sc.classify_clip(filled, threshold_z=z, min_state_duration_s=dur)),
                         ("com", lambda: metrics.compute_com_working(js, sex)),
                         ("speed", lambda: ai.pelvis_speed(filled)),
                         ("speed_summary", lambda: ai.speed_summary(filled)),
                         ("plateau", lambda: ai.plateau_stops(filled, pd_, pm)),
                         ("pelvis_xy", lambda: ai._pelvis_positions(filled))):
            try:
                v = fn()
            except Exception as exc:                           # noqa: BLE001
                log(f"{what} failed: {type(exc).__name__}: {exc}")
                continue
            if what == "classify":
                cls = v
                res["cls"] = v.summary()
            elif what == "com":
                com = v.positions
            elif what == "speed":
                speed_list = v.speed
            elif what == "speed_summary":
                res["speed"] = v
            elif what == "plateau":
                res["plateau"] = v
            else:
                for t, p in enumerate(v):
                    if p is not None:
                        res["pelvis"][t] = p
    plateau_flag = np.zeros(n, int)
    if res["plateau"] is not None and res["plateau"].status == "ok":
        for a, b, _ in res["plateau"].plateaus:
            plateau_flag[a:b + 1] = 1
    cols = frames_columns()
    with open(out_dir / "frames.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for t in range(n):
            row = [t, _fmt(t / fps, 4), int(pose["found"][t]), int(pose["n_boxes"][t])]
            b = pose["boxes"][t]
            row += ["", "", "", ""] if np.isnan(b[0]) else [_fmt(b[0], 2), _fmt(b[1], 2), _fmt(b[0] + b[2], 2), _fmt(b[1] + b[3], 2)]
            for j in COCO17:
                if joints is None:
                    row += ["", "", "", ""]
                    continue
                raw = joints[j]
                conf = raw.confidences[t]
                if j in filled:
                    p = js[j].positions[t]
                    tier = TIER_CODE[filled[j].flags[t]]
                else:                                           # face points: observed or nothing, no flag from the pipeline
                    p = raw.positions[t]
                    tier = 0 if p is not None else ""
                row += [_fmt(p[0], 2) if p else "", _fmt(p[1], 2) if p else "", _fmt(conf, 4), tier]
            c = com[t] if com is not None else None
            row += [_fmt(c[0], 2) if c else "", _fmt(c[1], 2) if c else ""]
            row += [_fmt(res["pelvis"][t][0], 2), _fmt(res["pelvis"][t][1], 2)]
            row += [_fmt(speed_list[t], 4) if speed_list is not None and speed_list[t] is not None else ""]
            if cls is not None:
                row += [cls.states[t].value, cls.states_raw[t].value, cls.unknown_reason[t] or ""]
            else:
                row += ["unknown", "unknown", "no_climber" if not pose["found"].any() else "classifier_unavailable"]
            row += [int(plateau_flag[t])]
            w.writerow(row)
    res["plateau_params"] = {"displacement_torso": pd_, "min_duration_s": pm}
    res["filled"] = filled                                    # for the hold layer (contact timeline), when switched on
    res["timestamps"] = list(joints["left_wrist"].timestamps) if joints is not None else None
    return res


# --------------------------------------------------------------------------------------------- input checks

def check_row(cid, label, result, value, detail) -> dict:
    return {"id": cid, "label": label, "result": result, "value": value, "detail": detail}


def frames_read_check(expected: int | None, n_read: int, fps: float) -> dict | None:
    """Overnight phase 9: a damaged file can decode only partly (ffmpeg stops at the damage) and still finish as done.
    Returns a warning row only when fewer than 98% of the frames the file declares were read; otherwise None, so the four
    usual checks are unchanged. The 2% margin allows for container frame counts that are off by a frame or two
    (no literature source, engineering heuristic)."""
    if not expected or n_read >= 0.98 * expected:
        return None
    return check_row("frames_read", "Whole file read", "warn", round(n_read / expected, 4),
                     f"Only {n_read} of {expected} frames could be read ({round(100 * n_read / expected)}%). The file may be damaged. "
                     f"The results cover the first {n_read / fps:.1f} s only.")


def climber_found_check(pose: dict) -> dict:
    n, k = pose["n_frames"], int(pose["found"].sum())
    if k == 0:
        return check_row("climber_found", "Climber found", "warn", 0.0, "No climber was found in any frame.")
    return check_row("climber_found", "Climber found", "info", round(k / n, 4), f"Climber found in {round(100 * k / n)}% of frames.")


def second_person_check(pose: dict) -> dict:
    """CONTRACT section 6 (v0.1.1). warn only if the person-lock log (<clip>_lock.csv) has at least one row (the lock refused a
    box it would otherwise have chosen). Else info if any frame has an unused detection at the detector's confidence (0.25
    in the D-050 preset) or above, with the share of frames. Else ok. No new threshold. D-027 / D-050 lock."""
    n = pose["n_frames"]
    extra = pose["n_boxes"] - pose["found"].astype(int)
    k = int((extra >= 1).sum())
    rows = int(pose.get("lock_rows", 0))
    if rows >= 1:
        return check_row("second_person", "Second person", "warn", round(k / n, 4) if n else 0.0,
                         f"The climber lock refused another person-like box in {rows} frame{'s' if rows != 1 else ''}"
                         f" (log rows). Check that the right person was followed.")
    if k:
        return check_row("second_person", "Second person", "info", round(k / n, 4),
                         f"Other people may be in frame. The climber was tracked without ambiguity. "
                         f"({k} of {n} frames, {round(100 * k / n)}%, had an unused detection.)")
    return check_row("second_person", "Second person", "ok", 0.0, "No other person was detected.")


def empty_wall_check(res: dict, fps: float) -> dict:
    label = "Empty wall at the start"
    if "error" in res:
        return check_row("empty_wall_start", label, "unknown", None, f"The scan could not run: {res['error']}")
    i = res.get("first_free_frame")
    if i is not None:
        return check_row("empty_wall_start", label, "ok", round(i / fps, 3),
                         f"A frame with no person was found at {i / fps:.1f} s (frame {i}).")
    return check_row("empty_wall_start", label, "warn", None,
                     f"No frame without a person in the first {res['frames_scanned']} frames. Next time, start filming about 5 s "
                     f"before you step onto the wall, as the filming guide says.")


def camera_motion_check(res: dict, cutoff_frac, height) -> dict:
    """CONTRACT section 6 (v0.1.1). warn when net drift >= cutoff_frac x video height (upright pixels), else info with the
    numbers. cutoff_frac is provisional (app/config/checks.json). value = net drift as a share of the video height."""
    label = "Camera motion"
    if "error" in res:
        return check_row("camera_motion", label, "unknown", None, f"The estimate could not run: {res['error']}")
    m, net = res["median_step_px_per_frame"], res["net_drift_px"]
    frac = net / height if height else None
    detail = (f"Median camera step {m:.3f} px per frame, net drift {net:.1f} px over the clip"
              f"{f' ({100 * frac:.1f}% of the video height)' if frac is not None else ''} "
              f"({res['n_pairs_valid']} of {res['n_pairs']} frame pairs measured).")
    if cutoff_frac is not None and frac is not None and frac >= cutoff_frac:
        return check_row("camera_motion", label, "warn", round(frac, 4),
                         detail + f" The camera may have moved (net drift is at least {round(100 * cutoff_frac)}% of the video height). Speeds and positions may be off.")
    return check_row("camera_motion", label, "info", round(frac, 4) if frac is not None else None, detail)


# --------------------------------------------------------------------------------------------- entry point

def process_clip(video_path, out_dir, sex, *, clip_id: str | None = None, original_filename: str | None = None,
                 source: str = "upload", uploaded_seconds: float | None = None, progress_cb=None) -> dict:
    """Run one clip end to end. `sex` is required ("male" or "female"; no default). Returns the final clip.json dict.
    Never raises for a clip problem: a failure is written to clip.json (state failed) and returned."""
    if sex not in ("male", "female"):
        raise ValueError("sex is required: 'male' or 'female'")
    video_path, out_dir = Path(video_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work, exports = out_dir / "work", out_dir / "exports"
    work.mkdir(exist_ok=True)
    exports.mkdir(exist_ok=True)
    existing = out_dir / "clip.json"
    clip = paths.load_json(existing) if existing.exists() else new_record(
        clip_id or out_dir.name, original_filename or video_path.name, source)
    reset_for_run(clip)
    for stale in ("frames.csv", "measures.json", "checks.json", "holds.json", "route.json", "contacts.csv", "reference.jpg"):  # a retry starts clean
        (out_dir / stale).unlink(missing_ok=True)
    rec = Recorder(out_dir, clip)
    logf = open(work / "log.txt", "a")
    cancel.begin(out_dir)

    def log(msg):
        logf.write(f"{now_iso()} {msg}\n")
        logf.flush()

    current = "uploaded"
    try:
        # uploaded
        rec.begin("uploaded")
        t0 = time.time()
        original = out_dir / f"original{video_path.suffix.lower() or '.bin'}"
        if video_path.resolve() != original.resolve():
            shutil.copy2(video_path, original)
        rec.done("uploaded", uploaded_seconds if uploaded_seconds is not None else time.time() - t0)
        clip["software"], clip["settings_used"] = software_info(), load_settings_used(sex)
        checks: list[dict] = []

        cancel.check()
        # checks: readable file, thumbnail, play.mp4, empty-wall scan
        current = "checks"
        rec.begin("checks")
        t0 = time.time()
        facts = probe_video(original)
        first_frame = facts.pop("_first_frame")
        make_thumb(first_frame, out_dir / "thumb.jpg")
        t1 = time.time()
        make_play(original, out_dir / "play.mp4")
        clip["timings_s"]["play_mp4"] = round(time.time() - t1, 2)
        clip["video"] = facts
        t1 = time.time()
        wall = scan_empty_wall(original)
        clip["timings_s"]["empty_wall_scan"] = round(time.time() - t1, 2)
        rec.done("checks", time.time() - t0)

        cancel.check()
        # pose
        current = "pose"
        rec.begin("pose")
        t0 = time.time()
        span = PROGRESS_AT["measures"] - PROGRESS_AT["pose"]
        pose_dir = run_pose(original, work, facts["n_frames"],
                            lambda p: (rec.progress(PROGRESS_AT["pose"] + span * p), progress_cb and progress_cb(clip)))
        rec.done("pose", time.time() - t0)

        cancel.check()
        # measures (and the three checks that need the pose output)
        current = "measures"
        rec.begin("measures")
        t0 = time.time()
        pose = read_pose(pose_dir)
        declared_frames = facts["n_frames"]                 # from the file's header, before decoding
        facts["n_frames"] = pose["n_frames"]
        facts["duration_s"] = round(pose["n_frames"] / facts["fps"], 3)
        res = compute_and_write(out_dir, work, pose, facts["fps"], sex, log)
        clip["timings_s"]["frames_and_measures"] = round(time.time() - t0, 2)
        t1 = time.time()
        cam = camera_motion(original, pose["boxes"], res["pelvis"], work)
        clip["timings_s"]["camera_motion"] = round(time.time() - t1, 2)
        checks_cfg = paths.load_json(paths.CONFIG_DIR / "checks.json")
        cutoff = checks_cfg.get("camera_motion_warn_net_drift_frac_of_height")
        checks = [climber_found_check(pose), second_person_check(pose), empty_wall_check(wall, facts["fps"]),
                  camera_motion_check(cam, cutoff, facts["height"])]
        partial = frames_read_check(declared_frames, pose["n_frames"], facts["fps"])
        if partial:
            checks.append(partial)
        if checks_cfg.get("input_warnings"):            # phase 4 (0.3.0): never blocks; provisional cut-offs
            checks += input_warnings.checks(facts, out_dir / "frames.csv", checks_cfg["input_warnings"])
        paths.write_json_atomic(out_dir / "checks.json", checks)
        measures = build_measures(res["cls"], res["speed"], res["plateau"], res["plateau_params"])
        paths.write_json_atomic(out_dir / "measures.json", {"schema_version": SCHEMA_VERSION, "measures": measures})
        rec.done("measures", time.time() - t0)
        cancel.check()

        # holds_route: switched off (stays 'skipped') unless all five parameters are set; exploratory; a failure here
        # marks only this stage failed, the clip still finishes (its measures do not depend on it)
        if holds_route.enabled() and res.get("filled") is not None:
            current = "holds_route"
            rec.begin("holds_route")
            t0 = time.time()
            try:
                clip["holds_route"] = holds_route.run_stage(out_dir, original, pose["boxes"], wall.get("first_free_frame"),
                                                            res["filled"], res["timestamps"])
                rec.done("holds_route", time.time() - t0)
            except cancel.Cancelled:
                raise
            except Exception as exc:                            # noqa: BLE001
                log(f"holds_route failed: {type(exc).__name__}: {exc}")
                st = rec._stage("holds_route")
                st["status"], st["seconds"] = "failed", round(time.time() - t0, 2)
                clip["holds_route"] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
                rec.save()
            cancel.check()
        rec.finish()
    except cancel.Cancelled:
        log(f"cancelled during {current}")
        rec.fail(current, CANCELLED)
    except StageError as e:
        if cancel.is_cancelled():       # a stage that failed because its process was stopped
            log(f"cancelled during {e.stage}")
            rec.fail(e.stage, CANCELLED)
            return clip
        log(f"failed in {e.stage}: {e.message}")
        rec.fail(e.stage, e.message)
    except Exception as exc:                                    # noqa: BLE001  (a bug must not leave a clip 'running')
        log(f"unexpected failure in {current}: {type(exc).__name__}: {exc}")
        rec.fail(current, f"Unexpected error in {current}. See work/log.txt.")
    finally:
        cancel.end(out_dir)
        logf.close()
    return clip
