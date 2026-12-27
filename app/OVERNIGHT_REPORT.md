# Overnight report: app build, 2026-12-24 to 25

Branch `app-overnight` (worktree `../ClimbAnalytics-app-overnight`), made from `app-build` at f31e1c7. Not merged. Machine: Apple M2, 8 cores, 8 GB RAM, macOS (Darwin 25.6.0). Decisions made without asking are drafted in `app/OVERNIGHT_DECISIONS_DRAFT.md` (OD-n), not in `DECISIONS.md`.

## Summary (one screen)

**Done.** All ten phases ran; every phase passed its own checks by 23:44 UK time on 2026-12-24 (deadline 09:00). Final suites on the final code (Apple M2): back end **34/34**, front end on the mock **32/32**, real end to end **5/5**; axe-core **0 violations in 32 scans**. Branch `app-overnight`, not merged. Commits ac73464 to the last report commit.
- **0. Timing:** 4 counted runs plus a long check run, plugged in. Pose 3.69 to 4.57 frames/s. Estimate in `config/estimate.json` (high bound widened after IMG_2420).
- **1. Export tab:** export buttons moved into the Export tab.
- **2. Tidy-up:** status merged into the catalogue.
- **3. Cancel and limits:** real cancel, tested on the real app (pose stopped, files gone). Limits 200 MB and 3 min, provisional. Upload confirmation with the estimate.
- **4. Plain text:** for 14 measures; no sentence dropped.
- **5. PDF:** 4 pages, no images, slots hidden; checked by text extraction and by rendering.
- **6. Hold layer:** plumbing, switched off: the five parameters are unset and shown as unset.
- **7. Accessibility:** fixes made. Found by tool and by manual walk are listed apart. Not a claim that the app is accessible.
- **8. Usability:** expert review, not a user study; 2 high-severity problems fixed. FK grade 5.1 overall.
- **9. Robustness:** 18 cases. Fixed: a damaged file finishing silently, wrong messages on server stop, an orphan pose process after Ctrl+C, no low-disk check, and a silent internet download of a missing weight file.
- **10. Final:** README updated.

**Decided and logged** (drafts in `OVERNIGHT_DECISIONS_DRAFT.md`, not in DECISIONS.md):
- OD-1 how I read the brief;
- OD-2 to OD-4 export and tidy-up;
- OD-5 cancel;
- OD-6 limits (provisional);
- OD-7 estimate;
- OD-8 plain text;
- OD-9 PDF;
- OD-10 hold layer off;
- OD-11 accessibility (control edges use `--ink-faint`, tokens unchanged);
- OD-12 usability fixes;
- OD-13 robustness: `frames_read` check with a 2% margin, 2 GB disk floor, shut-down handling, no auto-download.

Contract now 0.2.1.

**Needs me:**
1. Read OD-1 to OD-13 and log the ones you keep in DECISIONS.md. The plain-language text (phase 4) is a draft for you to edit, with each sentence's refs in `sentence_refs`.
2. Confirm or change the provisional values: limits 200 MB and 3 min, disk floor 2 GB, the M2-only estimate. And the hold layer's five parameters, when you want it on.
3. Design calls I did not make:
   - a warning for a sideways picture;
   - phone access (the server listens on 127.0.0.1 only);
   - plain names for the four timeline states (D-003);
   - search on Clips and comparing outside routes.

## How I read the brief

- **Power:** the brief says the laptop is plugged in. At 21:49 it was **on battery (24%, about 1 h 20 min left)**. I tried a notification, but it was not delivered (Remote Control off). Every timing run records its power state. Timings taken on battery are labelled as such.
- **Phase 0 "longer clip":** the full IMG_2416 (917 frames), the same clip as the 12 s cut. **Clean period:** 1-minute load below 5.0 at the start of each run (OD-1).
- Separate data folder: the server already reads `CLIMB_APP_DATA`. All runs tonight use folders under the session scratchpad or `app/tmp/`, never `app/data/`.
- Weights: `validation/weights/yolov8l-pose.pt` and `yolov8n.pt` are symlinked (untracked) from the main checkout.
- Footage: only `footage/test/IMG_24xx.MOV` (the five own clips) and cuts made from them in the scratchpad.

- Another app server was already running on port 8765 (from the `ClimbAnalytics-app` worktree, started before this session, idle). I left it alone. My servers use ports 8790 and up.

## Phase 0. Clean timing run

**Done.** Real server (`app/start.sh`), separate data folder in the scratchpad, sex male, one job at a time. The driver script uploads through `POST /api/clips`, polls until done, and records `clip.json` timings, load average and power (`pmset`) before and after each run. Script and raw results: session scratchpad `p0/timing_run.py` and `p0/results.json`. They are outside the repo; the numbers are copied below.

**What went wrong first (my error, logged):** the first attempt (21:53) ran on the worktree while I was editing it. Phase 2 removed `measure_status.json`, and the running server still had the old code, which reads that file in the measures stage. The run's measures stage failed, so the run is not counted (its pose stage, 89.7 s for 362 frames, was on battery). From then on the timing server ran from a frozen export of commit 499859e in the scratchpad (`git archive`; `software.git_commit` in those clips is therefore empty). No code or config change could reach it.

**Machine and conditions (all four counted runs):** Apple M2, 8 GB, **plugged in and charging** (the charger was connected at about 21:55; battery 24 to 28%). The 1-minute load at each start was 4.64, 4.46, 4.30 and 2.95. The driver waits for a load below 5.0, which took 0 to 45 s. Nothing else heavy ran: the top processes before each run were WindowServer, VS Code and Malwarebytes, each under 5% CPU. The author's idle server on 8765 was up throughout.

| Run (finished, UTC) | Clip | Frames | Checks s | Pose s | Pose frames/s | Measures s | Server total s | Upload to done s |
|---|---|---|---|---|---|---|---|---|
| 1 (21:59:57) | IMG_2416, 12 s cut | 362 | 19.38 | 98.02 | 3.693 | 5.36 | 122.76 | 124.18 |
| 2 (22:04:21) | IMG_2416, full | 917 | 19.40 | 200.69 | 4.569 | 13.33 | 233.42 | 233.61 |
| 3 (22:07:01) | IMG_2416, 12 s cut | 362 | 15.87 | 92.34 | 3.920 | 5.52 | 113.73 | 114.89 |
| 4 (22:11:11) | IMG_2416, full | 917 | 21.20 | 215.24 | 4.260 | 13.22 | 249.66 | 250.18 |

Resolution of all runs: 1080 x 1920 upright (stored 1920 x 1080, HEVC, rotated). Spread: cut total 113.7 to 122.8 s (8% apart), pose 3.69 to 3.92 frames/s. Full total 233.4 to 249.7 s (7% apart), pose 4.26 to 4.57 frames/s. Pose frames per second is lower on the short cut because the fixed cost of loading both models sits inside the pose stage (BACKEND_NOTES, known limits).

**Check run on a long clip (5th run, 22:22:49 UTC, same conditions, plugged in, load 2.84 at start):** IMG_2420, 2421 frames, 1080 x 1920: checks 33.91 s, pose 547.09 s (4.425 frames/s), measures 29.58 s, server total 610.58 s, upload to done 611.26 s. One run only, so no spread for this clip. Checks and measures grow with clip length too, so the "fixed" part is not truly fixed.

**Estimate built (`app/config/estimate.json`, provisional):** total = fixed + per-frame x frame count. Low line 35.6 s + 0.21566 s/frame (through the faster run of each IMG_2416 pair). High line: the first fit through the slower runs (40.0 s + 0.22865 s/frame) gave 593.6 s for IMG_2420, **below** the real 610.58 s. So I widened it to 35.9 s + 0.24 s/frame, the smallest line at or above all five runs (616.9 s for IMG_2420). Every timed run now falls inside its range (checked by script). Shown rounded outward to 10 s, labelled "estimate", with "This laptop only (Apple M2, plugged in)". A clip at another resolution gets an added note that only 1080 x 1920 was timed. It is built from frame count and resolution from ffprobe, not file size (OD-2). **Open:** one resolution, five runs, one long run. Other laptops will differ.


## Phase 1. Export tab

**Done (ac73464).** The CSV, overlay video and PDF buttons moved from the row above the tabs into the Export tab. Each sits in a row with its description, and the description is linked to the button (`aria-describedby`). The PDF stayed switched off with its note until phase 5. **Checked:** front-end tests f5 and f11 (new test: "buttons sit in the Export tab next to their descriptions") and the e2e test, which clicks the Export tab before downloading the CSV. **Open:** none.

## Phase 2. Tidy-up

**Done (499859e).** `measure_status.json` is merged into `measure_catalogue.json` (a `status` on each measure) and removed. The server and the Method page read the status from the catalogue. A running clip's "Cancel and delete" said it could not be cancelled yet; phase 3 replaced this. The README says a fresh checkout needs both weights linked (`yolov8l-pose.pt`, `yolov8n.pt`), with the `ln -s` commands; `start.sh` also warns when `yolov8n.pt` is missing. **Checked:** back end 24 passed at that commit. **Found later:** the front-end suite was not run at this commit because its node modules were not installed in the new worktree. When run in phase 3, one test (F8, Method page design classes) failed because of this phase: the grey "Not available" tag no longer appears on a measure panel, since no catalogue measure has that status. The test now also checks the Reliability tags section, where that tag appears.

## Phase 3. Real cancel and upload limits

**Done (85ff69f back end, 23b2474 front end; contract 0.1.3).**
- `POST /api/clips/{id}/cancel`: a queued clip is removed. For a running clip, the job's subprocesses (pose, helpers) run in their own process group and are stopped (SIGTERM, then SIGKILL after 3 s); the worker deletes the clip's folder. On restart, leftover processes of clips that were running are killed (`cancel.kill_strays`).
- Limits (`config/limits.json`, `"provisional": true`): **200 MB and 3 min**, from metadata only (OD-6). A clip over a limit is refused with a message that names it.
- `POST /api/clips/probe` reads the file's facts before upload. The front end now shows a "Ready to process" panel: size, length, frames, picture size, and the phase 0 estimate ("About 1 min 50 s to 2 min 10 s (estimate)", "This laptop only (Apple M2, plugged in)"). A file that is not a video is refused at this step.

**Checked:**
- Back-end tests for cancel (a real subprocess is stopped), queued cancel, limits, probe and the estimate.
- Front-end f3 and f4.
- e2e (it now goes through the confirmation panel).
- Real app in the browser (scratch data folder, port 8791, Apple M2, plugged in): uploaded the 12 s cut and cancelled during pose. There was 1 pose process before and 0 after, the clip folder was gone, the API answered 404 for that clip, and the browser was back on Clips in 0.2 s. A second upload ran to the end: 110 s from upload to review in the browser, at the low end of the shown 1 min 50 s to 2 min 10 s.

**Failed and fixed:** the limits test copied a config folder that an earlier step of the same test had already patched (test bug).

**Open:**
- Limits are provisional.
- An upload sent by `curl` past the browser's check is written to disk once before it is refused (framework buffering, OD-6).

## Phase 4. Plain-language text

**Done (85ff69f; contract 0.1.4).** All 14 measures now have `label`, `what_it_is`, `why_you_might_care`, `cannot_say`, `decision_refs` and per-sentence `sentence_refs`. The old wording is kept under `technical`. Measures, formulas, thresholds and statuses are unchanged: I checked by script that the `status` of all 14 is identical before and after. The Method page shows three columns plus a "Technical wording" section. The review panel shows the plain label and a "What is this?" section. The draft marker and status tags are kept.

**Refs used** (all exist in DECISIONS.md): D-003, D-008, D-015, D-035, D-036, D-052, D-060.

**Dropped sentences: none.** Every sentence found a supporting entry. Wording rules: no good/bad, better/worse, skill, efficiency or quality (D-010, D-015). For pauses, the text says studies "do not agree on what more stopping means".

**Checked:** back-end catalogue test, front-end f9, and the real app. Measure values are unchanged; the API's `measures[].label` still carries the technical label, and the screens and the PDF show the catalogue label.

**Open:** the text is a draft for the author to edit.

## Phase 5. PDF export

**Done (85ff69f; contract 0.1.5).** `backend/pdf_report.py` (reportlab 5.2.0) builds the report on request. It contains: the clip name, upload and report dates, length, frames and size; the input checks with results in words and a warnings count; the measure table with units and status tags; "What each measure means" (the phase 4 text); and "Method and limits" with the settings used. Labelled slots for "Main charts" and "Written evaluation" exist (`SLOTS`) and are drawn only when content is passed, so neither shows today. There are no video frames and no images at all. The PDF button is on.

**Checked:**
- Back-end test using pypdf text extraction: labels present, slots hidden, 0 images.
- A real report from the real app (IMG_2416 12 s cut): 4 pages, 0 images, text extracted with pypdf, pages 1 and 4 rendered with mutool and looked at.

**Fixed after looking:** the "What each measure means" heading was left alone at the foot of page 1. Headings now start a new page when less than 50 mm remains; the rebuilt report starts that section on page 2.

**Open:** the PDF is not tagged for screen readers (reportlab limit, OD-9).

## Phase 6. Hold-layer plumbing (switched off)

**Done (85ff69f, 23b2474; contract 0.2.0).** Everything here is exploratory. No accuracy evaluation was run and there is no hold or route result.
- Endpoints: `/api/hold-layer`, `/clips/{id}/reference-frame`, `/holds`, `/route`, `PUT` and `DELETE /route/correction`, `/contacts`. They are wired to the hold detector by path (D-049), `hold_contact.py` and route by start hold.
- A new `holds_route` stage runs only when all five parameters are set.
- The Route check screen (`#/clips/{id}/route`) shows the reference frame with hold shapes, tap or Enter/Space to add or remove a hold, a checkbox list as the alternative, save and reset. The correction is stored apart from what the app found.
- Overlay layers for holds, route and contacts.

**The five parameters are unset** (`config/hold_layer.json`, all `null`): `contact_margin_sqrt_area`, `min_contact_duration_s`, `second_start_window_s`, `colour_cutoff_delta_e`, `cluster_radius_k`. So the stage stays `skipped`, as seen in the real app run: stages uploaded, checks, pose and measures done, holds_route skipped. The Layers tab shows Holds, Route and Contacts as "Not available". Route check lists the five unset settings.

**Checked:**
- Back-end tests on hand-written stand-in files: endpoints, correction, and the stage wiring with test-only parameter values and a stubbed layout step.
- Front-end f12, on the mock's new `holds` scenario.

**Fixed:**
- The stand-in hold data first sat in the default mock scenario, which broke two older tests and did not match the real app. It is now its own scenario.
- Clicks on the middle of a hold shape fell through to the picture. The whole shape now takes the click.

**Open:** the detector checkpoint is named by path (`training/checkpoints/b/weights/best.pt`) and is not linked in this worktree. Nothing ran it tonight.

## Phase 7. Accessibility

**Done (884b73f, plus fixes inside 23b2474).** Target WCAG 2.2 AA (reference 1 in `REFERENCES_VERIFIED.md`; correction of 2026-12-25). **This is not a claim that the app is accessible:** a tool scan and a scripted walk find only part of the problems, and no disabled user has tried it.

**Found by tool (axe-core, 16 screens and states x light and dark = 32 scans, `tests/frontend/a11y/axe_run.mjs`).** First run:
- `label`: the hidden file input had no name (upload, first-run screens).
- `aria-progressbar-name`: progress bars had no name (processing, failed, settings).
- `aria-allowed-attr`: `aria-pressed` on non-toggle volume shapes (route check).
- `list`: Method index `<li role=button>`.

All four were fixed; the second run found **0 violations in all 32 scans**. axe left "incomplete" items for a manual look:
- contrast of the theme toggle glyph and the chart axis text (both drawn in `--ink-faint`, 4.7:1 or more by the token check below);
- the "CoM" label drawn on the video (not judged: video frame);
- the Play button's name (it is "Play" for a ▶ glyph);
- video captions (the video has no speech).

**Found by scripted checks:**
- **Token contrast** (`token_contrast.py`, WCAG formula). All text tokens pass 4.5:1 in both themes; the lowest is `--ink-faint` on raised surface, 4.71 light and 4.76 dark. `--line-strong` is 2.1 to 3.3:1, below 3:1. Fix: the edges of controls (field, select, switch track, scrubber) use `--ink-faint`. Token values are unchanged.
- **Keyboard walk** (`keyboard_walk.mjs`, 13 screens, Tab until focus comes round). Every stop shows a focus indicator, no traps, and every visible control is reachable. Fixed: targets under 24 px (native checkboxes 13 px, switches and Method index buttons 22 px tall). Remaining "under 24 px": 20 px checkboxes with 2 px margin inside their labels, which pass by the 2.5.8 spacing exception. The walk also listed the measure checkboxes inside the closed "Choose measures" section as unreachable; they are not shown until it is opened, so this is a false alarm.
- **Zoom** (`zoom_check.mjs`): 200% (640 x 450 CSS px) and 400% (320 x 225), 9 screens each. No sideways scrolling and no clipped text. The review screen at 200% was looked at.
- **Reduced motion:** the design system already turns off all animation and transition; nothing autoplays.
- **Colour-vision simulation** (`cvd_sim.py`, Machado, Oliveira & Fernandes 2009, reference 2 in `REFERENCES_VERIFIED.md`, severity 1.0). Overlay colours, CIE76 ΔE:

**Correction (2026-12-25):** the verified reference covers protan and deutan types only. The tritanopia column below was computed with a matrix that is not confirmed by that reference, so it is withdrawn (shown struck as n/a); the script no longer computes it.

| Pair | Normal | Protanopia | Deuteranopia | Tritanopia (withdrawn) |
|---|---|---|---|---|
| left / right | 105.3 | 96.5 | 107.0 | n/a |
| hold / hold-route | 37.8 | 19.4 | 18.4 | n/a |
| right / contact | 30.6 | 19.3 | 18.7 | n/a |
| hold-route / contact | 49.7 | 33.1 | 40.5 | n/a |

  Left and right stay far apart under protan and deutan simulation. The closest pairs are about 18 to 19 under red-green types, and they differ in shape as well as colour (hold outline vs filled route, contact marker vs limb line). Trunk and hold are both near-white, told apart by shape only (line vs outline). Colours unchanged. **Open:** the ΔE level that counts as "safe" is not settled by a standard; this is a heuristic check.

**Found by manual-style walk** (reading the screens and code, and driving the real app):
- No table alternative to the charts. Fixed: each line chart and the four-state timeline has a "Show as a table" section.
- The "a route needs a name" error was not tied to its field. Fixed: `aria-invalid`, `aria-describedby`, focus back to the field.
- Status tags carry words, never colour alone; warnings have a word label; layers say "Not available" in text.
- The upload text "Only an unreadable file does [stop a clip]" was wrong after phase 3. Fixed.

**Checked after fixes:** front end 32/32, back end 32/32.

**Open:** the PDF is untagged; no screen-reader run (VoiceOver) was done.

## Phase 8. Usability review

**This is an expert review by me (heuristics and cognitive walkthrough; Wharton et al. 1994, reference 7, publisher details unverified), not a user study.** No climber, coach or disabled user took part. Driven in the browser: the mock (all states) and the real app (scratch data, port 8791, Apple M2) for upload, cancel, review, PDF and route check. Screenshots of the interface only.

**Readability (Flesch-Kincaid grade, Kincaid et al. 1975, reference 4 in `REFERENCES_VERIFIED.md`: a rough guide scaled on Navy personnel and material, not a reading age; `tests/frontend/a11y/readability.py`, after tonight's fixes).** Method: prose sentences only (4 or more words, ending in . ? !), each counted once on the first screen it appears on. The open "What is this?" and "Technical wording" sections are included. Syllables use a vowel-group rule, so the numbers are approximate.

| Screen | Sentences | Words | FK grade |
|---|---|---|---|
| first run (no sex set, filming guide) | 3 | 24 | 4.7 |
| clips | 2 | 11 | 1.6 |
| processing (with cancel dialog) | 5 | 32 | 4.2 |
| review (all tabs, explanations open) | 38 | 545 | 4.7 |
| review with warnings | 2 | 14 | 4.8 |
| route check, off | 2 | 26 | 2.2 |
| route check, on | 1 | 15 | 8.4 |
| route | 1 | 5 | 7.6 |
| method (all sections, technical wording open) | 43 | 559 | 6.2 |
| settings (with delete-all dialog) | 4 | 24 | 5.9 |
| **all, each sentence once** | **101** | **1255** | **5.1** |

Screens with no new prose (clips empty, upload, failed, routes) are left out of the table. The hardest sentences are in the Method page's "Technical wording" (FK 10 to 14 each); it is meant for the technical reader and is hidden by default. The hardest plain sentences were the two long "Cannot say" sentences (FK 12.4 and 11.6). I split each into shorter sentences in the catalogue (9 entries; wording only, same meaning and refs). Before the fixes, all text together was grade 5.4.

**Cognitive walkthrough (first-time user):**

| Task | What happens | Problem | Severity | Done |
|---|---|---|---|---|
| First upload | Filming guide on first visit to Upload, then drop or choose, "Ready to process" with facts and estimate, Start, Processing, Review | After phase 3 the checks note wrongly said only an unreadable file stops a clip | Medium | Fixed |
| Set sex | Upload shows "Set sex first" with a link to Settings | The notice sat below the drop zone, under the fold at 1280 x 900, so a first-time user sees "Drop a clip here" first | High | Fixed: notice above the drop zone, says what it is for ("your balance point") |
| Find a clip | Clips list: file name, route, date, length, tags | No search or filter; files are named by the camera (IMG_2412.MOV). Fine for 5 clips, hard for 50 | Medium | Needs me (design) |
| Understand the review | Video with layers, hip speed chart, timeline, measures with "What is this?" | The chart said "Pelvis speed" and "Plateau stop" while the measures say "hip" and "pauses" | Medium | Fixed: "Hip speed", "Pause (3 s or more)" |
| Compare two attempts | Routes, then a route, then "Compare two" | Only possible after both clips are put on the same route; nothing on the review screen says so | Medium | Needs me (design) |
| Delete a clip | Review, "About this clip" tab, Delete, confirm | Delete sits in a tab a user may not open | Low | Open |
| Delete everything | Settings, "Delete everything", confirm with clear text | none found | n/a | n/a |

**States:**
- First run: guide and sex notice, see above.
- Empty: the clips list has an empty state with an upload button.
- Error, failed clip: the page said "You can leave. Processing continues in the background" and listed later steps as "Queued", both false for a failed clip. **High. Fixed:** the banner is hidden when failed, and those steps read "Not run".
- Errors on upload: each names the limit or the problem (phase 3).

**Nielsen's ten heuristics (main findings; reference 3 in `REFERENCES_VERIFIED.md`, the current NN/g page):**
1. Visibility of system status: stages with times, estimate, progress bar; the failed-clip banner was fixed (above).
2. Match with the real world: plain measure labels (phase 4); "torso lengths per second" stays a hard unit for a beginner. Low; Needs me if the author wants a gloss.
3. User control and freedom: cancel works for real (phase 3); "Choose another" before upload; deletes ask first.
4. Consistency: pelvis vs hip wording fixed. The file name is shown in capitals inside tags (`IMG_2416_12S.MOV`; the design's tag style uppercases). Low; open.
5. Error prevention: limits are checked before upload, there is a confirmation step, and sex is required.
6. Recognition over recall: status tags explained on the Method page and in each "What is this?".
7. Flexibility: keyboard works on every screen (phase 7); the scrubber now tells screen readers the time ("3.0 s of 12.0 s").
8. Minimalist design: the review is dense (video, chart, timeline, four tabs). The tabs keep it in check. No change.
9. Help users recover from errors: failure messages say Retry or Delete; field errors are tied to their field (phase 7).
10. Help and documentation: Method page, filming guide, "What is this?".

**Users:**
- Beginner: plain labels and FK about 5 help, but "centre of mass", "torso lengths" and the four-state names on the timeline (Immobility, Postural regulation, Hold interaction, Traction) are still technical. The timeline lane names are not plain yet. Medium; Needs me, because the four state names come from the literature (D-003).
- Experienced climber or coach: the technical wording is one click away; comparison needs routes (see above). A coach with many climbers has no notion of "who"; out of scope today.
- Non-native English reader: short sentences, FK about 5, no idioms found; "arete" and other climbing words come from the user's own route names.
- Low vision: 200% and 400% zoom pass; the overlay label "CoM" on the video is small (10 px) and not checked (video frame).
- Keyboard-only: every control reachable; focus visible.
- Phone-only: the layout works at 390 px. But the server listens on 127.0.0.1 only, so a phone cannot reach a laptop's app; a phone-only user cannot use it at all. High for that user, but it needs an author decision: serving on the local network is a privacy and scope choice. Needs me.

**Checked:** front end 32/32 after the fixes (F8 now maps the design's "Pelvis speed" panel to "Hip speed" on purpose), back end 32/32.

## Phase 9. Robustness

**Setup:** real server (`app/start.sh`) on separate data folders in the session scratchpad (ports 8792 and 8793), never `app/data`. Apple M2, plugged in. One pose job at a time throughout. The test files were made with ffmpeg from the 12 s cut of IMG_2416, or are synthetic (a test pattern, random bytes, text). No other footage was used.

| Case | File | Result before fixes | Now |
|---|---|---|---|
| Portrait, upright pixels | 6 s re-encode, 1080 x 1920, no rotation flag | done, 14/14 measures | same |
| Rotation flag only (as the phone stores it) | 6 s stream copy, 1920 x 1080 + rotation −90 | done, read as 1080 x 1920 | same |
| Sideways picture | 6 s, pixels turned 90°, no flag | done, 14/14 measures, **no warning that the climber is on their side** | same; Needs me |
| No climber | synthetic test pattern, 5 s | done; warning "No climber was found in any frame."; 14 measures Not available; review page works, no console errors | same |
| Corrupt (half the bytes) | first half of the cut | probe: "could not be read"; API upload: failed at checks, "The file could not be read." | same (documented API behaviour, pinned by existing tests) |
| Corrupt (header zeroed) | | as above | same |
| Corrupt in the middle | 2 MB of random bytes at 5 MB | **done with no warning, using 135 of 362 frames** | new warning check `frames_read`: "Only 135 of 362 frames could be read (37%). The file may be damaged. The results cover the first 4.5 s only." |
| Not a video | text named .mov | probe: "Not a readable video"; front end refuses before upload | same |
| Zero-length | empty .mov | probe: "Empty file"; refused in the browser | same |
| Over the length limit | synthetic 181 s | probe and upload: 413 "This clip is 3 min 1 s long. The longest clip the app takes is 3 min." | same |
| Over the size limit | 201 MB of random bytes | probe and upload: 413 "This file is 201 MB. The largest file the app takes is 200 MB." | same |
| Server stopped (SIGTERM to the group) during pose | corrupt-middle clip | **failed "Pose estimation failed. See work/pose.log."**, which is wrong and not plain | "The app was stopped while this clip was processing. Retry to process it again." (a pose exit by signal is not a pose failure) |
| Server killed hard (SIGKILL) during pose | same | n/a | orphan pose process (1) killed at the next start (0 left); clip failed with the message above |
| Ctrl+C (SIGINT to the server) during pose | same | the pose process has its own session and **would run on after the server stopped** | the server stops the job's subprocesses on shut-down (0 left after 8 s); the clip is kept, marked interrupted |
| Delete clip during processing | | 409, message mentioned `POST /clips/{id}/cancel` | 409 "This clip is being processed. Cancel it on its Processing page instead." |
| Delete everything during processing | | 409 "Delete everything when it has finished." | 409 "...Cancel it on its Processing page, or wait until it has finished, then delete everything." |
| Two uploads at once | portrait and sideways, sent at the same moment | both accepted (202), queued, run one after the other; 1 pose process at a time | same |
| Low disk | | **no check**: a full disk would fail mid-job | upload and probe refuse with 507 `low_disk` when free space after the upload would fall below 2 GB plus twice the file (provisional, `limits.json`). Tested only by a back-end test with a faked disk size: I did not fill the disk (brief: stop below 10 GB) |
| Fresh checkout via `app/start.sh` | `git clone --depth 1` of this branch into the scratchpad | starts, serves front end and API, warns about both missing weights. An upload without weights failed with **"Pose estimation failed"** (blames the video), and **ultralytics downloaded `yolov8n.pt` from the internet by itself** (the hash matches the author's copy) | missing pose weights: "The pose model file is missing (validation/weights/yolov8l-pose.pt)... Link it as app/README.md, Install, says, then retry." The empty-wall helper now refuses a missing `yolov8n.pt` (result Unknown) instead of downloading. After linking per the README: retry done, 14/14 measures, PDF 200 |

**Pinned by tests (bugs fixed):** `test_low_disk_refuses_upload_and_probe_with_a_plain_message`, `test_partly_read_file_gets_a_warning_check_only_when_frames_are_missing`. Back end 34/34, front end 32/32.

**My own error, logged:** one "delete everything while running" try returned 204 (deleted everything in the robustness scratch folder). This was correct behaviour: my retry call had been refused (the clip was already done, output discarded), so nothing was running. Repeated properly afterwards: 409.

**Open:**
- No warning for a sideways picture (needs a rule; Needs me).
- Helpers other than pose that are killed by a signal at shut-down report a helper error, not the interrupted message. Rare; the clip can be retried.
- Low disk tested by fake only.
- An upload sent by curl past the browser check is buffered to disk once before it is refused (phase 3).

## Phase 10. Final

**Done.** Final runs on the final code (Apple M2, plugged in):
- back end 34/34 (`pytest app/tests/backend`);
- front end 32/32 against the mock (`npm test`, `app/tests/frontend`);
- real end to end 5/5 (`npm test`, `app/tests/e2e`, 487 s, 12 s cut of IMG_2412, light and dark at 1280 and 390 wide);
- axe-core 0 violations in 32 scans.

`app/README.md` updated: contract 0.2.1, PDF, config files, cancel and Ctrl+C behaviour, missing-weights behaviour, 127.0.0.1 only, and the scan scripts.

Not merged, to main or to app-build. My scratch servers (ports 8790 to 8793) are stopped. The author's server on 8765 was not touched all night. Disk at the end: 13 GB free.
