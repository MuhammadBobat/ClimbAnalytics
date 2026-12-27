# Third overnight report: app, 2026-12-26 to 27

Branch `app-overnight`, worktree `../ClimbAnalytics-app-overnight` (equal to `app-build` at the start, 6e764b9). Machine for every figure here unless a line says otherwise: Apple M2, 8 cores, 8 GB RAM, macOS (Darwin 25.6.0), Chrome 159. Decisions made without asking are drafted in `app/OVERNIGHT_DECISIONS_DRAFT.md` (OD-24 onwards), not in `DECISIONS.md`. Decision IDs cited here were checked to exist in `DECISIONS.md`.

## How I read the brief

- **Documents the brief names but that are not in the repo:** `claude/PROJECT_PLAN.md` and `claude/FEEDBACK_RESEARCH.md` do not exist in any checkout (searched the five worktrees, the desktop and the documents folders). The only plan found is `~/Desktop/PROJECT_PLAN.md.pdf` (dated 2 Aug, phases 0 to 7, no step 3.6 and no step 5.4); I read it. **FEEDBACK_RESEARCH section 5 was not available**, so phase 5 follows the wording rules as the brief itself lists them (what was measured and over which time; estimates named as estimates; no grading, cause or advice; no depth, wall distance, grip or force; LDLJ and SPARC hidden; unreliable measures flagged or left out) plus D-010 and D-015.
- **Step 3.6 (climb window)** exists as `DECISIONS.md` D-058 (proposed; for Ego-Exo4D takes; cut-offs from four own clips and two takes, `evaluation/3.6_climb_window/`). The brief asks for margins from the own clips only, so phase 2 re-derives every number from the own clips with the same quantile conventions as `cutoffs.py`, and does not reuse `cutoffs.json` (which used take data). Only the code of that folder was read, never take data.
- **The author's server on 8765** (pid 84862, restarted by the author since job 2) runs from this worktree with `CLIMB_APP_DATA=ClimbAnalytics-app/app/data`. Front-end files are read from disk on each request, so the author's browser sees front-end changes on reload; Python changes need a restart, which I do not do. Every commit is kept in a working state.
- **Own clips:** `footage/test/IMG_2412, 2416, 2417, 2419, 2420.MOV` (main checkout, read only), uploaded through the app to a scratch server on port 8770 with `CLIMB_APP_DATA` in the session scratchpad; that data folder is deleted at the end. Sex set to male (D-005: the own footage is male).

## Phase 0. Baseline

Head `6e764b9` (app-overnight = app-build). Suites on it, Apple M2:
- back end **37/37** (10.5 s);
- front end on the mock **33/33** (4 min 23 s);
- end to end **5/5** (8 min 23 s). Note: the phase 1 front-end edits started while this run was on its third test; the run read front-end files from disk, so tests 3 to 5 may have seen partly edited files. The back-end and front-end runs above finished before any edit.

## Phase 1. "Little movement" renamed "Calmer moments" (label only)

**Done** (OD-24): lane **"Calmer moments"**, measure **"Time in calmer moments"** in the glossary (term and state), the catalogue (label, technical label, explanation, the time-shares group), `measure_labels.json`, the timeline lanes (`frames.js`), the mock, the PDF Figure 2 caption, the timeline data-table note and a new line under the review timeline. The one plain line, used wherever the state is explained: "Calmer moments are moments when your hips, hands and feet were all moving at or below this clip's own cut-off for fast movement. It does not mean you were still." The other three lane names are unchanged; their explanations now say "did not" instead of "moved little". The glossary's avoid list (little movement, fully still, immobile, immobility) is enforced by the existing wording lint. Internal keys, CSV columns and values are unchanged; no contract field changed, so the contract stays 0.3.0.

**Checked:**
- Back end 37/37: one test (`test_catalogue_endpoint`) pins the catalogue's technical label to `measure_labels.json`; the technical label was renamed too, so the pin holds. Front end 33/33. axe: **0 violations in 40 scans** (20 screens and states, light and dark).
- Driven in Chrome on the mock (1280 x 900, light and dark): review (lanes, measure row, "What is this?"), Method (Measures, Words used, Timeline names). The four lanes read: Calmer moments / Only hips moving / Only a hand or foot moving / Hips and a hand or foot moving / Could not judge. No console errors.
- PDF of IMG_2412 from the scratch server: `pdf_check.py` finds no layout problem (6 pages, 0 images); the Figure 2 caption carries the line; the summary reads "the largest share was 'Calmer moments' (75%)".
- End to end: run after the five own clips finish processing (one pose job at a time), see phase 2.

## How phases 2 to 6 were built and committed

Phases 2 to 6 share files (`server.py`, `review.js`, the mock, `CONTRACT.md` 0.4.0, the back-end module that serves the climb window and the reliability counts), and they were written together while the five own clips processed (one pose job at a time, about 35 min). So the phase 2 commit already carries the back-end code of phases 4 to 6 in those shared files; each later commit adds that phase's own files and says so. Every commit is in a working state. The suites were run on the finished tree of phases 2 to 6 (results under phase 6), not once per phase; that is a departure from the brief's "run all suites after each phase".

All screens on real data were checked through page text and the DOM only (screenshots of the real app hold video frames, so none were looked at; the few made were deleted unopened). Screens on the mock were looked at as screenshots.

## Phase 2. Climb window (plan step 3.6), pose only, exploratory (OD-25)

**Rule** (same shape as D-058, proposed): START = first frame from which both feet are in the picture and the lower ankle stays more than `h_off` above the per-clip floor for `n_stay` frames; the floor is the median lower-ankle height over the first 30 frames with both feet in the picture, so a clip whose feet start out of frame waits for them (and says so). END candidates, all shown, none chosen: A highest hip point after START; B first run of `n_hold` frames with the wrists within `d_pair` in the top 10% of wrist heights; C last frame. No valid start: a plain message and the whole clip.

**Numbers used, and where they came from** (`app/tools/derive_climb_window.py` on the four own clips IMG_2412, 2416, 2417, 2419; IMG_2420 excluded because the camera pans; all in `app/config/climb_window.json` with per-clip pools):

| Cut-off | Value | From |
|---|---|---|
| h_off | 0.1274 torso lengths | median over clips of the p95 foot height while standing (per clip 0.0626, 0.1923, 0.0324, 0.8923) |
| n_stay | 120 frames | p95 of the off-floor runs that are not a clip's longest, pooled: **only 3 runs** (1, 45, 128 frames) |
| d_pair | 0.4276 torso lengths | p10 of wrist separation in each clip's longest off-floor run, 2982 frames pooled |
| n_hold | 12 frames | p75 of the 24 runs with wrists within d_pair |
| n_ref 30 frames, edge 0.99, q_top 0.10 | conventions | taken from `evaluation/3.6_climb_window/cutoffs.py`, not derived |

**Per clip** (frame numbers, 0-based; seconds in brackets):

| Clip | Frames | Start | End A | End B | End C | Note |
|---|---|---|---|---|---|---|
| IMG_2412 | 718 | 91 (3.0 s) | 699 (23.3 s) | 688 (22.9 s) | 717 (23.9 s) | |
| IMG_2416 | 917 | 129 (4.3 s) | 747 (24.9 s) | not found | 916 (30.5 s) | |
| IMG_2417 | 980 | 39 (1.3 s) | 929 (31.0 s) | not found | 979 (32.7 s) | start is a 128-frame off-floor run that is not the longest (longest starts at 198) |
| IMG_2419 | 850 | 20 (0.7 s) | 670 (22.3 s) | 650 (21.7 s) | 849 (28.3 s) | standing reference foot height 0.89 torso lengths, far above the other clips |
| IMG_2420 | 2421 | 238 (7.9 s) | 2314 (77.1 s) | 2144 (71.5 s) | 2420 (80.7 s) | feet out of the picture at the start; camera pans, so heights are not heights |

All five clips have a start, so the "no valid start" message was tested only on synthetic data (`test_job3.py`, mock variant 2). Nothing here says whether a start or end is right: no frame was looked at and nothing was labelled.

**In the app:** a "Climb window (draft)" row on the Layers tab (off by default) draws lines Start, A, B, C on the hip speed chart; the Measures tab has "Draft end rule: None / End A / End B / End C" (default None). With a rule chosen, each measure shows "Whole clip: …" and "Climb window, draft end X: …" and a line names the window; the whole clip stays the main value and the PDF uses the whole clip only. Checked on 8770 (DOM): markers hidden then shown after the toggle, labels Start/A/B/C, IMG_2417 end A gives a 29.8 s window, no console errors.

## Phase 3. Noise floor, pose noise only, exploratory (OD-26)

`app/tools/noise_floor.py` on the five own clips; result and method in `app/config/noise_floor.json`. Jitter from second differences of the trunk joints inside pauses: per-clip sigma (torso lengths) IMG_2412 0.002952, 2416 0.004277, 2417 0.003041, 2419 0.003691, 2420 0.003037 (not used); **sigma used 0.003366** (median of the four). Gaussian noise of that size on every joint, frozen chain from CoM onward re-run, 200 reps per clip, seed 20261226, 47 s in all. Re-running with the same seed gave the same numbers.

Pooled change (noisy minus no-added-noise value, 1000 re-runs over five clips) and the "similar" band used on the Route page (larger absolute end of the 5th to 95th percentile of the difference between two noisy re-runs):

| Measure | pooled p5 | pooled p95 | similar band |
|---|---|---|---|
| state_share_immobility | -0.05671 | 0.041514 | 0.06119 |
| state_share_postural_regulation | 0.0 | 0.026201 | 0.027263 |
| state_share_hold_interaction | -0.032661 | 0.051286 | 0.047983 |
| state_share_traction | -0.033843 | 0.010905 | 0.032751 |
| state_share_unknown | 0.0 | 0.0 | 0.0 |
| pelvis_speed_median | 0.015054 | 0.038537 | 0.015178 |
| pelvis_speed_mean | 0.014451 | 0.027895 | 0.006146 |
| pelvis_speed_p25 | 0.010147 | 0.033671 | 0.013345 |
| pelvis_speed_p75 | -0.002066 | 0.038181 | 0.021207 |
| pelvis_speed_p90 | -0.006317 | 0.050902 | 0.032213 |
| pelvis_speed_path_over_duration | 0.014483 | 0.027863 | 0.006267 |
| plateau_count | 0.0 | 0.0 | 0.0 |
| plateau_total_s | -0.1696 | 2.834 | 2.77005 |
| plateau_share_of_clip | -0.004729 | 0.054498 | 0.053418 |

Read with care: added noise raises every hip speed (the change is one-sided), so a band from the change alone would be wrong for comparing two attempts that both carry noise; the band uses pair differences for that reason. Pauses get longer in some re-runs (p95 +2.8 s) while their count never changed; why was not checked. "Time the app could not judge" gets no band, because the noise is added only where a body point exists. **This covers pose noise only, not the practice effect, camera movement (D-054) or route differences**; that sentence is on the Route page, on the Method page and in this report.

## Phase 4. Body points seen (OD-27)

About tab and PDF: for hips, shoulders, each hand and each foot, frames and seconds seen, filled across a gap, and not estimated, in plain lines, with "What do these words mean?", a line naming the clip's warnings with a link to the input checks, and a Data table button. Counts and seconds only. Example, IMG_2412 (718 frames): hips seen 718; left hand seen 676, filled 42; right foot seen 704, filled 10, not estimated 4. Checked on the mock (light and dark screenshots) and on 8770 (text).

## Phase 5. Written observations, feedback tier 1, exploratory (OD-28)

Five templates fire on each own clip (judged share, largest time share, typical hip speed, fastest moments, pauses), at most six allowed. Each sentence carries text, measure ids, decision ids, time range, status Exploratory and a "Go to N s" button; on 8770 the pauses button on IMG_2412 moved the video to 5.37 s. Settings has "Show written observations" (on by default); off hides the section and leaves it out of the PDF. The speed sentences add "The camera-motion check warned for this clip, so this speed may be off" when that check warned (IMG_2420).

**Wording lint:** the brief's judgement words (better, worse, improve, should, try, good, bad, too fast, too slow, great, poor) now run over every user-facing string and the comparison wording. Exceptions, named in the test: "try again" in error messages, and the brief's own fixed comparison sentence. A second test keeps depth, wall distance, grip, force, LDLJ, SPARC, jerk and cause words out of the templates. Both pass.

**Reading grade** (Flesch-Kincaid, `a11y/readability.py`'s counter, rough guide; real sentences from 8770):

- observations (5 own clips): sentences 26, words 501, words per sentence 19.3, FK grade 7.0 (after the camera-check rewording)
- comparison sentences (2 pairs): sentences 32, words 849, words per sentence 26.5, FK grade 9.6
- comparison fixed lines: sentences 3, words 45, words per sentence 15.0, FK grade 8.6
- reliability lines and explanation: sentences 11, words 158, words per sentence 14.4, FK grade 4.4
- observation counts per clip: {'c_1b5d2400': 5, 'c_de4887ce': 5, 'c_6556d3fc': 5, 'c_83842d5d': 5, 'c_966dc022': 5}

## Phase 6. Attempt comparison on the Route page, exploratory (OD-29)

Tested on 8770 on a scratch route "Test route (job 3)" with IMG_2412, IMG_2416 and IMG_2420. "Compare two" now shows "What differs between the two": the intro, warnings, then one sentence per measure naming both attempts by clip name and upload date, "similar" inside the band, else "higher" or "lower". The two fixed sentences show above both modes whenever two or more attempts are done. The hip speed overlay has a shared time axis, a legend by clip name and date, and a Data table. Every string is in `app/config/comparison_wording.json`.
- IMG_2412 against IMG_2416: 7 similar, 5 higher or lower (average hip speed, hip speed in faster and fastest moments, pause count and total time), 1 with no band (time the app could not judge), no warning.
- IMG_2420 against IMG_2416: the camera-motion warning fires (2420 warns, 2416 does not). The picture-size warning was checked in phase 7 with a smaller copy.
- Upload dates are the only dates the app holds; the own clips were all uploaded within one minute, so the names differ only by clip name.

## Phase 7. Untested input warnings

Four ffmpeg copies of IMG_2412 made in scratch (H.264, no sound), uploaded to 8770 one at a time, then deleted: the MP4s, and the uploaded clips through the app's delete. Each copy fired its own warning and no other; every one finished processing with all 14 measures (none blocks).

| Copy | Made with | Warning fired (value) | Other new checks |
|---|---|---|---|
| j3_short | first 4 s | Clip length (4.004 s) | ok |
| j3_lowfps | 10 fps | Frame rate (10.0) | ok |
| j3_small | scaled to 540 x 960 | Picture size (540) | ok |
| j3_tiny | scaled to half and padded back to 1080 x 1920 | Climber size (0.191; the original is 0.383) | ok |

Found along the way:
- The 4 s copy gives the climb window's "no start" message on real data: "No start was found: the feet never stayed off the floor long enough. The measures use the whole clip." It appears on the Review page with the clip-length warning.
- The climb-window cut-offs `n_stay`, `n_hold` and `n_ref` are counts of frames taken from 30 fps clips. At 10 fps they last three times as long (n_stay 120 frames is 12 s). Not changed (the cut-offs are as derived); worth turning into seconds if the window is kept.
- The picture-size warning on the Route page fires for IMG_2412 against j3_small. Their comparison reads 10 similar, 2 lower, 1 with no band; this one pair is the only sign of how much halving the picture moves the measures.

## Phase 8. Finish

- **Suites on the finished tree** (Apple M2): back end **42/42** (9.4 s); front end on the mock **37/37** (4 min 26 s); end to end **5/5** (9 min 14 s, run after phase 7 with no other pose job). Changes since 6e764b9 broke three front-end tests that pinned the old screens: F2 (Settings now has two switches), F8 (the Layers tab has a sixth row, the draft climb window), and F11 (the knob test counted the new switch). Each pin was updated to the new structure. New tests: back end `test_job3.py` (3) and two wording-lint tests; front end `f14_job3.test.mjs` (4).
- **axe:** 0 violations in 48 scans: 24 screens, light and dark, including four new ones (About tab with observations and body points seen, climb-window layer switched on, a draft end rule chosen, two-attempt comparison). `axe_run.mjs` now opens only visible data tables, because the About tab's table sits in a hidden tab.
- **PDF checker** on three outputs from 8770: IMG_2412 (8 pages), IMG_2420 (10 pages), and IMG_2416 with observations switched off (8 pages). Each: no layout problem, 0 images. The observations section is present when the switch is on and absent when it is off. The body points table is in all three. No "little movement" anywhere.
- **Walk-through:**
  - On the mock, as screenshots: Review layers with the climb window on and End A chosen (dark, 1280), Method limits (dark), About tab and Route compare (light, 390 wide). No console errors.
  - On 8770, as page text and DOM only: Review layers and end rule, observations and seek, Route compare in light and dark, the short copy's warnings.
- **Method page and PDF limits text:** "written feedback is not built" is replaced by lines on what the written observations are (and are not), the draft climb window, the pose-noise-only floor and the repeat-route effect. The camera line now says the comparison warns when the camera check or picture size differs.
- `CONTRACT.md` 0.4.0 notes items 1 to 5 and API rows; `README.md` updated.
- **Not done:** `docs/DISSERTATION_NOTES.md` was not updated. The notes are kept on main, which this job may not touch, and earlier app jobs did not write to them either. The results are in this report and in `OVERNIGHT_DECISIONS_DRAFT.md` (OD-24 to OD-29).

## Sources that could not be checked

- `claude/PROJECT_PLAN.md` and `claude/FEEDBACK_RESEARCH.md` (section 5 wording rules) are not in the repo, so the brief's own list of wording rules was used.
- No new literature was cited. Every cut-off, quantile, noise method and template in this job is marked "no literature source, provisional" in the OD draft.
