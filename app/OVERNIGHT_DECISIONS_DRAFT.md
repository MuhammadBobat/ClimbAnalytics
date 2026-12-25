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
