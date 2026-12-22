# Steps 0.5.7 and 0.5.9: contact timeline and route by start hold — protocol (one combined review gate)

Written 2026-12-22 and committed **before any code is built or run**. Exploratory, not pre-registered. Decisions:
D-018, D-019, D-045 (proposed); D-046 and D-047 (proposed, logged with this file). Statuses are not upgraded here.
Choices marked **assistant choice** have no literature source: engineering heuristics, validate empirically.

## 1. Data rules
- The five clips in `footage/test` are **debugging only**: none opens climber-free (`evaluation/0.5.9/opening_frame_counts.csv`).
  Nothing computed on them is reported as a result.
- The real review uses **new clips with an empty start** (a person-free opening frame or a separate empty photo from the
  same camera position). It waits for them.
- Detector: arm B (provisional), loaded by path from `training/checkpoints/b/weights/best.pt`; nothing is copied into
  `hold_detection_weights/`.

## 2. The review (one gate, contacts and route)
The author reviews overlays and assigns causes; the assistant tallies and never pre-fills a verdict. Samples are seeded
(seed written in the script before it is run).
- **Contact events:** about **30** events, stratified hand / foot across clips (all events if fewer). Verdict: correct /
  wrong hold / not touching / wrong limb.
- **Misses:** **20** frames with no event: "a hand or foot is clearly on a hold" / "nothing to find".
- **Route:** one overlay per clip of the layout frame: start holds, assigned holds (with colour distance), rejected holds.
  Author marks: start holds right or wrong; each hold in-and-assigned / in-and-missed / intruder; finish right or wrong.
- **Unknown** contacts (stale keypoints, D-018) are counted, not reviewed, and reported as a share per clip.
- **Failure causes (fixed before the review):**
  1. detector: miss, false, climber detected as hold, volume or descent-hold confusion;
  2. hold identity: duplicate or unstable ID from the merge, wrong overlap resolution;
  3. pose keypoints: wrong keypoint, occlusion or filled keypoint, wrist or ankle is not the contact point;
  4. contact parameters: margin too small or too large, minimum duration;
  5. route colour: bad mask on the start hold, uneven lighting, pink/red similarity, cut-off too tight or too loose;
  6. route geometry or start: misread start, same-colour routes merged, clustering radius, no usable start hold;
  7. other (with a note).
- **Reported:** counts and denominators, the unknown share, counts per cause. No percentage is headlined from so few
  objects. No result is called pass or fail unless the author writes a rule below.

**Author's success rule:** *(empty; to be written by the author before the review)*

## 3. Parameters and the sweep
No value is invented (CLAUDE.md rule 9). These stay `None` in code until a sweep on the reviewed clips sets them. The
grids below are fixed now (a design, **assistant choices**); a value chosen after seeing review marks is "not
pre-registered" and optimistic, because it is set on the same clips.

| parameter | meaning | sweep grid |
|---|---|---|
| contact margin | extra distance around a polygon, in multiples of the layout's median hold sqrt-area | 0, 0.25, 0.5, 1.0 |
| minimum contact duration | shorter runs are merged or dropped, seconds | 0, 0.1, 0.2, 0.3 |
| second-start window | the other hand's first contact counts as a start hold if it begins within this many seconds | 0.5, 1, 2, 3 |
| colour cut-off | CIELAB distance (delta E) to the start holds' colour | 10, 15, 20, 30 |
| clustering radius k | single-link radius = k x median hold sqrt-area | 2, 3, 4, 6 |

## 4. Method summary (details in D-046, D-047)
- Layout: a person-free reference frame if one exists (explicit file, or the first of the first 300 frames with no
  person), else the sampled-frame merge with a climber filter (a detection is dropped if its polygon centroid lies inside
  the tracked climber's box in its source frame). `layout_source` is recorded per clip.
- Contact: wrists and ankles against polygons; observed gives a contact, filled is marked, stale or unavailable is
  unknown. Smallest polygon wins; descent holds ignored; volume contacts logged, never route.
- Route: start holds = first hand contact(s); other holds joined by CIELAB distance to the start holds' colour in the
  layout frame (one continuous distance); single-link position clustering; finish and progress per D-019.

## 5. Order
1. This protocol, D-046, D-047 and the CLAUDE.md rule 4 wording committed (no code). 2. Build both steps. 3. Debug on
the five clips (no review, no results). 4. Wait for the new clips. 5. Pose, run, seeded sheets, the review, the sweep.
