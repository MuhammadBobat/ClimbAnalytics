# CONTRACT.md: data contract and API for the ClimbAnalytics local app

Version 0.1, written 2026-12-24, status: proposed. This is the hand-off between the back end and the front end. Both sides build to this file. Change it only by editing this file and saying so in the commit message.

It is based on the read-only check of 2026-12-24 (what the pipeline saves today) and on the product requirements in `claude/PROJECT_PLAN.md`, step 5.4.

## 1. Rules

- The app is local. One climber per install. No accounts. No hosting.
- Nothing here invents a measure. A measure exists only if an existing pipeline function already returns it.
- A missing value is an empty cell or `null`. Never `0`, never a guess.
- Every measure carries a status tag. The tags are temporary and will be removed once everything is available. Keep them in one place.
- Input checks never block. Only an unreadable file stops a clip.
- The hold layer (holds, route, contacts) is NOT in version 0.1. Its fields are reserved (section 10).
- Ego-Exo4D footage never enters the app, its tests or its fixtures.
- Test fixtures made by hand or by script are labelled `"source": "synthetic"` in `clip.json`.

## 2. Folder layout

Everything the app writes lives under `app/data/`, which is gitignored.

```
app/data/settings.json
app/data/routes.json
app/data/clips/<clip_id>/
    clip.json        job record, video facts, settings used, attempt record
    checks.json      input checks
    measures.json    per-clip measures with status tags (only when state is done)
    frames.csv       one row per frame (only when state is done)
    thumb.jpg        first usable frame, small
    play.mp4         browser-playable copy (H.264, upright, rotation applied)
    original.<ext>   the uploaded file, untouched
    work/            temporary pipeline output, safe to delete
    exports/         files made on request
```

`clip_id` is `c_` plus 8 lowercase hex characters.

## 3. clip.json

```
{
  "schema_version": "0.1",
  "id": "c_1a2b3c4d",
  "source": "upload" | "synthetic",
  "original_filename": "IMG_2412.MOV",
  "created_at": "2026-12-24T16:30:00Z",
  "state": "queued" | "running" | "done" | "failed",
  "stage": "pose",                      current stage id, or null when done
  "progress": 0.0 to 1.0,
  "stages": [
    {"id": "uploaded",    "label": "Uploaded",         "status": "done",    "seconds": 1.2},
    {"id": "checks",      "label": "Checks",           "status": "done",    "seconds": 6.0},
    {"id": "pose",        "label": "Pose",             "status": "run",     "seconds": null},
    {"id": "measures",    "label": "Measures",         "status": "wait",    "seconds": null},
    {"id": "holds_route", "label": "Holds and route",  "status": "skipped", "seconds": null}
  ],
  "failure": null | {"stage": "checks", "message": "The file could not be read."},
  "video": {
    "width": 1080, "height": 1920,           upright size, after rotation
    "fps": 29.97, "n_frames": 362, "duration_s": 12.08,
    "rotation_deg_applied": 90,
    "codec_in": "hevc",
    "coordinate_space": "upright_pixels"      x right, y down, origin top left
  },
  "settings_used": {
    "sex": "male" | "female",
    "preset": "yolov8l-pose-gate0.5",         D-050
    "threshold_z": 1.0, "min_state_duration_s": 0.2,     D-004a
    "tier2_mirror": false,                    D-051
    "pelvis_plateau": {"displacement_torso": 0.35, "min_duration_s": 3},   D-060
    "decisions": ["D-004a", "D-026", "D-035", "D-036", "D-050", "D-051", "D-060"]
  },
  "attempt": {"route_id": null | "r_xxxx", "outcome": null | "topped" | "not_topped" | "not_sure", "note": ""},
  "software": {"git_commit": "abc1234", "python": "3.14.7", "packages": {"numpy": "2.3.2", "torch": "2.11.0", "ultralytics": "8.4.108", "transformers": "5.14.1"}},
  "timings_s": {"pose": 80.3, "measures": 0.1}
}
```

Stage status values: `wait`, `run`, `done`, `failed`, `skipped`. The front end shows `skipped` as "Not available" (the hold layer is not in this version).

The `attempt` record holds labels only. It is never an input to any measure.

## 4. frames.csv

One row per video frame, in order. Coordinates are pixels in the upright frame. `t_s = frame_idx / fps`.

Columns, in this order:

1. `frame_idx`, `t_s`
2. `climber_found` (1 or 0), `n_person_boxes`
3. `box_x1`, `box_y1`, `box_x2`, `box_y2` (empty when no climber)
4. For each COCO joint in this order: nose, left_eye, right_eye, left_ear, right_ear, left_shoulder, right_shoulder, left_elbow, right_elbow, left_wrist, right_wrist, left_hip, right_hip, left_knee, right_knee, left_ankle, right_ankle, four columns named `<joint>_x`, `<joint>_y`, `<joint>_conf`, `<joint>_tier`
   - `x`, `y` are the gap-filled position (empty when there is no position, for example tier 3 or no climber).
   - `conf` is the pose model's confidence for the observed keypoint (empty when none).
   - `tier` is the value `occlusion_handling` reports for that joint and frame. 0 means observed. The back end must write the values it actually finds and list them in `app/BACKEND_NOTES.md`.
5. `com_x`, `com_y`: working CoM (D-026, `compute_com_working`) for the sex used.
6. `pelvis_x`, `pelvis_y`: hip midpoint.
7. `pelvis_speed_torso_per_s`: D-036 pelvis speed in torso lengths per second.
8. `state`: `immobility`, `postural_regulation`, `hold_interaction`, `traction` or `unknown`. `state_raw`: the same before the minimum-duration step. `state_unknown_reason`: the classifier's reason, or empty.
9. `plateau`: 1 if the frame lies inside a pelvis plateau stop (D-060), else 0.

## 5. measures.json

```
{
  "schema_version": "0.1",
  "measures": [
    {"id": "state_share_traction", "label": "Time in traction", "value": 0.07, "unit": "share of classified frames",
     "status": "exploratory", "decision_refs": ["D-035"], "source": "state_classifier.ClassificationResult.summary", "note": ""}
  ]
}
```

- `status` is one of `available`, `exploratory`, `reference`, `not_available`.
- A measure exists only if an existing function returns it: one measure per value returned by `ClassificationResult.summary()`, `absolute_immobility.speed_summary()` and `plateau_stops()`. Do not add new measures.
- If a value could not be computed, write `"value": null` and `"status": "not_available"`.
- Labels and units come from `app/config/measure_labels.json` (plain language, taken from the functions' docstrings; the author reviews it).
- Status comes from `app/config/measure_status.json`, a map from measure id to status. Every measure defaults to `exploratory` (every decision involved is still proposed). The author edits this file to promote a measure.

## 6. checks.json

```
[
  {"id": "climber_found", "label": "Climber found", "result": "ok" | "warn" | "info" | "unknown", "value": 0.98, "detail": "Climber found in 98% of frames."},
  {"id": "second_person", ...}, {"id": "empty_wall_start", ...}, {"id": "camera_motion", ...}
]
```

- `climber_found`: `warn` only if no frame has a climber. Otherwise `info` with the share of frames.
- `second_person`: `warn` if the person lock rejected at least one other box in any frame. The detail gives the number of frames.
- `empty_wall_start`: `ok` if a person-free opening frame exists (existing scan), else `warn`. `unknown` if the scan cannot run.
- `camera_motion`: measured values only (median step in px per frame, net drift in px) using the existing 6.2 / 6.3 diagnostic if it can be called without editing it. The warning cut-off is UNSET in `app/config/checks.json` (`"camera_motion_warn_px_per_frame": null`). With no cut-off the result is `info` and shows the numbers. The author sets the cut-off. Never invent one.
- None of these stops a clip.

## 7. settings.json and routes.json

```
settings.json  {"schema_version": "0.1", "sex": null | "male" | "female"}
routes.json    [{"id": "r_ab12cd34", "name": "[Route name]", "grade": null | 0..15, "clip_ids": ["c_1a2b3c4d"]}]
```

`sex` has no default. Uploading with `sex` unset is refused (409, code `sex_required`). `grade` is an optional integer from 0 to 15 (V0 to V15). It is a label only. The climber assigns clips to routes by hand.

## 8. API (version 0.1)

All paths start with `/api`. JSON in and out. Errors: `{"error": {"code": "...", "message": "..."}}` with an HTTP status. The server also serves the front end from `/`.

| Method and path | Purpose |
|---|---|
| `GET /settings`, `PUT /settings` | read and set `sex` |
| `POST /clips` (multipart field `file`) | upload; returns 202 `{"id": "..."}`; 409 `sex_required` if sex is unset |
| `GET /clips` | list: id, original_filename, created_at, state, stage, progress, duration_s, route_id, outcome, warnings_count, thumb_url |
| `GET /clips/{id}` | `{"clip": clip.json, "checks": [...], "measures": [...] or null}` |
| `GET /clips/{id}/frames` | `{"fps": 29.97, "n_frames": 362, "columns": {"t_s": [...], "com_x": [...], ...}}`; add `?format=csv` for the raw file |
| `GET /clips/{id}/video` | `play.mp4`, with HTTP range requests |
| `GET /clips/{id}/thumb` | `thumb.jpg` |
| `POST /clips/{id}/retry` | run a failed clip again |
| `PATCH /clips/{id}` | set `route_id`, `outcome`, `note` |
| `DELETE /clips/{id}` | delete one clip and every file |
| `DELETE /clips?confirm=delete-all` | delete all clips and routes |
| `GET /routes`, `POST /routes` | list, create `{name, grade?}` |
| `PATCH /routes/{id}`, `DELETE /routes/{id}` | rename, set grade; delete (clips become unassigned) |
| `GET /routes/{id}/compare?clips=a,b` | measures of the chosen clips side by side. Includes `"warning": "Camera position was not checked. Compare with care."` |
| `GET /storage` | `{"used_bytes", "videos_bytes", "results_bytes"}` |
| `GET /clips/{id}/export/csv` | `frames.csv` as a download |
| `GET /clips/{id}/export/overlay` | overlay video (skeleton), H.264, made on request; `501` until built |
| `GET /clips/{id}/export/pdf` | `501` until built |

Jobs run one at a time in the background. They survive closing the browser. After a restart, a job left `running` is set to `failed` with the message "Interrupted. Retry."

## 9. Front-end drawing

The player plays `play.mp4`. The skeleton overlay, CoM and charts are drawn in the browser from the `frames` data (the design system's `v-*` classes), synced to the video time. The exported overlay video is a separate render. `mp4v` files are not playable in browsers, so never use them for `play.mp4`.

## 10. Reserved, not in 0.1

`holds.json` (hold polygons and classes), `route.json` (start holds, route holds, finish), `contact_*` columns in `frames.csv`, `contacts.csv`. Their stage is `holds_route` with status `skipped`. The front end shows "Not available". They wait for the author's contact and route settings (margin, minimum duration, second-start window, colour cut-off, cluster radius), which are unset.

## 11. Open points for the author

1. The camera-motion warning cut-off (all five own clips move slowly, so the choice matters).
2. The plain-language labels in `measure_labels.json`.
3. Which measures to promote from `exploratory`.
4. Maximum upload size and clip length.
5. Whether a typical clip is 12 s or nearer 24 to 81 s (the own clips). Pose runs at about 4.5 frames per second on the M2.
