# Overnight job 4: report (2026-12-26)

**Readings taken where the brief was unclear:**
- I read "Ego-Exo4D never appears in any output" as applying to run outputs. Part 1 (D-068) and this report have to
  name it, because recording that change is the task. No Ego-Exo4D data was opened.
- I added a sixth, unchanged re-encode copy as a control in part 3 (D-069).
- I took the rule_setting photos to be the `rule_setting` rows of `split.csv`, and excluded the volumes photos (D-039
  reserves them).
- The job 3 notes are on `log-decisions-1226`.

All results are exploratory and post hoc. No Status field was upgraded.

## Done
- **Part 1** (`log-decisions-1226`):
  - `0cc1f44`: D-066, D-067 and D-068, with matching `PROPOSAL.md` §3, §4 and §6 edits.
  - `063abd5`: notes, including the job 3 record.
  - `6a00f69`: D-071 and its addendum, plus a `PROPOSAL.md` §6 line.
  - `79e5939`: D-071 notes.
- **Part 2** (`body-measures-1226`, `7d82e88`, `7e8883c`): body measures on five clips, in `evaluation/body_measures_run/`
  (`TABLES.md`, `per_clip_summary.csv`, `chain_results.json`).
- **Part 3** (`robustness-6.3-1226`, `ca39eb6`): 24 of 24 runs. Results in `evaluation/6.3_robustness/`
  (`README.md`, `robustness_summary.csv`, `robustness_comparison.csv`). Copies deleted.
- **Part 4** (`alignment-7.1-1226`, `6fd5809`, plus this report): alignment prototype in `evaluation/7.1_alignment/`
  (`README.md`, `synthetic_summary.csv`, `real_pairs.csv`). Nothing is wired into the app.

## Decided and logged
- D-066, D-067, D-068 and D-071: the author's decisions, all proposed.
- D-069: robustness settings, the re-encode control, and observed joint share added post hoc because tracked share
  was always 1.0.
- D-070: alignment method and synthetic levels, with no pass level.
- The numbers D-069, D-070 and D-071 sit on three different branches. Each branch appends at the end of
  `DECISIONS.md` and edits the notes, so a merge will conflict there. Keep all three entries in number order.

## Needs me
1. Film the wall-view attempts listed below. This is the only way to test automatic alignment (D-071); there is no
   such footage now.
2. iCloud kept evicting repo files (videos, photos, `split.csv`, `.git` objects) mid-run. Consider "Keep Downloaded"
   for `Desktop/University`.
3. `CLAUDE.md` rule 7 and `ARCHITECTURE.md` §8.8 still forbid homography and name the four-corner fallback. Should they
   be edited to match D-067 and D-071?

---

## Part 1: decisions

Diff of `DECISIONS.md` and `PROPOSAL.md`, `git diff e919e78..79e5939` on `log-decisions-1226` (the notes diff is
not shown):

```diff
diff --git a/DECISIONS.md b/DECISIONS.md
index 1c0230e..52e79e8 100644
--- a/DECISIONS.md
+++ b/DECISIONS.md
@@ -1304,3 +1304,49 @@ Also: the sex table is assumed (male); the effect on x was not measured. The usa
 **Open item, flagged (`CLAUDE.md` rule 10):** the lock starts on the highest-confidence box of the first frame with a lock, which was the wrong person in about half of the Ego-Exo4D set-2 takes (D-061 item 15). Own and The Way Up footage may not show this, but a real gym with bystanders will; a start-selection rule is not designed here and would be a new decision.
 **Source(s):** no literature source — project sequencing.
 **Status:** proposed.
+
+## D-066: Suggestions ("try this") are allowed in principle, each behind its own written evidence rule and wording rule (proposed; post hoc, not pre-registered)
+**Date:** 2026-12-26
+**Decision (author's, 2026-12-26; proposed; post hoc: chosen after the written observations of the app's overnight job 3 were built):**
+1. **Suggestions are allowed in principle.** A suggestion is a sentence that proposes something to try on a next attempt.
+2. **Each suggestion needs, before it is built:** (a) its own written **evidence rule** (which measure, over which frames, at what cut-off, and how the cut-off was set; cut-offs come from data, `CLAUDE.md` rule 9) and (b) its own written **wording rule** (the exact sentence or template and what it may and may not claim). Both are written down and logged before any code for that suggestion exists. No suggestion is covered by this entry alone.
+3. **The first suggestions come from the climber's own attempts and from mechanical arguments only.** "Own attempts" means a comparison with the same climber's earlier attempts (D-020, D-067). "Mechanical arguments" means a reason that follows from the measured quantity itself, stated in the wording rule.
+4. **Coach tips are allowed only** (a) worded as "a common piece of advice people try", (b) tagged **unverified**, (c) only where the system can measure the thing the tip is about, and (d) **never about depth, wall distance, grip, force, toes or hip rotation** (none is measured: D-008, D-015, D-016; 2D pose gives no wall distance and no foot or toe keypoints).
+5. **Observations and comparisons come first.** No suggestion is built before the observations (what was measured, over which time) and the attempt comparison it rests on exist.
+**Relation to other entries:** feedback stays rule-based and metric-driven, not learned (`PROPOSAL.md` §3, §7). Wording stays comparative where it compares attempts (D-020, D-010, D-015). This entry adds a third kind of sentence after observations and comparisons; it does not replace either.
+**Rationale:** the author's choice: suggestions are what a climber would want from the system, and tying each one to its own evidence and wording rule keeps it as traceable as the measures it rests on.
+**Source(s):** no literature source — the author's design decision. No coach source is adopted by this entry; any tip used later is marked unverified as in item 4.
+**Status:** proposed (nothing built).
+
+## D-067: Cross-session alignment and homography are allowed (D-013, D-020); the within-clip fixed-camera assumption (D-008) is unchanged; DTW stays out (proposed; post hoc, not pre-registered)
+**Date:** 2026-12-26
+**Decision (author's, 2026-12-26; proposed):**
+1. **Cross-session alignment is allowed:** estimating a plane homography between two sessions' views of the same wall (from matched hold layouts, colour as a constraint and a robust fit such as RANSAC, with four manual corner points as the fallback), as proposed in D-013 and D-020. This is the alignment step of the per-move attempt comparison (stretch, `PROPOSAL.md` §6).
+2. **Within a clip, D-008 is unchanged:** every displacement and velocity measure inside one clip still assumes a fixed, perpendicular camera. No homography correction is applied within a clip, and off-axis or multi-camera footage stays out of scope. (Correcting a moving camera inside a clip is the separate, optional stabiliser of D-054, unchanged.)
+3. **DTW stays out of scope** (`PROPOSAL.md` §7) unless it is separately decided.
+**Limit to state with any result:** a homography is exact only for points on the wall plane. Climber keypoints are in front of the wall, so warping them is approximate and untested (D-020).
+**Rationale:** the author's choice; it settles D-013's open question in the direction D-020 proposed, without widening the camera assumption for single clips.
+**Source(s):** Maschek & Schedl (2025), arXiv:2505.12854, as cited in D-013 (homography, four-corner calibration). Layout matching itself: no literature source — engineering proposal, validate empirically.
+**Status:** proposed (nothing built into the pipeline or the app). D-013 and D-020 stay proposed; neither is upgraded.
+
+## D-068: Ego-Exo4D change recorded: Uniandes takes not usable for known groups, the full 721-take run stopped, known groups move to The Way Up plus own footage (proposed; post hoc, not pre-registered)
+**Date:** 2026-12-24 (judgement and new sets); 2026-12-26 (run recorded as stopped)
+**Decision (author's; proposed; post hoc: chosen after Ego-Exo4D failed):**
+1. **2026-12-24:** the Ego-Exo4D Uniandes takes were judged **not usable for the known-groups test**. Basis: the 33-take trial gave an untracked share of 0.1756 against a limit of 0.020; in a 10-take viewing set only 2 had a complete climb in view (details and limits in D-063).
+2. **2026-12-26:** the full 721-take run was never submitted and **is stopped**: it will not be submitted under the current plan.
+3. **Known groups will use The Way Up** (Maschek & Schedl 2025, Zenodo record 15196867, licence CC BY 4.0 as stated by the author; not checked in this repo) **plus the author's own footage**, and **AscendMotion only if access comes** (D-064). Validation stays paused until those arrive (D-065).
+**Relation to other entries:** this entry records the author's decision in one place; the evidence, limits and the paused config are in D-063, D-064 and D-065, which stay proposed and are not superseded. D-037 is not upgraded.
+**Source(s):** no literature source — QC and project decision. The Way Up: Maschek & Schedl (2025), arXiv:2505.12854 (already cited in D-002); the Zenodo record number and the licence are the author's statements, not verified here.
+**Status:** proposed.
+
+## D-071: Cross-attempt hold identity is fully automatic; no manual input; the four-corner fallback is dropped (proposed; author's decision in chat, 2026-12-26)
+**Date:** 2026-12-26
+**Decision (author's, stated in chat 2026-12-26; proposed):**
+1. The user films several attempts; the system recognises **automatically** which hold is which across attempts, so attempts can be compared move by move and tailored feedback, including suggestions under D-066, can be built from those comparisons.
+2. **No manual input** for alignment: the manual four-corner fallback of D-013 and D-020 (and of D-067 item 1 and D-070) is **dropped** for the product. This supersedes that fallback only; the rest of D-013, D-020 and D-067 stands.
+3. **Consequence, proposed by the assistant:** when automatic matching fails or is not trusted for a pair of attempts, the system says so and compares only the measures that need no alignment (time-based measures, four-state shares, dimensionless measures: D-020 "What needs alignment"); it does not guess hold identity. A per-move comparison is shown only for a pair whose matching passed a check whose rule is written before it is built (D-066 item 2 style).
+**Evidence so far (exploratory, overnight job 4, `evaluation/7.1_alignment/` on branch `alignment-7.1-1226`):** hold-centre matching failed on all 32 real candidate pairs, which are colour-calibration close-ups with 1 to 44 holds each, not wall views from a fixed camera; no real pair of wall views from two camera positions exists in the repo. Whether automatic matching works on real attempt footage is **untested**.
+**Rationale:** the author's product decision: comparison must work without the user doing anything beyond filming.
+**Source(s):** no literature source — product decision.
+**Status:** proposed. `ARCHITECTURE.md` §8.8 still names the four-corner fallback; not edited here (outside this job's files).
+**Addendum (2026-12-26, author's, in chat; proposed):** (a) **Alignment-based comparison is the goal.** Comparing whole attempts only is not enough for the product; item 3's whole-attempt comparison is the behaviour when a pair cannot be matched, not the target. (b) **Primary method: match whole wall pictures** (image features on the wall with the climber masked out), and line up holds and routes from that match; the hold layout is then a check on the match, not the only input. Hold-centre-only matching (D-070) is kept as a secondary check. (c) **Footage to test it** is the author's own filming of several attempts on the same walls from slightly different positions (no labelling, no clicks); what to film is in `evaluation/jobs/OVERNIGHT_REPORT_4.md` (branch `alignment-7.1-1226`). **Known risks, stated:** a bouldering wall is often several planes (slab, vertical, overhang, volumes), and one homography maps one plane only, so a per-panel or local fit may be needed; repeated wall texture; lighting changes between days; lens distortion of wide lenses. None is tested.
diff --git a/PROPOSAL.md b/PROPOSAL.md
index 85dbeab..12d0a00 100644
--- a/PROPOSAL.md
+++ b/PROPOSAL.md
@@ -30,7 +30,7 @@ Original proposal goals, plus amendments made during pre-term planning (each ame
 - Quantitative movement metrics from keypoint time-series: velocity, cumulative displacement, movement smoothness. *(original — smoothness now formally specified, see §5 and `ARCHITECTURE.md`)*
 - **Four-state motion classification** (immobility / postural regulation / hold interaction / traction), adapting Boulanger et al.'s (2015) IMU-based climbing activity framework to 2D pose-derived velocity. *(amendment — this fully replaces the originally-proposed standalone static-to-dynamic ratio, not just refines it. Resolution: the ratio is not a separate deliverable. It is trivially derivable from the four-state timeline as a summary statistic if needed later — e.g. `% time in Immobility` vs. `% time in Traction` — but is not implemented as an independent metric. See `DECISIONS.md` D-003.)*
 - Behaviour interpretation layer mapping computed metrics to performance descriptors (e.g. controlled vs. dynamic style). *(original)*
-- Rule-based, metric-driven natural language feedback. *(original — explicitly NOT a learned/LLM-based generator)*
+- Rule-based, metric-driven natural language feedback. *(original — explicitly NOT a learned/LLM-based generator)* Observations and attempt comparisons come first. Suggestions ("try this") are allowed in principle, each only behind its own written evidence rule and wording rule; the first come from the climber's own attempts and mechanical arguments; coach tips only as "a common piece of advice people try", tagged unverified, on things the system measures, never about depth, wall distance, grip, force, toes or hip rotation. *(amendment, 2026-12-26 — `DECISIONS.md` D-066, proposed; nothing built)*
 - Qualitative evaluation on real bouldering footage. *(original, see §7 for evaluation status)*
 - Generalisable architecture, in principle transferable to other dynamic sports. *(original)*
 - **Hold detection and route/grade assignment** via a hybrid approach: one YOLOv8n-seg hold detector with three classes (`hold` / `descent_hold` / `volume`, instance segmentation with polygon labels — D-022, superseding D-017's earlier box/single-class wording), combined with classical HSV colour-matching within each detected hold's mask to assign route/grade membership (this gym grades by hold colour). *(amendment, reverses D-009 — see `DECISIONS.md` D-017, D-022. Build has started; supervisor sign-off waived by the author's executive decision, see §9. Gym-specific, does not generalise without retraining — tension with this section's own generalisability goal, see D-017 Limitation 1. Reintroduces model fine-tuning, see `CLAUDE.md` rule 4, updated accordingly.)*
@@ -38,10 +38,10 @@ Original proposal goals, plus amendments made during pre-term planning (each ame
 
 ## 4. Assumptions (load-bearing — do not violate without a logged decision)
 
-- **Camera is fixed and mounted exactly perpendicular (90°) to the climbing wall plane**, as this project's own assumption (`DECISIONS.md` D-008). Related setups: Maschek & Schedl (2025) filmed at 90° to the wall with a handheld camera, after preliminary tests (shown in their Figure 2); the Roboflow blog case study cited here as "BoulderVision" (Reiff, 2024) used a single ground-level, front-facing camera and does not say whether it was fixed or perpendicular. Neither source states a fixed camera. This assumption underlies every 2D displacement/velocity metric, the heatmap (future work, §6), and the planned occlusion-handling framework. If footage is ever off-axis, metrics derived from pixel displacement are not valid without a homography correction — this is out of scope unless separately decided.
+- **Camera is fixed and mounted exactly perpendicular (90°) to the climbing wall plane**, as this project's own assumption (`DECISIONS.md` D-008). Related setups: Maschek & Schedl (2025) filmed at 90° to the wall with a handheld camera, after preliminary tests (shown in their Figure 2); the Roboflow blog case study cited here as "BoulderVision" (Reiff, 2024) used a single ground-level, front-facing camera and does not say whether it was fixed or perpendicular. Neither source states a fixed camera. This assumption underlies every 2D displacement/velocity metric, the heatmap (future work, §6), and the planned occlusion-handling framework. If footage is ever off-axis, metrics derived from pixel displacement are not valid without a homography correction — this is out of scope unless separately decided. Within a clip this is unchanged. Cross-session alignment by a wall-plane homography between two sessions (for the per-move comparison, §6) is allowed (D-067, proposed, 2026-12-26); it is exact only for points on the wall plane, so climber keypoints are warped approximately.
 - Camera does not pan, tilt, or zoom during a clip.
 - Single climber per clip (no multi-person disambiguation required as a core feature — see `ARCHITECTURE.md` §2 for how this constrains pose model choice).
-- Test footage source: own footage, bouldering only (own gym footage, footage of friends climbing, other self-shot video filmed for this project), including the author's own beginner and intermediate sets, reported as separate sets. Exception (D-064, proposed, 2026-12-24): the public dataset **The Way Up** (Maschek & Schedl 2025, arXiv:2505.12854; licence CC BY 4.0 as stated by the author; 10 climbers, 22 videos of **route climbing, not bouldering**) is used as an external known-groups source, reported separately from the own footage and with its limits stated (n = 10, years climbing is not skill, easy routes, route knowledge differs, camera handling unchecked); **AscendMotion** is an optional expert group if access is granted and RGB video is included (unverified). Ego-Exo4D (D-037) is **not used for the known-groups test** (D-063); unlabelled Ego-Exo4D takes already on the CSF may only serve as a development set under D-053 and are used under its licence (no third-party access; no footage or frames in any repo; cited as "Ego-Exo4D: Understanding Skilled Human Activity from First- and Third-Person Perspectives. https://arxiv.org/abs/2311.18259"). Known-groups validation is paused until the own footage and the AscendMotion reply arrive (D-065). No other internet or third-party footage is used for testing. Informal consent is still needed from anyone I film who is not me.
+- Test footage source: own footage, bouldering only (own gym footage, footage of friends climbing, other self-shot video filmed for this project), including the author's own beginner and intermediate sets, reported as separate sets. Exception (D-064, proposed, 2026-12-24): the public dataset **The Way Up** (Maschek & Schedl 2025, arXiv:2505.12854; Zenodo 15196867; licence CC BY 4.0 as stated by the author; 10 climbers, 22 videos of **route climbing, not bouldering**) is used as an external known-groups source, reported separately from the own footage and with its limits stated (n = 10, years climbing is not skill, easy routes, route knowledge differs, camera handling unchecked); **AscendMotion** is an optional expert group if access is granted and RGB video is included (unverified). Ego-Exo4D (D-037) is **not used for the known-groups test** (D-063); the full 721-take run was not submitted and is stopped (D-068, 2026-12-26); unlabelled Ego-Exo4D takes already on the CSF may only serve as a development set under D-053 and are used under its licence (no third-party access; no footage or frames in any repo; cited as "Ego-Exo4D: Understanding Skilled Human Activity from First- and Third-Person Perspectives. https://arxiv.org/abs/2311.18259"). Known-groups validation is paused until the own footage and the AscendMotion reply arrive (D-065). No other internet or third-party footage is used for testing. Informal consent is still needed from anyone I film who is not me.
 
 ## 5. Core metrics (see `ARCHITECTURE.md` §4 for full mathematical definitions)
 
@@ -57,7 +57,7 @@ Original proposal goals, plus amendments made during pre-term planning (each ame
 ## 6. Scope: nice-to-have / deferred (do NOT build unless explicitly promoted to core scope in this file)
 
 - **Time-spent heatmap** derived from keypoint dwell time (reuses existing keypoint data, no new model needed — genuinely low-cost, but not core deliverable until this section says so).
-- **Attempt-to-attempt comparison, per move by hold sequence — stretch goal** (D-020; replaces the earlier whole-climb-only version). Two attempts are aligned by hold identity (no DTW needed), compared move by move, with whole-climb aggregate deltas as the summary line, and fed into the feedback generator. Needs cross-session hold alignment (layout matching / homography, D-013, D-020). Nothing in the core pipeline depends on it.
+- **Attempt-to-attempt comparison, per move by hold sequence — stretch goal** (D-020; replaces the earlier whole-climb-only version). Two attempts are aligned by hold identity (no DTW needed), compared move by move, with whole-climb aggregate deltas as the summary line, and fed into the feedback generator. Needs cross-session hold alignment (layout matching / homography, D-013, D-020; allowed by D-067, proposed, 2026-12-26; DTW stays out). Hold identity across attempts is fully automatic, with no manual input; where matching fails, only measures that need no alignment are compared (D-071, proposed). Nothing in the core pipeline depends on it.
 - **Spoken/verbal feedback output**: piping the generated text report through an off-the-shelf text-to-speech API. Trivial to add once the text report exists (no new model or metric needed) — a presentation-layer addition, not a research contribution. Not core scope until promoted here.
 - Quantitative pose-accuracy evaluation (see §7).
 
```

Notes: topics A (D-066 and job 3), D (D-067), H (D-068) and J (D-071). Gaps rows 106 to 108.

**Job 3 record** (from `app/OVERNIGHT_REPORT_3.md` on `app-overnight`, read only): the notes record what was built,
the OD-24 to OD-29 numbers as that report gives them, and the limits it states. It is marked exploratory and post hoc.
That report names `claude/PROJECT_PLAN.md` and `FEEDBACK_RESEARCH.md`, which do not exist, and its OD drafts are not
in `DECISIONS.md` (gaps row 108).

## Part 2: body measures (exploratory)

**Inputs and chain:** IMG_2412, 2416, 2417, 2419 and 2420, run through the chain the brief specifies. The pose output
is byte-identical to `validation/output_full_frozen_d050/`. IMG_2420 is reported separately (D-052). Lateral sway was
not computed.

**Results:** all in `evaluation/body_measures_run/TABLES.md`.
- **Torso length,** frames more than 20% from the median (reported, not used as a threshold): 1 of 718 frames
  (IMG_2412) and 0 in IMG_2416, 2417 and 2419. IQR over median is 0.060 to 0.148. IMG_2420 has 106 of 2,421.
- **Unknown frames:**
  - Each clip has 1 for "first_frame".
  - "limbs_undetermined": 4 in IMG_2412 and 62 in IMG_2417.
- **Postural regulation** is 0 frames in all five clips (gaps row 109).

## Part 3: robustness (exploratory)

- **Pose runs:** all 24 ran, from 20:34 to 23:52.
  - The 3-hour cap fell during the last clip (IMG_2419), which was finished as the brief allows.
  - One run (IMG_2419, 85% crop) failed on a network lookup while loading the model. It was repeated once with
    Hugging Face set to offline and the same cached model; the log of the failed attempt is kept.
- **Re-encode control:** every banded measure stayed inside its band on all 4 clips.
- **Half frame rate:** median and p90 hip speed outside the band on 4 of 4 clips (always lower); calmer-moments share
  outside on 3 of 4.
- **Blur:** median hip speed outside on 4 of 4 (lower).
- **Half resolution:** median hip speed outside on 3 of 4.
- **85% crop:** calmer-moments share outside on 2 of 4.
- **One stop darker:** median hip speed outside on 1 of 4.
- **Pause count:** the band is 0, which is not a usable threshold, so only raw differences are reported: -1 to 0.
- **Tracked share** was 1.0 everywhere, baselines included, so it cannot show a change. Observed joint share was
  added instead: copies differ from baseline by -0.0043 to +0.0016.
- **IMG_2417 unknown frames:** the count changes with the re-encode itself, from 63 in the baseline to 32 in the
  control.
- **Not tested:** real low light, motion blur, camera shake, low bitrate, colour casts, other frame rates and levels,
  bystanders, and IMG_2420. Full list in the README.
- **Sample:** four clips of one climber, so these are single runs, not rates.

## Part 4: alignment (exploratory)

Method and all numbers: `evaluation/7.1_alignment/README.md`.

- **(i) Synthetic warps, clean, colour gate on, photos with 15 or more holds (n = 23):**
  - Hold-centre error, median / p90: L1 2.8 / 22.8 px; L2 7.9 / 89.6 px.
  - From L3 on, most fits miss by more than 1% of the diagonal.
  - Removing 30% of holds breaks even L1: p90 902 px.
  - Results are in `synthetic_summary.csv`.
- **(ii) Real pairs:** 32 candidate pairs, all close-ups for colour calibration. There are no wall views from two
  camera positions, and no saved reference frames exist in the repo.
  - With the colour gate: 0 of 32 homographies.
  - Without it: 11, each fitted on exactly 4 points, and all wrong (corner error 0.16 to 2.3 diagonals).
  - The colour gate was set from only 4 SIFT-paired holds.
- **(iii) Limit:** a homography is exact only on the wall plane. Warping climber keypoints is approximate and
  untested.
- **What this means:** hold centres alone are too sparse and too self-similar to align views. This supports the
  D-071 addendum: match whole-wall image features, with the climber masked out, and use the holds as a check.
  Untested on real attempts.

## Footage to film for alignment (all video)

- Tripod, 1× lens, portrait, no zoom; lock exposure and focus; do not touch the camera during a clip.
- Start every clip with 3 to 5 s of empty wall.
- One problem, 3 to 4 attempts, tripod not moved.
- The same problem, 3 to 4 attempts, tripod moved a little between attempts.
- Repeat on at least two walls: one flat, and one overhang or with big volumes.
- If possible, 2 attempts on another day.
- A quick OK from anyone else in shot.

## Not done, and why

- Nothing was merged or pushed: the brief says do not merge.
- Lateral sway was not computed, and IMG_2420 was left out of part 3, both as the brief says.
- Nothing was wired into the app; no server was started; port 8765 was not touched.
- The `CLAUDE.md` and `ARCHITECTURE.md` edits for D-067 and D-071 were not made: those files were outside the job.
- Keypoint CSVs were not committed. They are untracked in the part 2 and part 3 worktrees.
- The four worktrees (`CA-wt-*-1226`) are left in place for review.

## Follow-up (2026-12-27)

- Untracked outputs from the part 2 and part 3 worktrees (keypoint, flag and lock CSVs and pose logs; 20 + 121
  files) were copied to `~/climb-job4-outputs/<worktree name>/`, with file lists and SHA-256 sums there. Counts,
  byte totals and checksums match; the originals and the worktrees are untouched.
- `CLAUDE.md` rule 7 and `ARCHITECTURE.md` §8.8 were updated to match D-067 and D-071 (`3a4d43f`, branch
  `log-decisions-1226`); this answers "Needs me" item 3.
