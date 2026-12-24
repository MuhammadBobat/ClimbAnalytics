# ClimbAnalytics local app

A local web app: upload a climbing clip, watch it process, review the skeleton, centre of mass, speed chart, four-state timeline and measures. One climber per install, no accounts, nothing leaves the machine. The data contract is `CONTRACT.md` (version 0.1.1); the front-end design brief is `design/BRIEF.md`.

## Needs

- macOS or Linux with `ffmpeg` and `ffprobe` on the path, and Node 20+ (tests only).
- The pipeline environment `~/venvs/climbanalytics-np232` (Python 3.14, NumPy 2.3.2, D-038). The app never changes it.
- Two detector weight files in `validation/weights/` (gitignored, so **a fresh checkout or a new git worktree does not have them**): `yolov8l-pose.pt` (person boxes for pose, DECISIONS.md D-050) and `yolov8n.pt` (the empty-wall scan). Link them from a checkout that has them before the first upload, or every upload fails at the pose stage:

      mkdir -p validation/weights
      ln -s /path/to/main/checkout/validation/weights/yolov8l-pose.pt validation/weights/
      ln -s /path/to/main/checkout/validation/weights/yolov8n.pt validation/weights/

  `app/start.sh` warns when either file is missing. The ViTPose model is read from the Hugging Face cache (offline, `HF_HUB_OFFLINE=1`).
- Google Chrome for the browser tests.

## Install

The app has its own venv. It reads the packages of the pipeline environment through a `.pth` file (read only, no copy) and adds the server packages:

    python3.14 -m venv ~/venvs/climbanalytics-app
    echo ~/venvs/climbanalytics-np232/lib/python3.14/site-packages > ~/venvs/climbanalytics-app/lib/python3.14/site-packages/np232_readonly.pth
    ~/venvs/climbanalytics-app/bin/pip install -r app/requirements.txt
    cd app/tests/frontend && npm install        # only for the browser tests

## Start (one command)

    app/start.sh

Then open <http://127.0.0.1:8765>. The server serves the front end from `/` and the API from `/api`, on 127.0.0.1 only. Options (environment): `PORT`, `CLIMB_APP_DATA`, `OPEN_BROWSER=1`. First use: set Male or Female in Settings (there is no default); uploads are refused until it is set.

## Where data lives

Everything the app writes is under `app/data/` (gitignored): `settings.json`, `routes.json` and one folder per clip, `clips/c_xxxxxxxx/`, with the uploaded file, `play.mp4`, `thumb.jpg`, `clip.json`, `checks.json`, `measures.json`, `frames.csv`, and `work/` (temporary). Deleting a clip in the app removes its whole folder. Settings that are not code: `app/config/` (`checks.json`, `measure_labels.json`, `measure_catalogue.json`; each measure's status tag is the `status` field of its catalogue entry).

## Tests

    ~/venvs/climbanalytics-app/bin/python -m pytest app/tests/backend      # back end, synthetic stand-in for the pose model
    cd app/tests/frontend && npm test                                       # front end against the mock API (synthetic)
    cd app/tests/e2e && npm install && npm test                             # real server, real pose model, a 12 s own clip (see its README)

Test output and screenshots go outside the repo or under `app/tmp/` (gitignored). No test uses Ego-Exo4D footage.

## Mock API

`node app/frontend/mock/server.mjs --port 4173` serves the front end with synthetic data (no model, no ffmpeg except for one test pattern).
