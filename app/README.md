# ClimbAnalytics local app

A local web app: upload a climbing clip, watch it process, review the skeleton, centre of mass, hip speed chart, four-state timeline and measures, and download CSV, overlay video or a PDF report. One climber per install, no accounts, nothing leaves the machine. The data contract is `CONTRACT.md` (version 0.2.1); the front-end design brief is `design/BRIEF.md`.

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

## Where data lives

Everything the app writes is under `app/data/` (gitignored): `settings.json`, `routes.json` and one folder per clip, `clips/c_xxxxxxxx/`, with the uploaded file, `play.mp4`, `thumb.jpg`, `clip.json`, `checks.json`, `measures.json`, `frames.csv`, and `work/` (temporary). Deleting a clip in the app removes its whole folder. Settings that are not code: `app/config/`:
- `checks.json`, `measure_labels.json`;
- `measure_catalogue.json`: each measure's status tag (`status`) and its plain-language text (draft);
- `limits.json`: upload limits 200 MB and 3 min, and the 2 GB free-disk floor (provisional);
- `estimate.json`: the upload time estimate, timed on an Apple M2 only;
- `hold_layer.json`: the hold layer's five settings. All unset, so the layer is off.

To use a different data folder (tests, trials), set `CLIMB_APP_DATA`.

## Tests

    ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend      # back end, synthetic stand-in for the pose model
    cd app/tests/frontend && npm test                                       # front end against the mock API (synthetic)
    cd app/tests/e2e && npm install && npm test                             # real server, real pose model, a 12 s own clip (see its README)

Test output and screenshots go outside the repo or under `app/tmp/` (gitignored). No test uses Ego-Exo4D footage.

Accessibility and readability scans (not tests; they print tables, see `OVERNIGHT_REPORT.md`): `node a11y/axe_run.mjs`, `node a11y/keyboard_walk.mjs` and `node a11y/zoom_check.mjs`, run in `app/tests/frontend`; `python a11y/token_contrast.py`, `python a11y/cvd_sim.py` and `python a11y/readability.py` in the same folder. The mock also has a `holds` scenario with hand-written stand-in hold data, for the switched-off hold layer.

## Mock API

`node app/frontend/mock/server.mjs --port 4173` serves the front end with synthetic data (no model, no ffmpeg except for one test pattern).
