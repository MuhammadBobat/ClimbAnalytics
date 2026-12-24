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
