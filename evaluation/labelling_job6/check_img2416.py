"""Labelling job 6, task 2: run the label scorer on IMG_2416's existing labels (evaluation/labels/own_clips_v0.json, v0:
start and end only). EXPLORATORY; no pass level, no threshold.

The app's output for IMG_2416 is made WITHOUT a pose re-run and without the video: the app's own measures stage
(run_clip.read_pose, compute_and_write) is run on the committed frozen D-050 pose output
(validation/output_full_frozen_d050/IMG_2416_*.csv) in a scratch data folder outside the repo, as derive_tip_cutoffs did.
The hold layer is off, so the app has no contacts, moves or hold-based start or end; only the pose-only draft start and
ends can be scored.

Usage (app venv, from the repo root): python evaluation/labelling_job6/check_img2416.py <scratch folder outside the repo>
Writes evaluation/labelling_job6/output/IMG_2416_guess.json and score_img2416.json (counts and seconds, no frames).
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "validation"))
from app.backend import labelling, paths, run_clip  # noqa: E402
import score_own_labels as so  # noqa: E402

CLIP, FPS, N, W, H = "IMG_2416.MOV", 29.9967, 917, 1080, 1920       # BACKEND_NOTES.md (frames, fps) and contract 4a (size)
FROZEN = REPO / "validation" / "output_full_frozen_d050"


def main() -> int:
    scratch = Path(sys.argv[1]).resolve()
    if scratch.is_relative_to(REPO):
        raise SystemExit("the scratch folder must be outside the repo")
    d = scratch / "clips" / "c_2416f0d5"
    if d.exists():
        shutil.rmtree(d)
    pose_dir, work = d / "work" / "pose", d / "work"
    pose_dir.mkdir(parents=True)
    with open(FROZEN / "summary.csv", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["video"] == CLIP)
    assert int(row["total_frames"]) == N
    with open(pose_dir / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row)); w.writeheader(); w.writerow(row)
    for kind in ("keypoints", "flags", "lock"):
        shutil.copy(FROZEN / f"IMG_2416_{kind}.csv", pose_dir / f"clip_{kind}.csv")
    pose = run_clip.read_pose(pose_dir)
    run_clip.compute_and_write(d, work, pose, FPS, "male", lambda m: None)
    clip = run_clip.new_record("c_2416f0d5", CLIP, "upload", "2026-12-28T00:00:00Z")
    clip.update(state="done", stage=None, progress=1.0, settings_used=run_clip.load_settings_used("male"),
                video={"width": W, "height": H, "fps": FPS, "n_frames": N, "duration_s": round(N / FPS, 3), "rotation_deg_applied": 90,
                       "codec_in": "hevc", "coordinate_space": "upright_pixels"})
    paths.write_json_atomic(d / "clip.json", clip)
    paths.write_json_atomic(d / "checks.json", [])
    g = labelling.system_guess(clip, d)
    g["made_from"] = "frozen D-050 pose output, app measures stage in a scratch folder; no pose re-run, no video"
    out = REPO / "evaluation" / "labelling_job6" / "output"
    out.mkdir(parents=True, exist_ok=True)
    (out / "IMG_2416_guess.json").write_text(json.dumps(g, indent=1))
    doc = json.loads((REPO / "evaluation" / "labels" / "own_clips_v0.json").read_text())
    res = so.score_all(doc, {CLIP: g})
    (out / "score_img2416.json").write_text(json.dumps(res, indent=1))
    print(so.text_table(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
