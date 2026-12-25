# Second overnight report: app, 2026-12-25 to 26

Branch `app-overnight` (worktree `../ClimbAnalytics-app-overnight`). Machine for every figure here unless a line says otherwise: Apple M2, 8 cores, 8 GB RAM, macOS (Darwin 25.6.0). Decisions made without asking are drafted in `app/OVERNIGHT_DECISIONS_DRAFT.md` (OD-14 onwards), not in `DECISIONS.md`. References: only those in `app/REFERENCES_VERIFIED.md`; anything else is marked unverified.

## How I read the brief

- **"This worktree"**: the session opened in the main checkout (branch `main`). The brief says to work on branch `app-overnight`, which already has its own worktree, so all work is in `../ClimbAnalytics-app-overnight`. The main checkout was not changed (its untracked files are other work and were left alone).
- **The author's server on 8765 runs from this worktree's code.** Its working folder is `ClimbAnalytics-app-overnight`, and its data folder is `CLIMB_APP_DATA=ClimbAnalytics-app/app/data` (read from the process environment, nothing opened). Python modules load at start, so back-end changes reach it only after a restart, which I did not do. Front-end files and some config files are read from disk on each request (front end served with `Cache-Control: no-cache`), so **the author's browser sees front-end changes on reload**. I kept every commit in a working state. A second, stopped (state T) uvicorn on 8765 from 21:12 was also left alone.
- **"The author's real data folder"** (phase 7) = `ClimbAnalytics-app/app/data`, the folder the 8765 server uses. It is copied, never written.
- **Own clips** = `footage/test/IMG_2412, 2416, 2417, 2419, 2420.MOV` in the main checkout (read only; cuts and copies go in the session scratchpad).
- **Ports**: my servers use 8770 and up; the e2e suite uses its own 8797.
- **Branches**: no branch was created. The phase 0c dry run used a detached throwaway worktree (`git worktree add --detach`), removed after.

## Phase 0. Branches and merge clean-up

**a) Branches and worktrees (report only, 2026-12-25 00:30 UK).** "Merged" = the branch tip is an ancestor (`git merge-base --is-ancestor`, same answer as `git branch --merged`).

| Branch | Tip | Worktree | In app-build | In main |
|---|---|---|---|---|
| main | e919e78 | `ClimbAnalytics` (main checkout; untracked files of other work, untouched) | no | yes |
| app-build | f31e1c7 then dcb7202 (0b) | `ClimbAnalytics-app` (clean; holds the author's `app/data`, gitignored) | yes | no |
| app-backend | e29ae98 | `ClimbAnalytics-app-backend` (untracked `training/checkpoints`, `training/weights`, `validation/weights`) | yes | no |
| app-frontend | 71f8a0c | `ClimbAnalytics-app-frontend` (clean) | yes | no |
| app-overnight | dcb7202 at the start | `ClimbAnalytics-app-overnight` (this one) | yes after 0b | no |
| spike/blazepose-z | cdf40f2 | none | no | no |
| remote only: origin/classifier-4.1 | | none | not checked | not checked |

**b) Fast-forward.** The app-build worktree was clean and app-build (f31e1c7) was an ancestor of app-overnight (dcb7202, 12 commits ahead). Suites on dcb7202, before any change of this run: back end **34/34** (9.0 s), front end on the mock **32/32** (3 min 46 s), real end to end **5/5** (8 min 28 s; plugged in, 80%, load 2.96 at start). Then `git merge --ff-only app-overnight` in `ClimbAnalytics-app`: app-build is now **dcb7202**. Its `app/data` (gitignored) was not touched.

**c) Dry run for main.** Throwaway detached worktree from main (e919e78) in the session scratchpad; `git merge --no-commit --no-ff app-build`: **"Automatic merge went well", no conflicts.** 131 files added, 1 changed: `.gitignore` (the one file outside `app/`; it gains the app's ignore lines: `app/data/`, `app/tmp/`, `node_modules/`, video files under `app/`). Aborted, worktree removed and pruned. Main and its checkout were not touched.

**d) Could be removed, for the author to approve (nothing deleted):** branches `app-backend` and `app-frontend` (fully in app-build) and their worktrees `ClimbAnalytics-app-backend` and `ClimbAnalytics-app-frontend`. Note: the app-backend worktree holds untracked `training/checkpoints`, `training/weights` and `validation/weights`; check whether they are links or the only copy before removing it (`git worktree remove` refuses while untracked files are there, `--force` would delete them).

**Also done in phase 0:** `app/REFERENCES_VERIFIED.md` written as given. Earlier text corrected: `OVERNIGHT_REPORT.md` (WCAG, Machado, Kincaid, Nielsen and Wharton now point at the verified list; the tritanopia column of the colour table is withdrawn, since the verified reference does not cover tritan types) and `OVERNIGHT_DECISIONS_DRAFT.md` (OD-11 "all three types" now "protan and deutan"). `a11y/cvd_sim.py` no longer computes tritanopia; `readability.py` and `zoom_check.mjs` cite the verified list (1.4.10 is marked as outside its list of criteria).

## Phase 1. Text fixes from the PDF review

**Done** (OD-15 to OD-18; contract 0.3.0, additive):
- "Time fully still" is now **"Time with little movement"**, and its main sentence says "moved little compared with the rest of this clip". The other three shares say "moved more than usual for this clip". Units read "share of judged moments" and "share of the whole clip".
- **Average hip speed and Hip distance per second share one row.** Checked first on four earlier real outputs (scratch folders of the previous run, IMG_2416 cuts and copies, Apple M2): the two agree to three decimals and differ in the fourth (for example 0.53992 and 0.53984), from timestamp rounding. So the text says "almost exactly", and the row shows "Hip distance per second: the same at this precision", or the second value if it ever differs at the shown precision. Both stay in `measures.json`, the CSV and the API.
- **Zero note** "This did not happen in this clip." beside a value of exactly 0 (five time shares, three pause measures). Seen in a real-clip PDF: "Time with only the hips moving" and all three pause rows were 0 in that clip.
- **No "the author"** in user-facing text ("This text is a draft."; "footage filmed for this app"; "assumptions made for this app").
- **Groups:** Time shares, Hip speed, Pauses, each with one shared explanation (2 to 3 sentences, each with its DECISIONS.md refs) on the Method page and in the PDF; the review panel's measure list has the same group headings.
- **Glossary** `app/config/glossary.json`, shown on the Method page under "Words used". The video label "CoM" now reads "Centre of mass"; "your balance point" is gone from the upload notice; the route page used technical labels ("Pelvis speed, median") and now uses the plain ones.
- **Wording lint test** `app/tests/backend/test_wording_lint.py`: scans 845 user-facing strings (catalogue and glossary plain fields, front-end literals, back-end messages and PDF text) for jargon, the D-010 / D-015 words and each glossary term's "avoid" list. One extra test pins the timeline lane names to the glossary. The first run found one hit, in the glossary's own text ("fully still"), now reworded.
- **Draft names for the four timeline states** (OD-17, DRAFT for the author): Little movement; Only hips moving; Only a hand or foot moving; Hips and a hand or foot moving; Could not judge. Used on the timeline and listed on the Method page under "Timeline names", tagged Draft.
- **Version display:** `GET /api/version` (app 0.3.0, contract 0.3.0, git commit of the running checkout with "+changes" if `app/` is dirty, pipeline preset `yolov8l-pose-gate0.5`). Shown in Settings ("About this app"), on the Method page ("Version") and in the PDF footer, with the preset and commit the clip itself was processed with.

**Checked:** back end 36/36 (the lint test and the version endpoint included); front end: 3 tests pinned the old layout (one row per measure, per-measure "cannot say" on the Method page) and were updated to the groups and the shared row, then pass. Driven in Chrome on the mock (port 8770, 1280 x 900, light): review, About tab, Method (Measures, Words used, Version), Settings; no console errors. Interface screenshots only.

**Note on the author's running server:** it serves these front-end files on reload with its 0.2.1 back end. The new front end then shows "Not available" for the version rows and "This server sends no glossary" on Words used; the catalogue groups and wording come through, because the old back end reads the catalogue file from disk. This combination is tested in phase 7.

## Phase 2. PDF rebuild

**Done** (OD-19): `backend/pdf_report.py` rebuilt, charts in `backend/pdf_charts.py`.
- **Front page:** clip name, length, frames, picture size, dates; "Warnings: N" with each warning's text (or "Warnings: none"); three headline numbers (typical hip speed, pauses with total time, time the app could not judge) with their status tags; page pointers to the charts and the full table.
- **Charts page (vector, from `frames.csv`):** (a) hip speed over time, pauses as grey bands with diagonal hatching, numbered above, with a legend; (b) the timeline as one labelled lane per state (draft names), "Could not judge" hollow and hatched. Each has a caption ending in "Data table: page N" (two-pass build, so N is real) and a one-sentence summary from existing measures only.
- **Then** all measures (groups, merged hip row, zero notes) and the input checks; what each measure means (one explanation per group); method and limits; and the appendix **"Chart data"** with Table A1 (hip speed in 5 s bins: frames with a value, median, lowest, highest, seconds in a pause) and Table A2 (seconds in each state per 5 s bin).
- **Colours** checked by simulation (Machado et al. 2009, reference 2; protan and deutan only, severity 1.0; `a11y/cvd_sim.py --pdf`): smallest CIE76 ΔE between lane colours 20.7 (protan) and 17.9 (deutan); line against pause fill 68 or more. Colour is never the only cue (lane position, labels, hatching, numbers). No ΔE level is claimed as "safe".
- **Not tagged.** reportlab 5.2.0 cannot write a tagged PDF (no structure-tree support). The PDF says so in its method notes; the chart data is in tables. The written-evaluation slot stays hidden.

**Checked** (Apple M2) with the new `app/tests/pdf_check.py` on three real-clip folders copied from the previous run's scratch outputs (IMG_2416 12 s cut with one pause; a 6 s portrait copy with no pause and zero shares; a synthetic no-climber clip): every page rendered with mutool and looked at, text extracted with pypdf, layout boxes checked. **First look found two faults:** the one-line footer ran into "Page N", and a 0.3% share was written "0%". Fixed (two-line footer; "less than 1%"); numeric table headers now align over their numbers; the hip summary was two sentences and is now one. After the fixes: 6 pages each, **0 images, no clipped or overlapping text** in all three. The checker flagged both faults in a deliberately broken test PDF, so it does detect them. Build time 0.40 to 0.55 s per report. Back end 36/36 (the PDF tests now also check the front page, both figure captions with page pointers and the appendix tables). The same check on the five own clips run through the real app is in phase 4.

## Phase 3. On-screen chart tables

**Done.** Under each chart (review: hip speed and timeline; route page: the attempts chart and the compare chart) a small, low-emphasis **"Data table"** button with a tiny table icon (12 px text, `--ink-muted`). Click (or Enter or Space) opens the table below the chart; again closes it. It is a real `<button>` with `aria-expanded` and `aria-controls`; its accessible name is "Data table: <chart name>", which contains the visible text. Only the table is hidden while closed; the button itself is never `display:none`. The table gives the chart's data in **5 s bins, the same bins as the PDF appendix** (hip speed: frames with a value, middle, lowest, highest, seconds in a pause; timeline: seconds in each kind of moment). It replaces phase 7's "Show as a table" disclosure, which listed the nearest-frame value every 1 s (OD-20).

**The table is there first for screen-reader and keyboard users:** a chart drawn as a picture gives them nothing, and the table carries the same data as text (W3C WAI complex images, reference 5; WCAG 2.2 1.1.1, reference 1). Sighted mouse users can use it too, but it is kept small so it does not compete with the chart.

**Checked** (Chrome, mock, 1280 x 900, Apple M2):
- New script `a11y/datatable_check.mjs`, keyboard only, light and dark, 3 buttons x 2 themes: each reached by Tab, focus ring drawn, **87 x 24 CSS px**, text contrast **6.43:1 (light) and 7.75:1 (dark)** against its panel, display `inline-flex` before, while open and after closing; Enter opened the table below the button (3 rows for the 12 s mock clip), Space closed it, focus stayed on the button. **All pass.**
- axe-core (WCAG 2.0 to 2.2 A and AA tags): **0 violations in 40 scans** (20 screens and states x light and dark), including the review with both tables open and the new Method sections (Measures, Words used, Version).
- Front end 32/32. Interface screenshot looked at: the button sits under the chart's legend and does not draw the eye.


## Phase 4. Input warnings

**Done** (OD-21): five new input checks, never blocking, written after the pose step (`backend/input_warnings.py`, wired into `run_clip.process_clip`): **Picture upright** (from the torso's direction in the pose data, with the rotation tag and picture shape stated beside it), **Frame rate**, **Picture size**, **Clip length**, **Climber size**. Cut-offs are provisional, in `app/config/checks.json` under `input_warnings`: 45° from upright, 24 fps, 864 px short side, 5 s, 0.28 of the picture's long side. Each warning says what was found, why it matters and what to do. They show as banners in the review, in the About tab's check list, in the Clips list's warning count, on the PDF front page and in its checks table, and in CONTRACT.md section 6 (0.3.0). The mock has the new rows too (one sideways warning on its warning clip).

**Run** (Apple M2, 8 GB, plugged in; real server on a scratch data folder, frozen export of 643c7b7, then the worktree code for the browser check). Upload to done: IMG_2412 227 s, IMG_2416 251 s, IMG_2417 278 s, IMG_2419 229 s, IMG_2420 575 s; each rotated 12 s cut 93 to 109 s. Raw results: `input_warnings_results.json` in the session scratch folder (not committed).

| Clip | Picture | Torso from upright | Climber share | Result |
|---|---|---|---|---|
| IMG_2412 | 1080 x 1920, tag 90° | −8.0° | 0.383 | no warning |
| IMG_2416 | 1080 x 1920, tag 90° | −6.3° | 0.348 | no warning |
| IMG_2417 | 1080 x 1920, tag 90° | −13.5° | 0.410 | no warning |
| IMG_2419 | 1080 x 1920, tag 90° | −0.6° | 0.381 | no warning |
| IMG_2420 | 1080 x 1920, tag 90° | −22.6° | 0.487 | no warning |
| 12 s cut, 0° (tag kept) | 1080 x 1920, tag 90° | −6.2° | 0.371 | no warning |
| 12 s cut, 90° | 1920 x 1080, no tag | 84.5° | 0.368 | **sideways warning** |
| 12 s cut, 180° | 1080 x 1920, no tag | 174.5° | 0.370 | **upside-down warning** |
| 12 s cut, 270° | 1920 x 1080, no tag | −96.2° | 0.374 | **sideways warning** |

- **All three rotations detected; no false alarm on the five own clips** (largest angle 22.6°, against 45°). The 180° copy is the one a shape or tag check would miss: same shape as the upright clip, no tag.
- The pose model still found the climber in every frame of every rotated copy. The 180° copy had 33 frames the app could not judge, against 1 in the upright cut; the 90° and 270° copies had 1 each.
- **Not shown by this run:** the frame-rate, picture-size, clip-length and climber-size cut-offs never fired on the own clips (all are about 30 fps, 1080 px, 12 s or longer, climber 0.35 or more), so they are untested on real low-quality footage. Only the synthetic back-end test clip (10 fps, 160 px) shows that two of them fire. One person, one wall, one phone.
- **Wording fix during the phase:** the first text said "body points are found less often on a sideways person". The 90° copy did not show that, so all four warnings now say only "The app was tried only on ..., so the results for this clip are less certain".

**Checked:**
- Back end 36/36. Two tests updated for the new rows: the main-flow test now pins the five ids and results, and the PDF test counts warnings from the API. Front end 32/32; the F3 count of the warning clip went from 2 to 3. Wording lint: no hits.
- Driven in Chrome on the worktree code (port 8772) after a fresh upload of the 90° cut: the Clips row says "1 warning"; one "Picture upright" banner above the video, with the full text; the About tab lists all nine checks; the PDF front page shows "Warnings: 1" with the text. No console errors.
- `pdf_check.py` on the five own clips' reports: **IMG_2417 and IMG_2420 failed** because pause number 1 overlapped the chart's unit label when a pause starts near 0 s. Fixed by moving the unit label up (`pdf_charts.py`). After the fix all six reports (five own clips and the 90° cut) had 6 or 7 pages, 0 images and no layout problem.
- Also fixed: the PDF footer showed the clip's code version without "+changes" while the app's showed it. Both now use the same helper.
- The rotated copies and their clips were deleted after the run and never committed.

## Phase 5. Browser performance

**Machine:** Apple M2 (8 cores), 8 GB RAM, macOS 25.6.0, on mains power (battery 80%, not charging), load average about 2. Chrome 159.0.8154.113, headless, 1280 x 900, through Playwright with the DevTools protocol. Server: the worktree code on port 8772, scratch data. Each run uses a fresh browser context, so the cache starts empty. The script is `app/tests/frontend/perf/perf_run.mjs`. It is not a test; it prints the medians, and the raw runs are in the session scratch folder. **5 runs per clip; the numbers below are medians of the second batch.** The first batch had the same medians, apart from the tab timing, which was then measured differently (below).

| | IMG_2420 (80.7 s, 2421 frames) | IMG_2412 (23.9 s, 718 frames) |
|---|---|---|
| Review page load (navigation start to measure list on screen) | 237 ms | 120 ms |
| First chart drawn | 250 ms | 131 ms |
| Scrubbing, 3 s pointer drag: frame time median / 95th percentile | 16.7 / 16.8 ms | 16.7 / 16.8 ms |
| Frames over 50 ms; long tasks (over 50 ms) during the drag | 0; 0 | 0; 0 |
| Tab switch (click to the frame after the next paint) | 32.5 ms | 32.5 ms |
| JS heap after the drag | 7.3 MB | 5.2 MB |
| PDF made by the server (request to last byte) | 117 ms | 72 ms |

- **Clips page with 50 entries:** 5 real clips plus 45 synthetic list entries (clip.json and thumbnail only, removed after). Navigation start to all 50 rows on screen: median **56 ms** (53 to 58).
- **Memory over time:** 10 round trips between the Clips list and the IMG_2420 review, with the heap measured after forced garbage collection: 2.01, 2.17 and 2.24 MB after 0, 5 and 10 trips. DOM nodes stayed at 532. No clear leak.
- **Tab timing note:** in the first batch, tab switches read about 50 ms. That figure included Playwright's own round trips. Measured inside the page it is 32.5 ms, which is two 60 Hz frames: the switch is done within the next paint.
- The first review load of each batch was slower (355 ms against 236 ms on IMG_2420): it is the server's first read of that clip's frames.
- **Result: nothing to fix.** No long tasks, scrubbing at the display's frame rate, every page under 0.25 s.
- **What this cannot show:** a headless browser on a fast laptop. There is no CPU throttling and no slower machine or phone; the pointer drag is synthetic. The 60 Hz frame cap means smoothness above 60 fps is not measured.
