# BACKEND_NOTES.md

Back-end build notes for the local app (`app/CONTRACT.md` v0.1). Written 2026-12-24, in order of the build steps B1 to B9.
Nothing here is a research result. Every setting comes from the decisions named; nothing is tuned.

## Environments

- Pipeline: `~/venvs/climbanalytics-np232` (Python 3.14.7, NumPy 2.3.2, D-038). Never modified.
- App: `~/venvs/climbanalytics-app`, a new venv made for the app. It sees the np232 packages through a `.pth` file that points at the np232 `site-packages` (read only), and adds `fastapi 0.168.4`, `uvicorn 0.58.0`, `python-multipart 0.0.37`, `pytest 9.2.0` (and their dependencies). NumPy is the np232 one (2.3.2). Chosen over a full copy of the venv (copying breaks the absolute paths inside a venv, and torch alone is several GB; 14 GB of disk free at the start).
- Pose runs as a subprocess of `~/venvs/climbanalytics-np232/bin/python` (`validation/validate_vitpose.py`, unedited), with `HF_HUB_OFFLINE=1`.

## B1. Coordinate space of the keypoints (checked from numbers, no frame viewed)

Facts read with `ffprobe` and OpenCV on `footage/test/IMG_2412.MOV` (the same tag is on all five own clips):

| Fact | Value |
|---|---|
| Stored stream size (ffprobe) | 1920 wide x 1080 high |
| Rotation tag (display matrix, ffprobe `rotation`) | -90 (a 90 degree clockwise turn to display upright) |
| OpenCV `CAP_PROP_ORIENTATION_META` / `CAP_PROP_ORIENTATION_AUTO` | 90 / 1 (auto-rotation on) |
| OpenCV `CAP_PROP_FRAME_WIDTH` x `HEIGHT` | 1080 x 1920 |
| Shape of a decoded frame | (1920, 1080, 3), i.e. 1080 wide, 1920 high |
| Frame count, OpenCV against ffprobe `nb_frames` | 718 and 718 |

Keypoint ranges in the committed-pipeline outputs (`validation/output_full_frozen_d050/*_keypoints.csv`, D-050 pipeline), joint x and y over all rows:

| Clip | x range (px) | y range (px) |
|---|---|---|
| IMG_2412 | -1.06 to 1015.49 | 184.27 to 1595.24 |
| IMG_2417 | 80.78 to 699.56 | 123.65 to 1755.65 |
| IMG_2420 | 106.81 to 1080.12 | 175.78 to 1903.49 |

**Result.** Because OpenCV applies the rotation tag on decode, `validate_vitpose.py` sees the upright frame, and every keypoint, box and CoM is in **upright pixels: 1080 wide, 1920 high, x right, y down, origin top left**. Every y value exceeds the stored height of 1080 (up to 1903), so the keypoints cannot be in the stored 1920x1080 space. This is the contract's `coordinate_space: "upright_pixels"`. `rotation_deg_applied` is 90 (the tag says -90; the applied turn is 90 clockwise). Small excursions outside the frame (x -1.06, 1080.12) are the pose model's own output and are not clipped.

`play.mp4` is made by ffmpeg, which also applies the tag by default, so its frame size is 1080x1920 and matches the keypoints. This is checked in B2 by reading the size of `play.mp4`.

### Tier values (`occlusion_handling.Flag`) found on real clips

Counts of joint-frames over the 12 gap-filled body joints (`fill_gaps`, default parameters, so the trunk mirror is off, D-051):

| Clip | observed | tier2 | tier3 | unavailable | tier1 |
|---|---|---|---|---|---|
| IMG_2412 | 8,516 | 96 | 0 | 4 | 0 |
| IMG_2417 | 11,615 | 84 | 61 | 0 | 0 |
| IMG_2420 | 28,934 | 118 | 0 | 0 | 0 |

Values the function reports: `observed`, `tier1`, `tier2`, `tier3`, `unavailable`. `tier1` is never assigned in production (D-030). `fill_gaps` covers only the 12 body joints (shoulders, elbows, wrists, hips, knees, ankles). **The five face points (nose, eyes, ears) are not gap-filled by the pipeline** and have no flag.

`frames.csv` tier codes (a clarification of contract section 4, which says only "0 means observed"): `0` observed, `1` tier1 (legacy, never seen), `2` tier2, `3` tier3, `4` unavailable. Face points: tier empty, position only where observed (confidence at or above the pipeline's occlusion threshold). The values found in the full run are under B8.

## What was built (files)

| File | Role |
|---|---|
| `app/backend/run_clip.py` | `process_clip(video_path, out_dir, sex)`: the chain, the four checks, all contract files |
| `app/backend/helpers/scan_empty_wall.py`, `camera_motion.py` | run under the pipeline python; call the existing scripts unedited |
| `app/backend/store.py`, `jobs.py`, `server.py`, `overlay.py`, `paths.py` | files under `app/data/`, one-at-a-time job queue, the API, the overlay export |
| `app/config/measure_labels.json`, `measure_status.json`, `checks.json` | B4 |
| `app/tests/backend/` | 19 tests, all fixtures synthetic |

Start: `~/venvs/climbanalytics-app/bin/python -m app.backend.server` from the repo root; `http://127.0.0.1:8765`. It serves `app/frontend/` at `/` if that folder exists (it does not in this branch, so the static mount was not exercised). Binds to 127.0.0.1 only.

## B2. The chain (what `process_clip` calls)

| Step | Call | Setting and source |
|---|---|---|
| pose | `validation/validate_vitpose.py` as a subprocess of the np232 python, `--preset yolov8l-pose-gate0.5 --no-overlay`, `HF_HUB_OFFLINE=1` | D-050 (passed explicitly) |
| fill gaps | `occlusion_handling.fill_gaps(joints)` with default `OcclusionParams` (trunk mirror off) | D-030, D-051 |
| states | `state_classifier.classify_clip(filled, threshold_z, min_state_duration_s)` | read from `validation/known_groups_config.json` "primary": 1.0 and 0.2 s (D-004a) |
| CoM | `metrics.compute_com_working(oh.as_joint_series(filled, joints), sex)` | D-026; same call as `evaluation/6.2_stabiliser` |
| speed | `absolute_immobility.pelvis_speed`, `speed_summary` | D-036 |
| plateaus | `absolute_immobility.plateau_stops(filled, 0.35, 3.0)` | the config's "plateau_grid" primary (D-060) |
| pelvis x, y | `absolute_immobility._pelvis_positions` (private function, called, not edited) | D-036 |

Nothing in the pipeline or evaluation files was edited. No value is typed into the app code; thresholds are read from the committed config at run time and written to `clip.json` `settings_used`.

Stage mapping (a clarification of contract section 3): `uploaded` = copy of the file; `checks` = readability (ffprobe + a decoded frame), `thumb.jpg`, `play.mp4`, the empty-wall scan; `pose`; `measures` = frames.csv, measures, **and the three checks that need the pose output** (`climber_found`, `second_person`, `camera_motion`; the last needs the climber's box to mask). All four results are written together to `checks.json` at the end of `measures`. If a clip fails before that, `checks.json` is not written.

`clip.json` `timings_s` carries the two contract keys and extra sub-timings: `uploaded`, `checks`, `pose`, `measures`, and `play_mp4`, `empty_wall_scan`, `frames_and_measures`, `camera_motion`.

`fps` in `clip.json` is OpenCV's `CAP_PROP_FPS` (29.9875 for IMG_2412), the value the pose script uses for its timestamps, so `t_s = frame_idx / fps` agrees with the classifier's timestamps. ffprobe's nominal rate is 29.97.

## B3. Input checks

| Check | How | Result rule |
|---|---|---|
| `climber_found` | frames with a keypoint row in the pose CSV | `warn` if none, else `info` with the share |
| `second_person` | per frame: boxes at or above the detector confidence (`n_person_boxes`) minus the one tracked | `warn` if at least one frame has an unused box; detail gives frames; else `ok` |
| `empty_wall_start` | `evaluation/0.5.7_0.5.9/run_clip.py` `scan_person_free` (YOLOv8n, person, conf 0.25, first 300 frames), then `hold_contact.first_person_free_frame` | `ok` with the time of the first person-free frame; `warn` if none in 300 frames; `unknown` on error |
| `camera_motion` | `evaluation/6.2_stabiliser/estimate_motion.py` `run`, then the 6.3 step of the reference point | `warn` when net drift is at least `camera_motion_warn_net_drift_frac_of_height` (0.10, provisional) of the video height, else `info` with the numbers (contract 0.1.1). `value` = net drift as a share of the height; the detail gives the median step and the drift in px |

How the unedited scripts are used: the scan is imported and called as is. `estimate_motion.run` is written for the project's named clips (its loader `clips` and output folder `OUT` are fixed). The wrapper `helpers/camera_motion.py` swaps three module attributes of the imported module (`C`, `video_path`, `OUT`) for the one clip; the estimator code runs untouched. Then the 6.3 formula (`s = M[0] q - q`, q the median pelvis) gives the median step. The **net drift** is the wrapper's own summary (the reference point moved by the composed valid frame-pair transforms), not part of 6.3.

Finding (IMG_2412 only; the other own clips were not run): the scan reports `warn` because a person is in frame throughout the first 300 frames. This is the scan's real result, not an error.

## B4. Measures

Exactly the values below are exposed (14). Other values of `ClassificationResult.summary()` (frame counts, per-reason unknown counts, per-signal statistics, counts on filled data, smoothing counts) are **not** shown as measures: they are diagnostics, not climber-facing values. This is a subset of "one measure per value returned"; the author can ask for more.

| Source | Measure ids |
|---|---|
| `ClassificationResult.summary()` | `state_share_immobility`, `_postural_regulation`, `_hold_interaction`, `_traction` (from `fraction_of_known`), `state_share_unknown` (from `fraction_of_all`) |
| `speed_summary()` | `pelvis_speed_median`, `_mean`, `_p25`, `_p75`, `_p90`, `_path_over_duration` (torso lengths per second) |
| `plateau_stops()` | `plateau_count`, `plateau_total_s`, `plateau_share_of_clip` |

A value that cannot be computed is `null` with status `not_available` (also when the plateau status is not `ok`; the `note` says which). All start as `exploratory`. The labels in `measure_labels.json` are the assistant's draft for the author to review.

## B5. Service

Every endpoint of contract section 8 is built; `export/pdf` returns 501 (`not_implemented`); `export/overlay` was built under B9. Errors are `{"error": {"code", "message"}}`. Codes used: `bad_request` (400), `confirm_required` (400), `not_found` (404), `sex_required`, `not_ready`, `not_failed`, `job_running` (409), `not_implemented` (501), `overlay_failed` (500).

- One job at a time in a worker thread; a queue; jobs continue when the browser closes.
- At start-up, a clip left `running` becomes `failed` ("Interrupted. Retry.", the stage it was in marked failed); a clip left `queued` is queued again.
- `sex` is stored in the clip at upload and used by retry (a retry with the setting since changed still uses the sex the clip was uploaded with; the sex used is in `settings_used`).
- `DELETE` of the clip being processed, and `DELETE ?confirm=delete-all` while any job runs, return 409 `job_running`. Otherwise delete removes the folder, the clip from `routes.json`; delete-all also empties routes and keeps `settings.json`.
- `PATCH /clips/{id}`: `route_id` (must exist or null), `outcome` (null, topped, not_topped, not_sure), `note` (up to 2000 characters). `routes.json` `clip_ids` is kept in step.
- `compare` returns `{"route", "warning", "clips": [{id, original_filename, created_at, outcome, measures}]}`; the clips need not belong to the route.
- Storage: `videos_bytes` = `original.*`, `play.mp4` and other video files (the overlay too); `results_bytes` = everything else.
- No upload size or length limit (contract open point 4).

## B6. CSV export

`GET /clips/{id}/export/csv` serves `frames.csv` as an attachment named `<original name>_frames.csv`. Tested byte-identical in the test suite and on the full run (`cmp`).

## B7. Tests (`app/tests/backend/`)

`~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend` gives **19 passed** (about 6 s). Fixtures are synthetic (`"source": "synthetic"`): a generated test-pattern video and a stand-in pose stage that writes synthetic keypoints; the three stand-in seams are `run_clip.run_pose`, `scan_empty_wall` and `camera_motion`. Everything else is the real code (ffmpeg, fill, classify, CoM, speed, plateaus). The real pose model is covered by B8 only.

Covered: settings; sex unset gives 409 and creates nothing; the full path and every read endpoint (list, detail, frames JSON and CSV, video with a range request giving 206, thumb, storage); CSV byte-identity; unreadable and empty file fail at `checks` with "The file could not be read." and the service goes on; no climber and second person finish with warnings (`done`); empty-wall `warn` and `unknown` do not block; pose failure then retry; routes, patch, compare; delete one and delete all leave no files; one job at a time; a job left running becomes failed after a restart and a queued one runs; delete refused while running; overlay export. A first run of the restart test failed twice from the test's own setup (race, then a stand-in leaving a second clip `running`); both were test errors, fixed in the test, no back-end change.

## B8. One full real run through the API

Clip: `footage/test/IMG_2412.MOV` (own clip, 1080x1920 upright, 718 frames, 23.9 s, HEVC), uploaded with `curl` to the running service on 2026-12-24, sex male, YOLOv8l-pose preset, MPS. State `done`. Seconds per stage, from `clip.json`:

| Stage | Seconds |
|---|---|
| uploaded (copy) | 0.0 |
| checks | 19.8 (of which `play.mp4` 5.84, empty-wall scan 13.80) |
| pose | 167.26 (718 frames, 4.29 frames per second) |
| measures | 11.18 (of which frames and measures 0.36, camera motion 10.82) |
| total | 198.2 |

A 12 s cut (`ffmpeg -c copy`, 362 frames decodable) of the same clip, run straight through `process_clip` during development: checks 17.0, pose 101.0 (3.6 frames per second), measures 6.1.

Outputs of the full run: `frames.csv` 718 rows, 85 columns, 356,877 bytes; `play.mp4` H.264 yuv420p 1080x1920, 718 frames (checked with ffprobe; no frame viewed); `original.mov` is the untouched upload; the whole clip folder was 70 MB. Checks: climber found in 100% of frames (info); second person warn (15 of 718 frames had another box); empty-wall warn (a person in all of the first 300 frames); camera motion info (median step 0.674 px per frame, net drift 14.6 px, 717 of 717 frame pairs measured). CSV export `cmp` identical; range request gave 206; overlay export (B9) made.

Tier values in this `frames.csv`: body joints `0` (observed), `2` (tier2) and `4` (unavailable) only. Counts over all 17 columns' tiers: 0: 11,644; 2: 96; 4: 4; empty: 462 (face points with no position). **The tier2 (96) and unavailable (4) counts equal the counts of the same clip in the committed D-050 pipeline output** (B1 table), a check that the app's chain reproduces the pipeline's fill. Tiers 1 and 3 did not occur in this clip (tier 3 occurs in IMG_2417, B1).

## B9. Overlay export

`app/backend/overlay.py`: reads `frames.csv` positions and the frames of `play.mp4`, draws the 17-point skeleton (bones and joints) with OpenCV, pipes raw frames to ffmpeg, libx264, yuv420p. Skeleton only: no CoM, boxes, state or text. Made on the first request (4.3 s for the 718-frame clip), saved in `exports/overlay.mp4`, reused while newer than `frames.csv`. Checked by number: H.264, 1080x1920, 718 frames (equal to `play.mp4`); in the test the overlay frame differs from the play frame in a window around a joint. No frame was viewed. This was built before B8 finished (the order asked was after), and was re-run after B8 passed.

## Contract changes and clarifications

None changes a field name or removes anything. Listed so the front end and the author can see them:

1. `frames.csv` tier codes: 0 observed, 1 tier1, 2 tier2, 3 tier3, 4 unavailable; empty for face points with no position (section 4 said only "0 means observed").
2. Face points (nose, eyes, ears) are not gap-filled by the pipeline: x, y are the raw position when confidence is at or above the pipeline's occlusion threshold, else empty; tier 0 or empty.
3. Stage mapping (above): three of the four checks run in the `measures` stage.
4. `timings_s` has extra keys (sub-timings).
5. `settings_used` has an extra key `min_state_duration_s` (the contract example lists it as part of the line with `threshold_z`, so this is the name used) and `decisions` as in the example.
6. `compare` response shape (above) was not specified in the contract.
7. `PATCH /clips/{id}` accepts any of `route_id`, `outcome`, `note`; an empty body is 400.
8. Test fixtures are labelled `synthetic` by the service's `source_label` argument (tests only), so the API has no new parameter.
9. `DELETE` of a running clip, or delete-all with a job running, is 409 `job_running`.

## Decided and logged (for DECISIONS.md; not written there because this build may touch only `app/`)

Each is a small engineering choice with no literature source; the author can overrule any of them.

1. App environment: a new venv that reads the np232 packages through a `.pth` file (no copy).
2. Pose, empty-wall scan and camera motion run in subprocesses of the pipeline python, so the server process stays light and the numerics are the np232 ones.
3. Which values are exposed as measures (B4) and the label wording.
4. `second_person` (contract 0.1.1): `warn` only if the lock log `clip_lock.csv` has a row; `info` (share of frames) if only unused detections at or above the detector confidence exist; else `ok`.
5. Camera-motion net drift as the composed valid frame-pair transforms of the reference point (own summary), and `value` = the median step.
6. `empty_wall_start` uses the 300-frame scan as it is (`warn` when the person is in all of them).
7. Tier code 4 for `unavailable`.
8. Thumbnail: the first decodable frame, 360 px wide.
9. `play.mp4`: libx264, preset veryfast, crf 23, no audio, yuv420p, even dimensions.
10. Overlay colours and line width; overlay is made at the first request and kept.
11. Port 8765, local address only.
12. `CLAUDE.md` rule 11 asks for `docs/DISSERTATION_NOTES.md` to be updated at each step. It is outside `app/`, so it was not touched; this file is the record until the author decides.

## Known limits

- If the server process is killed, the pose subprocess it started can keep running and writing into the clip's `work/pose` folder; a retry started meanwhile deletes that folder. Stop the service normally, or check for a stray `validate_vitpose.py` before a retry. (Seen once during development, from starting a run twice by mistake.)
- The Dolby Vision / HDR HEVC of the phone clips is converted to H.264 yuv420p without tone mapping. Colour fidelity of `play.mp4` was not checked (no frame viewed).
- A 12 s cut made with `-c copy` has 371 container frames but 362 decodable frames; the app counts decodable frames.
- The front end was not available in this branch, so serving it from `/` was not tested.
- Only one real clip went through the API (B8); the other four own clips were not run.
- The pose subprocess loads both models for every clip (the time this takes was not measured separately; it is inside the pose seconds).

## Follow-up 2026-12-24: camera numbers and real runs of the other four own clips

No cut-off was set. All five clips: video height 1920 px (upright), HEVC phone clips, `footage/test`.

### Camera-motion check on all five clips

Step 1 was run without the full pipeline: `helpers/camera_motion.py` (existing 6.2 estimator, unedited) with the person boxes and the pelvis taken from the committed D-050 pipeline output (`validation/output_full_frozen_d050/*_keypoints.csv`). Step 2 then produced the same numbers inside the app, from the app's own pose run (identical to the digits shown, for all five clips; the median step and net drift in the API runs equal those of the stand-alone run).

| Clip | Frames | Median step (px per frame) | Net drift (px) | Video height (px) |
|---|---|---|---|---|
| IMG_2412 | 718 | 0.674 | 14.6 | 1920 |
| IMG_2416 | 917 | 0.587 | 39.2 | 1920 |
| IMG_2417 | 980 | 0.454 | 56.8 | 1920 |
| IMG_2419 | 850 | 0.382 | 49.6 | 1920 |
| IMG_2420 | 2421 | 1.061 | 708.6 | 1920 |

Frame pairs measured: all pairs in every clip. The net drift is the wrapper's own summary (see B3). Reference point: median pelvis position of the clip.

### Real runs through the API (sex male, one clip at a time; IMG_2412 is B8 above)

All four finished `done` on the first attempt. No failure, no retry.

| Clip | Frames | uploaded | checks (play.mp4 / scan) | pose (frames per s) | measures (camera) | total s |
|---|---|---|---|---|---|---|
| IMG_2416 | 917 | 0.0 | 20.88 (7.59 / 13.15) | 223.54 (4.10) | 17.88 (17.51) | 262.3 |
| IMG_2417 | 980 | 0.0 | 24.67 (10.75 / 13.76) | 270.69 (3.62) | 18.39 (17.67) | 313.8 |
| IMG_2419 | 850 | 0.0 | 22.65 (9.03 / 13.46) | 276.47 (3.07) | 14.84 (14.44) | 314.0 |
| IMG_2420 | 2421 | 0.0 | 40.78 (25.85 / 14.71) | 775.71 (3.12) | 43.5 (42.76) | 860.0 |

Checks (result, value):

| Clip | climber_found | second_person | empty_wall_start | camera_motion |
|---|---|---|---|---|
| IMG_2416 | info, 1.0 | warn, 0.0055 (5 of 917 frames) | warn, None | info, 0.5866 |
| IMG_2417 | info, 1.0 | warn, 0.0051 (5 of 980 frames) | warn, None | info, 0.4544 |
| IMG_2419 | info, 1.0 | warn, 0.9824 (835 of 850 frames) | warn, None | info, 0.3818 |
| IMG_2420 | info, 1.0 | warn, 0.0244 (59 of 2421 frames) | warn, None | info, 1.0615 |

Tier counts in `frames.csv` (all 17 joint columns; "empty" = face points with no position; tier 1 never occurred):

| Clip | 0 observed | 2 | 3 | 4 unavailable | empty |
|---|---|---|---|---|---|
| IMG_2416 | 15345 | 51 | 0 | 3 | 190 |
| IMG_2417 | 15871 | 84 | 61 | 0 | 644 |
| IMG_2419 | 14102 | 54 | 0 | 0 | 294 |
| IMG_2420 | 40666 | 118 | 0 | 0 | 373 |

IMG_2417 (tier2 84, tier3 61) and IMG_2420 (tier2 118) equal the counts in the B1 table from the committed pipeline output.

Per-clip measures are in each clip's `measures.json` (the data folder was deleted after the runs; `app/data/` is not committed). Disk free after the runs: 15 GB. The server was stopped. Nothing in `app/` needed a fix.
