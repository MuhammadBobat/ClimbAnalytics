# Tips report: Things to try and observation clean-up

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
