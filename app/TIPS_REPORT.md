# Tips report: Things to try and observation clean-up

> **Read the follow-up at the end first.** It supersedes parts of this first section: R1, R7 and R15 no longer show, the pauses, written observations and Body points seen panel are hidden, and the contract is now 0.6.0 (OD-38 to OD-41).

Branch `app-tips`, off `app-build` at aaa4c64. Worked on scratch copies only. The author's `app/data` was not written. No pose was re-run, except in the end-to-end suite, which runs pose on its own 12 s cut of IMG_2412, the shortest clip.

## Done
- **Pause count fixed (phase 1).** The text, the caption, the table, the headline and the chart bands all read one pause list. A test checks that they agree. The cause is under Details.
- **Climb-window cut-offs in seconds (phase 2).** `app/config/climb_window.json` now stores n_stay_s 4.0, n_hold_s 0.4 and n_ref_s 1.0. Frames come from each clip's own frame rate. Starts and ends are unchanged on all five clips.
- **Raw pause-count comparison (phase 3).** The Route page shows the two counts and the raw difference. It says the band measures only pose noise.
- **Observations cut down (phase 4).** The four generic sentences are deleted. A numbered pause list remains, with a Go-to button for each pause. A short "About this clip" line shows only when something is wrong.
- **New "Things to try" section (phase 5).**
  - It sits at the top of the review page and on page 1 of the PDF.
  - Rules R1, R6, R7 (drop-down only) and R15 are built. R2, R3, R4, R5, R8, R11 and R13 are records only.
  - Code: `backend/tips.py`, `config/tips.json`, `backend/pauses.py`.
- **Checks (phase 6).**
  - Back end: 57/57 passed.
  - Front end: 41/41 passed (37 old, with F14 updated, and 4 new in F15), 5 min 43 s, on the mock with ports offset by 4200.
  - End to end: **not completed**, the same as the baseline. 2 subtests passed, then the file hit the 25 min timeout and 1 was cancelled (details under Suites).
  - axe: 0 violations in 14 scans. These covered the three new screens (`review-tips`, `review-tips-more-open`, `review-tips-empty`) and the review, Method, Settings and route-compare screens, each in light and dark. axe also lists items it cannot decide (16 contrast, 1 label, 1 video caption). Those are the same with and without cards, so they come from the existing page.
  - IMG_2416 PDF: the checker passes.
  - Reading grades: listed under Details.
- **Docs (phase 7).**
  - Contract 0.5.0 (additive) in `CONTRACT.md`; `README.md` and the Method page are updated.
  - Drafts OD-30 to OD-37 are in `OVERNIGHT_DECISIONS_DRAFT.md`. `DECISIONS.md` was not touched.
- **Commit:** one commit on `app-tips`, made after this report was written (see `git log app-tips`). Scratch copies deleted.

## Decided and logged
- **OD-30:** the section's layout, ranking and evidence labels. The R1 and R6 study is named only as "one study on other climbers" and was not checked.
- **OD-31:** the observations cut-down.
- **OD-32:** the "worth mentioning" cut is p95 = 0.04788. **I chose it after seeing p90**, which named the left hand in 3 of 5 clips.
- **OD-33:** cut-offs in seconds, rounded up to 0.1 s.
- **OD-34:** the pause list is the single source of the pause count.
- **OD-35:** R6 fires below 1.143 s and R7 fires above 0.1871 torso lengths per second. Both are provisional and not validated.
- **OD-36:** the raw comparison verdict.
- **OD-37:** the `MOCK_PORT_OFFSET` setting for tests.

## Needs me
1. **The p95 cut (OD-32).** I chose it post hoc. Do you approve it, or do you want p90, which names the left hand in 3 of 5 clips?
2. **The R7 cut (OD-35) is fragile.** IMG_2417 is at 0.1863, just under the cut of 0.1871. Should R7 stay in the drop-down as it is, or wait until there are more clips?
3. **The study behind R1 and R6 is unchecked, and the end-to-end suite never finished.** The suite hit its 25 min timeout here and at the baseline, both times under load. Please re-run it on a quiet machine (`E2E_PORT=8797 npm test` in `app/tests/e2e`). The study is S5 for R1, the route-preview study. Please name and check the study before these cards say more than "one study on other climbers".

---

## Details

### Pause mismatch: the cause
IMG_2416 has 4 pauses, at frames 164-253, 468-570, 634-724 and 725-852. The 3rd and 4th pauses touch, because `plateau_stops` starts looking again on the frame after a pause. `frames.csv` keeps only a 0/1 `plateau` column, so those two pauses form one run of 1s. Both charts drew one band per run, which gave 3 bands. The text used `measures.json` `plateau_count` = 4.

The fix: `backend/pauses.py` finds the pauses again from `frames.csv` with the clip's own settings. Its count matches `plateau_count` on all five clips: 3, 4, 5, 3 and 13. Pauses also touch in IMG_2417 (pauses 2 and 3) and in IMG_2420 (pauses 2 and 3).

The bands are now numbered. The test is `test_tips.py::test_pause_count_is_equal_in_text_caption_table_and_chart_bands`, and F15d checks the same thing on the page.

### Frame rates of the five clips (from `clip.json`)
| Clip | fps |
|---|---|
| IMG_2412 | 29.9875 |
| IMG_2416 | 29.9967 |
| IMG_2417 | 29.945 |
| IMG_2419 | 29.9965 |
| IMG_2420 | 29.9969 |

None is exactly 30. In every clip the cut-offs convert to 120, 12 and 30 frames, as before. Start and the end candidates A, B and C, before and after:

| Clip | Start | A | B | C |
|---|---|---|---|---|
| IMG_2412 | 91 | 699 | 688 | 717 |
| IMG_2416 | 129 | 747 | none | 916 |
| IMG_2417 | 39 | 929 | none | 979 |
| IMG_2419 | 20 | 670 | 650 | 849 |
| IMG_2420 | 238 | 2314 | 2144 | 2420 |

There is no difference on any clip. The before and after files are in the scratch folder, which has now been deleted. The values are written into `climb_window.json` `derivation`.

### Distributions used (five own clips, frozen D-050 pose output, rebuilt without re-running pose)
- **"Worth mentioning" (OD-32).** This is the share of frames filled or not estimated, per body part. It is pooled over 30 part-clip values. Non-zero values:

  | Clip | Left hand | Right hand | Left foot | Right foot |
  |---|---|---|---|---|
  | 2412 | .0585 | .0028 | | .0195 |
  | 2416 | .0349 | .0185 | .0011 | |
  | 2417 | .0765 | .0041 | .0316 | |
  | 2419 | .0318 | .0165 | .0012 | .0047 |
  | 2420 | .0058 | .0227 | | |

  Every other value is 0. p90 = 0.03211 and p95 = 0.04788 (the cut used).
- **R6, in seconds from the first frame with a climber to the draft start.** 2412 3.035, 2416 4.3, 2417 1.302 and 2419 0.667. 2420 (7.934) was excluded because its camera pans. The cut is p25 = 1.143 s, so the rule fires on 2419 only.
- **R7, the largest difference between the median hip speeds of the thirds (torso lengths per second).** 2412 0.0636, 2416 0.0535, 2417 0.1863 and 2419 0.1895. 2420 (0.0745) was excluded. The cut is p75 = 0.1871, so the rule fires on 2419 only.
- **Cards that fired** (on rebuilds whose empty-wall and camera checks were not run):
  - 2412: R1.
  - 2416: R1, plus R15 empty wall on the author's copy, where that check warned.
  - 2417: R15 left hand, then R1.
  - 2419: R1 and R6, with R7 in the drop-down.
  - 2420: R1.

### Every sentence the section can show, with its reading grade
This is the Flesch-Kincaid grade from `tests/frontend/a11y/readability.py`, counted per sentence. Placeholders were filled with "4", so the grades are approximate. The internal fields that are never shown are left out.

Two sentences score above 7, both because of a required word. "A common tip, unverified" scores 9.6, and "unverified" is the brief's wording. "The whole section is exploratory." scores 12.3, and "exploratory" is the required tag. I reworded three Method sentences that scored 7.6 to 8.5.

| Grade | Where | Sentence (placeholders filled with 4) |
|---|---|---|
| 0.6 | `tips.section_note` | Ideas to test on your next go. |
| 5.3 | `tips.section_note` | The app does not know why a number is what it is, and none of these has been checked for this app. |
| 0.5 | `tips.empty_text` | Nothing stood out in this clip. |
| -1.8 | `tips.more_label` | More things that showed up |
| -2.2 | `tips.labels.saw` | What the app saw |
| -2.6 | `tips.labels.go_to` | Go to 4 s |
| 6.6 | `tips.labels.filming` | About filming, not climbing |
| 9.6 | `tips.evidence_labels.common_tip.text` | A common tip, unverified |
| -1.4 | `tips.rules[0].saw` | You paused for 4 s at 4 s. |
| 3.1 | `tips.rules[0].try` | A common tip is to plan the next move before you reach it. |
| 1.3 | `tips.rules[0].try` | You could try that at this spot and see if the pause changes. |
| -0.7 | `tips.rules[0].limits` | The app does not know why you paused. |
| 6.5 | `tips.rules[0].limits` | The tip comes from coaching and one study on other climbers, and neither was checked for this app. |
| 2.6 | `tips.rules[0].compare.saw` | Your other attempt on this route, 4, had 4 4 of 3 s or more. |
| 2.3 | `tips.rules[0].compare.saw` | This clip had 4, a raw difference of 4. |
| 2.5 | `tips.rules[0].compare.no_band` | The app does not say if this difference is real. |
| 3.4 | `tips.rules[0].compare.no_band` | Its noise band for the pause count measures only pose noise, and it is 0. |
| 0.5 | `tips.rules[1].title` | Time before you left the floor |
| 2.2 | `tips.rules[1].saw` | You left the floor 4 s after the app first found you, at 4 s. |
| 7.0 | `tips.rules[1].try` | You could try reading the problem a little longer before you pull on and see how the first moves feel. |
| 1.9 | `tips.rules[1].limits` | The start comes from a draft rule that has not been checked. |
| 4.8 | `tips.rules[1].limits` | The video may have begun after you looked at the problem. |
| 4.8 | `tips.rules[1].limits` | The tip comes from coaching and one study on other climbers. |
| 0.7 | `tips.rules[2].title` | Pace across the clip |
| 7.0 | `tips.rules[2].saw` | Your typical hip speed was 4, 4 and 4 torso lengths per second in the first, middle and last third of the clip. |
| 2.3 | `tips.rules[2].try` | A common tip is to keep a steady pace. |
| 2.8 | `tips.rules[2].try` | You could try one even pace on your next go and see how it feels. |
| 2.5 | `tips.rules[2].limits` | This tip is coach advice only. |
| 2.6 | `tips.rules[2].limits` | The thirds cover the whole clip, with time on the floor. |
| 2.1 | `tips.rules[2].limits` | The app's noise band is too tight to say which changes in pace are real. |
| 3.4 | `tips.rules[3].items.empty_wall_start.saw` | The app found no frame without a person near the start of the clip. |
| 5.2 | `tips.rules[3].items.empty_wall_start.try` | Start recording with about 5 s of empty wall so the app can find the holds. |
| 4.4 | `tips.rules[3].items.empty_wall_start.limits` | This is about filming, not climbing. |
| 1.0 | `tips.rules[3].items.empty_wall_start.limits` | The holds are not used yet in this version. |
| 4.9 | `tips.rules[3].items.camera_motion.saw` | The camera seemed to move by 4% of the picture height during the clip. |
| 2.5 | `tips.rules[3].items.camera_motion.try` | Fix the phone on a stand and leave it still for the whole climb. |
| 4.4 | `tips.rules[3].items.camera_motion.limits` | This is about filming, not climbing. |
| 4.2 | `tips.rules[3].items.camera_motion.limits` | When the camera moves, the speeds and heights the app measures can be off. |
| 0.7 | `tips.rules[3].items.upright.saw` | The picture looked turned. |
| 6.7 | `tips.rules[3].items.upright.saw` | Your body leaned 4 degrees from upright on average. |
| 2.6 | `tips.rules[3].items.upright.try` | Hold the phone so that you stand upright in the picture. |
| 4.4 | `tips.rules[3].items.upright.limits` | This is about filming, not climbing. |
| 3.1 | `tips.rules[3].items.upright.limits` | The app reads heights from the picture, so a turned picture changes them. |
| 2.5 | `tips.rules[3].items.frame_rate.saw` | The video has 4 frames per second. |
| 0.6 | `tips.rules[3].items.frame_rate.try` | Film at 30 frames per second or more. |
| 4.4 | `tips.rules[3].items.frame_rate.limits` | This is about filming, not climbing. |
| 0.8 | `tips.rules[3].items.frame_rate.limits` | With fewer frames, short moves can be missed. |
| 2.3 | `tips.rules[3].items.picture_size.saw` | The short side of the picture is 4 pixels. |
| -1.8 | `tips.rules[3].items.picture_size.try` | Film at 1080p or more. |
| 4.4 | `tips.rules[3].items.picture_size.limits` | This is about filming, not climbing. |
| 2.5 | `tips.rules[3].items.picture_size.limits` | In a small picture the body points are less sure. |
| -1.8 | `tips.rules[3].items.clip_length.saw` | The clip is 4 s long. |
| 4.0 | `tips.rules[3].items.clip_length.try` | Film the whole climb, from before you start until you are back down. |
| 4.4 | `tips.rules[3].items.clip_length.limits` | This is about filming, not climbing. |
| 2.3 | `tips.rules[3].items.clip_length.limits` | A short clip gives the app little to measure. |
| 2.5 | `tips.rules[3].items.climber_size.saw` | You fill about 4% of the long side of the picture. |
| 6.8 | `tips.rules[3].items.climber_size.try` | Move the camera closer, but keep the whole problem in the picture. |
| 4.4 | `tips.rules[3].items.climber_size.limits` | This is about filming, not climbing. |
| 3.1 | `tips.rules[3].items.climber_size.limits` | When you are small in the picture, the body points are less sure. |
| 4.8 | `tips.rules[3].items.second_person.saw` | The app saw another person and had to pick who to follow. |
| 4.2 | `tips.rules[3].items.second_person.try` | Film when no one else is near the camera, so the app follows you. |
| 4.4 | `tips.rules[3].items.second_person.limits` | This is about filming, not climbing. |
| 2.5 | `tips.rules[3].items.second_person.limits` | Check the skeleton stays on you. |
| 1.3 | `tips.rules[3].items.climber_found.saw` | The app did not find a climber in any frame. |
| 2.6 | `tips.rules[3].items.climber_found.try` | Check that you are in the picture for the whole clip. |
| 4.4 | `tips.rules[3].items.climber_found.limits` | This is about filming, not climbing. |
| 3.7 | `tips.rules[3].items.frames_read.saw` | The app could read only part of the video file. |
| 5.8 | `tips.rules[3].items.frames_read.try` | Copy the video again from the phone, then upload the new copy. |
| 5.2 | `tips.rules[3].items.frames_read.limits` | This is about the video file, not climbing. |
| 1.6 | `tips.rules[3].items.body_part.saw` | The app could not place your 4 for 4 s, starting at 4 s. |
| 4.2 | `tips.rules[3].items.body_part.try` | Film from straight in front, far enough back that your hands and feet stay in the picture. |
| 4.4 | `tips.rules[3].items.body_part.limits` | This is about filming, not climbing. |
| 6.9 | `tips.rules[3].items.body_part.limits` | A hand or foot can also hide behind your body, and filming cannot always fix that. |
| 0.9 | `observations.pauses_lead_one` | 1 pause of 3 s or more, timed from the start of the clip: |
| 0.9 | `observations.pauses_lead_many` | 4 pauses of 3 s or more, timed from the start of the clip: |
| -1.8 | `observations.pause_item` | Pause 4: 4 s to 4 s (4 s). |
| 0.7 | `observations.about_warnings_one` | this input check warned: 4 |
| 0.7 | `observations.about_warnings_many` | these input checks warned: 4 |
| 4.8 | `observations.about_end` | Results that need this body point may be less reliable. |
| 0.8 | `observations.about_part_filled` | your 4 was filled across a gap for 4 s |
| 2.5 | `observations.about_part_none` | your 4 was not estimated for 4 s |
| 4.0 | `observations.about_part_both` | your 4 was filled across a gap for 4 s and not estimated for 4 s |
| 4.8 | `observations.about_end_many` | Results that need these body points may be less reliable. |
| 2.3 | `comparison.raw` | 4: 4 in 4 and 4 in 4, a raw difference of 4. |
| 2.5 | `comparison.raw` | The app does not say if this difference is real. |
| 4.2 | `comparison.raw` | Its noise band for this measure is 0, and that band measures only pose noise. |
| 2.8 | `method.limits-tips` | Things to try is a short list of ideas to test on your next go. |
| 0.6 | `method.limits-tips` | Each card comes from a fixed rule. |
| 0.8 | `method.limits-tips` | Each card says where its idea comes from. |
| 4.9 | `method.limits-tips` | It may come from your own attempt, from how the body moves, or from a common tip. |
| 1.3 | `method.limits-tips` | None of these ideas has been checked for this app. |
| 2.4 | `method.limits-tips` | The cut-offs that make a card show come from five clips and are not checked. |
| 12.3 | `method.limits-tips` | The whole section is exploratory. |
| 5.2 | `method.limits-observations` | Written observations list each pause of 3 s or more with its start and end time. |
| 4.8 | `method.limits-observations` | A line called About this clip shows only when something is wrong. |
| 5.0 | `method.limits-observations` | That is when an input check warned or a body point was often missing. |
| 5.9 | `method.limits-observations` | The same Settings switch hides Things to try and written observations. |
| -0.7 | `method.limits-pause-count` | The noise band for the pause count is 0. |
| 6.8 | `method.limits-pause-count` | So a comparison shows only the two counts and the raw difference. |
| 2.3 | `method.limits-pause-count` | It does not say if the difference is real. |
| 4.2 | `method.climb-window` | Its cut-offs are kept in seconds and turned into frames with each clip's own frame rate. |

### Suites
- **Baseline at aaa4c64.**
  - Back end: 42/42 passed.
  - Front end: 37/37 passed. It ran on the mock with ports offset by 4200 (8801 to 8834), because other sessions were using ports nearby.
  - End to end: **not completed**. 2 subtests passed, then the file hit the suite's 25 min timeout under heavy machine load (load average 32 to 48), and 1 subtest was cancelled.
- **After the change.**
  - Back end: 57/57 passed. That is 42 old tests, 14 in `test_tips.py` and 1 new wording-lint test.
  - Front end: 41/41 passed (37 old, with F14 updated, and 4 new in F15), 5 min 43 s, on the mock with ports offset by 4200.
  - End to end: **not completed**, the same as the baseline. 2 subtests passed, then the file hit the 25 min timeout and 1 was cancelled. Subtest 1 (start) passed. Subtest 2 (real pose on the 12 s cut of IMG_2412, at 1280 wide, light, with the new interface) passed in 15.8 min. The rest of the file was cancelled when it reached 25 min. Load average was about 21 at the end. It was not re-run, to keep processor use low.
  - axe: 0 violations in 14 scans. These covered the three new screens (`review-tips`, `review-tips-more-open`, `review-tips-empty`) and the review, Method, Settings and route-compare screens, each in light and dark. axe also lists items it cannot decide (16 contrast, 1 label, 1 video caption). Those are the same with and without cards, so they come from the existing page.
  - PDF: the IMG_2416 scratch copy is 9 pages with 0 images, and the checker found no layout problem. Things to try is on page 1, and the 4 numbered pauses and the About line are on page 2.
- **Real-data page check.** I checked the page text on a scratch server (port 8791) for IMG_2416. Things to try comes before the chart. There are 4 numbered bands and 4 pause items, each with a Go-to button. The About line names the empty-wall warning. The R1 comparison against IMG_2412 reads 4 against 3, a raw difference of 1. There were no console errors.

### Wording
- The lint now scans `tips.json` and `observations.json`.
- "You could try" and "A common tip" are allowed only in `tips.json` strings, and a test checks this.
- The banned-topics test now adds toes and hip rotation.

### Not tested
- **Empty-wall and camera-motion checks.** They were not run on the rebuilt clips, so R15 for those checks was seen only on the author's IMG_2416 copy (empty wall) and in synthetic tests. The R6 and R7 silence when the camera check warns was tested only synthetically.
- **Frame rates other than about 30 fps.** No clip at another rate exists, so the seconds conversion was checked only in a synthetic unit test.
- **R1's comparison form on real data.** It was seen with one pair only, IMG_2416 against IMG_2412, both placed on one route in the scratch copy.
- **Whether the cut-offs generalise.** Each cut comes from 4 or 5 clips.
- **Any claim that a tip helps.** Nothing here measures whether a tip works.
- **`docs/DISSERTATION_NOTES.md`.** It was not updated, because this job's decisions are drafts in `OVERNIGHT_DECISIONS_DRAFT.md`, as the brief asked.


---

# Follow-up (same branch, after commit efa7889)

Written for the author. Scratch copies only. The author's `app/data` was not written. No pose was re-run. The end-to-end suite was not run, because another job was running.

## Done
- **Item 1, R15 removed.** R15 is a record in `config/tips.json` with status "removed: filming problems are warnings only", and its card wording is deleted. Filming problems show only as warnings at the top of the review and the PDF.
- **Item 2, Body points seen panel removed.** It is gone from the review and the PDF; the data stays in `GET /reliability` and the CSV export. A new warning shows at the top when a body point was not seen for more than **0.746 s in a row**. That cut is p95 of the five-clip distribution and fires on IMG_2417 only. The cut lives in `config/body_point_warning.json`.
- **Item 3, R7 retired.** Its status is "retired, to return per move", and the 0.1871 cut is retired, with the old value kept as history.
- **Item 4, pauses hidden.** No bands, list, count or total time on the review, the Route page or the PDF, and R1 is suspended ("hidden until the pause measure is evaluated"). The spans stay in the CSV export as `hips_still_spans` and in `GET /clips/{id}/hips-still-spans`. The Method page says the pause measure is being checked.
- **Item 5, labels.** `evaluation/labels/own_clips_v0.json` holds IMG_2416 (start 1.1 s, end 25.4 s, pauses 1 real, 2 to 4 not real). The other four clips are left empty for you.
- **Items 6 and 7, report only.** No rule was changed and no version was chosen. Tools: `app/tools/report_pause_variants.py` and `app/tools/report_start_check.py`. Results are below.
- **Item 8, checks.**
  - Back end: 56/56 passed.
  - Front end: 41/41 passed (mock, ports offset by 4200).
  - axe: 0 violations in 18 scans (9 screens, light and dark).
  - PDF checker: passes on IMG_2416 (author copy) and IMG_2417 (rebuild).
  - Reading grade: every new sentence is at grade 7 or lower, except "The whole section is exploratory." (12.3, a required word).
- **Contract 0.6.0.** This change is **not** additive: `/pauses` is removed, the observations are empty and a CSV column is renamed. `CONTRACT.md`, `README.md` and the Method page are updated.

## Decided and logged
- **OD-38:** R15 removed; filming problems are warnings only.
- **OD-39:** body-point warnings.
  - "For a long time" is read as one run in a row, not a share of the clip.
  - The level p95 was fixed **before** I looked at the distribution.
  - Provisional and not validated.
  - It retires OD-32's cut.
- **OD-40:** R7 retired, for the reason you gave.
- **OD-41:** pauses hidden and R1 suspended.
  - The CSV column `plateau` is exported as `hips_still_spans`. frames.csv on disk is unchanged.
  - The Settings switch is renamed "Show Things to try".
  - The comparison drops the pause measures.

## Needs me
1. **Item 6: every limb-travel version (c) drops your real pause 1 on IMG_2416, even at D = 0.4.** In that span the right wrist ends 1.15 torso lengths from where it started. Does a hand that moves and then holds count as a pause? Your definition says a move to a different hold ends a pause. If so, the span the rule finds may start too early, during the move.
2. **Item 7: the start is late because the right foot stays at floor height until frame 128.** Halving h_off does not help (frame 128). Is the right foot on a foothold at floor level, or still on the floor? I could not check, because I did not look at the video.
3. **Label the other four clips** in `evaluation/labels/own_clips_v0.json`, so the pause and start checks can use more than one clip.

---

## Follow-up details

### Item 2: the body-point distribution (five own clips, frozen D-050 pose output, no pose re-run)
The measure is the longest run of frames in a row in which a body part was filled across a gap or not estimated, in seconds. Hips and shoulders are 0.0 on every clip.

| Clip | Left hand | Right hand | Left foot | Right foot |
|---|---|---|---|---|
| IMG_2412 | 0.300 | 0.033 | 0.0 | 0.133 |
| IMG_2416 | 0.233 | 0.267 | 0.033 | 0.0 |
| IMG_2417 | 1.002 | 0.067 | 1.035 | 0.0 |
| IMG_2419 | 0.200 | 0.233 | 0.033 | 0.067 |
| IMG_2420 | 0.133 | 0.433 | 0.0 | 0.0 |

- Pooled over the 30 values, p95 = 0.746 s (numpy linear quantile).
- The warning fires on IMG_2417 only, for the left hand and the left foot.
- R6's cut was re-derived in the same run and is unchanged: 1.143 s, with the same distribution as before.

### Item 6: pause variants (report only; no version or D chosen)
- **What each version does.**
  - (a) is the current rule (D-036, D-060).
  - (b) cuts each span to the draft climb window, start to end A or start to end C. It drops any span cut below 3 s, as the rule itself would.
  - (c) keeps a span from (b) only if no wrist or ankle moves more than D torso lengths from its first usable position in the span.
- **Which positions count.** Only positions the chain uses (tiers 0 and 2). A joint with no position in the span is listed as unknown and does not drop the span. There were none on these clips.
- **Peak travel and net shift.** Peak travel is the farthest the limb got from its start position during the span. The net shift is the start against the end. The net shift is context only and is not part of rule (c).
- **IMG_2420.** Its camera pans, so image distances are not body distances there (D-052).

#### Pause variants per clip (span number as the current rule numbers it: start s to end s)

**IMG_2412.MOV**: draft window start 3.0 s, end A 23.3 s, end C 23.9 s.

| Version | Spans kept |
|---|---|
| (a) current rule | 1: 5.4-8.5; 2: 11.6-16.0; 3: 17.1-20.1 |
| (b) cut to start..end A | 1: 5.4-8.5; 2: 11.6-16.0; 3: 17.1-20.1 |
| (c) end A, D = 0.15 | none |
| (c) end A, D = 0.25 | none |
| (c) end A, D = 0.4 | none |
| (b) cut to start..end C | 1: 5.4-8.5; 2: 11.6-16.0; 3: 17.1-20.1 |
| (c) end C, D = 0.15 | none |
| (c) end C, D = 0.25 | none |
| (c) end C, D = 0.4 | none |

Largest limb travel from the span start, torso lengths (left wrist / right wrist / left ankle / right ankle), with the net shift start to end for context:

| Span | Peak travel | Net shift | Unknown joints |
|---|---|---|---|
| 1 (5.4-8.5 s) | 1.23 / 0.09 / 0.82 / 0.40 | 1.23 / 0.09 / 0.82 / 0.39 | none |
| 2 (11.6-16.0 s) | 1.35 / 1.63 / 0.51 / 0.86 | 1.32 / 1.61 / 0.18 / 0.71 | none |
| 3 (17.1-20.1 s) | 0.58 / 0.78 / 0.69 / 0.47 | 0.47 / 0.73 / 0.65 / 0.33 | none |

**IMG_2416.MOV**: draft window start 4.3 s, end A 24.9 s, end C 30.5 s.

| Version | Spans kept |
|---|---|
| (a) current rule | 1: 5.5-8.5; 2: 15.6-19.0; 3: 21.1-24.2; 4: 24.2-28.4 |
| (b) cut to start..end A | 1: 5.5-8.5; 2: 15.6-19.0; 3: 21.1-24.2 |
| (c) end A, D = 0.15 | none |
| (c) end A, D = 0.25 | none |
| (c) end A, D = 0.4 | none |
| (b) cut to start..end C | 1: 5.5-8.5; 2: 15.6-19.0; 3: 21.1-24.2; 4: 24.2-28.4 |
| (c) end C, D = 0.15 | none |
| (c) end C, D = 0.25 | none |
| (c) end C, D = 0.4 | none |

Largest limb travel from the span start, torso lengths (left wrist / right wrist / left ankle / right ankle), with the net shift start to end for context:

| Span | Peak travel | Net shift | Unknown joints |
|---|---|---|---|
| 1 (5.5-8.5 s) | 0.17 / 1.16 / 0.30 / 0.62 | 0.17 / 1.15 / 0.29 / 0.61 | none |
| 2 (15.6-19.0 s) | 1.55 / 0.18 / 0.36 / 1.77 | 1.55 / 0.13 / 0.33 / 0.71 | none |
| 3 (21.1-24.2 s) | 1.07 / 0.20 / 0.54 / 1.09 | 1.06 / 0.20 / 0.54 / 1.07 | none |
| 4 (24.2-28.4 s) | 1.43 / 0.60 / 1.40 / 0.57 | 1.43 / 0.40 / 0.32 / 0.57 | none |

**IMG_2417.MOV**: draft window start 1.3 s, end A 31.0 s, end C 32.7 s.

| Version | Spans kept |
|---|---|
| (a) current rule | 1: 1.6-4.8; 2: 9.3-12.5; 3: 12.5-17.8; 4: 17.9-21.8; 5: 24.7-28.8 |
| (b) cut to start..end A | 1: 1.6-4.8; 2: 9.3-12.5; 3: 12.5-17.8; 4: 17.9-21.8; 5: 24.7-28.8 |
| (c) end A, D = 0.15 | none |
| (c) end A, D = 0.25 | none |
| (c) end A, D = 0.4 | none |
| (b) cut to start..end C | 1: 1.6-4.8; 2: 9.3-12.5; 3: 12.5-17.8; 4: 17.9-21.8; 5: 24.7-28.8 |
| (c) end C, D = 0.15 | none |
| (c) end C, D = 0.25 | none |
| (c) end C, D = 0.4 | none |

Largest limb travel from the span start, torso lengths (left wrist / right wrist / left ankle / right ankle), with the net shift start to end for context:

| Span | Peak travel | Net shift | Unknown joints |
|---|---|---|---|
| 1 (1.6-4.8 s) | 0.23 / 0.21 / 0.27 / 1.44 | 0.16 / 0.14 / 0.26 / 1.23 | none |
| 2 (9.3-12.5 s) | 0.93 / 0.15 / 0.14 / 1.27 | 0.88 / 0.06 / 0.14 / 1.27 | none |
| 3 (12.5-17.8 s) | 0.36 / 1.56 / 0.23 / 0.19 | 0.08 / 1.13 / 0.23 / 0.10 | none |
| 4 (17.9-21.8 s) | 0.43 / 0.10 / 0.87 / 0.07 | 0.18 / 0.10 / 0.74 / 0.05 | none |
| 5 (24.7-28.8 s) | 0.20 / 1.68 / 0.90 / 0.13 | 0.18 / 1.68 / 0.88 / 0.09 | none |

**IMG_2419.MOV**: draft window start 0.7 s, end A 22.3 s, end C 28.3 s.

| Version | Spans kept |
|---|---|
| (a) current rule | 1: 5.4-8.4; 2: 14.4-18.5; 3: 21.4-24.5 |
| (b) cut to start..end A | 1: 5.4-8.4; 2: 14.4-18.5 |
| (c) end A, D = 0.15 | none |
| (c) end A, D = 0.25 | none |
| (c) end A, D = 0.4 | none |
| (b) cut to start..end C | 1: 5.4-8.4; 2: 14.4-18.5; 3: 21.4-24.5 |
| (c) end C, D = 0.15 | none |
| (c) end C, D = 0.25 | none |
| (c) end C, D = 0.4 | none |

Largest limb travel from the span start, torso lengths (left wrist / right wrist / left ankle / right ankle), with the net shift start to end for context:

| Span | Peak travel | Net shift | Unknown joints |
|---|---|---|---|
| 1 (5.4-8.4 s) | 0.61 / 0.31 / 0.57 / 1.65 | 0.56 / 0.30 / 0.49 / 1.47 | none |
| 2 (14.4-18.5 s) | 0.74 / 0.22 / 1.02 / 0.93 | 0.74 / 0.21 / 1.00 / 0.89 | none |
| 3 (21.4-24.5 s) | 1.25 / 0.65 / 0.15 / 0.94 | 1.16 / 0.34 / 0.08 / 0.91 | none |

**IMG_2420.MOV**: draft window start 7.9 s, end A 77.1 s, end C 80.7 s.

| Version | Spans kept |
|---|---|
| (a) current rule | 1: 3.6-6.8; 2: 7.9-14.6; 3: 14.6-17.8; 4: 17.8-22.9; 5: 22.9-26.2; 6: 26.2-30.5; 7: 30.5-34.6; 8: 40.2-43.7; 9: 48.9-52.2; 10: 53.9-56.9; 11: 61.4-64.4; 12: 64.4-70.8; 13: 70.9-73.9 |
| (b) cut to start..end A | 2: 7.9-14.6; 3: 14.6-17.8; 4: 17.8-22.9; 5: 22.9-26.2; 6: 26.2-30.5; 7: 30.5-34.6; 8: 40.2-43.7; 9: 48.9-52.2; 10: 53.9-56.9; 11: 61.4-64.4; 12: 64.4-70.8; 13: 70.9-73.9 |
| (c) end A, D = 0.15 | none |
| (c) end A, D = 0.25 | none |
| (c) end A, D = 0.4 | 3: 14.6-17.8; 10: 53.9-56.9 |
| (b) cut to start..end C | 2: 7.9-14.6; 3: 14.6-17.8; 4: 17.8-22.9; 5: 22.9-26.2; 6: 26.2-30.5; 7: 30.5-34.6; 8: 40.2-43.7; 9: 48.9-52.2; 10: 53.9-56.9; 11: 61.4-64.4; 12: 64.4-70.8; 13: 70.9-73.9 |
| (c) end C, D = 0.15 | none |
| (c) end C, D = 0.25 | none |
| (c) end C, D = 0.4 | 3: 14.6-17.8; 10: 53.9-56.9 |

Largest limb travel from the span start, torso lengths (left wrist / right wrist / left ankle / right ankle), with the net shift start to end for context:

| Span | Peak travel | Net shift | Unknown joints |
|---|---|---|---|
| 2 (7.9-14.6 s) | 0.81 / 0.38 / 1.45 / 0.33 | 0.81 / 0.24 / 1.45 / 0.21 | none |
| 3 (14.6-17.8 s) | 0.35 / 0.38 / 0.25 / 0.34 | 0.35 / 0.38 / 0.25 / 0.34 | none |
| 4 (17.8-22.9 s) | 1.07 / 0.87 / 1.13 / 0.41 | 0.86 / 0.87 / 0.99 / 0.32 | none |
| 5 (22.9-26.2 s) | 0.40 / 0.48 / 0.39 / 0.35 | 0.40 / 0.18 / 0.39 / 0.35 | none |
| 6 (26.2-30.5 s) | 0.33 / 0.36 / 0.78 / 0.28 | 0.33 / 0.36 / 0.78 / 0.28 | none |
| 7 (30.5-34.6 s) | 0.36 / 0.80 / 0.45 / 0.38 | 0.36 / 0.80 / 0.21 / 0.38 | none |
| 8 (40.2-43.7 s) | 1.37 / 0.64 / 0.38 / 0.35 | 1.12 / 0.64 / 0.10 / 0.03 | none |
| 9 (48.9-52.2 s) | 0.25 / 1.04 / 0.21 / 1.49 | 0.24 / 0.98 / 0.20 / 1.49 | none |
| 10 (53.9-56.9 s) | 0.24 / 0.26 / 0.32 / 0.15 | 0.23 / 0.26 / 0.32 / 0.14 | none |
| 11 (61.4-64.4 s) | 0.46 / 0.66 / 0.63 / 0.59 | 0.46 / 0.66 / 0.53 / 0.58 | none |
| 12 (64.4-70.8 s) | 2.47 / 0.71 / 0.91 / 0.47 | 2.22 / 0.66 / 0.87 / 0.47 | none |
| 13 (70.9-73.9 s) | 0.36 / 1.80 / 0.28 / 0.47 | 0.36 / 1.48 / 0.28 / 0.46 | none |

#### IMG_2416 against the author's labels (1 real; 2, 3, 4 not real)

| Version | Kept | Label of each kept span | Real pause kept? | Not-real spans kept |
|---|---|---|---|---|
| (a) current rule | 1, 2, 3, 4 | 1 real, 2 not real, 3 not real, 4 not real | yes | 3 of 3 |
| (b) end A | 1, 2, 3 | 1 real, 2 not real, 3 not real | yes | 2 of 3 |
| (b) end C | 1, 2, 3, 4 | 1 real, 2 not real, 3 not real, 4 not real | yes | 3 of 3 |
| (c) end A, D = 0.15 | none | - | no | 0 of 3 |
| (c) end A, D = 0.25 | none | - | no | 0 of 3 |
| (c) end A, D = 0.4 | none | - | no | 0 of 3 |
| (c) end C, D = 0.15 | none | - | no | 0 of 3 |
| (c) end C, D = 0.25 | none | - | no | 0 of 3 |
| (c) end C, D = 0.4 | none | - | no | 0 of 3 |

#### Start check, IMG_2416, frames 0 to 150

Torso 183.96 px; h_off 0.1274 torso lengths; n_stay 120 frames; n_ref 30 frames. Floor estimate (image y, px) at each pass of the rule: 1753.97, 1740.47, 1740.24; final floor 1740.24. Runs of frames with both feet above h_off, from frame 0: 29-35 (7 frames, 0.97-1.20 s); 37-39 (3 frames, 1.23-1.33 s); 42-43 (2 frames, 1.40-1.47 s); 129-916 (788 frames, 4.30-30.57 s).

<details><summary>Per-frame table (151 rows)</summary>

| Frame | Time (s) | Left foot above floor | Right foot above floor | Both above h_off | Not off the floor because |
|---|---|---|---|---|---|
| 0 | 0.000 | -0.395 | -0.036 | no | lower foot not above h_off |
| 1 | 0.033 | -0.401 | -0.227 | no | lower foot not above h_off |
| 2 | 0.067 | -0.406 | -0.256 | no | lower foot not above h_off |
| 3 | 0.100 | -0.408 | -0.259 | no | lower foot not above h_off |
| 4 | 0.133 | -0.411 | -0.256 | no | lower foot not above h_off |
| 5 | 0.167 | -0.410 | -0.261 | no | lower foot not above h_off |
| 6 | 0.200 | -0.409 | -0.225 | no | lower foot not above h_off |
| 7 | 0.233 | -0.402 | -0.222 | no | lower foot not above h_off |
| 8 | 0.267 | -0.398 | -0.200 | no | lower foot not above h_off |
| 9 | 0.300 | -0.382 | -0.240 | no | lower foot not above h_off |
| 10 | 0.333 | -0.362 | -0.105 | no | lower foot not above h_off |
| 11 | 0.367 | -0.326 | -0.063 | no | lower foot not above h_off |
| 12 | 0.400 | -0.286 | -0.075 | no | lower foot not above h_off |
| 13 | 0.433 | -0.177 | -0.083 | no | lower foot not above h_off |
| 14 | 0.467 | -0.094 | 0.007 | no | lower foot not above h_off |
| 15 | 0.500 | -0.011 | 0.043 | no | lower foot not above h_off |
| 16 | 0.533 | 0.083 | 0.013 | no | lower foot not above h_off |
| 17 | 0.567 | 0.171 | 0.017 | no | lower foot not above h_off |
| 18 | 0.600 | 0.277 | -0.056 | no | lower foot not above h_off |
| 19 | 0.633 | 0.372 | -0.042 | no | lower foot not above h_off |
| 20 | 0.667 | 0.445 | -0.051 | no | lower foot not above h_off |
| 21 | 0.700 | 0.546 | -0.034 | no | lower foot not above h_off |
| 22 | 0.733 | 0.645 | -0.021 | no | lower foot not above h_off |
| 23 | 0.767 | 0.751 | -0.012 | no | lower foot not above h_off |
| 24 | 0.800 | 0.842 | 0.045 | no | lower foot not above h_off |
| 25 | 0.833 | 0.927 | 0.091 | no | lower foot not above h_off |
| 26 | 0.867 | 1.011 | 0.111 | no | lower foot not above h_off |
| 27 | 0.900 | 1.113 | 0.120 | no | lower foot not above h_off |
| 28 | 0.933 | 1.164 | 0.115 | no | lower foot not above h_off |
| 29 | 0.967 | 1.265 | 0.129 | yes | - |
| 30 | 1.000 | 1.336 | 0.144 | yes | - |
| 31 | 1.033 | 1.348 | 0.136 | yes | - |
| 32 | 1.067 | 1.391 | 0.147 | yes | - |
| 33 | 1.100 | 1.396 | 0.150 | yes | - |
| 34 | 1.133 | 1.385 | 0.136 | yes | - |
| 35 | 1.167 | 1.378 | 0.128 | yes | - |
| 36 | 1.200 | 1.367 | 0.126 | no | lower foot not above h_off |
| 37 | 1.233 | 1.339 | 0.135 | yes | - |
| 38 | 1.267 | 1.322 | 0.128 | yes | - |
| 39 | 1.300 | 1.334 | 0.136 | yes | - |
| 40 | 1.333 | 1.339 | 0.127 | no | lower foot not above h_off |
| 41 | 1.367 | 1.336 | 0.120 | no | lower foot not above h_off |
| 42 | 1.400 | 1.327 | 0.133 | yes | - |
| 43 | 1.433 | 1.343 | 0.131 | yes | - |
| 44 | 1.467 | 1.313 | 0.125 | no | lower foot not above h_off |
| 45 | 1.500 | 1.288 | 0.115 | no | lower foot not above h_off |
| 46 | 1.534 | 1.305 | 0.122 | no | lower foot not above h_off |
| 47 | 1.567 | 1.305 | 0.119 | no | lower foot not above h_off |
| 48 | 1.600 | 1.295 | 0.120 | no | lower foot not above h_off |
| 49 | 1.634 | 1.279 | 0.100 | no | lower foot not above h_off |
| 50 | 1.667 | 1.282 | 0.111 | no | lower foot not above h_off |
| 51 | 1.700 | 1.295 | 0.117 | no | lower foot not above h_off |
| 52 | 1.734 | 1.292 | 0.084 | no | lower foot not above h_off |
| 53 | 1.767 | 1.306 | 0.085 | no | lower foot not above h_off |
| 54 | 1.800 | 1.322 | 0.076 | no | lower foot not above h_off |
| 55 | 1.834 | 1.302 | 0.092 | no | lower foot not above h_off |
| 56 | 1.867 | 1.288 | 0.095 | no | lower foot not above h_off |
| 57 | 1.900 | 1.285 | 0.094 | no | lower foot not above h_off |
| 58 | 1.934 | 1.282 | 0.101 | no | lower foot not above h_off |
| 59 | 1.967 | 1.267 | 0.087 | no | lower foot not above h_off |
| 60 | 2.000 | 1.277 | 0.090 | no | lower foot not above h_off |
| 61 | 2.034 | 1.265 | 0.093 | no | lower foot not above h_off |
| 62 | 2.067 | 1.254 | 0.073 | no | lower foot not above h_off |
| 63 | 2.100 | 1.254 | 0.076 | no | lower foot not above h_off |
| 64 | 2.134 | 1.252 | 0.081 | no | lower foot not above h_off |
| 65 | 2.167 | 1.244 | 0.072 | no | lower foot not above h_off |
| 66 | 2.200 | 1.245 | 0.083 | no | lower foot not above h_off |
| 67 | 2.234 | 1.241 | 0.067 | no | lower foot not above h_off |
| 68 | 2.267 | 1.233 | 0.061 | no | lower foot not above h_off |
| 69 | 2.300 | 1.226 | 0.059 | no | lower foot not above h_off |
| 70 | 2.334 | 1.211 | 0.050 | no | lower foot not above h_off |
| 71 | 2.367 | 1.202 | 0.039 | no | lower foot not above h_off |
| 72 | 2.400 | 1.204 | 0.020 | no | lower foot not above h_off |
| 73 | 2.434 | 1.197 | 0.011 | no | lower foot not above h_off |
| 74 | 2.467 | 1.183 | 0.014 | no | lower foot not above h_off |
| 75 | 2.500 | 1.191 | 0.003 | no | lower foot not above h_off |
| 76 | 2.534 | 1.179 | -0.011 | no | lower foot not above h_off |
| 77 | 2.567 | 1.188 | -0.007 | no | lower foot not above h_off |
| 78 | 2.600 | 1.170 | -0.006 | no | lower foot not above h_off |
| 79 | 2.634 | 1.187 | -0.009 | no | lower foot not above h_off |
| 80 | 2.667 | 1.202 | 0.002 | no | lower foot not above h_off |
| 81 | 2.700 | 1.185 | -0.014 | no | lower foot not above h_off |
| 82 | 2.734 | 1.178 | -0.008 | no | lower foot not above h_off |
| 83 | 2.767 | 1.169 | -0.011 | no | lower foot not above h_off |
| 84 | 2.800 | 1.178 | -0.011 | no | lower foot not above h_off |
| 85 | 2.834 | 1.187 | -0.021 | no | lower foot not above h_off |
| 86 | 2.867 | 1.199 | -0.005 | no | lower foot not above h_off |
| 87 | 2.900 | 1.185 | -0.018 | no | lower foot not above h_off |
| 88 | 2.934 | 1.172 | -0.019 | no | lower foot not above h_off |
| 89 | 2.967 | 1.167 | -0.028 | no | lower foot not above h_off |
| 90 | 3.000 | 1.157 | -0.019 | no | lower foot not above h_off |
| 91 | 3.034 | 1.169 | -0.013 | no | lower foot not above h_off |
| 92 | 3.067 | 1.169 | -0.029 | no | lower foot not above h_off |
| 93 | 3.100 | 1.140 | -0.030 | no | lower foot not above h_off |
| 94 | 3.134 | 1.167 | -0.007 | no | lower foot not above h_off |
| 95 | 3.167 | 1.141 | -0.049 | no | lower foot not above h_off |
| 96 | 3.200 | 1.126 | -0.047 | no | lower foot not above h_off |
| 97 | 3.234 | 1.170 | -0.029 | no | lower foot not above h_off |
| 98 | 3.267 | 1.144 | -0.036 | no | lower foot not above h_off |
| 99 | 3.300 | 1.150 | -0.013 | no | lower foot not above h_off |
| 100 | 3.334 | 1.131 | -0.028 | no | lower foot not above h_off |
| 101 | 3.367 | 1.135 | -0.009 | no | lower foot not above h_off |
| 102 | 3.400 | 1.146 | 0.001 | no | lower foot not above h_off |
| 103 | 3.434 | 1.143 | -0.012 | no | lower foot not above h_off |
| 104 | 3.467 | 1.134 | -0.012 | no | lower foot not above h_off |
| 105 | 3.500 | 1.139 | -0.003 | no | lower foot not above h_off |
| 106 | 3.534 | 1.128 | -0.007 | no | lower foot not above h_off |
| 107 | 3.567 | 1.126 | -0.008 | no | lower foot not above h_off |
| 108 | 3.600 | 1.133 | -0.001 | no | lower foot not above h_off |
| 109 | 3.634 | 1.135 | -0.013 | no | lower foot not above h_off |
| 110 | 3.667 | 1.139 | -0.008 | no | lower foot not above h_off |
| 111 | 3.700 | 1.139 | 0.006 | no | lower foot not above h_off |
| 112 | 3.734 | 1.142 | 0.001 | no | lower foot not above h_off |
| 113 | 3.767 | 1.136 | 0.011 | no | lower foot not above h_off |
| 114 | 3.800 | 1.143 | 0.039 | no | lower foot not above h_off |
| 115 | 3.834 | 1.142 | 0.039 | no | lower foot not above h_off |
| 116 | 3.867 | 1.139 | 0.041 | no | lower foot not above h_off |
| 117 | 3.900 | 1.149 | 0.058 | no | lower foot not above h_off |
| 118 | 3.934 | 1.134 | 0.044 | no | lower foot not above h_off |
| 119 | 3.967 | 1.134 | 0.035 | no | lower foot not above h_off |
| 120 | 4.000 | 1.142 | 0.032 | no | lower foot not above h_off |
| 121 | 4.034 | 1.128 | 0.025 | no | lower foot not above h_off |
| 122 | 4.067 | 1.124 | -0.001 | no | lower foot not above h_off |
| 123 | 4.100 | 1.111 | -0.011 | no | lower foot not above h_off |
| 124 | 4.134 | 1.106 | -0.018 | no | lower foot not above h_off |
| 125 | 4.167 | 1.103 | -0.022 | no | lower foot not above h_off |
| 126 | 4.200 | 1.108 | 0.011 | no | lower foot not above h_off |
| 127 | 4.234 | 1.097 | 0.042 | no | lower foot not above h_off |
| 128 | 4.267 | 1.101 | 0.101 | no | lower foot not above h_off |
| 129 | 4.300 | 1.089 | 0.157 | yes | - |
| 130 | 4.334 | 1.103 | 0.218 | yes | - |
| 131 | 4.367 | 1.091 | 0.263 | yes | - |
| 132 | 4.400 | 1.083 | 0.303 | yes | - |
| 133 | 4.434 | 1.076 | 0.349 | yes | - |
| 134 | 4.467 | 1.068 | 0.429 | yes | - |
| 135 | 4.500 | 1.044 | 0.505 | yes | - |
| 136 | 4.534 | 1.040 | 0.572 | yes | - |
| 137 | 4.567 | 1.038 | 0.654 | yes | - |
| 138 | 4.601 | 1.011 | 0.725 | yes | - |
| 139 | 4.634 | 0.974 | 0.788 | yes | - |
| 140 | 4.667 | 0.986 | 0.853 | yes | - |
| 141 | 4.701 | 0.980 | 0.951 | yes | - |
| 142 | 4.734 | 0.975 | 0.944 | yes | - |
| 143 | 4.767 | 0.998 | 0.947 | yes | - |
| 144 | 4.801 | 0.970 | 0.961 | yes | - |
| 145 | 4.834 | 0.989 | 0.955 | yes | - |
| 146 | 4.867 | 0.990 | 0.955 | yes | - |
| 147 | 4.901 | 0.995 | 0.961 | yes | - |
| 148 | 4.934 | 1.003 | 0.931 | yes | - |
| 149 | 4.967 | 1.036 | 0.944 | yes | - |
| 150 | 5.001 | 1.038 | 0.966 | yes | - |

</details>

#### Start frame per clip, current rule and with h_off halved

| Clip | Current (h_off 0.1274) | h_off halved (0.0637) |
|---|---|---|
| IMG_2412.MOV | frame 91 (3.035 s) | frame 89 (2.968 s) |
| IMG_2416.MOV | frame 129 (4.300 s) | frame 128 (4.267 s) |
| IMG_2417.MOV | frame 39 (1.302 s) | frame 32 (1.069 s) |
| IMG_2419.MOV | frame 20 (0.667 s) | frame 20 (0.667 s) |
| IMG_2420.MOV | frame 238 (7.934 s) | frame 210 (7.001 s) |


**What these results cannot show.**
- There is one labelled clip, and the labels were made after the app's numbering was seen.
- Large limb travel inside a span may be a real move, a failed attempt (your definition allows those), or pose error. This report cannot tell them apart without looking at the video.

### Item 7: start check, what delayed the start
- **The rule.** The start is the first frame of 120 frames in a row (4.0 s) in which both feet are in the picture and the **lower** foot is more than h_off (0.1274 torso lengths) above the floor.
- **The left foot is not the cause.** It leaves the floor at about 0.7 s and stays at least 0.97 torso lengths up from frame 30 to 150.
- **The right foot is.**
  - It sits just around h_off from frame 29 to 45 (0.115 to 0.150). It is above h_off on frames 29 to 35, then dips under it on frames 36, 40 and 41.
  - From about frame 70 to 127 it stays between -0.049 and 0.058, which is floor height.
  - It rises past h_off only at frame 129 (0.10 at 128, 0.22 at 130).
- **So the only condition that delayed the start** was "lower foot not above h_off", on the right foot. The box-edge test and missing ankles never fired in frames 0 to 150.
- **Your start of 1.1 s (frame 33) falls inside the first short run** (frames 29 to 35). That run is only 7 frames long, not 120.
- **The floor estimate moved over three passes:** 1753.97, then 1740.47, then 1740.24 px.
- **Halving h_off moves the start very little:** IMG_2416 from frame 129 to 128, IMG_2412 from 91 to 89, IMG_2417 from 39 to 32, IMG_2419 unchanged at 20, and IMG_2420 from 238 to 210. On IMG_2416 the right foot is at floor height for most of frames 70 to 127, so a lower h_off still waits for it.

### Reading grades of the new sentences (Flesch-Kincaid, `tests/frontend/a11y/readability.py`; numbers filled in)
I reworded two sentences that scored 7.8 and 8.0; their new forms are listed.

| Grade | Where | Sentence |
|---|---|---|
| 0.6 | warning label | Left hand not seen for a while |
| 3.5 | warning detail | The app could not see this body point for 1.0 s in a row, from 20.1 s to 21.1 s. |
| 2.3 | warning detail | It filled the gap or gave no position. |
| 3.7 | warning detail | Results that need this point may be less reliable. |
| 2.9 | catalogue hidden_note | The pause measure is being checked, so its values are not shown. |
| 1.6 | catalogue hidden_note | They are kept in the CSV export as hips_still_spans. |
| -2.2 | method group note | Not shown for now. |
| 3.6 | settings help | Ideas to test on your next go, on the Review page and in the PDF. |
| -0.3 | settings help | None of them has been checked for this app. |
| 2.9 | pdf method note | The pause measure is being checked, so this report shows no pauses. |
| 3.9 | pdf method note | The spans in which the hips stayed still are kept in the CSV export as hips_still_spans. |
| 6.9 | pdf warnings none | None of the input checks found a problem, and every body point was seen well enough. |
| 2.3 | pdf warnings none | All checks are listed after the measures. |
| 5.0 | pdf summary | The typical hip speed was 0.405 torso lengths per second. |
| 3.8 | pdf summary | One measured moment in ten was faster than 0.858. |
| 2.8 | method limits-tips | Things to try is a short list of ideas to test on your next go. |
| 0.6 | method limits-tips | Each card comes from a fixed rule. |
| 0.8 | method limits-tips | Each card says where its idea comes from. |
| 4.9 | method limits-tips | It may come from your own attempt, from how the body moves, or from a common tip. |
| 1.3 | method limits-tips | None of these ideas has been checked for this app. |
| 2.4 | method limits-tips | The cut-off that makes a card show comes from five clips and is not checked. |
| 12.3 | method limits-tips | The whole section is exploratory. |
| 0.5 | method limits-tips | The Settings switch hides it. |
| 5.8 | method limits-warnings | Problems with the filming or the body points are shown only as warnings. |
| 1.6 | method limits-warnings | They sit at the top of the review and the PDF. |
| 5.2 | method limits-warnings | A body point gets a warning when the app could not see it for a long time in a row. |
| 0.1 | method limits-warnings | That cut comes from five clips and is not checked. |
| 0.5 | method limits-pauses | The pause measure is being checked. |
| 2.5 | method limits-pauses | Until then the app shows no pauses, no pause count and no pause time. |
| 3.9 | method limits-pauses | The spans in which the hips stayed still are kept in the CSV export as hips_still_spans. |

### Suites (follow-up)
- **Back end: 56/56 passed.**
  - `test_tips.py` was rewritten to 13 tests. They cover the touching spans, no pause text in the PDF, the spans endpoint and CSV name, the hidden measures, the raw wording kept, the observations switched off, the seconds cut-offs, the body-point warning, the rule statuses, no R1/R7/R15 card, R6 firing and its camera silence, the switch, and the label file.
  - `test_api.py` B6 changed. The CSV is byte-identical except the renamed header column.
  - `test_api.py`'s PDF test now expects the hidden measures to be absent.
  - The wording lint now scans the warning wording.
- **Front end: 41/41 passed** (4 min 48 s, mock, ports offset by 4200). The first full run had 2 failures, F5 and the v0.1.1 compare test, because both still counted the hidden pause rows. Both now skip a measure in a hidden catalogue group and check that it has no row.
  - F14a and F14b were rewritten: no observations or panel, and a body-point warning at the top using the mock-only scenario `bodywarn` with a test cut of 0.5 s.
  - F15 was rewritten: one R6 card, the empty state, the renamed switch, and no pause text on the page or a Method note.
  - F8 now allows the review's missing `v-band` class.
- **axe: 0 violations in 18 scans.** The screens were review, review-about, review-tips (one R6 card), review-tips-empty, review-bodywarn (new), route, route-compare, method and settings, each in light and dark. The drop-down screen was removed, because no rule can put a card there now.
- **End to end:** not run (another job was running).
- **PDF.** Both are 6 pages, 0 images, and "no layout problem found".
  - IMG_2416 author copy: "Warnings: 1" and "Nothing stood out in this clip."
  - IMG_2417 rebuild: "Warnings: 2", the left hand and left foot warnings.

### Not tested (follow-up)
- The end-to-end suite.
- The body-point warning on a real clip in the browser. It was seen only on the mock at a test cut, and in the IMG_2417 PDF.
- R6 on a real clip in the browser.
- Whether 0.746 s generalises beyond five clips.
- Whether any pause version matches your labels on more than one clip.

### Item 6 re-scored after the author's label revision (2026-12-27, post hoc)
- **The revision.** You changed IMG_2416 pause 1 (app span about 5.5 to 8.5 s) from real to not real. Your reason: from 5.5 s the feet re-adjust and the right leg flags, and the right hand moves to a new hold at 7.4 s. So there is no 3 s stretch without a hold change. You also added one event: the right hand moves to a new hold at 7.4 s.
- **It is post hoc.** You made it after seeing the pause test, and it is recorded that way in `evaluation/labels/own_clips_v0.json` (`revisions`). All 4 app spans on IMG_2416 are now labelled not real.
- **Method.** The spans are the item-6 results from the same code and the same frozen pose output. Only the labels changed. No code, rule or cut-off was changed, and no version or D was chosen.

| Version | Spans kept | Not-real spans kept | Real pauses kept | Spans that contain the 7.4 s hold change |
|---|---|---|---|---|
| (a) current rule | 1, 2, 3, 4 | 4 of 4 | none labelled | 1 |
| (b) cut to start..end A | 1, 2, 3 | 3 of 4 | none labelled | 1 |
| (b) cut to start..end C | 1, 2, 3, 4 | 4 of 4 | none labelled | 1 |
| (c) end A or C, D = 0.15, 0.25 or 0.4 | none | 0 of 4 | none labelled | none |

- **Read plainly.**
  - The current rule keeps all 4 spans the author calls not real.
  - Cutting to end A drops only span 4, the one after the labelled end at 25.4 s.
  - Every limb-travel version keeps none, so it now agrees with every label on this clip.
  - Span 1 contains the labelled hold change at 7.4 s, which fits its right-wrist net shift of 1.15 torso lengths (item 6).
- **What this cannot show.**
  - The revised labels contain no real pause. So (c) cannot be told apart from a rule that finds no pauses at all, and a rule that is too strict would score just as well.
  - The revision was made after seeing that (c) dropped pause 1. The agreement is therefore not a test, and it is not pre-registered.
  - It is one clip with four spans.
  - The other four clips still have no labels.
- **Test change.** `test_tips.py::test_label_file_holds_the_author_labels_for_img_2416_only` pins the label file's contents. I updated its expected values to the revised labels, the event and the post-hoc flag. No app code changed.
