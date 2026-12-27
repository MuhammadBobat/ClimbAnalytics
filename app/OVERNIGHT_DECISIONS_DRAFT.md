# Overnight decisions, draft (2026-12-24 to 25)

Written for the author to move into `DECISIONS.md` (the overnight brief kept that file closed). Each is a small product or engineering choice made without asking. Unless an entry says otherwise, none has a literature source (engineering heuristic, to check empirically) and all are **proposed**. The author can overrule any of them.

## OD-1. Reading of the brief
- "A longer own clip" in phase 0 = the full IMG_2416 (917 frames), so the short and long runs share one clip and one resolution. Order: cut, full, cut, full, so a slow drift in machine state falls on both.
- "Clean period" = 1-minute load average below 5.0 when a run starts. The idle level at the start of the session was 4.28 (WindowServer, VS Code, Malwarebytes), and an M2 has 8 cores. This is my own threshold.
- The brief says the laptop is plugged in. At 21:49 it was **on battery (24%)**. The timing runs record the power state before and after each run, and the report states it.

## OD-2. Export buttons (phase 1)
- Wording: "Download CSV", "Download video", "Download PDF", each in the row of its description, linked to it by `aria-describedby`.
- The PDF button starts disabled with the Not available tag. Before, it only disabled after a click that got a 501. The brief says "stays disabled".

## OD-3. Status in the catalogue (phase 2)
- `measure_status.json` is merged into `measure_catalogue.json` as a `status` field per entry. The file is removed. Contract 0.1.2.
- `measures.json` still carries the status in force when the clip was processed. The Method page shows the catalogue's current status. After the author promotes a measure, an old clip keeps its old tag until it is run again.

## OD-4. Running clip (phase 2, temporary)
- Until a cancel endpoint exists, "Cancel and delete" on a running clip opens a plain dialog: "A running clip cannot be cancelled yet." A queued clip can still be deleted.
- `start.sh` also warns about a missing `yolov8n.pt`: the empty-wall scan needs it, and the README did not say so.

## OD-5. Cancel (phase 3)
- `POST /clips/{id}/cancel` stops a queued or running clip and deletes it with every file, so the button keeps its name "Cancel and delete". `DELETE` of a running clip stays refused (409), so a delete can never race a job.
- How it stops: every subprocess of a job (ffprobe, ffmpeg, pose, the two helpers) starts in its own process group through `app/backend/cancel.py`. Its pid goes into `work/pids.txt`. Cancel sends SIGTERM to each group, then SIGKILL after 3 s (my own grace period). `process_clip` checks a flag between stages. The endpoint waits up to 20 s (my choice) for the job to end, then answers 200; if the job has not ended, it answers 202 and the folder is deleted when it does.
- After a server crash, start-up stops any process group from `pids.txt` that is still alive, but only if its command line names that clip's folder, so a reused pid of another program is never touched. This fixes the known limit in BACKEND_NOTES (a pose subprocess outliving a killed server).

## OD-6. Upload limits (phase 3), provisional
- Basis (metadata only, ffprobe and `stat`): the largest own clip is IMG_2420, 88.7 MB, 80.7 s, 2421 frames. The one clip in the author's app (`ClimbAnalytics-app/app/data`, `clip.json` read only) is IMG_2416, 33.9 MB, 30.6 s. At 2x, rounded up: **200 MB** and **180 s (3 min)**. Stored in `app/config/limits.json`, `"provisional": true`. MB = 1,000,000 bytes.
- Enforcement: the browser checks the size against `GET /limits` before sending anything. The server stops copying as soon as an upload passes the size limit (413 `file_too_large`), then checks the length with ffprobe (413 `clip_too_long`). Each message names the limit.
- Limit, not fixed: the web framework buffers a whole multipart upload to a temporary file before the handler runs. So a very large file sent past the browser check (for example with curl) is written to disk once before it is refused.
- Confirmation: after a file is chosen, `POST /clips/probe` reads its facts (ffprobe, nothing kept), and a "Ready to process" panel shows size, length, frames, picture size and the time estimate. Processing starts only on "Start processing". A file that is not a video is refused there, before upload. Before tonight such a file was accepted and failed at the checks stage. Uploads by API still behave as before.

## OD-7. Time estimate (phase 0 and 3)
- Model: total seconds = fixed + per_frame x frames. The low line runs through the faster run of each IMG_2416 pair. The high line is the smallest line at or above all five runs; the first fit through the slower runs fell short of the long IMG_2420 run (593.6 s against 610.58 s), so it was widened. No literature source, engineering heuristic. It is shown rounded outwards to 10 s, as "About X to Y (estimate)", with "this laptop only". It is fitted on 1080 x 1920 clips only; for other picture sizes the note says the estimate is less sure (no size scaling is assumed). Values: `app/config/estimate.json`, from the phase 0 runs.

## OD-8. Plain-language text (phase 4)
- Everyday words: "hips" for the pelvis (hip midpoint, D-035 and D-036), "judged moments" for classified frames, "pauses" for plateaus, "Hip speed in slower moments" for the 25th percentile.
- Each sentence lists the `DECISIONS.md` entries it rests on (`sentence_refs`). No sentence was dropped: each one found an entry (see the report for the list). The old technical wording is kept under `technical`, shown on the Method page behind "Technical wording".
- Neutral wording: "why you might care" says what a number lets you compare or describe. It never says good, bad, better, worse, skill, efficiency or quality. For pauses it says the studies "do not agree on what more stopping means" (D-015 addendum, D-036).
- `measures.json` keeps the technical label from `measure_labels.json`. The screens and the PDF show the catalogue label.

## OD-9. PDF (phase 5)
- Library: reportlab 5.2.0 (platypus), pypdf 7.4.2 for the test (both pinned in requirements.txt), built-in Helvetica. No video frames, no images at all. A test counts the image objects (0).
- Slots: `pdf_report.SLOTS` = Main charts (after the measure table) and Written evaluation (after the plain-language text). Each is drawn only when content is passed in, so neither appears today.
- The PDF is rebuilt on each request (`exports/report.pdf`). It is not tagged for screen readers (reportlab does not write tagged PDF); that is an accessibility limit, stated in phase 7.

## OD-10. Hold layer plumbing (phase 6), switched off
- `app/config/hold_layer.json` holds the five parameters, all `null`: `contact_margin_sqrt_area`, `min_contact_duration_s`, `second_start_window_s`, `colour_cutoff_delta_e`, `cluster_radius_k` (the `hold_contact.py` placeholders, D-046 and D-047). The stage runs only when all five are set. Otherwise it stays `skipped`.
- When on, it runs: the layout helper under the pipeline Python (the evaluation/0.5.7_0.5.9 path, detector arm B by path, D-049, module defaults for sampling, confidence and IoU), then `hold_contact` contact timeline, events and route by start hold. A failure there marks only that stage failed; the clip still finishes.
- The route correction (tap-to-correct) is stored apart from what the app found (`route_correction.json`), shown beside it, and never feeds a measure.
- The screen requests hold data only when the clip's `holds_route` stage is `done`, so a clip without it makes no failing request.

## OD-11. Accessibility fixes (phase 7)
- Target: WCAG 2.2 AA (reference 1, `REFERENCES_VERIFIED.md`), checked with axe-core 4.x (tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa) plus scripted keyboard, zoom and contrast checks. No claim that the app is accessible.
- Tokens unchanged. `--line-strong` is below 3:1 on every background (2.1 to 3.3:1), so the edges of controls (text field, select, switch track, scrubber track) use `--ink-faint` (4.7:1 or more) in `theme.css`. Decorative lines keep `--line-strong`.
- Chart alternative: every line chart and the four-state timeline gets a closed "Show as a table" section. The line chart table shows the value at the frame nearest each 1 s mark (2 s for clips over 60 s), not an average, and says so. No literature source, engineering heuristic.
- Target size: native checkboxes 20 px with 2 px margin inside their label (24 px), switches and Method index buttons at least 24 px tall.
- Form errors tied to the field (`fieldError` in `ui.js`): `aria-invalid`, `aria-describedby` and focus back to the field.
- Overlay colours were not changed: the colour-vision simulation (Machado et al. 2009, reference 2, severity 1.0) keeps left and right apart under protan and deutan types (tritan types withdrawn on 2026-12-25: not covered by the verified reference); the close pairs are told apart by shape (see the report).
- Mock: the stand-in hold data now lives in its own scenario (`holds`), so the default mock matches the real app, where the hold layer is off.

## OD-12. Usability fixes (phase 8)
- High-severity fixes made without asking: a failed clip no longer says "processing continues", and its unrun steps read "Not run"; the "Set sex first" notice moved above the drop zone.
- Wording: the chart panels say "Hip speed" and "Pause (3 s or more)", matching the phase 4 labels; the design file's "Pelvis speed" panel is mapped in test F8 as a deliberate rename. Two long "Cannot say" sentences were split (9 catalogue entries, same meaning and refs).
- Readability counted with my own Flesch-Kincaid script (Kincaid et al. 1975, reference 4; a grade, not a reading age) (vowel-group syllables, approximate), because no readability library was installed.
- Left for the author (design decisions): search or filter on Clips, comparing outside routes, plain names for the four timeline states (D-003), serving on the local network for phones.

## OD-13. Robustness fixes (phase 9)
- `frames_read` warning check, only when fewer than 98% of the frames the file declares were decoded. The 2% margin: no literature source, engineering heuristic. An optional fifth check, so the four usual checks are unchanged (contract 0.2.1).
- Low disk: refuse upload and probe (507 `low_disk`) when free space after the upload would fall below `min_free_disk_mb` (2000, provisional) plus twice the file. No literature source, engineering heuristic.
- Shut-down: the server stops the running job's subprocesses (no cancel flag, so the clip is kept). A pose exit by signal is recorded as interrupted, not as a pose failure. One plain message for both cases.
- Missing weights: pose names the missing file. The empty-wall helper refuses a missing `yolov8n.pt` rather than letting ultralytics download it (the app should make no network calls; the downloaded file's hash did match the author's copy).
- API uploads of unreadable or empty files still return 202 and then fail at checks with "The file could not be read." This is the existing, tested behaviour. The front end refuses them before upload.

# Second overnight run (2026-12-25 to 26)

Same rules as above: drafts for the author, small product or engineering choices, none with a literature source unless stated, all **proposed**. References: only `app/REFERENCES_VERIFIED.md`.

## OD-14. Reading of the second brief
- Work happens in the existing `ClimbAnalytics-app-overnight` worktree (branch `app-overnight`), not in the main checkout the session opened in. No branch was created; the merge dry run used a detached throwaway worktree.
- The author's 8765 server runs from this worktree's code, so front-end and config edits reach it on reload. Every front-end change therefore tolerates the older (0.2.1) back end it is running with: a missing endpoint or field shows "Not available", nothing breaks.

## OD-15. Text fixes (phase 1)
- "Time fully still" becomes **"Time with little movement"**, with the relative meaning in the main sentence ("moved little compared with the rest of this clip"). The other three shares follow the same pattern ("moved more than usual for this clip"). Units: "share of judged moments" (was "share of classified frames") and "share of the whole clip". These are catalogue units; `measures.json` keeps its technical units.
- **Average hip speed and Hip distance per second share one row** (catalogue `shown_with`). They are almost exactly the same number because frames are evenly spaced; on earlier real outputs they agreed to three decimals and differed after that (timestamp rounding). The row shows the second value only when the two differ at the shown precision, otherwise "Hip distance per second: the same at this precision." Both stay in `measures.json`, the CSV and the API; on the route page the second is not offered as a column of its own.
- **Zero note** "This did not happen in this clip." beside a value of exactly 0, for the five time shares and the three pause measures (the brief says shares; the pause count and total are included because a zero there means the same thing). The row is never hidden.
- "The author" is gone from user-facing text: draft notes read "This text is a draft."; the Available tag reads "Computed and checked on footage filmed for this app."; pause cut-offs are "assumptions made for this app".
- **Groups** (catalogue `groups`): Time shares, Hip speed, Pauses, each with one shared explanation of two or three sentences with their DECISIONS.md refs, shown once on the Method page and in the PDF; each measure keeps its own "what it is" sentence. The per-measure "why" and "cannot say" stay in the catalogue for the review panel's "What is this?".
- The route page's attempt table and compare view now use the catalogue labels (they showed "Pelvis speed, median" from `measures.json`); the compare chart panel says "Hip speed".

## OD-16. Glossary and wording lint (phase 1)
- `app/config/glossary.json`: one word per idea. Choices: "moving" = more than usual for this clip; "little movement" (not "still" or "immobile"); "hips" (not "pelvis"); "judged moments" (not "classified frames"); "centre of mass" (not "CoM" or "balance point"; the video label "CoM" now reads "Centre of mass"); "pause" (not "plateau" or "stop"); "filled across a gap".
- `test_wording_lint.py` scans every user-facing string (catalogue and glossary plain fields, front-end string literals, back-end message and PDF strings; 845 strings at the time of writing) for the jargon list (z-score, LDLJ, tier, pelvis, CoM), the evaluative words of D-010 and D-015 (good, bad, better, worse, best, worst, skill, efficient, improve and forms), and each glossary term's "avoid" words. Technical fields are exempt, since they are shown only behind "Technical wording". It is a heuristic scan (a string built from pieces is checked piece by piece).

## OD-17. Draft names of the four timeline states (phase 1), DRAFT for the author
From the definitions in D-003 and D-035 (pelvis moving or not; at least one limb moving or not; moving = within-clip z above the threshold):

| State (D-003) | Draft plain name | Draft one-line meaning |
|---|---|---|
| Immobility | Little movement | Hips, hands and feet all moved little for this clip. |
| Postural regulation | Only hips moving | The hips moved more than usual for this clip; the hands and feet moved little. |
| Hold interaction | Only a hand or foot moving | At least one hand or foot moved more than usual for this clip; the hips moved little. |
| Traction | Hips and a hand or foot moving | The hips and at least one hand or foot moved more than usual for this clip. |
| unknown | Could not judge | The app could not tell whether the hips, or all of the hands and feet, were moving. |

They are shown on the timeline and on the Method page ("Timeline names", tagged Draft). Not final: the author approves or replaces them; the literature names stay in the glossary's `technical` field.

## OD-18. Version display (phase 1)
- App version 0.3.0 and contract version 0.3.0 in `backend/version.py`; git commit of the running checkout (short hash, "+changes" if `app/` has uncommitted changes), read once per server start; pipeline preset = `run_clip.POSE_PRESET` (D-050). Shown in Settings ("About this app"), on the Method page ("Version") and in the PDF footer, which also gives the preset and commit the clip itself was processed with (from its `clip.json`).

## OD-19. PDF rebuild (phase 2)
- Order: front page (clip facts, warnings with their detail, three headline numbers), charts, all measures and the input checks, what each measure means, method and limits, appendix "Chart data". Headline numbers: Typical hip speed, Pauses of 3 seconds or more (with the total time), Time the app could not judge. Chosen because they cover the three groups without ranking the four time shares; no literature source, editorial choice.
- Charts are reportlab vector drawings from `frames.csv`: hip speed (line) with pauses as light-grey bands with diagonal hatching and a number above each, and a legend; the timeline as one labelled lane per state, "Could not judge" hollow and hatched. Colour is never the only cue (lane position and label, hatch and number). Lane colours: #56b4e9, #e69f00, #009e73, #cc79a7, white; line #1d3f6e. Simulated with Machado et al. (2009, reference 2) for protan and deutan at severity 1.0: smallest CIE76 ΔE 20.7 (protan, little movement / traction) and 17.9 (deutan, only a hand or foot / hips and a hand or foot). No ΔE level is claimed as "safe".
- Each chart has a caption ending in "Data table: page N" (the document is built twice so N is the real page) and a one-sentence summary that uses existing measures only (typical hip speed, the 90th percentile, pause count and total; the largest of the four time shares and the share not judged). A share above 0 that rounds to 0% is written "less than 1%".
- Appendix in 5 s bins (the last bin is shorter): hip speed median, lowest and highest of the frames with a value, frames with a value, seconds in a pause; seconds in each state. These describe the plotted values; they are not new measures. No literature source for the 5 s bin width (engineering heuristic: 3 to 17 rows for the own clips).
- **Not a tagged PDF.** reportlab 5.2.0 has no structure-tree builder (it only lists `StructTreeRoot` as a catalogue key), so tagging is not possible with it. The Method note in the PDF says so, and the chart data is given as tables. A tagged PDF would need another library (not tried).
- Footer on every page: two lines (app version, code, contract; preset and code of the clip) with the page number on the right; the first layout check found the one-line footer running into "Page N".
- Check script `app/tests/pdf_check.py` (not a test): renders every page with mutool, extracts text with pypdf, flags text at or beyond the page edge and overlapping text lines from mutool's layout boxes (more than 25% of the smaller box), and counts images. It flagged both faults in a deliberately broken PDF.

## OD-20. On-screen chart tables (phase 3)
- The chart table is behind a small "Data table" button (12 px, `--ink-muted`, table icon, at least 24 x 24 px, focus ring in `--accent`), replacing the "Show as a table" `<details>`. Accessible name "Data table: <chart>"; `aria-expanded` and `aria-controls`; the table is hidden with the `hidden` attribute, the button never is.
- The table uses 5 s bins, the same as the PDF appendix, so screen and paper agree; it replaces the earlier nearest-frame value every 1 s (OD-11). Bin statistics describe the plotted values only (median, lowest, highest; seconds in a pause or in each state). No literature source for the bin width (engineering heuristic).

## OD-21. Input warnings (phase 4), provisional cut-offs
- Five new rows in checks.json, written after the pose step by `backend/input_warnings.py`, never blocking: `upright`, `frame_rate`, `picture_size`, `clip_length`, `climber_size` (CONTRACT.md 0.3.0, section 6). Cut-offs in `app/config/checks.json` under `input_warnings`, `"provisional": true`. **No literature source for any cut-off: engineering heuristics, validate on more footage.**
- **Sideways or upside-down picture:** judged from the body, not from the file. Circular mean of the torso direction (hip midpoint to shoulder midpoint, frames with all four trunk joints observed); warn when it is more than **45°** from straight up (halfway between upright and sideways). The rotation tag and the picture shape are reported in the text but do not decide, because a correctly tagged phone clip and a wrongly saved one can have the same shape. At least 30 such frames are needed, else `unknown`.
- **Frame rate under 24, short side under 864 px:** 0.8 times what the own clips have (about 30 fps, 1080 px). **Clip under 5 s:** the filming guide's 5 s of empty wall. **Climber under 0.28 of the picture's long side** (median box): 0.8 times the smallest own clip (0.348).
- Run on (Apple M2): the five own clips and 0/90/180/270° copies of a 12 s cut of IMG_2412 (made with ffmpeg in scratch, deleted after). Results in OVERNIGHT_REPORT_2.md, phase 4. Only the upright check was tried on positives from real footage; the other four never fired on the own clips, and only the synthetic test clip (10 fps, 160 px) shows that frame rate and size fire.
- Wording says only what was tried ("The app was tried only on upright clips, so the results for this clip are less certain"); a first draft claimed body points are found less often on a sideways person, which the 90° copy did not show, and was removed.
- Clips processed before 0.3.0 keep their old checks.json (no retry of done clips), so they show no new rows.

## OD-22. Error messages and feedback (phase 6)
- Rule used for every message: what happened, why (when known), and what to do next, in plain words (Nielsen heuristic 9, reference 3). Messages that lacked a next step were extended (upload limits, missing clip, server unreachable, video not playing, empty-wall warning, missing pose model, unreadable file, pose failure).
- A damaged file in the data folder (unreadable JSON or CSV) now gives a JSON error `damaged_file` with a next step, not a bare 500, and the clip page then offers "Delete this clip". Any other unexpected server error gives `unexpected` with "Try again; restart the app if it happens again". A file missing from a done clip gives `file_missing`, not "the clip is not done".
- A failed clip's message gets "Retry or delete the clip." added only when it does not already say what to do (it was said twice before).
- Export buttons show a "Making the video / the PDF" notice and `aria-busy` while the server works, and ignore a second click (Nielsen heuristic 1). The 12.8 s overlay time is from IMG_2420 on an Apple M2.
- No literature source for the wording rules beyond the heuristics page (reference 3); they are engineering choices for the author to review.

## OD-23. Backup command and figures (phase 8)
- `app/backup.sh` copies the data folder to `~/ClimbAnalytics-backups/app-data-<date-time>/` (or a folder given as the argument), refuses a target inside the repo or the data folder, and refuses when less than **10 GB** would stay free afterwards. 10 GB is the floor this project's overnight runs use (the brief's "stop below 10 GB"); provisional, no literature source. It copies everything (videos included) and verifies file count and bytes; it never deletes.
- Interface figures are made from the mock only (`app/tests/frontend/figures/make_figures.mjs`) into `app/tmp/figures/` with a README written beside them; they are not committed, because the repo's pre-commit hook refuses new images, so the write-up can show the interface without any real person or footage. Their numbers are synthetic and are not results.

## OD-24. "Little movement" renamed "Calmer moments" (job 3, phase 1), label only
- The state `immobility` (D-003, D-035) means that no hip or hand-or-foot speed was above this clip's own cut-off (z above 1.0, `validation/known_groups_config.json` primary). It holds most moments of a clip, so "Little movement" read as "still". Every user-facing name is now **"Calmer moments"** (lane) and **"Time in calmer moments"** (measure): glossary term and state, catalogue label and explanation, `measure_labels.json`, timeline lanes (`frames.js`), mock, PDF Figure 2 caption, the timeline data table note and a line under the review timeline.
- One plain line goes wherever the state is explained (catalogue entry, time-shares group, glossary term and state, PDF caption, timeline note): "Calmer moments are moments when your hips, hands and feet were all moving at or below this clip's own cut-off for fast movement. It does not mean you were still." (wording given in the brief).
- The other three lane names are unchanged. Their explanations said "the hands and feet moved little" / "the hips moved little"; that leaned on the retired phrase, so they now say "did not" (move more than usual). Glossary "avoid" list for the term: little movement, fully still, immobile, immobility (the wording lint enforces it).
- Internal keys (`immobility`, `state_share_immobility`), CSV columns and values, and the `technical` fields are unchanged. No contract field changed, so the contract version stays 0.3.0. Clips processed earlier keep "Time in immobility" in their stored measures.json label; the screens and the PDF take the label from the catalogue.
- No literature source, provisional (a naming choice for the author to approve; the names stay marked Draft).

## OD-25. Draft climb window from pose only (job 3, phase 2), exploratory, not pre-registered
- Same rule shape as D-058 (proposed): START = first frame from which both feet are in the picture and the lower ankle stays more than `h_off` torso lengths above the floor for `n_stay` frames; floor = median lower-ankle height over the first `n_ref` frames with both feet in the picture (so a clip whose feet start out of frame waits for them, and says so). END candidates, all shown, none chosen: A = the frame of the highest hip point after START; B = first run of `n_hold` frames with the wrists within `d_pair` torso lengths, in the top `q_top` of wrist heights after START; C = the last frame.
- **Cut-offs re-derived from the own clips only** (D-058 used two Ego-Exo4D takes as well): `app/tools/derive_climb_window.py`, written to `app/config/climb_window.json` with the derivation of each value. IMG_2420 excluded (camera pans, image y is not a height; D-008, D-052). Values: h_off 0.1274 torso lengths (median of per-clip p95 of foot height while standing), n_stay 120 frames (p95 of the non-longest off-floor runs; **pool of only 3 runs: 1, 45, 128 frames**), d_pair 0.4276 torso lengths (p10 of wrist separation in the longest off-floor run, 2982 frames pooled), n_hold 12 frames (p75 of 24 together-runs). n_ref 30, edge_frac 0.99, q_top 0.10 are conventions from `evaluation/3.6_climb_window/cutoffs.py`, not derived.
- Shown behind a "Climb window (draft)" layer (lines Start, A, B, C on the hip speed chart, off by default) and a "Draft end rule: None / A / B / C" control (default None = whole clip); a chosen rule shows windowed values beside the whole-clip values, both labelled. The whole clip stays the headline, in the app and in the PDF. Windowed values re-run the frozen chain on START..END from frames.csv (`backend/rechain.py`; zero-noise re-run matched stored measures exactly, pelvis_speed_mean within 3e-5).
- No literature source for any cut-off or quantile level, provisional. The thin n_stay pool lets a 128-frame off-floor run that ends on the floor count as the start in IMG_2417 (start 39, longest run starts at 198).

## OD-26. Noise floor, pose noise only (job 3, phase 3), exploratory
- Jitter: second differences of the four trunk joints inside pauses (frames.csv plateau = 1, D-036, D-060), three observed frames in a row, per axis, in torso lengths; sigma = 1.4826 x MAD / sqrt(6) (robust SD of a second difference of white noise). sigma used = median of per-clip pause sigmas over IMG_2412, 2416, 2417, 2419 = **0.003366** torso lengths; IMG_2420 listed, not used (camera pans).
- Gaussian noise of that sigma added to every body-joint position in frames.csv, the frozen chain from CoM onward re-run (no pose re-run), 200 reps per clip, seed 20261226, numpy default generator. Recorded per measure, pooled and per clip: 5th to 95th percentile of the change. `app/config/noise_floor.json` holds the method.
- "similar" band for the comparison = larger absolute end of the 5th to 95th percentile of the difference between two independent noisy re-runs of the same clip (both attempts carry noise; the one-sided change is biased upward for speeds). "Time the app could not judge" gets no band: the noise is added only where a body point exists, so it cannot move that share.
- Covers pose noise only: not the practice effect, camera movement (D-052, D-054) or route differences; said on screen and in the report. No literature source for the method choices, provisional.

## OD-27. Body points seen panel (job 3, phase 4)
- Per group (hips, shoulders, left/right hand = wrist, left/right foot = ankle): frames and seconds seen (all joints tier 0), filled across a gap (any joint tier 1 or 2, none missing), not estimated (any joint with no position), from frames.csv tiers (D-030, D-035). Counts and seconds only, no good or bad labels, no thresholds. On the About tab with a data table and a link to the input checks; in the PDF after the input checks. Grouping and the "any joint missing" rule are engineering choices: no literature source, provisional.

## OD-28. Written observations, feedback tier 1 (job 3, phase 5), exploratory
- Six templates (`backend/observations.py`), at most 6 sentences per clip (5 on each own clip): judged share, largest time share, typical hip speed, fast moments (p90), pauses. Each restates a measure already shown, names the whole clip as the time, carries measure ids, decision ids, time range, status Exploratory and a jump-to time (the video seeks there). Settings switch "Show written observations", on by default; the same sentences go in the PDF when on.
- Wording rules: the job 3 brief's list (claude/FEEDBACK_RESEARCH.md is not in the repo, so its section 5 was not checked). Lint extended (`test_wording_lint.py`) with the brief's judgement words over all user strings and the comparison wording; exceptions named in the test: "try again" in error messages, and the brief's own fixed comparison sentence. A second test bans depth, wall distance, grip, force, LDLJ, SPARC, jerk and cause words in the templates.
- A speed sentence adds "The camera-motion check warned for this clip, so this speed may be off" when that check warned. No literature source for the templates, provisional.

## OD-29. Whole-attempt comparison on the Route page (job 3, phase 6), exploratory
- Two attempts on one route, whole clip against whole clip, time-based and torso-scaled measures only (no hold alignment; per-move comparison is D-020, stretch, not built). Each sentence names both attempts by clip name and upload date (the only date the app holds; not the filming date), says "similar" inside the OD-26 band, otherwise "higher" or "lower"; never better or worse, never a cause. A measure with no band says the app does not say whether they are similar.
- Always shown: the brief's sentence on repeating a route, and that the noise floor covers pose noise only. Warns when the camera-motion check result or the picture size differs (or both warn). Hip speed overlay on a shared time axis with a data table. All wording in `app/config/comparison_wording.json`. No literature source, provisional.

## OD-30. "Things to try" section (tips job, phase 5), exploratory, not pre-registered
- A new section at the top of the review page (above the charts) and on page 1 of the PDF (after the headline numbers). At most 3 cards; any further card that fired goes in a drop-down "More things that showed up (N)". No card fired: "Nothing stood out in this clip." Each card: What the app saw (with a Go-to button), You could try (one short experiment), an evidence label (your own attempt, mechanical argument, or "A common tip, unverified"), the Exploratory tag, and one limits line. Each card carries its rule id, decision ids and time range in the API and as data attributes; the PDF prints them in small type.
- Rules are records in `app/config/tips.json` (`backend/tips.py`). Built: R1 longest pause of 3 s or more (D-036, D-060), with a comparison form when the route has another done attempt (raw counts, no band, practice-effect line); R6 time from the first frame with a climber to the draft climb-window start (OD-25, unchecked; silent when there is no start or the camera-motion check warned); R7 pacing, drop-down only (median hip speed per third of the whole clip; coach advice only; the 0.015 pose-noise band is too tight to say which changes are real); R15 filming (input checks that warned, and body parts named in the About line). R2, R3, R4, R5, R8, R11, R13 are records only, status "hidden until contacts pass the check".
- Ranking: evidence rank first (own attempt and mechanical argument 0, common tip 1), then cards with a usable noise band by how far the difference is beyond it, then file order.
- The R1 and R6 tips name their study only as "one study on other climbers". The study (S5 for R1) was not looked up or checked in this job. No literature source checked for any rule, trigger or wording; provisional.
- The existing Settings switch (`show_observations`) now hides this section too, renamed "Show Things to try and written observations".
- Wording lint: "You could try" and "A common tip" are allowed only in strings from `tips.json`; a test checks they appear nowhere else. "Things to try" is allowed as the section title.

## OD-31. Written observations cut down (tips job, phase 4), supersedes part of OD-28
- The judged-share, calmer-moments-share, typical-hip-speed and fastest-hip-speed sentences are deleted: they only restated numbers shown next to them. The pause line stays as a numbered list, each pause with its start and end time and its own Go-to button.
- Data-quality notes move to one short "About this clip" line, shown only when an input check warned or a body part passes the OD-32 cut. Wording in `app/config/observations.json`. No literature source, provisional.

## OD-32. "Worth mentioning" cut for the About line (tips job, phase 4), provisional, chosen post hoc
- Measure: per body part (hips, shoulders, each hand, each foot), the share of frames filled across a gap or not estimated (frames.csv tiers, D-030, D-035). Pooled over 30 part-clip values from the five own clips.
- p90 was tried first (0.03211); it named the left hand in 3 of 5 clips. **p95 (0.04788) was then chosen after seeing that**, so it names the left hand in IMG_2412 (0.0585) and IMG_2417 (0.0765) only. Not pre-registered. The distribution is in `app/config/observations.json` `worth_mentioning`, made by `app/tools/derive_tip_cutoffs.py`. No literature source, provisional; needs the author's approval.

## OD-33. Climb-window cut-offs in seconds (tips job, phase 2)
- `n_stay`, `n_hold`, `n_ref` are stored as `n_stay_s`, `n_hold_s`, `n_ref_s` in `app/config/climb_window.json` and turned into frames with each clip's own frame rate (floor(s x fps + 0.5), at least 1; `climb_window.frame_cutoffs`). The derivation tool converts each run to seconds with its clip's frame rate and rounds up to 0.1 s: n_stay_s 4.0 (3.9971 unrounded), n_hold_s 0.4 (0.3839), n_ref_s 1.0 (convention). An old frame-count config still works unchanged.
- The five clips run at 29.945 to 29.9969 fps; all convert to 120, 12 and 30 frames, and every start and end candidate is unchanged. No clip below 30 fps was tested. Rounding rule: no literature source, provisional.

## OD-34. One pause list as the single source of the pause count (tips job, phase 1)
- Cause of the mismatch: frames.csv keeps only a 0/1 `plateau` column. `plateau_stops` restarts on the frame after a pause, so two pauses can touch (IMG_2416 frames 634-724 and 725-852); both the PDF chart and the review chart drew one band per run of 1s, giving 3 bands against the stored count of 4.
- Fix: `backend/pauses.py` finds the plateau stops again from frames.csv with the clip's own settings (no pose re-run). The text, the caption, the table, the headline and the chart bands (numbered) all read it; its count matches `plateau_count` on all five clips. A test checks they agree. Engineering fix, no literature source needed.

## OD-35. R6 and R7 cut-offs (tips job, phase 5), provisional, not validated
- R6 fires when the time from the first frame with a climber to the draft start is below 1.143 s (p25 over IMG_2412, 2416, 2417, 2419: 3.035, 4.3, 1.302, 0.667 s). IMG_2420 excluded (camera pans, D-008, D-052). Fires on IMG_2419 only. The start rule is unchecked (OD-25), and the limits line says so.
- R7 fires when the largest difference between the median hip speeds of the three thirds is above 0.1871 torso lengths per second (p75 over the same four: 0.0636, 0.0535, 0.1863, 0.1895). Fires on IMG_2419 only. IMG_2417 (0.1863) sits 0.0008 below the cut, so the cut is fragile.
- Levels chosen so each rule fires on a minority of clips, as the brief asked. Four clips only. No literature source, provisional, not validated. Values and distributions in `app/config/tips.json` `cutoffs`.

## OD-36. Pause count compared as a raw difference (tips job, phase 3)
- `noise_floor.json` gives the pause count a band of 0 (pose noise never moves it), so "similar" could never be said and any difference would read as real. The Route comparison now gives verdict `raw`: the two counts and the raw difference, "The app does not say if this difference is real", and that the band measures only pose noise. No literature source, provisional.

## OD-37. Test port offset (tips job, phase 0), engineering
- `app/tests/frontend/lib.mjs` adds `MOCK_PORT_OFFSET` to each mock port so the suite can run beside another session's servers. Default 0, so nothing changes unless it is set. No literature source needed.

## OD-38. R15 removed: filming problems are warnings only (tips follow-up, item 1), supersedes part of OD-30
- R15 is no longer a Things to try card. Its record stays in `app/config/tips.json` with status "removed: filming problems are warnings only", and its card wording is deleted. Filming and data-quality problems (empty wall at the start, camera drift, picture not upright, frame rate, picture size, clip length, climber size, and body points not seen, OD-39) show only as warnings at the top of the review and on the PDF front page, as the input checks already did. Things to try has no filming text.
- The R15 card for IMG_2416 gave "Start recording with about 5 s of empty wall so the app can find the holds." That line is gone with the card. The empty-wall warning keeps its own detail text from `checks.json`, which was not changed.
- Reason: the author's instruction (filming is not climbing advice). No literature source needed.

## OD-39. Body points seen panel replaced by body-point warnings (tips follow-up, item 2), supersedes OD-27's display and OD-32, provisional, not validated
- The Body points seen panel is removed from the review and the PDF. The counts stay in `GET /clips/{id}/reliability` and the per-frame tiers stay in the CSV export.
- A warning shows when a body part (hips, shoulders, each hand = wrist, each foot = ankle) was filled across a gap or not estimated for longer **in one run** than a cut. Measure: `clip_extras.longest_gaps`, the longest run of frames in a row in which any joint of the part was not tier 0, in seconds. "For a long time" was read as one continuous run, not a total share (the retired OD-32 measure was a share).
- Cut: **0.746 s** = p95 of the 30 pooled per-part longest runs over the five own clips (all five used: not a speed or position measure). **The level p95 was fixed before this distribution was looked at** (the same level as OD-32). It fires on IMG_2417 only (left hand 1.002 s, left foot 1.035 s). Distribution in `app/config/body_point_warning.json`, written by `app/tools/derive_tip_cutoffs.py`.
- The "About this clip" line and its "worth mentioning" cut (OD-32, 0.04788) are retired; the old value stays in `observations.json` as history.
- No literature source, provisional, not validated. Five clips only.

## OD-40. R7 (pacing by thirds) retired (tips follow-up, item 3), supersedes R7 in OD-30 and OD-35
- R7 is hidden everywhere. Its record stays in `tips.json` with status "retired, to return per move". The 0.1871 cut is retired: `cutoffs.R7_cut.value` is null, with the old value and its derivation kept as history. The derivation tool no longer writes it.
- Reason: no source says a hip-speed gap between thirds of a clip is good or bad. The gap also mixes route shape, pauses, dynamic moves, time on the floor and camera motion, so it cannot be read as pacing. It may return as a per-move measure once hold-to-hold segmentation exists (D-018, D-019).

## OD-41. Pause measure hidden and R1 suspended until the pause measure is evaluated (tips follow-up, item 4), supersedes the display parts of OD-31, OD-34 and OD-36
- Trigger: the author labelled the 4 pauses the app found on IMG_2416 as 1 real, 2 not real, 3 not real, 4 not real (`evaluation/labels/own_clips_v0.json`). This is one clip, labelled after the fact, so it is a reason to stop showing the measure, not a test of it.
- Hidden from the review and the PDF: the pause bands, the numbered pause list, the pause count, the total pause time and the share of the clip (the catalogue's pause group carries `hidden: true`, so the measure lists, the Route page table, the comparison sentences and the PDF tables skip it). The headline numbers lose the pause count. R1's record stays in `tips.json` with status "hidden until the pause measure is evaluated".
- Kept as data: `measures.json` is unchanged. `GET /clips/{id}/hips-still-spans` replaces `GET /clips/{id}/pauses`. The CSV export names the `plateau` column `hips_still_spans`, and frames.csv on disk keeps `plateau`. The raw comparison wording (OD-36) stays in the code for when the measure returns.
- The Method page says the pause measure is being checked. The Settings switch now hides Things to try only ("Show Things to try"), because the written observations are gone.
- Report-only checks for the evaluation (no rule changed, no version or D chosen): the pause variants and the start check, both in `app/TIPS_REPORT.md` (follow-up section).
- Contract 0.6.0 (not additive). No literature source needed for hiding; the measure itself rests on D-036 and D-060 (proposed).
