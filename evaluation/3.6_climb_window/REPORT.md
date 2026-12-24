# 3.6 Climb window from pose only: prototype report (exploratory, not pre-registered)

Date 2026-12-24. Code: `wlib.py`, `rule.py`, `cutoffs.py`, `compare.py`, `posthoc.py`. Protocol and cut-offs were committed (4fdb3b6) before `compare.py` was written.
Data: frozen D-050 keypoints, D-030 filling; four own clips (IMG_2412, 2416, 2417, 2419) and two Ego-Exo4D takes (take_1, take_2), full length. IMG_2420 is excluded from every cut-off (camera pans, D-008) and shown once, marked.
No Ego-Exo4D frame was viewed or written. No overlay videos were made (nothing in the repo or in `~/lab22-data/exp/overlays/` was added). Author's frames used: take_1 start 336, end 1462; take_2 end 598.

## Cut-offs (`cutoffs.json`, from the clips' own signals, fixed before comparing)
| Cut-off | Value | From |
|---|---|---|
| H_OFF (lower foot above floor) | 0.046 torso | median over 6 clips of the per-clip p95 of lowest-foot height in the first 30 in-frame frames (on-floor noise band) |
| N_STAY (stay off) | 184 frames (about 6.1 s) | p95 of off-floor run lengths other than each clip's longest, pooled (16 runs) |
| D_PAIR (wrists together) | 0.371 torso | p10 of wrist-wrist distance inside each clip's longest off-floor run, pooled (4,258 frames) |
| Q_TOP / near-top level | top decile of mean-wrist height, per clip | convention (no literature source) |
| N_HOLD (held) | 12 frames (0.4 s) | p75 of "wrists together" run lengths, pooled (38 runs) |
| edge tolerance, reference window | box bottom at 0.99 of image height; 30 frames | conventions, no source |

N_STAY is large because the pool is tiny and holds two long non-longest runs (137 frames in IMG_2417; 324 in take_1, where the feet leave the frame intermittently); it is a property of 6 clips, not a stable estimate.

## Results (frame numbers; `results.csv`)
| Clip | START | END (a) pelvis | END (a) wrists | END (b) held | END (c) |
|---|---|---|---|---|---|
| IMG_2412 | 88 | 699 | 692 | 688 | 717 |
| IMG_2416 | 128 | 738 | 837 | not found | 916 |
| IMG_2417 | 198 | 928 | 952 | not found | 979 |
| IMG_2419 | 19 | 667 | 666 | 651 | 849 |
| take_1 | 1197 (V0: 723) | 1503 | 1454 | not found | 1520 |
| take_2 | 38 | 596 | 608 | 588 | 969 |
| IMG_2420 (EXCLUDED, panning) | 208 | 2314 | 2362 | 2145 | 2420 |

### Gap to the author's frames (rule not tuned; frames and seconds at 30 fps)
| Item | Rule | Author | Gap |
|---|---|---|---|
| take_1 START (draft rule) | 1197 | 336 | +861 frames, +28.7 s |
| take_1 START (V0, post hoc: no floor re-estimation) | 723 | 336 | +387 frames, +12.9 s |
| take_1 END (a) pelvis / wrists / (b) / (c) | 1503 / 1454 / none / 1520 | 1462 | +41 (+1.37 s) / -8 (-0.27 s) / n.a. / +58 (+1.93 s) |
| take_2 END (a) pelvis / wrists / (b) / (c) | 596 / 608 / 588 / 969 | 598 | -2 (-0.07 s) / +10 (+0.33 s) / -10 (-0.33 s) / +371 (+12.4 s) |
| take_2 START | 38 | unknown | not comparable |
| Own clips, START and END | see table above | not available | the author's definition (first wall interaction; both hands on the finish hold) needs hold contact, which is not built; it is not visible in the keypoints |

n = 2 takes for END and 1 for START: these are gaps, not accuracy.

## What the START rule does (and where it fails)
- Works mechanically where the feet are in frame from the first frames (the four own clips and take_2): the floor estimate settles in 1 to 4 iterations. Whether the values are right is unchecked (no author frames for own clips; take_2 start unknown).
- **Fails on take_1, by a large margin.** The feet are out of frame (box touching the bottom edge) for frames 0 to 388 (360 box-clipped frames), so the first in-frame feet are already on the wall. The "wait until the feet come into frame" step therefore gives a floor that is not the floor (V0 723). The floor re-estimation then makes it worse: each pass takes the floor from the frames just before the previous START, which are climbing frames, so the floor drifts up the wall (floor y 400, 345, 296, 313; START 723, 1078, 1203, 1197). This contradicts the draft's "frames before the climber leaves the floor": that stretch does not exist in view. It is not "a little late": it is 13 to 29 s late.
- Take_2 starts with the climber walking up to the wall; the rule gives 38. Whether that is walk-in or the wall is not checkable without the author's start.
- The floor is only a floor under D-008 (fixed, perpendicular camera); the image-y of a walking climber also drifts with depth. This is the likely reason IMG_2420 (pans) is not usable.

## END candidates
- (a) highest wrists: -8 and +10 frames on the two takes (mean absolute 9 frames, 0.3 s). (a) highest pelvis: +41 and -2 (mean 21.5). (b) held at top: -10 on take_2, **not found** in 3 of 6 clips (IMG_2416, IMG_2417, take_1; cause not investigated, possibly hands apart at the finish or D_PAIR too tight). (c) clip end: +58 and +371; on IMG_2419 the clip runs about 200 frames past the top (the climber drops to the floor), so (c) is the worst there too.
- **Recommendation: (a) highest wrists as the END, with (b) as a confirming check when it exists, and (c) never.** Why: smallest gap on both takes, always defined, simple, and it follows the climbing result, not the clip length. Caveats: two takes only, own clips unverified, and the highest point is the *last arrival at the top*, not "both hands on the finish hold". It fails if the climber falls before the top (the maximum is then mid-wall) and if the highest wrist frame lies in a lost-keypoint gap. (b) is closer to the author's wording but its two cut-offs are weakly supported (n = 38 runs) and it moves a lot with small dropouts (below).

## Pelvis or feet lost inside the window (`gaps_in_window.csv`, `dropout.csv`)
- Real gaps inside each rule window are small: pelvis 0 to 3 filled frames, feet 0 to 72 filled frames (take_1: 72, take_2: 31), no tier3 gap for pelvis or feet in any clip. The wrists have the tier3 gaps (IMG_2417 one of 21 frames; take_1 two, longest 49; IMG_2416 one of 3), which matters for END (a)/(b).
- Synthetic dropout (hips, ankles and wrists removed together; 10 frames, filled by D-030, and 30 frames, over the 20-frame cut so no position; four places; 8 cases per clip; exploratory):
  - **10-frame gaps:** START moves 0 to 10 frames in 5 of 6 clips; the exception is a gap at clip frames 0 to 9 on IMG_2419, which corrupts the floor reference and moves START by +89. END (b) is not stable: it disappears (IMG_2412), appears (IMG_2417: from none to 949) or shifts +9 (IMG_2419).
  - **30-frame gaps:** a gap at START delays START by the gap length (+30 on five clips, +41 on take_1); a gap 40 frames before START moved it by +19 (take_2), +6 (take_1) or +89 (IMG_2419, gap at clip frames 0 to 29, ruining the floor reference): unknown frames break the stay-off run, so the run restarts after the gap. A 30-frame gap in the middle of take_1's long run **removes START altogether** (no run of 184 left). END (a) pelvis moves -44, +21, -38, +17 when the gap covers the top: argmin silently picks another frame.
- Consequence for the rule wording: unknown frames should not silently lengthen the delay; a highest-point frame inside or next to a tier3 gap should be reported as uncertain (an interval), not as a frame.

## Draft wording for DECISIONS.md (text only; not added; status would be `proposed`, exploratory, not pre-registered)
> **D-0xx: Climb window from pose only (draft).** START: the first frame of the first run of N frames in which both ankles have a usable position (observed or D-030 tier 2), the person box does not touch the bottom image edge, and the lower ankle is more than H torso lengths above the floor. Floor: median image-y of the lower ankle over the first 30 in-frame frames; **no re-estimation** (it drifts, see 3.6 REPORT). If the first in-frame frames are already off the floor (feet out of frame at the real start), START is reported as **undetermined, not later than the first in-frame frame**, not as a number. END: the first frame at which the mean wrist height is lowest in image y (highest on the wall) after START; reported as an interval when that frame lies in or within 20 frames of a tier-3 wrist gap; END (b) (both wrists within D_PAIR for N_HOLD frames, in the top decile of wrist height) is a confirmation, not a definition. Clip end is not used. Cut-offs are in torso lengths and frames and come from the pooled distributions of the clips (H = 0.046, N = 184, D_PAIR = 0.371, N_HOLD = 12 at 3.6); they come from six clips and are **not validated**. Camera assumption: D-008; fails on panning clips (IMG_2420). Source: no literature source, engineering heuristic, validate empirically. Status: proposed.

## Contradictions with existing decisions or the draft (said plainly)
- The draft START rule (floor from "the frames before the climber leaves the floor", with "wait until the feet come into frame") does not hold on the Uniandes take: those frames are not in view. D-037's open question "the climb window needs a rule" is not closed; a pose-only START is undetermined there.
- The author's window definition (D-037, hold contact) is the only one that can mark START on take_1-like footage or "both hands on the finish hold" exactly; this prototype only approximates the end.
- Own-clip ENDs from (a) differ by up to 99 frames between pelvis and wrists (IMG_2416: 738 vs 837); without the author's frames I cannot say which is right.

## Not done / limits
- No sweep of H_OFF, N_STAY, D_PAIR, N_HOLD (would be tuning); the cut-offs come from 6 clips and N_STAY is dominated by 2 runs.
- No overlay videos (the Ego-Exo4D licence rules out viewing or storing frames; own-clip overlays were not needed for the numbers).
- Post hoc items (labelled): V0 variant and floor-iteration history (`posthoc.csv`).

---

# Round 2 (2026-12-24): fallback START, END = highest wrists, bridging test
**Everything in this section was chosen after seeing round 1: NOT pre-registered, exploratory.** Code: `rule.py` (added block at the end), `compare2.py`, `infeed.py`. Output: `results2.csv`, `dropout2.csv`, `take_1_in_frame_runs.csv`. Cut-offs unchanged (`cutoffs.json`, not re-derived).
Author checks for the own clips and the Minnesota start are **pending** (the author will supply frames), not failed.

## Results (START by the draft rule where the floor reference is valid, else the labelled fallback; END = highest wrists)
| Clip | START (status) | END highest wrists | END (b) check | Gap to author |
|---|---|---|---|---|
| IMG_2412 | 88 (rule) | 692 | 688 | pending |
| IMG_2416 | 128 (rule) | 837 | none | pending |
| IMG_2417 | 198 (rule) | 952 | none | pending |
| IMG_2419 | 19 (rule) | 666 | 651 | pending |
| take_1 | 723 (**fallback**) | 1454, uncertain (wrist gap within 20 frames) | none | START +387 frames (+12.9 s); END -8 frames (-0.27 s) |
| take_2 | 38 (rule) | 608 | 588 | START pending; END +10 frames (+0.33 s) |
| IMG_2420 (EXCLUDED, panning) | 56 (fallback) | 2362 | 2145 | not used |

- **Without the fallback, 1 of the 2 takes (take_1) is undetermined**; 1 of 6 clips. (IMG_2420, excluded, would also be undetermined.)
- **The fallback is about 387 frames late on take_1, not the expected 52.** Reason: the fallback needs N_STAY = 184 consecutive in-frame frames, as instructed. take_1's in-frame runs of 30 or more frames are 389-487 (99 frames), 723-1046 (324) and 1078-1520 (443) (`take_1_in_frame_runs.csv`); the first run of 184 starts at 723. The first in-frame frame, 389, is +53 frames (+1.77 s) from 336; it is shown as a lower bound only ("not later than 389"), not as the fallback. Bridging unknown stretches of up to 20 frames does not change these runs. I did not shorten the run length to make it fit.
- END (a) highest wrists rests on **two takes** (-8 and +10 frames) and is unverified on the own clips. END (b) agrees within 20 frames of it where it exists (IMG_2412: 4, IMG_2419: 15, take_2: 20 frames earlier).

## Gap handling: one change tested (a stay-off run may be rebuilt across unknown stretches of at most 20 frames)
- **It does not help; left OFF (default 0).** Real clips: START is identical with and without bridging on all six clips. Synthetic dropout (hips, ankles and wrists removed; `dropout2.csv`, gaps at START, 60 frames into the first run, and mid-window): 10 and 20 frame gaps are already filled by D-030 (positions given), so bridging adds nothing; 30-frame gaps are over the limit and are not bridged by design, so START moves the same with or without it.
- **The limit that remains:** a gap over 20 frames inside the first 184-frame run restarts the run. START then moves later by +90 (IMG_2412, IMG_2419), +171 (IMG_2416), +334 (IMG_2417), +101 (take_2) and +101 (take_1 fallback). On take_1 the fallback also moves +84 for a 20-frame gap (the ankle context there is too thin for the filler, so the gap stays unfilled). Mid-window gaps no longer matter for START on any clip (the first run is complete before the gap) and do not move END (a) in these tests.
- END (a): a gap over the top moves the highest-wrist frame in round 1 (17 to 44 frames); round 2 flags the END as uncertain when a wrist gap (tier 3) lies within 20 frames (take_1 is flagged).

## Updated draft wording for DECISIONS.md (text only; not added; proposed; exploratory; not pre-registered; chosen after seeing results)
> **D-0xx: Climb window from pose only (draft, 3.6).** *Camera:* D-008 (fixed, perpendicular); not valid on panning clips. *Positions:* observed and D-030 tier-2 only; tier-3 frames have no position and break runs; no bridging across unknown stretches (tested, no gain).
> *START (rule):* the first frame of the first run of N consecutive frames in which both ankles have a position, the person box does not touch the bottom image edge (box bottom < 0.99 of image height), and the lower ankle is more than H torso lengths above the floor. Floor = median image-y of the lower ankle over the first 30 in-frame frames, re-estimated from the 30 in-frame frames before the found START until stable (max 10 passes). The rule applies only if both feet are in frame from frame 0; otherwise the floor reference is not trusted and START is **undetermined**.
> *START (fallback, labelled, chosen after seeing results):* when the rule is undetermined, START is the first frame of the first run of N consecutive in-frame frames (same N). On the one take where it was needed it is later than the rule's target by 387 frames (12.9 s) because that take's in-frame runs are short; its lower bound (first in-frame frame) is 53 frames after the author's frame. Report the status (`rule` or `fallback`) with every START.
> *END:* the first frame, after START, with the lowest mean wrist height in the image (highest wrists). Reported as uncertain when a tier-3 wrist gap lies within 20 frames of it. END (b), both wrists within D_PAIR of each other and in the clip's top 10% of wrist height for N_HOLD frames, is a check only; the clip end is never used. Rests on two takes (-8 and +10 frames); own clips pending.
> *Cut-offs (torso lengths, frames; from six clips, tiny pool, N dominated by two runs):* H = 0.046, N = 184, D_PAIR = 0.371, N_HOLD = 12. Source: no literature source, engineering heuristic, validate empirically. Status: proposed.
> *Known limit:* a gap over 20 frames inside the first N-frame run delays START by 90 to 334 frames in the tests.

---

# Round 3 (2026-12-24): scoring against the author's frames
**Post hoc, exploratory, not pre-registered.** The rule, wording and cut-offs are frozen as in round 2, with one change the author asked for: the fallback run length is 20 frames (D-030's fill limit) instead of 184 (`rule.FALLBACK_N`). Code: `score.py`; output `scores.csv`, `diag_end.csv`, `diag_take2_start.csv`, `sensitivity_h_off_posthoc.csv`; `results2.csv`/`dropout2.csv` regenerated with the 20-frame fallback. The four numbered own-clip copies were made (in `~/lab22-data/exp/overlays/`, not in the repo).
Gap = rule minus author; positive = rule late, negative = rule early; seconds at the clip's frame rate.

| Clip | Rule START (status) | Author START | START gap | Rule END (highest wrists) | Author END | END gap |
|---|---|---|---|---|---|---|
| IMG_2412 | 88 (rule) | 0 | +88 f, +2.93 s, late | 692 | 696 | -4 f, -0.13 s, early |
| IMG_2416 | 128 (rule) | 34 | +94 f, +3.13 s, late | 837 | 761 | +76 f, +2.53 s, late |
| IMG_2417 | 198 (rule) | 177 | +21 f, +0.70 s, late | 952 | 952 | 0 f, exact |
| IMG_2419 | 19 (rule) | 41 | -22 f, -0.73 s, early | 666 | 670 | -4 f, -0.13 s, early |
| take_2 | 38 (rule) | 153 | -115 f, -3.83 s, early | 608 | 598 | +10 f, +0.33 s, late |
| take_1 | 389 (fallback, 20 frames) | about 336 | +53 f, +1.77 s, late | 1454 (uncertain: wrist gap within 20 frames) | about 1462 | -8 f, -0.27 s, early |

With the earlier 184-frame fallback take_1 START was 723 (+387 f); the 20-frame value equals the first frame in which both feet are in view. It is a **bound, not an estimate**: the climber left the floor before the feet came into view, so the true START is at or before it (the author's 336 is 53 frames before it). Own clips and take_2 START are scored with 5 own-clip and 1 Minnesota author frames; n is 4 + 2 for START, 6 for END.
Summary: END absolute gap 0 to 76 frames (median 6); five of six within 10 frames (0.33 s). START absolute gap 21 to 115 frames (median 70.5).

## 1. Which differences the definitions explain
- **START, own clips (expected late):** the author's START is first contact with the wall, mine is feet off the floor; the hands are on the wall before the feet leave. IMG_2412 (+88) and IMG_2416 (+94) are late by about 3 s, and IMG_2417 (+21) by 0.7 s, consistent with that. The size cannot be checked from keypoints, since hand contact is not detected.
- **START, not explained by the definitions:** IMG_2419 is 22 frames **early**: the rule says both feet are off the floor before the author's first contact. Its floor reference window is unstable (the lowest foot moves 0.97 torso in the first 30 frames, the largest of any clip, `cutoffs_log.csv`), so a poor floor reference is a candidate cause; not investigated further. Take_2 is 115 frames early (section 2).
- **END (expected small differences):** "highest wrists" is the frame the wrists are highest; "both hands on the finish hold" can come before (second hand arrives, then a hand goes higher) or after. IMG_2412 is -4 (the author notes the head covers the hands, so its own frame is uncertain), IMG_2419 -4, IMG_2417 0, take_2 +10, take_1 -8: all within the range these definitions allow.
- **END, not explained:** IMG_2416 is +76 frames (2.5 s) late. Between 761 and 837 the mean wrist height rises by 0.19 torso, and the wrists are far apart at the rule's END (0.86 torso, against 0.34 at the author's END): one hand goes higher after both were on the finish hold, so highest wrists is not the same event. Cause beyond that unknown without the video.

## 2. Take_2 START: is walking being treated as "feet off the floor"?
(`diag_take2_start.csv`; keypoints only, no frames viewed.)
- **Yes, in effect.** The cut-off H_OFF is 0.046 torso, which is **1.74 px** for this take (torso 38 px). The lower ankle's own jitter on the floor is 0.27 px (std, frames 0-29), but the floor is a fixed value from the first 30 frames. Frame 38 is the first frame where the lower foot is 1.8 px above that value, and it never comes back under it for 184 frames.
- The lower foot then rises slowly: 0.4 torso by frame 80, 0.9 by frame 140, while the pelvis moves sideways by 1.05 torso over frames 0 to 153 (28 px; 0.28 over the next 150) and its height stays within about 10 px. That pattern is a climber walking up to the wall: a stale floor reference (the floor line shifts with distance from the camera, and the first 30 frames are not at the wall) plus real steps. Both feet are not literally off the floor; the lower foot is higher than a stale floor line.
- A clear step appears at the author's START: the lower foot goes 0.94 torso (frame 140) to 1.52 (frame 150) and stays above 1.7 from frame 160.
- **Cause: (i) H_OFF is at the noise scale of a small image, and is the same in torso units for every clip; (ii) the floor is one fixed line, so a slow drift while walking crosses it.** Not caused by the "stay off" length.
- Options, all **post hoc and not applied**:
  1. Raise H_OFF. Sensitivity (`sensitivity_h_off_posthoc.csv`, not tuned): at 0.5 torso take_2 START is 147 (-6 f) but IMG_2412 moves to 344 (+344 f) and 1.0 leaves four clips with no START. No single value works for all, so this is not recommended on its own.
  2. A walking guard: do not accept a START while the pelvis is still travelling sideways faster than some limit (needs a new cut-off from the distributions; D-008 makes lateral travel meaningful).
  3. A moving floor: re-estimate the floor from the frames just before each candidate (as the draft's iteration does) but over a short window only, so slow drift is absorbed and a step is not. The iteration already tried drifted on take_1; needs a test.
  4. Use hand contact with the wall (D-037's definition); out of scope until contact detection exists.

## 3. Final draft wording for DECISIONS.md (text only; not added)
> **D-0xx: Climb window from pose only (draft, step 3.6). Status: proposed. Exploratory, post hoc, not pre-registered.** *Camera:* D-008 (fixed, perpendicular); not valid on panning clips. *Positions:* observed and D-030 tier-2 only; tier-3 frames have no position and break a run; no bridging across unknown stretches (tested, no gain).
> *START (rule):* the first frame of the first run of N consecutive frames in which both ankles have a position, the person box does not touch the bottom image edge, and the lower ankle is more than H torso lengths above the floor. Floor: median image-y of the lower ankle over the first 30 in-frame frames, re-estimated from the 30 in-frame frames before the found START until stable (at most 10 passes). Valid only if both feet are in frame from frame 0.
> *START (fallback, post hoc):* if the feet are out of frame at the start, START is the first frame of the first run of 20 consecutive in-frame frames (D-030's fill limit). It is a bound, not an estimate: the true START is at or before it. Report the status (`rule` or `fallback`) with every START.
> *END:* the first frame after START with the lowest mean wrist height in the image (highest wrists); uncertain when a tier-3 wrist gap lies within 20 frames. Both wrists together near the top for N_HOLD frames is a check only; the clip end is not used.
> *Cut-offs (torso lengths, frames; from six clips): H = 0.046, N = 184, D_PAIR = 0.371, N_HOLD = 12.* No literature source: engineering heuristic, validate empirically.
> *Evidence (6 clips, author's frames, exploratory):* END gap 0 to 76 frames, median 6, five of six within 10 frames. START gap 21 to 115 frames, median 70.5; late on three own clips (+88, +94, +21), early on IMG_2419 (-22) and take_2 (-115); fallback take_1 +53.
> *Limits:* (1) the own-clip definition is first wall contact and both hands on the finish hold; the rule's START is a later event by construction, so it is not a replacement. (2) H is 1.7 px on take_2 and treats a walk-up with a stale floor as feet off the floor. (3) Gaps over 20 frames in the first N-frame run delay START by 90 to 334 frames. (4) Highest wrists is not "both hands on the finish hold" when one hand goes higher afterwards (IMG_2416, +76). (5) Cut-offs rest on six clips, with N dominated by two runs; the author's own frames were not used to set them but were known beforehand for the two takes. (6) END rests on six clips; the highest-wrist choice was made after seeing two takes.
