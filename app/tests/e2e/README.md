# End-to-end test (real server, real pose model, own footage)

    cd app/tests/e2e && npm install && npm test        # about 8 to 10 minutes: four runs of the 12 s clip

Starts the app with `app/start.sh` under `app/tests/offline/no_network.sh` (network blocked; job 9, D-100) (port 8797, a fresh data folder under `app/tmp/e2e/`), then in Chrome, at 1280 and 390 px wide, light and dark: sets sex in Settings, uploads a 12 s cut of an own clip through the Upload screen, watches Processing until done, opens the review and checks it from the DOM and the data (not by looking at frames), then deletes the clip and checks every file is gone.

The clip: set `E2E_SOURCE_CLIP` to an own video. Default: `footage/test/IMG_2412.MOV` in this checkout or in the main checkout next to it. A 12 s cut is made with `ffmpeg -c copy` into `app/tmp/e2e/` (gitignored). Ego-Exo4D footage is never used. Screenshots go to `$SHOTS_DIR` (default: the OS temp folder), never into the repo.
