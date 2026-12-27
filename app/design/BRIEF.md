# Front-end brief (read first)

This folder is the design target for the ClimbAnalytics local web app. It is a brief, not code to ship.

## What is here
- `tokens.json`: colours (light default, dark option), fonts, spacing.
- `components/bundle.css`: all component styles (`ca-*` classes for the interface, `v-*` for the data and overlay layer). `components/<Name>/README.md` says how each is used; `preview.html` shows it.
- `DESIGN_SYSTEM_README.md`: rules (themes, responsive layout, screens and patterns, states, written feedback).
- `screens/*.html`: the 12 target screens as standalone pages with placeholder values in [square brackets]. Open them in a browser to see the target. Nine desktop (Main = Upload, Clips, Processing, RouteCheck, Review, RoutePage, Method, Settings, States) and three phone screens. The dark toggle is the half-moon button.

## Rules for the front end
- Light theme is the default; dark is a toggle. Phone layout uses the bottom tab bar (Clips, Routes, Method, Settings). Upload is a button on Clips.
- Placeholders in [square brackets] are replaced by real values from the data contract. Never invent a number or a label. If a value does not exist yet, show "Not available" with the not-available tag.
- Every measure shows a status tag (Available, Exploratory, Reference, Not available). The tags are temporary and will be removed later, so keep them in one place in the code.
- The short written lines on the review screen are placeholders and may change. Do not build text generation. Behaviour interpretation and feedback are not built yet.
- Input checks never block: no empty wall at the start, a second person, no climber found and moving camera are all warnings. Stop only if the file cannot be read.
- Settings has a required sex field (Male or Female). Route grade is an optional number V0 to V15, a label only, never an input to any measure.
- Ego-Exo4D footage must never be used in the app, in tests, in fixtures or in screenshots.
- Fonts (Space Grotesk, Inter, IBM Plex Mono) come from Google Fonts in the mocks. For the app, vendor the font files locally so it works offline.
- The heatmap on the review screen is a placeholder for a colour ramp. Do not build a heatmap measure unless told to.
