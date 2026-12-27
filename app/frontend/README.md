# Front end (vanilla JS, no build step)

Served as static files by the real server from `/` (the API is at `/api`). Hash routes: `#/clips`, `#/upload`, `#/clips/<id>`, `#/routes`, `#/routes/<id>`, `#/method`, `#/settings`.

- API address: one setting, `config.js` (`apiBase`, default `/api`). No code changes are needed to swap the mock for the real server.
- Status tags (Available, Exploratory, Reference, Not available) live only in `js/tags.js`. Set `SHOW_STATUS_TAGS = false` to remove them everywhere.
- Fonts are vendored in `fonts/` (SIL OFL licences beside them), so it works offline.
- `css/bundle.css` is a copy of `app/design/components/bundle.css` without the Google Fonts import.

## Mock API (synthetic data)

    node app/frontend/mock/server.mjs --port 4173 [--scenario seeded|empty|nosex]

Implements CONTRACT section 8 and serves this front end. All clips are `"source": "synthetic"`. The sample video is made with ffmpeg into `app/tmp/mock/` (git-ignored) on first start.

## Tests

    cd app/tests/frontend && npm install && npm test

Needs Google Chrome (H.264 video). Screenshots are written to `$SHOTS_DIR` (default: the OS temp folder), never into the repo.

## Clip review panel

The right panel has the CSV, Overlay video and PDF buttons in a row at the top, then four tabs (Measures, Layers, About this clip, Export), one visible at a time. On a screen 1024 px or wider the panel is exactly as tall as the video-and-chart column and a long tab scrolls inside it; below that it sits under the charts at a fixed height of 560 px. Switching tabs never changes the page height. Styles: the `.rv-*` and `.ca-switch` rules at the end of `css/theme.css`.
