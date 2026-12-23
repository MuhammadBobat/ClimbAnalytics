# Ego-Exo4D pilot step 1: run log (D-037, proposed)

No dataset content is recorded here: only job ids, versions, field and option names, counts and sizes.

## Phase A: environment (2026-12-21)

- Connection: the first attempt (earlier the same day) found no open SSH control socket and the host name did not resolve from the laptop, so nothing ran. The author reopened the connection; `ssh -O check csf3` then reported a running master. No authentication was attempted by the assistant.
- Partitions (`sinfo`, 2026-12-21): `serial` 1 core, 7-day maximum, used for the job; `multicore`, `multicore_small`, `interactive`, `himem`, GPU partitions also listed, not used.
- Working folder: `~/scratch/egoexo_pilot` on the CSF, mode 700, with `logs/`. Job names prefixed `egoexo_`.
- Job `26735835` (`egoexo_env`, partition `serial`, script `jobs/egoexo_env.sh`): COMPLETED, exit 0, 3 min 47 s.
- Environment: conda env `egoexo` in the home folder (`~/.conda/envs/egoexo`), Python 3.11 (choice of the assistant; the only Python constraint checked was that `pip` found `ego4d>=1.7.1`).
- Versions recorded: ego4d 1.7.3, awscli 1.46.3, boto3 1.45.5, botocore 1.45.5, Python 3.11.18, pip 26.3.1. `pip check`: no broken requirements.
- `egoexo --help` checked against the plan: the options `-o/--out_dir`, `--parts`, `--uids`, `--views`, `--splits`, `-u/--universities`, `--benchmarks`, `-y/--yes`, `-d/--delete`, `--force`, `--s3_profile` all exist. The listed parts include `metadata`, `annotations`, `downscaled_takes/448`, `expert_commentary`. Without `--parts` the default is `{metadata, captures, takes, trajectory, annotations}`, so `--parts` is always passed. Benchmarks listed include `proficiency`, `proficiency_demonstration`, `proficiency_demonstrator`.
- Not touched: `~/.aws`, environment variables, the author's other project.

Stopped here for the author to configure the `egoexo` S3 profile.

## Failed and abandoned attempts (2026-12-21 to 2026-12-23)

- Job `26736151` (`egoexo_preview1`, AWS route, `echo n | egoexo ... --s3_profile egoexo`): the job state was COMPLETED (4 s) because the script's last command succeeded, but the log ends `botocore.exceptions.ProfileNotFound: The config profile (egoexo) could not be found`, `exit: 1`. Nothing previewed, `data/` empty. The author never created the profile. **The AWS route is dropped (author, 2026-12-23).** Its script was deleted from the repo; this entry is the record.
- Route change: the author installed `lab22` 0.1.7 on the laptop (pip, venv; not used for any download) and put a Lab22 API key in `~/.lab22-key` on the CSF (mode 600, 56 bytes, prefix `l22_sk_` checked by the author; the assistant never read it). **Correction (2026-12-23, author):** the key is in `~/.lab22-key` on the laptop, not on the CSF; the terminal paste showing that file was from the CSF, so a copy may exist there (not checked).
- Jobs `26786403`, `26786423` and `26814856` (`egoexo_lab22_install`, `serial`): all FAILED, exit 127 (`lab22: command not found`) after `pip` reported `Errno 101 Network is unreachable` reaching pypi.org (jobs 26786403 and 26786423 checked in the log; 26814856 showed the same exit code and time, its log not read). `lab22` was not installed on the CSF. The third job was submitted before the author's message arrived; it had already ended when checked.
- **Cause (author's statement, 2026-12-23):** the CSF has blocked all outbound connections until at least 2027-01-04 (HPC notice of 2026-12-22, not in the repo). The first environment job (26735835, 2026-12-21) had network, which is consistent.
- **Paused, as instructed:** no retry, no ticket, no proxy or tunnel. No CSF job is running. Step 1 is rewritten for `lab22` in `PLAN_step1_lab22.md` with unsubmitted scripts in `jobs/` (`egoexo_lab22_describe_preview.sh`, `egoexo_lab22_download.sh`, `egoexo_lab22_video_size_preview.sh`). None was run or tested.

## Step 1b: schema of the files on the laptop (2026-12-23)

- Laptop rule changed by the author (D-037). Data in `~/lab22-data/egoexo4d` (9 JSON files, 47 MB; the `proficiency_demonstrator` files exist for train and val only, no test file). Read in place with `python3 -I evaluation/4.2/egoexo/schema_step1b.py ~/lab22-data/egoexo4d`; output saved as `schema_step1b_output.txt` (schema, counts and category values only; identifier-like keys and values are masked in the script).
- Script fix during the run: the first version treated any key longer than 30 characters as an identifier, which hid the per-take field names (the field `trimmed_trajectory_relative_path` is a fixed name, one per take). Corrected to mask only UUID-like or long hex keys, then re-run. No identifier was printed in either run.
- Nothing was run on the CSF.

## Step 2 and step 3 (2026-12-23, laptop, counts only)

- `counts_step2.py` (family rule in its docstring) wrote `counts_task_name_families.csv`, `counts_family_summary.csv`, `counts_family_labels.csv`, `counts_family_exo_cameras.csv`, `counts_family_settings.csv`, `counts_labelled_climbers.csv` and `counts_checks.csv`, each starting with comment lines (script, git commit `3e55a39`, release v2, SHA-256 of the five input files, date). No identifier appears in any CSV (checked for UUID patterns: none).
- Two issues found and fixed during the run: (1) a loop variable overwrote the check for takes without a participant id (printed 13, correct 0); (2) climber counts first included 61 label records that have no matching take, now counted separately in `counts_checks.csv`.
- Unexplained findings kept as counts: the Rock Climbing take counts differ from the paper's (1,215 against 1,251 and 186 against 210); 61 label records have no matching Rock Climbing take (60 absent from `takes.json`); 190 Uniandes takes list 5 non-ego cameras in the capture but 4 in `frame_aligned_videos`; one matched record sits in a different split in `splits.json` than the file it is in.
- Step 3: `check_takes_step3.py` wrote a two-line private file (mode 600, outside the repo; 74 bytes) with candidates (a) 721 and (b) 183 before the rule picked the first of each. Printed only: 2 lines, the two family names, label of take (a). `lab22` was not run and no video was opened.

## Correction: per-label climber counts (2026-12-23)

- **Wrong figure, corrected:** the first run of `counts_step2.py` counted climbers per label over all 782 label records, including the 61 that have no matching take: Novice 6, Early Expert 9, Intermediate Expert 12, Late Expert 9, total 36 distinct climbers. That figure was reported once in chat and written to `counts_labelled_climbers.csv`; the CSV was overwritten in the same session (before any commit) and the chat figure is superseded.
- **Cause:** my error. The script was changed to use matched records only (721), but I read the earlier run's final line, because the later output was cut by `head`. The per-file counts (train 6 + 5 + 8 + 4 = 23, val 0 + 3 + 3 + 2 = 8) were from matched records throughout. Arithmetic: 36 = 31 climbers with matched takes + 5 climbers who have only unmatched label records (the per-label differences 0 + 1 + 1 + 3 = 5 are those same 5 climbers).
- **Recomputed** (matched records, 721, train and val together): Novice 6, Early Expert 8, Intermediate Expert 11, Late Expert 6, total 31; no climber is in both files and none has more than one label, so the per-file counts sum to the combined counts (23 + 8 = 31). The script now writes per-file, sum and combined side by side, plus takes per label and takes per climber (min / median / max) to `counts_labelled_climbers.csv`.

## Smoke test on two cam03 videos (2026-12-23, laptop, exploratory, not a headline result)

- **What:** `cam03` of one Minnesota take (`Minnesota_VE_Casual`) and one Uniandes take (`LosAndes_V#_R#`), from the 448-px downscaled set (796 x 448, 30 fps; 970 and 1,521 frames; 32.33 s and 50.70 s). The author's observation, not generalised: both are bouldering without ropes, one climber, fixed camera, whole climb in view, `cam03` square-on (D-037). The climber starts on the floor; the analysis-window rule is open and nothing here assumes one.
- **Where and how:** laptop, MPS, `~/venvs/climbanalytics-np232` (NumPy 2.3.2, D-038), Hugging Face offline. `validation/validate_vitpose.py` unchanged settings (gated lock D-027, ViTPose-L): 112.7 s for the Minnesota video and 57.6 s for the Uniandes video. Then `smoke_step.py`: `occlusion_handling.fill_gaps` (D-030) with default parameters and `metrics.compute_com_working` (D-026 addendum). Four-state classifier not run. Nothing tuned.
- **Outputs outside the repo** (`~/lab22-data/smoke/`, mode 700, files 600): pose outputs, per-frame tables and overlay videos (skeleton coloured by observed / Kalman, working CoM in red). Not viewed by the assistant. In the repo: `smoke_step.py` and `smoke_summary.csv` (counts, no ids, SHA-256 of the two videos and two keypoint files in the header).
- **Findings from the counts (no frame was viewed):**
  - Uniandes video: the gated lock accepted a box on 245 of 1,521 frames (frames 0 to 263 are the last accepted stretch); from frame 264 to the end (1,257 frames) no box was accepted, 1,273 frames in all were rejected by the distance gate (rejected-box distance over reference height: minimum 0.26, median 2.42; allowance 0.25), 851 rejections logged (712 gate, 139 gate and size), and the rule has no release (`release_n` None). 218 frames had more than one person box at or above 0.5. Pose, gap filling and CoM therefore cover only the first 264 frames of this video.
  - Minnesota video: 683 of 970 frames have a person box; 287 frames have no box at all (22 runs, the longest 102 frames, starting at frame 605); no frame has more than one box at or above 0.5; no gate rejection was logged; 235 frames use a rescue-tier box (confidence 0.1 to 0.5).
  - Gap filling (D-030): Minnesota observed 68.8%, Tier 2 (Kalman) 9.1%, Tier 3 14.8%, unavailable 7.3% of 11,640 body joint-frames; Uniandes (264 frames in the series) observed 54.1%, Tier 2 4.0%, Tier 3 41.0%, unavailable 1.0%. Tier 1 is not assigned since D-030 (0).
  - Working CoM defined on 759 Minnesota frames and 261 Uniandes frames; male against female table differs by 0.39 px mean (0.01 torso lengths) and 2.79 px mean (0.049 torso lengths).
- **What this cannot show:** whether the lock followed the right person (needs the author's viewing), whether the overlay is right, anything about the metrics, or anything beyond two takes. Low-resolution (448-px) input may affect person detection; not tested.
- **Needs the author (stage outcome, no change made):** the unchanged lock rule lost the climber on one of two videos and found no person on 29.6% of frames of the other. Whether to change anything (D-027 has no release rule) is the author's call; nothing was tuned. The sex used for the working CoM is an assumption (male table default).

## Lock diagnostics on the two smoke videos (2026-12-23, laptop, exploratory; no rule changed, no frame viewed)

- **What:** the detector's boxes at confidence 0.05 or above were re-cached for `cam03` of both takes (`evaluation/lock_rule/cache_boxes.py` unchanged, outputs in `~/lab22-data/smoke/box_cache_*`, outside the repo). The unchanged gated lock (D-027) was replayed on them by `lock_diag.py`; the replay reproduced the smoke run's tier and reason on all 970 and all 1,521 frames. Counts and medians are in `lock_diag_summary.csv` and `lock_diag_windows.csv` (50-frame windows). The box cache was made at 0.05 and the live run at 0.1; the lock ignores boxes below 0.1, which is why the replay matches.
- **Minnesota, 287 frames with no accepted box:** 246 have no box at all at confidence 0.05 or above; 41 have a box at 0.05 or above; none has one at 0.1 or above, and none at 0.5 or above. On those 41 frames the best box has confidence 0.05 to 0.1 and height 87.5 to 153.0 px (median 122.6); accepted frames (683) have heights 79.9 to 207.9 px (median 128.0). Per 50-frame window the no-accepted-box frames are: 0 to 49: 0; 100 to 199: 1 each; 250 to 299: 3; 300 to 349: 20; 400 to 449: 7; 450 to 499: 37; 500 to 549: 49; 550 to 599: 50; 600 to 649: 49; 650 to 699: 50; 700 to 749: 19; all other windows 0. The detector produced no usable box on those frames at any floor; the lock rule never saw one.
- **Uniandes, 1,273 gated frames (frames 264 to 1520 apart from 3 `no_box` frames):** of the frame's candidate (nearest box to the last accepted centre, boxes at 0.5 or above if any, else 0.1 to 0.5): gate only 688, size only 0, both 585. No box at 0.1 or above on any gated frame was within the gate allowance (0.25 h_ref), and on 1,268 gated frames some box passed the size check. So the gate, not the size check, rejected every gated frame. 798 gated frames had a box at 0.5 or above, 475 only boxes at 0.1 to 0.5. h_ref from frame 264 on is 89.1 px, frozen, and the last accepted centre is at x 262, y 403 px of 796 x 448 (CORRECTED 2026-12-23: the first version of this line said 80.9 px and x 189, y 409, which was the state at the first gated frame, an earlier frame, not at frame 264; fixed in `lock_diag.py`).
- **Uniandes per window (frames 300 onwards, all gated):** the candidate sits at a median of about 2.2 to 3.1 h_ref from the last accepted centre, with a height ratio to h_ref of about 1.2 (candidate height about 107 px), or about 1.9 (about 170 px), or about 4.1 (about 365 px) depending on the window; the same few values repeat from window to window (full table in `lock_diag_windows.csv`). Windows 150 to 299 (where the climber was last accepted) have a median distance of 0.27, 1.39 and 0.37 h_ref.
- **Box height, accepted vs rejected (Uniandes):** accepted boxes 74.4 to 122.0 px (median 107.3, 245 frames); gated candidates 93.3 to 371.4 px (median 109.8, 1,273 frames). The accepted 5th to 95th percentile height range (86.0 to 120.4 px) contains a box on 1,268 of the 1,273 gated frames. Heights alone do not separate accepted from rejected boxes.
- **What this cannot show:** who or what the rejected boxes are (frames not viewed); whether the climber was detected at all after frame 263; whether the Minnesota frames without a box show the climber or an empty wall; anything about footage other than two videos at 448 px. No fix is proposed here.

## Box-only overlays and a detector-size check on the smoke videos (2026-12-23, laptop, exploratory; no rule changed; frames not viewed by the assistant)

- **Overlays (outside the repo, `~/lab22-data/smoke/`, files 600; `lock_diag_render.py`):** `overlay_boxes_uniandes_264_end.mp4` (1,257 frames, 6,081 boxes at 0.1 or above drawn; green if the unchanged gated lock accepted it, red if not; white cross = last accepted centre, white circle = gate radius) and `overlay_boxes_minnesota_440_720.mp4` (281 frames, 54 boxes at 0.05 or above drawn; blue 0.05 to 0.1, orange 0.1 to 0.5, green 0.5 or above). For the author to view.
- **Detector size on Minnesota frames 440 to 720 (281 frames; `detector_size_diag.py`, `detector_size_diag.csv`; diagnostic, not a decision):** same call as the pipeline's detector (person class, full-resolution frame), confidence floor 0.05 so the 0.1 and 0.5 cut-offs can be counted, cut-offs unchanged. Weights: YOLOv8n is the repo's `validation/weights/yolov8n.pt`; YOLOv8s, m and l are the public Ultralytics release assets (v8.4.0), downloaded by the `ultralytics` package on 2026-12-23 into `~/lab22-data/smoke/weights/` (outside the repo; SHA-256 in the CSV header). Only the public weight files were fetched; no data left the laptop.

| setting | frames with a box at 0.05 or above | 0.1 or above | 0.5 or above |
|---|---|---|---|
| YOLOv8n, input 640 (the pipeline's; reproduces the 0.05 box cache: 54 / 37 / 8) | 54 | 37 | 8 |
| YOLOv8s, 640 | 231 | 227 | 152 |
| YOLOv8m, 640 | 281 | 275 | 87 |
| YOLOv8l, 640 | 281 | 281 | 53 |
| YOLOv8n, 1280 | 271 | 263 | 155 |

- **What this cannot show:** whether any of those boxes is the climber (frames not viewed); the 281 frames are a stretch chosen because the pipeline's detector missed the climber there, so these counts say nothing about the detectors' behaviour elsewhere; larger models give fewer boxes at 0.5 or above than the small ones at 1280, so the confidence scales differ between settings and the counts are not like for like; one video. No detector change is proposed or made.

## Border touches, h_ref over time, overlay re-render (2026-12-23, laptop, exploratory; no rule changed; frames not viewed by the assistant)

- **Overlays re-rendered** (`lock_diag_render.py`, outside the repo, files 600): frame number and time in seconds top-left; a box touching the frame border within 2 px is drawn dashed, others solid. Same frames and boxes as before (1,257 and 281 frames).
- **Uniandes, boxes touching the frame border (`border_diag.py`, `border_diag.csv`; frame 796 x 448, tolerance 2 px):** of the 245 accepted boxes, 239 touch a border and 239 touch the bottom edge. Of the 1,273 gated candidates (the box nearest the last accepted centre, 0.5 or above if any else 0.1 to 0.5), 596 touch a border and 460 touch the bottom edge.
- **h_ref and the last accepted box (state after the frame):**

| frame | h_ref (px) | last accepted box at frame | centre x, y (px) | height (px) |
|---|---|---|---|---|
| 150 | 116.9 | 150 | 190.8, 387.6 | 117.4 |
| 200 | 118.6 | 200 | 192.7, 388.1 | 118.4 |
| 250 | 117.3 | 250 | 213.7, 387.3 | 117.2 |
| 263 | 89.1 | 263 | 262.2, 402.8 | 89.2 |

- **What this cannot show:** why 239 of 245 accepted boxes touch the bottom edge (whether the feet or the body are cut off by the frame, or the box is clipped by the detector, is not known; frames not viewed). The height of the last accepted box falls from about 117 px at frame 250 to 89 px at frame 263, so h_ref at the point the lock was lost is smaller than for most of the clip. Whether this is the climber moving or the box being clipped is not known. No fix is proposed.
