# Hold check protocol: hold layer contacts and moves against the author's labels

**Written:** 2026-12-28, branch `protocol-1228`. **Decision:** `DECISIONS.md` D-096 (proposed).
**Status of everything in this file:** proposed and exploratory. This is a written check with a pass rule fixed before any test clip is scored. It is **not** one of the two pre-registered headline results (`CLAUDE.md`: the known-groups test and the final detector test) and is not reported as one.
**Numbers:** no number in this file comes from a run. Every number is the author's (a pass level, a clip count) or a starting value already logged in `DECISIONS.md` with its source. Anything not decided says **NOT SET** and is listed in section 10.

**What this check gates:** D-087 item 2. Hold-based sentences (R2, R3, R4, R5, R8, R11, R13; D-078 to D-084) and every `moves.py` output (D-072, `display_allowed = False`) stay hidden unless this check passes. Passing allows them in principle only: each rule still needs its own written evidence rule and wording rule (D-066 item 2, D-093).

---

## 1. Question

Do the hold layer's contacts (`hold_contact.py`, D-046, D-047) and the move builder's moves (`moves.py`, D-072, D-073) agree well enough with the author's labels to switch on hold-based sentences?

If not, they stay hidden (section 8).

---

## 2. Data

- **15 labelled clips:** 5 **rule-setting** clips and 10 **test** clips.
- **The split is made before any labelling** of the clips in this check, and recorded in an amendment to this file (section 7) with the clip IDs, before the first label is saved. The clip IDs are **NOT SET**; the way the split is drawn (by hand to meet the coverage list below, or at random within it) is **NOT SET**.
- **Split by climber as far as possible:** no climber appears in both sets where the footage allows it. With one to three climbers this split is rough: the same climber, or the same gym and wall, will almost certainly be on both sides, so the test clips are not independent of the rule-setting clips in climber, wall or filming style. This is stated in the report.
- **The 10 test clips must include at least one of each:**
  1. a small, low start hold;
  2. a real pause (by the author's pause definition in `evaluation/labels/own_clips_v0.json`);
  3. overhang or volumes;
  4. handheld filming.

  One clip may cover more than one item. Handheld filming breaks the fixed-camera assumption (D-008); it is in the test set as a stress case the app will meet (D-055: warn and carry on), and its result is reported per clip as well as in the pool.
- **Clips not allowed in the test set** (assistant's rule, D-096): any clip the hold layer was debugged on (the five clips IMG_2412, IMG_2416, IMG_2417, IMG_2419, IMG_2420 are "debugging only", D-046), and any clip with labels or a scored system output from before this file (IMG_2416: v0 start, end and pauses, and its pose-only guess scored in `evaluation/labelling_job6/`). They may be rule-setting clips.
- **Not used:** the Rock_Spot clip (downloaded, not own footage), Ego-Exo4D, The Way Up, any third-party footage (`PROPOSAL.md` §4).
- **Labels file:** `evaluation/labels/own_clips_v0.json`, format as in D-095 items 4 and 5.

---

## 3. Settings

All settings are chosen **only on the 5 rule-setting clips**, against the author's labels on those clips. No group labels (experience, grade, known-groups data) are used. They are then **frozen**: written with their values into a settings file, **NOT SET** (path), and committed before any test clip is scored. The commit hash of that settings freeze is recorded in section 7.

| Setting | Module | Where logged | Starting state | How it is chosen |
|---|---|---|---|---|
| contact margin | `hold_contact.py` | D-046 | `None` | sweep on the rule-setting clips; candidate grid as in `evaluation/0.5.7_0.5.9/PROTOCOL.md` §3 (0, 0.25, 0.5, 1.0 x median hold sqrt-area); selection criterion **NOT SET** |
| minimum contact duration (hold layer) | `hold_contact.py` | D-046 | `None` | sweep; grid as in that protocol (0, 0.1, 0.2, 0.3 s); criterion **NOT SET** |
| second-start window | `hold_contact.py` | D-047 | `None` | sweep; grid as in that protocol (0.5, 1, 2, 3 s); criterion **NOT SET** |
| colour cut-off | `hold_contact.py` | D-047 | `None` | sweep; grid as in that protocol (delta E 10, 15, 20, 30); criterion **NOT SET** |
| clustering radius k | `hold_contact.py` | D-047 | `None` | sweep; grid as in that protocol (2, 3, 4, 6 x median hold sqrt-area); criterion **NOT SET** |
| speed-peak smoothing (`PEAK_SMOOTHING_S`) | `moves.py` | D-072 item 13, D-092 | `None` | set from the noise floor on the rule-setting clips (D-072 item 13); grid and rule **NOT SET** |
| minimum peak height (`PEAK_MIN_HEIGHT`) | `moves.py` | D-072 item 13, D-092 | `None` | set from the noise floor on the rule-setting clips; grid and rule **NOT SET** |
| contact floor | `moves.py` | D-072 item 2 | 0.5 s, borrowed from Maschek & Schedl (2025), a different task, unvalidated | starting value; may be overturned by the rule-setting clips; how **NOT SET** |
| re-grip gap limit (`REGRIP_MAX_GAP_S`) | `moves.py` | D-072 item 4, D-073 item 3 | 0.5 s, author's starting value, no literature source | starting value; may be overturned by the rule-setting clips; how **NOT SET** |
| foot re-set window | `moves.py` | D-072 item 6 | 2 s, starting value, no literature source | starting value; may be overturned by the rule-setting clips; how **NOT SET** |

Notes:
- The grids above were fixed in the 0.5.7/0.5.9 protocol (assistant's choices there). Using them here is the assistant's choice (D-096); the author may change them before the settings freeze.
- The hold layer's minimum contact duration and the move builder's 0.5 s contact floor are two different settings in two modules; both are frozen.
- The five hold-layer settings interact (a route cut-off changes which holds a contact can land on). Whether they are swept one at a time or jointly is **NOT SET**.
- Speed peaks are not in the pass rule (section 5). They are frozen here only so that nothing is tuned after a test clip is seen.
- Any setting the rule-setting sweep cannot fix (no clear choice) is frozen at its starting value, or, for a `None` setting, the check cannot run until the author picks a value; that pick is logged as an amendment.

---

## 4. Labels

- **The labels scored are the author's first-pass blind labels**, hands and feet: labelling `L1` of each clip (D-095 item 4), made before the system's guess is revealed (D-095 item 2: the server refuses the guess until the reveal is recorded).
- **Later changes are post hoc.** Any change after the reveal carries a reason and is stored as a revision (D-095 item 3). Results on revised labels may be reported, **separately**, labelled post hoc. They never replace the first-pass results, and the pass rule is judged on the first pass only.
- **Self-consistency:** the author re-labels **3 of the 15 clips** days later (a new labelling `L2`, D-095 item 4), scored against `L1` with `validation/score_own_labels.py --self`, the same counts and rates as section 6. This is reported as a **ceiling**: the system is not expected to agree with the author better than the author agrees with themself. Which 3 clips and the minimum gap in days are **NOT SET**.
- **The re-labelling is not fully blind:** if the system's guess was revealed after `L1`, `L2` is made having seen it (`prior_guess_seen`, D-095 item 4). This is stated with the ceiling.
- **One labeller:** the author. No second labeller.

---

## 5. Pass rules (hands only)

The check **passes** only if both hold on the 10 test clips, scored on first-pass labels with the frozen settings:

- **(a) Hand contacts:** precision **and** sensitivity both **at least 85%**, at time overlap above 0 (tIoU > 0, D-014). Matching as the scorer does it (D-095 item 8): a labelled and a detected contact match when limb and hold agree and they overlap in time; one-to-one. Sensitivity = labelled hand contacts matched / all labelled hand contacts. Precision = detected hand contacts matched / all detected hand contacts.
  - **Pooled or per clip: NOT SET.** **Proposal (for the author's decision):** pooled over the 10 test clips (all hand contacts together), with the per-clip precision and sensitivity also reported. Per-clip numbers are reported either way.
- **(b) Hand move count:** the number of hand moves `moves.py` numbers on the app's contacts is within 1 of the number it numbers on the author's labelled contacts (D-095 item 8) on **at least 7 of the 10** test clips.

Also reported, **not part of the pass rule:** precision and sensitivity at tIoU 0.5 or more.

**Neither pass level has a literature target.** 85% and "within 1 move on 7 of 10" are the author's levels.

Open points of counting (all **NOT SET**, section 10):
- how a labelled contact that the system marks unknown (tier 3 or unavailable, D-018) counts in (a);
- how a labelled contact whose hold cannot be placed on the app's layout (D-095 item 8, "unplaced") counts in (a);
- whether contacts on `volume` count in (a) alongside `hold` contacts.

---

## 6. What is reported

For every test clip and pooled over the 10, separately for the first pass and (if any) post hoc revisions:

- **Counts as well as rates:** labelled contacts, detected contacts, matched, **missed**, **extra**, **split** (one label, two or more detections), **merged** (one detection over two or more labels), for hands; the same for feet.
- Hand precision and sensitivity at tIoU > 0 and at tIoU >= 0.5.
- Hand move count, app and label, and the difference.
- **With no pass level:** foot contacts (counts and rates, tIoU > 0 and >= 0.5); climb start and end errors (app minus label, seconds, per source, D-095 item 8); pauses (labelled pauses against the hold-based pauses if wired, else the pose-only hips-still spans, named as such, D-095 items 7 and 8).
- Unknown and unplaced counts, per clip.
- The self-consistency ceiling (section 4), on the 3 re-labelled clips.
- The rule-setting clips' results are reported, labelled as rule-setting (not a test).

Missing output is "not_available" or "not_labelled", never 0 (D-095 item 8).

---

## 7. Freezing and amendments

- This file is committed. After that commit it is **not edited**, except by adding an entry to the amendment log below.
- **Every amendment is marked post hoc**, with the date, the reason, what changed, and whether any test clip had been scored at the time.
- Filling a NOT SET item is an amendment.
- **No test clip is scored before the freeze commit** (this file, all NOT SET items needed for scoring filled by amendment, and the settings file of section 3, committed). Its hash is recorded here before scoring starts.
- Nothing about the test clips (labels, system output, scores) is looked at to choose a setting, a counting rule or a pass level.

### Amendment log

| # | Date | Post hoc | Test clip scored at the time? | What changed | Reason |
|---|---|---|---|---|---|
| 1 | 2026-12-28 | yes | no test clip scored yet (no clip split, no labels for this check) | Settles section 10 items 9 to 12 (author's decisions). Item 9: rule (a) is judged **pooled over the 10 test clips**; per-clip precision and sensitivity are also reported. Item 10: a labelled hand contact that the system marks unknown (tier 3 or unavailable) counts as a **miss**. Item 11: a labelled contact on a hold the detector never found (unplaced, D-095 item 8) counts as a **miss**. Item 12: contacts on `volume` count **like contacts on `hold`** in (a). Items 1 and 2 (clip IDs, how the split is drawn) stay NOT SET; the author's stated plan, not yet set: drawn after filming by a fixed random seed (seed NOT SET), the four hard cases of section 2 put in the test set by rule, and the five existing clips (IMG_2412, IMG_2416, IMG_2417, IMG_2419, IMG_2420) allowed only as rule-setting clips. | Filling NOT SET items needed before scoring; the proposal in section 5 accepted. Treating unknown and unplaced labels as misses keeps (a) from rising when the system abstains or misses a hold. |

**Freeze commit (filled in by amendment):** NOT SET.

---

## 8. If it fails

- The numbers are reported, with what failed: (a) precision, (a) sensitivity, (b), or more than one, and the counts behind them (section 6).
- **Nothing is tuned on the test clips.** No setting, counting rule or pass level is changed in light of the test result.
- **Hold-based sentences stay hidden** (D-087).
- A later attempt needs new test clips, not the 10 used here, and a new or amended protocol written before they are scored. That attempt is reported with this one, not instead of it.

---

## 9. Limits (stated in the report)

- One to three climbers; the climber split is rough (section 2).
- One or two gyms.
- 10 test clips; 5 rule-setting clips for ten settings.
- The pass levels have no literature target.
- The hold layer (D-046, D-047) and the move builder (D-072, D-073) are unvalidated until this check; they have run on synthetic data only (D-095 evidence).
- One labeller; the self-consistency ceiling is on 3 clips and not fully blind.
- Wrist and ankle keypoints are coarse contact points (D-016, D-018); the hand label is a hand on a hold, the system's point is the wrist.
- The label move count is made by `moves.py` from the labelled contacts, so it depends on the frozen move-builder settings too (D-095 limits).
- A handheld test clip breaks D-008 by design.
- A pass shows agreement with one person's labels on these clips, not accuracy in general.

---

## 10. NOT SET

1. The clip IDs of the 5 rule-setting and 10 test clips (section 2).
2. How the split is drawn: by hand to meet the coverage list, or at random within it (section 2).
3. Path of the frozen settings file (section 3).
4. The selection criterion for each of the five hold-layer sweeps (section 3).
5. Whether the five hold-layer settings are swept one at a time or jointly (section 3).
6. Grid and rule for speed-peak smoothing and minimum peak height from the noise floor (section 3).
7. How the 0.5 s contact floor, the 0.5 s re-grip limit and the 2 s foot re-set may be overturned on the rule-setting clips (section 3).
8. Which 3 clips are re-labelled, and the minimum gap in days (section 4).
9. Pooled or per clip for pass rule (a); **proposed: pooled over the 10 test clips, per-clip numbers also reported** (section 5).
10. How a labelled hand contact the system marks unknown counts in (a) (section 5).
11. How an unplaced labelled hand contact counts in (a) (section 5).
12. Whether `volume` contacts count in (a) (section 5).
13. The freeze commit hash (section 7).
