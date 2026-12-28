# ClimbAnalytics local app

A local web app: upload a climbing clip, watch it process, review the skeleton, centre of mass, hip speed chart, four-state timeline and measures, and download CSV, overlay video or a PDF report. Version 0.4.0 adds, all exploratory: a draft climb window (start and three possible ends, behind a layer and a "Draft end rule" control; the whole clip stays the main result), how much of each body part was seen, written observations, and on the Route page a whole-clip comparison of two attempts against a pose-noise floor (`config/climb_window.json` and `config/noise_floor.json` are made by `python -m app.tools.derive_climb_window` and `python -m app.tools.noise_floor`). Version 0.5.0 adds, also exploratory: a "Things to try" section at the top of the review page and on page 1 of the PDF (rule cards from `config/tips.json`, at most 3 plus a drop-down, each with its evidence label and limits; cut-offs made by `python -m app.tools.derive_tip_cutoffs`), written observations cut down to a numbered pause list and an "About this clip" line, one pause list as the source of every pause count (`GET /api/clips/{id}/pauses`), climb-window cut-offs kept in seconds, and a raw-difference wording for the pause count in comparisons. One Settings switch hides Things to try and written observations. Version 0.6.0 (tips follow-up) hides the pause measure while it is checked (no bands, list, count or time; the spans stay in the CSV export as `hips_still_spans`), shows filming and body-point problems only as warnings at the top, removes the Body points seen panel and the written observations, and leaves R6 as the only Things to try rule. Version 0.7.0 (labelling job 6) hides R6 too, so every clip shows "Nothing stood out in this clip.", and adds a hidden labelling page at `#/labelling` (not in the menu): the author marks climb start and end, hand and foot contacts on a hold layout, and real pauses, sees the app's guess only after the first pass, and every later change is kept with its reason as a post hoc revision (labels in `evaluation/labels/own_clips_v0.json`; `CLIMB_LABELS_FILE` overrides the path). `python -m app.tools.export_guesses --data <data> --out <folder>` writes the app's output per clip for `validation/score_own_labels.py`. One climber per install, no accounts, nothing leaves the machine. The data contract is `CONTRACT.md` (version 0.7.0; the app's version, code commit and contract version are shown in Settings, on the Method page and in the PDF footer, and by `GET /api/version`); the front-end design brief is `design/BRIEF.md`.

## Needs

- macOS or Linux with `ffmpeg` and `ffprobe` on the path, and Node 20+ (tests only).
- The pipeline environment `~/venvs/climbanalytics-np232` (Python 3.14, NumPy 2.3.2, D-038). The app never changes it.
- Two detector weight files in `validation/weights/` (gitignored, so **a fresh checkout or a new git worktree does not have them**): `yolov8l-pose.pt` (person boxes for pose, DECISIONS.md D-050) and `yolov8n.pt` (the empty-wall scan). Link them from a checkout that has them before the first upload, or every upload fails at the pose stage:

      mkdir -p validation/weights
      ln -s /path/to/main/checkout/validation/weights/yolov8l-pose.pt validation/weights/
      ln -s /path/to/main/checkout/validation/weights/yolov8n.pt validation/weights/

  `app/start.sh` warns when either file is missing. Without `yolov8l-pose.pt` an upload fails at the pose stage with a message that names the file; without `yolov8n.pt` the empty-wall check shows Unknown (the app does not download it). The ViTPose model is read from the Hugging Face cache (offline, `HF_HUB_OFFLINE=1`).
- Google Chrome for the browser tests.

## Install

The app has its own venv. It reads the packages of the pipeline environment through a `.pth` file (read only, no copy) and adds the server packages:

    python3.14 -m venv ~/venvs/climbanalytics-app
    echo ~/venvs/climbanalytics-np232/lib/python3.14/site-packages > ~/venvs/climbanalytics-app/lib/python3.14/site-packages/np232_readonly.pth
    ~/venvs/climbanalytics-app/bin/pip install -r app/requirements.txt
    cd app/tests/frontend && npm install        # only for the browser tests

## Start (one command)

    app/start.sh

Then open <http://127.0.0.1:8765>. The server serves the front end from `/` and the API from `/api`, on 127.0.0.1 only, so a phone cannot reach it. Options (environment): `PORT`, `CLIMB_APP_DATA`, `OPEN_BROWSER=1`. First use: set Male or Female in Settings (there is no default); uploads are refused until it is set.

Processing: the upload screen shows the file's facts and a time estimate (laptop only) before it starts. A queued or running clip can be cancelled (its files are deleted). Ctrl+C stops the server and the running job. That clip is kept, marked "The app was stopped while this clip was processing", and can be retried.

## Offline and local only (0.10.0, DECISIONS.md D-100)

The app and the pipeline never need the network. Models are read from this computer only (the two weight files above and the ViTPose folder `models--usyd-community--vitpose-plus-large` in the Hugging Face cache, `~/.cache/huggingface/hub` unless `HF_HUB_CACHE` or `HF_HOME` is set); a missing one stops the pose stage with a message that names it, and nothing is downloaded. `app/backend/offline.py` turns off the model libraries' network calls, telemetry and update checks. The server listens on 127.0.0.1 only and refuses requests that name another host or come from another website (403); there is no cross-origin setting.

## Filming guide

`docs/FILMING_GUIDE.md` is the one source. The app shows it once on first use (Upload page) and in full on the Method page. The author has read and approved it (2026-12-28); it is not tested with real users, and none of it has been tested as a rule. It has no filming session list (removed 2026-12-28; the author's own research checklist is not in the repo).

## Where data lives

Everything the app writes is under `app/data/` (gitignored): `settings.json`, `routes.json` and one folder per clip, `clips/c_xxxxxxxx/`, with the uploaded file, `play.mp4`, `thumb.jpg`, `clip.json`, `checks.json`, `measures.json`, `frames.csv`, and `work/` (temporary). Deleting a clip in the app removes its whole folder. Settings that are not code: `app/config/`:
- `checks.json`, `measure_labels.json`;
- `measure_catalogue.json`: each measure's status tag (`status`) and its plain-language text (draft);
- `limits.json`: upload limits 200 MB and 3 min, and the 2 GB free-disk floor (provisional);
- `estimate.json`: the upload time estimate, timed on an Apple M2 only;
- `hold_layer.json`: the hold layer's five settings. All unset, so the layer is off.

- `glossary.json`: the plain words the app uses and what each means (draft), shown on the Method page under "Words used".
- `checks.json` also holds the input warnings' cut-offs (`input_warnings`, provisional): a sideways or upside-down picture, a low frame rate, a small picture, a very short clip, a small climber. They never stop a clip.

To use a different data folder (tests, trials), set `CLIMB_APP_DATA`.

## Back up before an update

    app/backup.sh                       # copies app/data to ~/ClimbAnalytics-backups/app-data-<date-time>/
    app/backup.sh /Volumes/Disk/backups # or to a folder you choose (outside the repo)

It copies the whole data folder (or `$CLIMB_APP_DATA`) to a new dated folder **outside the repo**, checks that the copy has the same number of files and bytes, and never deletes or overwrites anything. It refuses when the target is inside the repo or the data folder, when the dated folder already exists, or when less than 10 GB would stay free on the target disk after the copy (`BACKUP_MIN_FREE_GB` to change; provisional). To restore: stop the app, move `app/data` aside, and copy the backup folder back to `app/data`. Clips processed by an older version keep their results; new checks (such as the 0.3.0 input warnings) appear only on clips processed after the update.

## Tests

    ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend      # back end, synthetic stand-in for the pose model
    cd app/tests/frontend && npm test                                       # front end against the mock API (synthetic)
    cd app/tests/e2e && npm install && npm test                             # real server, real pose model, a 12 s own clip (see its README)
    ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/offline     # network blocked: real model, a 12 s own clip, port 8770 (about 3 min)

Test output and screenshots go outside the repo or under `app/tmp/` (gitignored). No test uses Ego-Exo4D footage.

Performance (not a test): `node perf/perf_run.mjs <base-url> <clip-id>[,<clip-id>] [runs]` in `app/tests/frontend`, against a running server (median review load, first chart, scrubbing frame times and long tasks, tab switch, heap, Clips page, PDF time). PDF layout check: `python app/tests/pdf_check.py <report.pdf> <pages-dir>` (renders with mutool; flags text at the edge or overlapping, and any image).

Interface figures for the write-up: `node figures/make_figures.mjs` in `app/tests/frontend` regenerates `app/tmp/figures/` (gitignored; the repo's hook keeps images out of git) from the mock only (synthetic clips and a test-pattern video, so no real person appears); see the README there.

Accessibility and readability scans (not tests; they print tables, see `OVERNIGHT_REPORT.md`): `node a11y/axe_run.mjs`, `node a11y/keyboard_walk.mjs` and `node a11y/zoom_check.mjs`, run in `app/tests/frontend`; `python a11y/token_contrast.py`, `python a11y/cvd_sim.py` and `python a11y/readability.py` in the same folder. The mock also has a `holds` scenario with hand-written stand-in hold data, for the switched-off hold layer.

## Mock API

`node app/frontend/mock/server.mjs --port 4173` serves the front end with synthetic data (no model, no ffmpeg except for one test pattern).
