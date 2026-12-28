# CONTRACT.md: data contract and API for the ClimbAnalytics local app

Version 0.11.0, status: proposed. This is the hand-off between the back end and the front end. Both sides build to this file. Change it only by editing this file and saying so in the commit message.

**Version note.** 0.1 was written 2026-12-24. 0.1.1 (join of the two branches, 2026-12-24) changes:
1. `GET /api/routes/{id}/compare` has a fixed shape (section 8): `{"warning", "clips": [{"id", "label", "outcome", "measures": [{"id", "label", "value", "unit", "status"}]}]}`. The front end uses it for the compare view.
2. New `GET /api/catalogue` (sections 5a and 8), stored in `app/config/measure_catalogue.json`, marked `"draft": true`. The Method page shows it.
3. There is no cancel endpoint. Cancel is a confirmed `DELETE /api/clips/{id}`, and the button reads "Cancel and delete".
4. The pelvis-speed chart tag follows the measure `pelvis_speed_median`. If that measure is missing, the tag is Not available.
5. `camera_motion` (section 6): warns when net drift is at least 10% of the video height. The cut-off is `camera_motion_warn_net_drift_frac_of_height` in `app/config/checks.json`, provisional. The old per-frame key `camera_motion_warn_px_per_frame` is removed. `value` is now the net drift as a share of the video height (was the median step).
6. `second_person` (section 6): `warn` only if the person-lock log has a row; `info` if only unused detections; else `ok`.
7. Missing values in `GET /clips/{id}/frames` are `null` and tier 4 means unavailable (section 4a, checked in J3).

**0.1.2** (overnight build, phase 2, 2026-12-24): the status tag of each measure moves into `app/config/measure_catalogue.json` (a `status` field per entry); `measure_status.json` is removed. `GET /api/catalogue` therefore carries `status` per measure (section 5a), and the Method page shows it instead of borrowing the tag of the first finished clip. No other field changes.

**0.1.3** (overnight build, phase 3): (1) `POST /clips/{id}/cancel` stops a queued or running clip and deletes it with every file. 200 `{"id", "cancelled": true, "deleted": true}`; 202 with `"deleted": false` if the job has not stopped within 20 s (it is deleted when it does); 409 `not_running` for a done or failed clip. This replaces item 3 of 0.1.1: "Cancel and delete" now calls this endpoint. `DELETE` of a running clip stays 409 `job_running`. (2) Upload limits, provisional, in `app/config/limits.json` (`max_file_mb`, `max_duration_s`). `GET /limits` returns them. An upload over a limit is refused with 413, code `file_too_large` or `clip_too_long`, and a message that names the limit. Nothing is kept. (3) `POST /clips/probe` (multipart `file`) returns `{"filename", "size_bytes", "video": {"width", "height", "fps", "duration_s", "n_frames", "codec"} | null, "problems": [{"code", "message"}], "estimate"}` and keeps nothing. Problem codes: `file_too_large`, `clip_too_long`, `unreadable`, `empty_file`. (4) `estimate` = `{"low_s", "high_s", "label": "estimate", "text", "same_resolution_as_timed", "note"}` or `null`. It is fitted in `app/config/estimate.json` from timed runs on one laptop and applies to that laptop only. `clip.json` gains `"estimate"` (the same object, set at upload).

**0.1.4** (overnight build, phase 4): catalogue entries carry plain-language fields for a climber with no technical background: `label` (everyday words), `what_it_is`, `why_you_might_care` (neutral, never good or bad), `cannot_say`, `sentence_refs` (`{"what_it_is": [...], "why_you_might_care": [...], "cannot_say": [...]}`, the `DECISIONS.md` entries each sentence rests on) and `decision_refs` (their union). The former `shows`, `cannot_say` and `label` move under `technical`. The Method page and the review panel show the plain fields; the review panel takes each row's label from the catalogue. `measures.json` keeps the technical label from `measure_labels.json`, so the API's measure objects are unchanged.

**0.1.5** (overnight build, phase 5): `GET /clips/{id}/export/pdf` is built (was 501). It returns `application/pdf`: clip name and dates, input checks (each result written as a word), the measure table (plain label, value, unit, status tag as text), what each measure means (the catalogue's plain fields), and the method and limits note. It has two labelled slots (main charts, written evaluation) that are left out until that content exists. It contains no video frames and no images. 409 `not_ready` until the clip is done.

**0.2.1** (overnight build, phase 9, robustness): (a) a fifth check, `frames_read` ("Whole file read", `warn`), appears **only** when fewer than 98% of the frames the file declares could be decoded (a damaged file used to finish as done with no word that it was cut short); the four usual checks are unchanged. (b) Upload and probe refuse with 507 `low_disk` when free disk space after the upload would fall below `min_free_disk_mb` in `app/config/limits.json` (provisional, 2000) plus twice the file. (c) Plain failure messages: interrupted jobs and pose processes stopped by a signal say "The app was stopped while this clip was processing. Retry to process it again."; a pose failure says "The pose step could not finish on this video. Retry, or delete the clip." (d) Stopping the server stops the running job's subprocesses (the clip is kept and marked interrupted, not deleted).

**0.3.0** (second overnight run, 2026-12-25). Additive; an older front end still works with it, and the new front end works with a 0.2.1 server (it shows "Not available" where a field is missing).
1. Catalogue (section 5a) gains `groups` (`[{"id", "title", "measures": [ids], "explanation": [{"text", "refs"}]}]`: one shared explanation per group of measures, each sentence with its DECISIONS.md refs; every measure is in exactly one group), `zero_note` ("This did not happen in this clip.") with `zero_note_measures` (the measures that get it when their value is exactly 0), and per entry an optional `shown_with` (the measure whose row it shares: `pelvis_speed_path_over_duration` is shown with `pelvis_speed_mean`, since the two are almost exactly the same number). The catalogue `unit` is now a plain unit (for example "share of judged moments") and may differ from the technical unit in `measures.json`, which is unchanged. `GET /api/catalogue` also carries the glossary under `glossary` (`app/config/glossary.json`: terms, the jargon and evaluative word lists, and the draft plain names of the four timeline states).
2. New `GET /api/version`: `{"app_version", "contract_version", "git_commit", "pipeline_preset"}`. `git_commit` is the short commit of the running checkout, with "+changes" when `app/` has uncommitted changes. Shown in Settings, on the Method page and in the PDF footer.
3. The PDF (section 8) groups the measures, puts the two hip-speed measures in one row, adds the zero note and a footer with the version facts.
4. checks.json (section 6) gains five input-warning rows (`upright`, `frame_rate`, `picture_size`, `clip_length`, `climber_size`), never blocking, on clips processed by 0.3.0 or later. The PDF front page lists every warning; the review shows each as a banner; `warnings_count` counts them.
5. New error codes (section 8): `damaged_file` (500, a file in the data folder could not be read), `unexpected` (500, any other server error, with a next step), `file_missing` (409, a done clip lacks a file such as play.mp4). Stage failure messages and upload refusals now end with what to do next. `clip.software.git_commit` uses the same text as `GET /api/version`.

**0.4.0** (third overnight run, 2026-12-26). Additive; every new endpoint is read-only and computed on request from a done clip's saved files (no pose re-run, no stored file changed). A 0.3.0 server answers 404 to them and the front end then shows nothing new.
1. `GET /clips/{id}/climb-window`: the DRAFT climb window from pose only (`backend/climb_window.py`, cut-offs in `app/config/climb_window.json`, derived from the own clips, OD-25; same rule shape as D-058). `{"draft": true, "exploratory": true, "status": "ok" | "no_start", "start": {"frame", "t_s"} | null, "ends": {"A", "B", "C": {"frame", "t_s"} | null}, "end_text", "message" (plain words when there is no start; the measures then use the whole clip), "note", "cutoffs", "windowed": {"A" | "B" | "C": {"available", "first", "last", "seconds", "measures": [{"id", "value"}]} | {"available": false, "reason"}}, "decision_refs"}`. The windowed measures are the frozen chain re-run on frames START..END (`backend/rechain.py`). Whole-clip measures stay the headline. 409 `not_ready` until done; 409 `not_available` when the config file is missing.
2. `GET /clips/{id}/reliability`: per body group (hips, shoulders, each hand, each foot) the frames and seconds seen, filled across a gap and not estimated, from frames.csv tiers (OD-27). `{"n_frames", "fps", "duration_s", "groups": [{"id", "name", "joints", "frames": {"seen", "filled", "not_estimated"}, "seconds": {...}, "text"}], "warnings": [{"id", "label"}], "explanation": [str], "decision_refs"}`. Counts only; no labels, no thresholds.
3. `GET /clips/{id}/observations`: written observations, feedback tier 1 (OD-28). `{"exploratory": true, "show": bool, "sentences": [{"id", "text", "measure_ids", "decision_refs", "time_range_s": [start, end], "jump_to_s", "status": "exploratory"}]}`, at most 6. `show` is the Settings switch; the front end hides the section when false.
4. `PUT /settings` also accepts `{"show_observations": true | false}` (alone or with `sex`); `GET /settings` returns it once set. Absent means on.
5. `GET /routes/{id}/compare` adds `comparison` when exactly two distinct clips are given: `{"exploratory", "a": {"id", "name"}, "b", "always": [str, str], "intro", "warnings": [str], "sentences": [{"measure_id", "verdict": "similar" | "higher" | "lower" | "no_floor" | "missing", "text", "band", "difference"}], "noise_floor": {"covers", "not_covered", "sigma_torso"} | null, "decision_refs"}` (OD-29). "similar" uses `app/config/noise_floor.json` (pose noise only, OD-26). All wording is in `app/config/comparison_wording.json`.

**0.11.0** (one comparison warning, finish-1228-merge, 2026-12-28; author's decision; DECISIONS.md D-102). **Not additive**: two fields are removed and the wording keys change, so a 0.10.0 front end on a 0.11.0 server shows no difference warning in Compare two (it reads `comparison.warnings`), and a 0.11.0 front end on a 0.10.0 server shows only the standing sentence. Why: when two attempts differed in picture size, Compare two showed two warnings (the camera-position one, `warn_size`, and the frame-rate and picture-size one, `warn_recording`), and the page showed the standing "Camera position was not checked" banner beside them. The author decided that a comparison shows ONE warning.
1. **Removed** `comparison.warnings` (`[str]`). **Added** `comparison.caution`: `null` when nothing differs, else `{"title": "Compare with care", "causes": [id], "lines": [{"id", "text"}], "text", "decision_refs"}`. Line ids in order: `camera_motion` (the camera-motion check differs) or `camera_moved` (it warned in both), `picture_size`, `frame_rate`, `speed_check` (once, when the picture size or the frame rate differs; the D-069 robustness-check sentence), `basis` (D-098), and always last `end`, the standing sentence `warning`. `causes` is the line ids without `speed_check` and `end`. `text` is the lines joined with spaces. Every cause warned about before is still a line: the picture-size line keeps the camera-position sentence and adds that hip speed changes with picture size. The rules are unchanged (frame rates differ when apart by more than 2% of the higher one; sizes upright and exact; D-101).
2. **Removed** `recording.warning` (`str | null`). **Added** top-level `caution`, the same shape, over every clip asked, with the `picture_size`, `frame_rate`, `speed_check` and `end` lines only (as before, the table view does not compare camera checks). `recording` keeps its other fields with their meaning.
3. `warning` (the standing sentence) is unchanged. The Route page shows exactly one "Compare with care" warning banner (`data-testid="compare-caution"`) in each mode: in Table and chart the page `caution`, in Compare two `comparison.caution`, each as a list of its lines; with no caution, `warning` alone, as before.
4. `app/config/comparison_wording.json`: `warn_camera`, `warn_camera_moved`, `warn_size`, `warn_recording`, `warn_recording_what`, `recording_item` and `warn_basis` are replaced by `caution_title`, `cause_camera_motion`, `cause_camera_moved`, `cause_picture_size`, `cause_frame_rate`, `speed_check`, `size_item`, `fps_item`, `cause_basis` and `caution_end`. Long sentences are split; no claim is added. Nothing else in the repo read the removed fields or keys (checked by a search of `app/`, `evaluation/`, `validation/` and the root modules, and by `app/tests/backend/test_recording_warning.py`). No measure, threshold or number changes; the PDF has no comparison and is unchanged.

**0.11.0, unchanged by guide-and-log-tidy (2026-12-28; DECISIONS.md D-101).** No field is added, removed or renamed, so the version stays 0.11.0 and the change is additive. The author approved the filming guide and removed its "Filming session list" section. `GET /filming-guide` still serves `docs/FILMING_GUIDE.md` as written, so its `markdown` no longer has that section; the first-use dialog and the Method page show the whole guide, with no checklist. Nothing else in the repo reads the removed text (checked by a search and by `app/tests/backend/test_filming_guide.py`).

**0.10.0** (product finish, job 9, finish-1228, 2026-12-28; DECISIONS.md D-100, D-101). **Additive only**: no field is removed, renamed or given a new meaning, so a 0.9.0 front end works with a 0.10.0 server, and the new front end on a 0.9.0 server shows no frame-rate warning and falls back to its old filming text.
1. `GET /routes/{id}/compare` adds `recording`: `{"frame_rate_differs", "picture_size_differs", "differs", "clips": [{"id", "fps", "width", "height"}], "fps_tolerance_share": 0.02, "warning": str | null, "decision_refs"}`, over every clip asked. Frame rates differ when apart by more than 2% of the higher one; sizes are the upright width and height, compared exactly. When exactly two clips are compared, `comparison.warnings` also carries the same sentence (`comparison_wording.json` `warn_recording`); `warn_size` is unchanged beside it. The Route page shows `recording.warning` in Table and chart mode and `comparison.warnings` in Compare two, each as a "Compare with care" warning banner (the style of `warn_basis`). The PDF has no comparison, so it is unchanged.
2. New `GET /filming-guide`: `{"source": "docs/FILMING_GUIDE.md", "markdown", "decision_refs"}`, the guide file as written (409 `not_available` if the file is missing). Shown once on first use (Upload page dialog, without the session list) and in full on the Method page. (The session list was removed from the guide on 2026-12-28; see the note above.)
3. Local-server checks (D-100), on every request: a Host name other than `127.0.0.1` or `localhost` gets 403 `forbidden_host`; an Origin other than `http://` + the Host, or `Sec-Fetch-Site` `cross-site`/`same-site` outside a top-level page visit, gets 403 `forbidden_origin`. A request with neither header (typing the address, curl, scripts) passes. No CORS headers are ever sent.
4. Offline running (D-100): no model is ever downloaded; a missing ViTPose cache now fails the pose stage with a message naming it (the stage's failure shape is unchanged).

**0.9.0** (UI tidy-up, ui-tidy-1228, 2026-12-28; DECISIONS.md D-098, D-099). The API shape is additive: no field is removed or renamed, so a 0.8.0 front end works with a 0.9.0 server and the new front end works with a 0.8.0 server (it then treats the whole-clip measures as the headline, as before). One behaviour change, the author's headline decision (D-098, supersedes D-097 item 1): while a corrected start and end is saved, the headline numbers ARE the measures inside it; the whole-clip set is not shown beside them; undo restores the whole clip. Which basis is used is decided in one place, `backend/headline.py`.
1. `GET /clips/{id}` adds `headline`: `{"basis": "whole_clip" | "corrected_window", "corrected_by_you", "label": "Corrected by you" | null, "window": {"start_s", "end_s", "first", "last", "seconds", "text"} | null, "note": "* Based on your corrected start and end (1.2 s to 25.55 s)" | null, "unavailable_reason", "decision_refs", "measures": [measure + "basis"]}` (null until done). `measures` stays the whole clip, unchanged. The pause measures (`plateau_*`) are not recalculated in a window and keep `basis: "whole_clip"`. A window too short to measure keeps the whole-clip headline and gives `unavailable_reason`.
2. `GET /routes/{id}/compare`: each `clips[]` entry adds `basis`, `corrected_by_you`, `window`, `note`, `unavailable_reason`; its `measures` are the headline measures (each with `basis`), so their values are the window's when a correction is saved. `comparison` uses the same values, adds `a.basis` and `b.basis`, and adds the `warn_basis` warning (`app/config/comparison_wording.json`) when one attempt uses a corrected window and the other the whole clip.
3. `GET /clips/{id}/export/corrections` adds `headline_basis` (`{"basis", "corrected_by_you", "window", "note", "unavailable_reason"}`). The frames CSV stays byte-identical (it has no headline numbers; the Export tab says it is the whole clip).
4. PDF: one headline set. Page 1 and the "All measures" table use the headline basis, marked once with an asterisk line and one "Corrected by you" label; the separate window section and its per-row "Marked" column are removed. The charts show the whole clip with the corrected window shaded (hip speed) or marked by dashed lines (timeline). Status: one note per section; a row names its status only where it is not exploratory (D-099).
5. Catalogue: `state_share_unknown` unit reads "share of the whole clip, judged or not" (it is a share of all frames by design, while the four time shares are shares of judged moments). Wording only.

**0.8.0** (Moves tab and corrections, job 7, 2026-12-28; DECISIONS.md D-097). The API is additive and backward compatible: no field of 0.7.0 is removed or renamed, so a 0.7.0 front end works with a 0.8.0 server, and the new front end on a 0.7.0 server gets 404 from the new endpoints and shows nothing new. Two behaviour changes: (a) the front end now hides every hold-based item (hold layers, route check, Moves tab, route and move corrections) unless the new Settings switch is on; (b) the route correction is stored in `corrections.json` instead of `route_correction.json` (the old file is still read; `PUT`/`DELETE /clips/{id}/route/correction` keep their shape) and it now changes the hold-based top hold in the Moves tab.
1. `PUT /settings` accepts `{"show_hold_results": true | false}` ("Show hold-based results (for testing)", Exploratory, Unvalidated); absent means **off**.
2. New `GET /clips/{id}/moves`, `GET /clips/{id}/corrections`, `PUT /clips/{id}/corrections/window | route | moves`, `DELETE /clips/{id}/corrections/{part}`, `DELETE /clips/{id}/corrections`, `GET /clips/{id}/export/corrections`, `GET /clips/{id}/export/moves-csv` (section 13).
3. `GET /clips/{id}/route` adds `corrected_by_you` (bool).
4. The PDF marks a corrected climb window "Corrected by you" on the front page and adds a section of the measures inside it. Nothing hold-based is in the PDF.
5. `validation/score_own_labels.py` and the labelling tool refuse any object with `kind: "climber_correction"` or `not_a_label: true`.

**0.7.0** (labelling job 6, 2026-12-28). Additive and backward compatible: no field of 0.6.0 is changed or removed, so a 0.6.0 front end works with a 0.7.0 server and the new front end's hidden page answers 404 on a 0.6.0 server.
1. New hidden labelling endpoints under `/api/labelling/...` (section 12) and a page at `#/labelling` that is not in the navigation.
2. `GET /clips/{id}/tips`: R6's status in `app/config/tips.json` is now "hidden pending a hold-based start" (D-075 update, D-088, D-094), so **no rule is active**, `main` and `more` are empty on every clip and the front end shows `empty_text` ("Nothing stood out in this clip.", D-093). `hidden_rules` lists R6. The shape is unchanged.

**0.6.0** (tips follow-up, 2026-12-26). Not additive: items 2, 3 and 5 change or remove fields of 0.5.0. A 0.5.0 front end on a 0.6.0 server shows no pauses (the old endpoint answers 404) and an empty observations section.
1. Things to try (`GET /clips/{id}/tips`): only rules whose status in `app/config/tips.json` is `active` run, and only R6 is active (0.7.0: R6 hidden too, no rule active). R1 is "hidden until the pause measure is evaluated" (OD-41), R7 is "retired, to return per move" with its cut retired (OD-40), and R15 is removed: filming and data-quality problems are warnings only (OD-38). `hidden_rules` lists them. No card has `about: "filming"`.
2. `GET /clips/{id}/pauses` is removed. `GET /clips/{id}/hips-still-spans` returns the same spans as data only: `{"name": "hips_still_spans", "status", "shown": false, "note", "count", "spans": [{"n", "first", "last", "start_s", "end_s", "duration_s"}], "total_s", "min_duration_s", "displacement_torso", "decision_refs"}` (OD-41).
3. `GET /clips/{id}/export/csv`: the `plateau` column is exported as `hips_still_spans` (1 inside a span). Every row is byte-identical to frames.csv; frames.csv on disk keeps the pipeline name `plateau`.
4. `GET /catalogue`: a group may carry `"hidden": true`, `hidden_note` and `hidden_refs`. The pause group is hidden (OD-41): its measures stay in `measures.json` and `GET /clips/{id}`, but the review, the Route page, the comparison and the PDF do not show them. The comparison has no `plateau_*` sentence.
5. `GET /clips/{id}/observations` returns `{"exploratory", "show", "sentences": [], "about": null, "suspended": {"pauses", "about_clip"}}`: the pause line is hidden (OD-41) and the About line is replaced by body-point warnings (OD-39).
6. `GET /clips/{id}/reliability` adds `longest_gaps` (`[{"id", "name", "frames", "first", "last", "seconds"}]`: per body group the longest run of frames in a row not fully seen) and `body_warnings` (`[{"id", "group", "label", "detail", "seconds", "time_range_s", "cut_s", "decision_refs"}]`: groups whose longest run is above `cut_s` in `app/config/body_point_warning.json`, provisional, OD-39). The review shows each as a warning banner at the top; the PDF lists them with the input warnings on its front page. The Body points seen panel and PDF section are removed.
7. PDF: no pause band, caption, table, headline, sentence or appendix column; no written observations; the headline numbers are typical hip speed and time the app could not judge.
8. The Settings switch `show_observations` now hides Things to try only; its label is "Show Things to try".

**0.5.0** (tips job, 2026-12-26). Additive except item 3, whose old fields are replaced; a 0.4.0 server answers 404 to the new endpoints and the front end then shows nothing new.
1. `GET /clips/{id}/pauses`: the single source of the pause list (`backend/pauses.py`, OD-34). The plateau stops (D-036, D-060) are found again from frames.csv with the clip's own settings, so two pauses that touch stay two. `{"status", "count", "pauses": [{"n", "first", "last", "start_s", "end_s", "duration_s"}], "total_s", "stored_count", "min_duration_s", "displacement_torso", "decision_refs"}`. `count` equals `measures.json` `plateau_count`. The review text, the chart bands, the PDF caption, the PDF table and the headline all read this list.
2. `GET /clips/{id}/tips`: the "Things to try" section (`backend/tips.py`, rules in `app/config/tips.json`, OD-30). `{"exploratory": true, "show": bool, "title", "note", "labels", "empty_text", "more_label", "main": [card] (at most 3), "more": [card], "hidden_rules": [{"id", "status"}]}`. A card is `{"rule_id", "card_id", "title", "about": "climbing" | "filming", "saw": [str], "try", "limits", "evidence": {"id", "text", "note"}, "status": "exploratory", "decision_refs", "time_range_s": [a, b], "jump_to_s", "go_to_label", "measure_ids", "where", "beyond_floor" | null}`. Empty `main` means no card fired; the front end shows `empty_text`.
3. `GET /clips/{id}/observations` now returns `{"exploratory", "show", "sentences": [...], "about": {...} | null}`. The four generic sentences are gone (OD-31). The only sentence is id `pauses`: `{"id", "text", "items": [{"n", "text", "time_range_s", "jump_to_s"}], "count", "measure_ids", "decision_refs", "time_range_s", "jump_to_s", "status"}`. `about` (the "About this clip" line) is present only when an input check warned or a body part passed the "worth mentioning" cut (OD-32): `{"id": "about_clip", "title", "text", "parts", "warnings", "cut", "decision_refs", "status"}`.
4. `GET /routes/{id}/compare`: `comparison.sentences[].verdict` may be `"raw"` when the measure's noise band is 0 (the pause count, OD-36). The text gives the two counts and the raw difference and says the app does not say if it is real.
5. `app/config/climb_window.json` keeps `n_stay_s`, `n_hold_s`, `n_ref_s` in seconds (OD-33); frames come from each clip's own frame rate. `climb-window.cutoffs` carries the `*_s` keys and the frame values used.
6. The Settings switch `show_observations` now hides both Things to try and written observations; its label is "Show Things to try and written observations". The PDF puts Things to try on page 1 after the headline numbers.

**0.2.0** (overnight build, phase 6): the hold layer of section 10, **switched off and exploratory**. New: `GET /hold-layer` (`{"enabled", "exploratory": true, "unset_params", "params"}`), `GET /clips/{id}/reference-frame` (JPEG), `GET /clips/{id}/holds`, `GET /clips/{id}/route`, `PUT /clips/{id}/route/correction` (`{"add": [ids], "remove": [ids], "start_holds": [ids] | null}`), `DELETE /clips/{id}/route/correction`, `GET /clips/{id}/contacts`. Each answers 409 `not_available` when the clip has no hold data. The `holds_route` stage runs only when all five parameters in `app/config/hold_layer.json` are set; they are unset, so it stays `skipped`. Section 10 below gives the file shapes. No hold or route accuracy is claimed.

It is based on the read-only check of 2026-12-24 (what the pipeline saves today) and on the product requirements in `claude/PROJECT_PLAN.md`, step 5.4.

## 1. Rules

- The app is local. One climber per install. No accounts. No hosting. It listens on 127.0.0.1 only, refuses other Host names and other websites' requests, and never needs the network (0.10.0, D-100).
- Nothing here invents a measure. A measure exists only if an existing pipeline function already returns it.
- A missing value is an empty cell or `null`. Never `0`, never a guess.
- Every measure carries a status in the data (measures.json, the API, the exports, the catalogue). The tags are temporary and will be removed once everything is available. Keep them in one place. Since 0.9.0 (D-099) the screens and the PDF show one status note per page or section for the default (exploratory) and a tag only on an item whose status differs; the Method page shows every measure's status.
- Input checks never block. Only an unreadable file stops a clip.
- The hold layer (holds, route, contacts) is built in 0.2.0 but switched off until its five settings are set (section 10). Everything it shows is exploratory.
- Ego-Exo4D footage never enters the app, its tests or its fixtures.
- Test fixtures made by hand or by script are labelled `"source": "synthetic"` in `clip.json`.

## 2. Folder layout

Everything the app writes lives under `app/data/`, which is gitignored.

```
app/data/settings.json
app/data/routes.json
app/data/clips/<clip_id>/
    clip.json        job record, video facts, settings used, attempt record
    checks.json      input checks
    measures.json    per-clip measures with status tags (only when state is done)
    frames.csv       one row per frame (only when state is done)
    thumb.jpg        first usable frame, small
    play.mp4         browser-playable copy (H.264, upright, rotation applied)
    original.<ext>   the uploaded file, untouched
    work/            temporary pipeline output, safe to delete
    exports/         files made on request
    corrections.json the climber's corrections (0.8.0, section 13); never a label, never a system file
```

`clip_id` is `c_` plus 8 lowercase hex characters.

## 3. clip.json

```
{
  "schema_version": "0.1",
  "id": "c_1a2b3c4d",
  "source": "upload" | "synthetic",
  "original_filename": "IMG_2412.MOV",
  "created_at": "2026-12-24T16:30:00Z",
  "state": "queued" | "running" | "done" | "failed",
  "stage": "pose",                      current stage id, or null when done
  "progress": 0.0 to 1.0,
  "stages": [
    {"id": "uploaded",    "label": "Uploaded",         "status": "done",    "seconds": 1.2},
    {"id": "checks",      "label": "Checks",           "status": "done",    "seconds": 6.0},
    {"id": "pose",        "label": "Pose",             "status": "run",     "seconds": null},
    {"id": "measures",    "label": "Measures",         "status": "wait",    "seconds": null},
    {"id": "holds_route", "label": "Holds and route",  "status": "skipped", "seconds": null}
  ],
  "failure": null | {"stage": "checks", "message": "The file could not be read."},
  "video": {
    "width": 1080, "height": 1920,           upright size, after rotation
    "fps": 29.97, "n_frames": 362, "duration_s": 12.08,
    "rotation_deg_applied": 90,
    "codec_in": "hevc",
    "coordinate_space": "upright_pixels"      x right, y down, origin top left
  },
  "settings_used": {
    "sex": "male" | "female",
    "preset": "yolov8l-pose-gate0.5",         D-050
    "threshold_z": 1.0, "min_state_duration_s": 0.2,     D-004a
    "tier2_mirror": false,                    D-051
    "pelvis_plateau": {"displacement_torso": 0.35, "min_duration_s": 3},   D-060
    "decisions": ["D-004a", "D-026", "D-035", "D-036", "D-050", "D-051", "D-060"]
  },
  "attempt": {"route_id": null | "r_xxxx", "outcome": null | "topped" | "not_topped" | "not_sure", "note": ""},
  "software": {"git_commit": "abc1234", "python": "3.14.7", "packages": {"numpy": "2.3.2", "torch": "2.11.0", "ultralytics": "8.4.108", "transformers": "5.14.1"}},
  "timings_s": {"pose": 80.3, "measures": 0.1}
}
```

Stage status values: `wait`, `run`, `done`, `failed`, `skipped`. The front end shows `skipped` as "Not available" (the hold layer is not in this version).

The `attempt` record holds labels only. It is never an input to any measure.

## 4. frames.csv

One row per video frame, in order. Coordinates are pixels in the upright frame. `t_s = frame_idx / fps`.

Columns, in this order:

1. `frame_idx`, `t_s`
2. `climber_found` (1 or 0), `n_person_boxes`
3. `box_x1`, `box_y1`, `box_x2`, `box_y2` (empty when no climber)
4. For each COCO joint in this order: nose, left_eye, right_eye, left_ear, right_ear, left_shoulder, right_shoulder, left_elbow, right_elbow, left_wrist, right_wrist, left_hip, right_hip, left_knee, right_knee, left_ankle, right_ankle, four columns named `<joint>_x`, `<joint>_y`, `<joint>_conf`, `<joint>_tier`
   - `x`, `y` are the gap-filled position (empty when there is no position, for example tier 3 or no climber).
   - `conf` is the pose model's confidence for the observed keypoint (empty when none).
   - `tier` is the value `occlusion_handling` reports for that joint and frame. 0 means observed. The back end must write the values it actually finds and list them in `app/BACKEND_NOTES.md`.
5. `com_x`, `com_y`: working CoM (D-026, `compute_com_working`) for the sex used.
6. `pelvis_x`, `pelvis_y`: hip midpoint.
7. `pelvis_speed_torso_per_s`: D-036 pelvis speed in torso lengths per second.
8. `state`: `immobility`, `postural_regulation`, `hold_interaction`, `traction` or `unknown`. `state_raw`: the same before the minimum-duration step. `state_unknown_reason`: the classifier's reason, or empty.
9. `plateau`: 1 if the frame lies inside a pelvis plateau stop (D-060), else 0.

## 4a. How `GET /clips/{id}/frames` carries missing values and tiers (checked on a real 12 s own clip, 2026-12-24)

- A missing value is JSON `null`. The server never sends `NaN` or `Infinity`. The front end reads `null` (and `""`) as "not there".
- Tier codes: `0` observed, `1` tier 1 (legacy, never seen), `2` filled across a gap (has a position), `3` stale (no position), `4` unavailable (no position). Face points (nose, eyes, ears) are not gap-filled: they have a position and tier `0` where observed, and `null` x, y, conf and tier where not.
- The front end draws only joints that have both `x` and `y`. A joint is drawn as filled (dotted) only for tiers 1 to 3.
- The API base is `/api` (`app/frontend/config.js`); the real server serves `app/frontend/` from `/`.

## 5. measures.json

```
{
  "schema_version": "0.1",
  "measures": [
    {"id": "state_share_traction", "label": "Time in traction", "value": 0.07, "unit": "share of classified frames",
     "status": "exploratory", "decision_refs": ["D-035"], "source": "state_classifier.ClassificationResult.summary", "note": ""}
  ]
}
```

- `status` is one of `available`, `exploratory`, `reference`, `not_available`.
- A measure exists only if an existing function returns it: one measure per value returned by `ClassificationResult.summary()`, `absolute_immobility.speed_summary()` and `plateau_stops()`. Do not add new measures.
- If a value could not be computed, write `"value": null` and `"status": "not_available"`.
- Labels and units come from `app/config/measure_labels.json` (plain language, taken from the functions' docstrings; the author reviews it).
- Status comes from the `status` field of each entry in `app/config/measure_catalogue.json` (merged from the former `measure_status.json`, version 0.1.2). Every measure defaults to `exploratory` (every decision involved is still proposed). The author edits that field to promote a measure.

## 5a. Catalogue (`GET /api/catalogue`)

```
{"draft": true,
 "measures": [{"id", "label", "unit", "status", "what_it_is", "why_you_might_care", "cannot_say",
               "sentence_refs": {"what_it_is": ["D-036"], "why_you_might_care": ["D-036"], "cannot_say": ["D-008"]},
               "decision_refs": ["D-008", "D-036"], "technical": {"label", "shows", "cannot_say", "decision_refs"}}],
 "tags": [{"id": "available" | "exploratory" | "reference" | "not_available", "label", "meaning"}]}
```

One entry per measure id in `measure_labels.json`. `shows` and `cannot_say` are one plain sentence each, taken only from the definitions and limits already written in `DECISIONS.md` and `ARCHITECTURE.md` (the D-number is in `decision_refs`). The tag meanings are a draft for the author to edit. Source: `app/config/measure_catalogue.json`.

## 6. checks.json

```
[
  {"id": "climber_found", "label": "Climber found", "result": "ok" | "warn" | "info" | "unknown", "value": 0.98, "detail": "Climber found in 98% of frames."},
  {"id": "second_person", ...}, {"id": "empty_wall_start", ...}, {"id": "camera_motion", ...}
  (+ {"id": "frames_read", ...} only when part of the file could not be read, 0.2.1)
  (+ {"id": "upright", ...}, {"id": "frame_rate", ...}, {"id": "picture_size", ...}, {"id": "clip_length", ...},
     {"id": "climber_size", ...} when checks.json in app/config has "input_warnings", 0.3.0)
]
```

- `climber_found`: `warn` only if no frame has a climber. Otherwise `info` with the share of frames.
- `second_person`: `warn` only if the person-lock log (`<clip>_lock.csv`) has at least one row, meaning the lock refused a box it would otherwise have chosen. Otherwise, if any frame has an unused detection at confidence 0.25 or above, `info` with the share of frames in `value` and the sentence "Other people may be in frame. The climber was tracked without ambiguity." Otherwise `ok`. No new threshold.
- `empty_wall_start`: `ok` if a person-free opening frame exists (existing scan), else `warn`. `unknown` if the scan cannot run.
- `camera_motion`: measured values (median step in px per frame, net drift in px, both in upright pixels) using the existing 6.2 / 6.3 diagnostic, unedited. `warn` when the net drift is at least `camera_motion_warn_net_drift_frac_of_height` (0.10) times the video height. The cut-off is stored in `app/config/checks.json` with `"provisional": true` and the note "Set after seeing five own clips (only one with real camera movement). Not validated." Below the cut-off the result is `info` and shows the numbers. `value` is the net drift as a share of the video height. `unknown` if the estimate cannot run.
- Input warnings (0.3.0, `backend/input_warnings.py`). Cut-offs in `app/config/checks.json` under `"input_warnings"`, `"provisional": true`, set from the five own clips and rotated copies of one of them (OVERNIGHT_REPORT_2.md, phase 4). No literature source. Each row is `ok`, `warn` or `unknown`:
  - `upright`: circular mean of the torso direction (hip midpoint to shoulder midpoint, frames where all four trunk joints were observed). `warn` when it is more than `upright_max_deg` from straight up; the detail also states the picture shape and whether a rotation tag was applied. `unknown` below `upright_min_frames` such frames. `value` = mean angle in degrees (0 = upright, ±180 = upside down).
  - `frame_rate`: `warn` below `min_fps`. `value` = fps.
  - `picture_size`: `warn` when the upright picture's short side is below `min_short_side_px`. `value` = pixels.
  - `clip_length`: `warn` below `min_duration_s`. `value` = seconds.
  - `climber_size`: median, over frames with a climber, of the box's longer side as a share of the picture's longer side; `warn` below `min_climber_share`. `unknown` when no climber was found. `value` = the share.
  - Clips processed before 0.3.0 keep their old checks.json; the new rows appear only on clips processed by 0.3.0 or later.
- None of these stops a clip.

## 7. settings.json and routes.json

```
settings.json  {"schema_version": "0.1", "sex": null | "male" | "female"}
routes.json    [{"id": "r_ab12cd34", "name": "[Route name]", "grade": null | 0..15, "clip_ids": ["c_1a2b3c4d"]}]
```

`sex` has no default. Uploading with `sex` unset is refused (409, code `sex_required`). `grade` is an optional integer from 0 to 15 (V0 to V15). It is a label only. The climber assigns clips to routes by hand.

## 8. API (version 0.11.0)

All paths start with `/api`. JSON in and out. Errors: `{"error": {"code": "...", "message": "..."}}` with an HTTP status. The server also serves the front end from `/`.

| Method and path | Purpose |
|---|---|
| `GET /settings`, `PUT /settings` | read and set `sex`, `show_observations`, `show_hold_results` (0.8.0) |
| `POST /clips` (multipart field `file`) | upload; returns 202 `{"id": "..."}`; 409 `sex_required` if sex is unset |
| `GET /clips` | list: id, original_filename, created_at, state, stage, progress, duration_s, route_id, outcome, warnings_count, thumb_url |
| `GET /clips/{id}` | `{"clip": clip.json, "checks": [...], "measures": [...] or null, "headline": {...} or null}` (`headline` since 0.9.0, D-098) |
| `GET /clips/{id}/frames` | `{"fps": 29.97, "n_frames": 362, "columns": {"t_s": [...], "com_x": [...], ...}}`; add `?format=csv` for the raw file |
| `GET /clips/{id}/video` | `play.mp4`, with HTTP range requests |
| `GET /clips/{id}/thumb` | `thumb.jpg` |
| `POST /clips/{id}/retry` | run a failed clip again |
| `POST /clips/{id}/cancel` | stop a queued or running clip and delete it (0.1.3) |
| `POST /clips/probe` (multipart `file`) | facts, limit problems and time estimate of a file; nothing kept (0.1.3) |
| `GET /limits` | upload limits, provisional (0.1.3) |
| `PATCH /clips/{id}` | set `route_id`, `outcome`, `note` |
| `DELETE /clips/{id}` | delete one clip and every file |
| `DELETE /clips?confirm=delete-all` | delete all clips and routes |
| `GET /routes`, `POST /routes` | list, create `{name, grade?}` |
| `PATCH /routes/{id}`, `DELETE /routes/{id}` | rename, set grade; delete (clips become unassigned) |
| `GET /routes/{id}/compare?clips=a,b` | `{"warning": "Camera position was not checked. Compare with care.", "clips": [{"id", "label", "outcome", "measures": [{"id", "label", "value", "unit", "status"}]}]}`, in the order asked; `recording` since 0.10.0; `caution` (one warning) since 0.11.0, which removes `recording.warning` and `comparison.warnings` |
| `GET /hold-layer`, `GET /clips/{id}/reference-frame`, `/holds`, `/route`, `/contacts`; `PUT`, `DELETE /clips/{id}/route/correction` | hold layer, switched off, exploratory (0.2.0, section 10) |
| `GET /catalogue` | the measure catalogue and tag meanings (section 5a), draft; with `groups`, `zero_note` and `glossary` (0.3.0) |
| `GET /version` | app version, contract version, git commit, pipeline preset (0.3.0) |
| `GET /filming-guide` | the filming guide, `docs/FILMING_GUIDE.md` as written (0.10.0) |
| `GET /clips/{id}/climb-window` | draft climb window and windowed measures (0.4.0, exploratory) |
| `GET /clips/{id}/reliability` | seconds and frames each body group was seen, filled, not estimated (0.4.0); longest gaps and body-point warnings (0.6.0) |
| `GET /clips/{id}/observations` | written observations: switched off in 0.6.0 (empty, with the reason) |
| `GET /clips/{id}/hips-still-spans` | spans in which the hips stayed still, data only while the pause measure is checked (0.6.0; was `/pauses` in 0.5.0) |
| `GET /clips/{id}/tips` | Things to try cards, at most 3 main plus a drop-down; no rule active since 0.7.0, so every clip shows the empty text (0.5.0, 0.6.0, 0.7.0, exploratory) |
| `GET /clips/{id}/moves`, `/corrections`; `PUT /clips/{id}/corrections/{window,route,moves}`; `DELETE /clips/{id}/corrections[/{part}]` | Moves tab and climber corrections (0.8.0, section 13, exploratory) |
| `GET /clips/{id}/export/corrections`, `/export/moves-csv` | corrections JSON (marked not a label) and the move list as CSV (0.8.0) |
| `/labelling/...` (section 12) | hidden labelling page: labels, hold layout for labelling, the system's guess (0.7.0, exploratory) |
| `GET /storage` | `{"used_bytes", "videos_bytes", "results_bytes"}` |
| `GET /clips/{id}/export/csv` | `frames.csv` as a download |
| `GET /clips/{id}/export/overlay` | overlay video (skeleton), H.264, made on request; `501` until built |
| `GET /clips/{id}/export/pdf` | the clip report PDF (0.1.5) |

The front end offers "Cancel and delete" on a queued or running clip, which asks for confirmation and then calls `POST /clips/{id}/cancel` (0.1.3).

Jobs run one at a time in the background. They survive closing the browser. After a restart, a job left `running` is set to `failed` with the message "The app was stopped while this clip was processing. Retry to process it again." (0.2.1; was "Interrupted. Retry."). A pose process stopped by a signal while the server shuts down gets the same message.

## 9. Front-end drawing

The player plays `play.mp4`. The skeleton overlay, CoM and charts are drawn in the browser from the `frames` data (the design system's `v-*` classes), synced to the video time. The exported overlay video is a separate render. `mp4v` files are not playable in browsers, so never use them for `play.mp4`.

## 10. Hold layer (0.2.0: plumbing built, switched off, exploratory)

The stage is `holds_route`. It runs only when all five parameters in `app/config/hold_layer.json` are set (`contact_margin_sqrt_area`, `min_contact_duration_s`, `second_start_window_s`, `colour_cutoff_delta_e`, `cluster_radius_k`; the `hold_contact.py` placeholders, D-046 and D-047). They are unset, so the stage is `skipped` and the front end shows "Not available". When it runs, it writes in the clip folder:

```
reference.jpg        the frame the layout was found on (person-free opening frame, or the first sampled frame)
holds.json           {"schema_version": "0.2", "exploratory": true, "layout_source": "opening_frame" | "merge", "frame_index",
                      "coordinate_space": "upright_pixels", "holds": [{"id", "class": "hold" | "volume" | "descent_hold", "polygon": [[x, y]], "centroid", "conf"}]}
route.json           {"schema_version": "0.2", "exploratory": true, "status", "start_holds", "route_hold_ids", "finish_hold",
                      "progress_holds", "furthest_hold", "params", "unknown_share", "short_dropped"}
contacts.csv         hold_id, limb, class, start_frame, end_frame, start_s, duration_s, provenance (observed | filled)
route_correction.json  before 0.8.0: the user's tap-to-correct {"add", "remove", "start_holds", "updated_at"}; since 0.8.0 kept as the
                      route part of corrections.json (section 13) and changes the Moves tab top hold only, never a whole-clip measure
```

`GET /clips/{id}/route` returns `route.json` with the correction applied (`route_hold_ids`, `start_holds`) plus `found_route_hold_ids`, `found_start_holds`, `corrected` and `correction`. Contacts that rest on stale (tier-3) or unavailable keypoints are never events (D-018). `contact_*` columns in `frames.csv` are not added (the events are in `contacts.csv`). The front end requests these files only when the `holds_route` stage is `done`. Overlay layers Holds, Route and Contacts and the Route check screen (`#/clips/<id>/route`) are tagged Exploratory.

## 12. Hidden labelling page (0.7.0, exploratory; DECISIONS.md D-095)

Reached by `#/labelling` and `#/labelling/<clip id>` only; not in the navigation. Nothing here is shown in the review, and nothing here changes a measure, a status or a threshold.

| Method and path | Purpose |
|---|---|
| `GET /labelling/clips` | `{"labels_file", "clips": [{"id", "original_filename", "created_at", "duration_s", "labellings": [summary]}]}`, done clips only |
| `GET /labelling/clips/{id}` | `{"clip", "app_clip_id", "labels_file", "labellings": [summary], "current": labelling or null, "v0", "layout", "video", "hold_layer_ran"}`; earlier labellings only as summaries |
| `POST /labelling/clips/{id}/layout` | find the holds once for labelling (the hold layer's layout step, unedited) into `<clip>/labelling/holds.json` and `reference.jpg`; 201 layout; 409 `exists` (never overwritten) |
| `GET /labelling/clips/{id}/reference-frame` | the layout's reference frame (JPEG); 409 `not_available` |
| `POST /labelling/clips/{id}/labellings` | start a labelling (`L1`, `L2`, ...); 201 |
| `PUT /labelling/clips/{id}/labellings/{lid}` | `{"start_s", "end_s", "contacts": [{"limb", "hold_id", "start_s", "end_s"}], "pauses": [{"start_s", "end_s"}], "reason"?}`; 400 `reason_required` after the guess was seen; 409 `not_latest`, `no_layout`, `layout_changed` |
| `POST /labelling/clips/{id}/labellings/{lid}/reveal` | records `guess_seen_at`, then returns `{"guess", "compare", "labelling"}` |
| `GET /labelling/clips/{id}/labellings/{lid}/guess` | the same; 409 `guess_hidden` before the reveal |

`limb` is `left_hand`, `right_hand`, `left_foot` or `right_foot` (the app follows the wrist and ankle points). A labelling is `{"id", "app_clip_id", "fps", "n_frames", "duration_s", "started_at", "updated_at", "guess_seen_at", "prior_guess_seen", "layout": {"source": "hold_layer" | "labelling", "fingerprint"}, "start_s", "end_s", "contacts": [{"limb", "hold_id", "hold_class", "hold_centroid", "start_s", "end_s"}], "pauses", "revisions": [{"date", "reason", "post_hoc": true, "field", "before", "after"}]}`, stored in `evaluation/labels/own_clips_v0.json` under each clip's `labellings` (the v0 fields are kept). `guess` has the schema `climbanalytics.system_output.v1` read by `validation/score_own_labels.py`: `start` and `end` (`hold_based`, `pose_only_draft`), `contacts`, `moves`, `pauses` (`hold_based`, `hips_still_spans`), `layout`, each with a `status`; `compare` is that script's `score_clip` result for the labelling.

## 13. Moves tab and climber corrections (0.8.0, exploratory, unvalidated; DECISIONS.md D-090, D-097)

Hold-based output stays off for normal use until the hold check (D-096) passes (D-087). The Settings switch `show_hold_results` is off by default. With it off, `GET /moves` answers `{"status": "hidden", "shown": false, "reason"}` and the route and move corrections answer 409 `hidden`. Without hold data (every real clip today, the hold layer's five settings are unset) they answer `not_available`.

`GET /clips/{id}/moves` → `{"exploratory": true, "unvalidated": true, "display_allowed": false, "shown", "status": "hidden" | "not_available" | "ok", "system": {"rows", "summary", "settings"}, "corrected": {"label", "parts", "rows", "summary", "edits"} | null, "parts", "holds_available", "decision_refs"}`. A row: `{"key": "<limb>@<release_s>", "limb", "limb_name", "is_hand", "kind": "move" | "foot_reset" | "unknown_gap", "number" (hands only), "from_hold", "to_hold", "classes", "release_s", "grasp_time_s", "reach_time_s", "time_on_previous_hold_s", "flags", "reliability": [text], "corrected_by_you", "correction": null | "added" | "merged" | "renumbered"}`, in time order, built from `moves.py` public output. `summary`: `hand_moves`, `foot_rows`, `climb_start`, `first_movement`, `top_hold` (each with `corrected_by_you`).

`corrections.json`: `{"schema": "climbanalytics.climber_corrections.v1", "kind": "climber_correction", "not_a_label": true, "note", "clip_id", "created_at", "updated_at", "window": {"start_s", "end_s"} | null, "route": {"add", "remove", "start_holds", "updated_at"} | null, "moves": {"remove": [key], "merge": [[key, key, ...]], "add": [{"limb", "release_s", "grasp_s", "from_hold", "to_hold"}]} | null, "history": [{"at", "part", "before", "after"}]}`. System files (`measures.json`, `frames.csv`, `contacts.csv`, `route.json`) are never changed, so `DELETE` of a part (or of all) restores the app's output. `limb` is `left_hand`, `right_hand`, `left_foot` or `right_foot`.

`GET /clips/{id}/corrections` → `{"exploratory", "label": "Corrected by you", "corrected", "parts", "can_correct": {"window", "route", "moves"}, "show_hold_results", "window": {"correction", "first", "last", "seconds", "available", "measures": [{"id", "value", "status", "corrected_by_you": true}]} | null, "route", "moves", "history"}`. The window measures are the frozen chain re-run on frames first..last (`backend/rechain.py`, pose not re-run). Since 0.9.0 (D-098) they are the headline numbers while the window is saved (`GET /clips/{id}` `headline`); before, the whole-clip measures stayed the headline. Every `PUT`/`DELETE` returns this view.

Exports: `export/corrections` (JSON with the marker, 409 `not_available` when nothing is corrected); `export/moves-csv` (columns `number, hand_or_foot, kind, from_hold, to_hold, grasp_time_s, reach_time_s, time_on_previous_hold_s, reliability, source`; `source` is "app" or "corrected by you"). `export/csv` (frames.csv) is unchanged.

## 11. Open points for the author

1. The camera-motion warning cut-off (provisional 10% of video height; only one of the five own clips has real camera movement).
2. The plain-language labels in `measure_labels.json`.
3. Which measures to promote from `exploratory`.
4. Maximum upload size and clip length (provisional values since 0.1.3: 200 MB and 3 min, `app/config/limits.json`).
5. Whether a typical clip is 12 s or nearer 24 to 81 s (the own clips). Pose runs at about 4.5 frames per second on the M2.
