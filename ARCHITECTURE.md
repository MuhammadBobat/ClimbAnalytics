# ARCHITECTURE.md — High-Level Design Document (HLDD)

Describes *what the system is*: pipeline stages, data contracts, the pose model decision, occlusion handling, and the mathematical definitions of every metric. Read alongside `PROPOSAL.md` (scope) and `DECISIONS.md` (why, with sources).

---

## 1. Pipeline stages and data contracts

```
Video Input → Pose Estimation → Temporal Tracking → Feature Extraction
→ Behaviour Interpretation → Feedback Generation → Output
```

| Stage | Input | Output |
|---|---|---|
| Video Input | Video file path (fixed camera, perpendicular to wall — see `PROPOSAL.md` §4) | Decoded frame sequence |
| Pose Estimation | Frame sequence | Per-frame array of keypoint `(x, y, confidence)` tuples for the tracked climber only (single-person, see §2) |
| Temporal Tracking | Per-frame keypoints | Per-joint time-series, gap-filled per the occlusion framework (§3) |
| Feature Extraction | Gap-filled time-series | Velocity, cumulative displacement, CoM trajectory, four-state classification, LDLJ smoothness (§4) |
| Behaviour Interpretation | Computed metrics | Rule-based performance descriptors (thresholds sourced from `DECISIONS.md`) |
| Feedback Generation | Descriptors | Natural language report (template-based, not learned) |
| Output | Report + metrics | Annotated video w/ skeleton overlay, time-series graphs, text report |

Keypoint format: standard 17-keypoint COCO convention (confirmed as the actual output of the chosen ViTPose-L checkpoint, and the only format it can produce — see D-012; do not remap unnecessarily). Joint names referenced throughout this document assume standard COCO naming (`left_hip`, `right_hip`, `left_wrist`, etc.). No foot/toe keypoints are available — see D-016.

This table covers the per-frame body-tracking chain only. Hold detection (D-017) is a separate auxiliary branch off Video Input, run at a different cadence — see §8. The contact timeline and hold-to-hold segmentation (D-018) join the body-tracking chain to the hold layout between Feature Extraction and Behaviour Interpretation — see §8.6.

---

## 2. Pose estimation model — validated (qualitative) on own footage

**Status: validated (qualitative) on own gym footage — see `DECISIONS.md` D-002 and D-002a.** Not yet a quantitative accuracy comparison against MediaPipe/YOLOv8-pose on *this project's* footage specifically (that would need ground-truth annotation, deferred under D-010); what's confirmed is that ViTPose-L tracks real climbers on real gym footage well enough to build the rest of the pipeline on top of, including graceful degradation under occlusion.

**Currently chosen: ViTPose-L, standard 17-keypoint COCO format** (no "COCO-25" variant exists in the `usyd-community` HuggingFace releases — an earlier version of this document incorrectly stated that; see D-012. This is not a claim about ViTPose in general: easy_ViTPose has a COCO+feet "coco_25" model, not used here — see D-012's 2026-10-28 addendum and D-023), paired with a simple single-target bounding-box selector (nearest-to-previous-frame / largest-confidence-box heuristic) to lock onto one climber and reject bystanders walking through frame. Implementation route: HuggingFace `transformers` (`VitPoseForPoseEstimation`, checkpoint `usyd-community/vitpose-plus-large`), with YOLOv8n (`ultralytics`) as the upstream person-bounding-box source — see D-011. No foot/toe keypoints are available from this checkpoint under any configuration; ViTPose-WholeBody and MediaPipe were both evaluated as ways to get them and neither was adopted — see D-016.

Reasoning (full citations in `DECISIONS.md` D-002):
- No real-time requirement exists in this project (`PROPOSAL.md` §7), so ViTPose's slower inference (~0.25s/frame vs. MediaPipe's ~0.12s/frame) is not a real cost.
- On climbing-specific footage, ViTPose achieved the highest accuracy of the three benchmarked models (86.6% overall, vs. MediaPipe 83.5% and YOLOv8-pose 75.3%) and had the fewest missing-detection frames (2–10 missed frames across seven videos, vs. MediaPipe's 150+ consecutive missed frames in three videos).
- YOLOv8-pose was specifically worse on feet because it relies on ankle keypoints rather than toe position, requiring larger, less precise overlap margins — a real weakness for "good limb position" accuracy.
- ViTPose is a top-down method requiring an external person detector/bounding box, which is actually convenient here: it gives an explicit point to enforce single-climber tracking (reject/ignore secondary detections), rather than relying on a model's built-in (and less controllable) multi-person handling.

**Documented fallback:** if ViTPose proves too slow or complex to integrate in the available time, YOLOv8-pose has native multi-person tracking (ID persistence via ByteTrack in Ultralytics) which simplifies single-climber locking at an accuracy cost, particularly for feet. If this fallback is used, log it as a new `DECISIONS.md` entry with the reasoning at the time.

**Done, as a qualitative check rather than a literal numeric replication** (see D-002a): a full quantitative re-run of Maschek & Schedl's accuracy comparison would need ground-truth joint annotation on this project's own footage, which stays deferred under D-010. What's confirmed instead is per-keypoint confidence and missing-detection rates across 5 own-gym clips, plus direct visual inspection — logged in D-002a regardless of outcome, per the original intent of this line.

---

## 3. Occlusion handling framework

Single fixed RGB camera means occlusion (hands behind torso, limbs crossing, climber facing away) is a certainty, not an edge case — Maschek & Schedl specifically found longer hand occlusions behind the upper body degraded detection accuracy. This project uses a three-tier policy based on confidence drop duration, keyed to a per-joint confidence threshold `C < 0.5`.

> **Note on provenance:** this specific three-tier framework (tier boundaries, mirroring, root-locking) is an original design for this project, not lifted directly from the surveyed literature. The individual techniques it composes are standard in tracking/kinematics (cubic spline interpolation, Kalman filtering, joint-limit clamping), but the tier thresholds (5 frames, 20 frames) are engineering heuristics to be validated empirically on real footage, not values with a literature citation behind them. State this honestly in the dissertation methodology chapter — do not retroactively imply these numbers come from a paper.

### Tier 1 — Short occlusion (< 5 frames, ≈ 0.15s)
**Method:** bi-directional cubic spline interpolation over the joint's pixel-position time series, using the trajectory before and after the gap (not linear interpolation — limbs move along arcs).
**Implementation note:** buffer 5–10 frames so the interpolator can see the "landing" trajectory, not just the approach.

### Tier 2 — Mid occlusion (5–20 frames, ≈ 0.15–0.6s)
**Method:** physics-constrained Kalman filter (constant velocity/acceleration model), clamped to human joint-limit constraints (max angular range per joint — do not let a knee "unbend" past shin length, etc.).
**Alternative for symmetric joints:** if a paired joint (e.g. right hip) is fully visible while its mirror (left hip) is occluded, estimate the occluded joint via rigid transformation from the visible one plus torso/shoulder orientation, rather than running the Kalman filter.

### Tier 3 — Long occlusion (> 20 frames, > 0.6s)
**Method:** flag joint "stale" — freeze its position rigidly relative to the hip/shoulder root rather than letting it drift. Exclude the joint from any per-limb metric (e.g. elbow angle) while stale. For CoM computation specifically, **do not drop the frame** — substitute a statistical default limb position (e.g. resting ~40° from torso) so the whole-body mass formula does not break. Document the exact default values chosen as a `DECISIONS.md` entry once implemented, since they are a modelling assumption that affects CoM accuracy during long occlusions.

**Required before implementation:** validate all three tiers against real occlusion events in your own test footage (e.g. a climber turning fully sideways, or a hand disappearing behind the head during a dynamic move) — do not assume the tier boundaries transfer without checking.

---

## 4. Metric definitions (mathematical)

### 4.1 Per-joint velocity
For joint `j`, frame `t`, sampling interval `Δt`:
```
v_j(t) = || p_j(t) − p_j(t−1) || / Δt
```
where `p_j(t)` is the (smoothed, gap-filled) 2D pixel position.

### 4.2 Cumulative displacement
```
D_j = Σ_t || p_j(t) − p_j(t−1) ||   over the full clip or a chosen window
```

### 4.3 Whole-body centre of mass (CoM)
```
CoM(t) = Σ_i w_i · p_i(t)  /  Σ_i w_i
```
using anthropometric segment mass-weighting applied to the tracked joint set. The table chosen is de Leva (1996), Table 4 (adjusted Zatsiorsky–Seluyanov parameters), logged in the D-005 follow-up of 2026-10-28 together with the trunk-centroid proxy; the earlier mention of Dempster/Winter tables as the conventional default is superseded. **If full segment-mass weighting is too heavy an implementation lift, a simplified proxy (logged as the equal-weight mean of the hip midpoint and the shoulder midpoint, with no head; D-005 follow-up, 2026-10-28) is an acceptable fallback — but this simplification must be logged as a `DECISIONS.md` entry with the exact weights used**, since it is a genuine modelling choice that affects every downstream CoM-based metric.

**Working CoM (D-026 addenda, 2026-11-01 and 2026-11-26; status proposed): candidate "EdLfill_c0.5"** (author's decision of 2026-11-26, superseding the 2026-11-01 choice of E-dL at 0.5 with a raw-confidence gate), `metrics.compute_com_working(joints, sex)` = `compute_com_blended(position_gated(joints), sex, w_hip=trunk_cm_fraction(sex), confidence_cutoff=0.5)`, fed the gap-filled joints (`occlusion_handling.as_joint_series`). A trunk point `B = (1 − w)·shoulder midpoint + w·hip midpoint` with w = de Leva's trunk CM fraction (0.4310, male table, the current footage per the author) plus limb terms gated on position:
```
CoM(t) = B(t) + Σ_s m'_s · ( CM_s(t) − B(t) )      over upper arms, forearms, thighs, shanks, hands (at wrists), feet (at ankles)
```
with `m'_s` the de Leva (1996) Table 4 mass fractions renormalised to sum to 1 after removing the head, and `CM_s` the segment centre as in D-005. **The gate:** a limb segment is used only when every one of its joints has a position, observed or filled by the Kalman (D-030, Tier 2), and never on a Tier 3 frame (D-030 gives those no position); otherwise its term is zero and the estimate falls back toward the trunk point. It is undefined only where a trunk joint is a gap. It needs `JointSeries.confidences`. The head is not represented. **The trunk-centroid proxy above (`compute_com`) is kept as the baseline.** The choice is the author's: the D-030 gap filling is in the pipeline anyway and this version performed slightly better (their reason, not a result); the evidence is the 2.2c repeat on gap-filled data and a blind review (one judge, five clips, a rule fixed after judging; `EdLfill_c0.5` and `EdL_c0.5` were not separated by the judgements, one window apart), not accuracy, and no ground-truth CoM exists. **It depends on D-030, which is adopted but not validated; if D-030 is revised or overturned (the 20-frame boundary, the Kalman fill, the Tier 3 rule), re-check this choice.** **Fallback, documented:** `metrics.compute_com_working_edl_raw_gate` = E-dL at 0.5 with the raw-confidence gate (a limb segment used only when all its joints have a position at confidence ≥ 0.5, the D-007 gap threshold); on input with no gap filling the two are identical. 5.1a and the earlier runs used the fallback and keep that label. `metrics.py` functions still take the CoM series explicitly; nothing defaults to the working CoM.

**Justification for using whole-body CoM as the primary tracked quantity** (not just one metric among many): both Boulanger et al. and the JFMK biomechanics review treat pelvis/CoM motion as the central variable distinguishing climbing activity states — Boulanger's entire four-state model is built on pelvis motion vs. limb motion as the two defining axes, and the JFMK paper identifies "Center of Mass Shift" as one of five fundamental climbing principles, further noting that a low CoM-distance to the wall has been empirically associated with competition ranking (citing Werner et al.'s 3D climbing technique analysis). Sibella et al.'s dedicated 3D body-CoM-in-climbing study (cited by both Boulanger and the JFMK paper) is the direct precedent for treating CoM as a first-class climbing-specific measurement, not just a convenience metric.

### 4.4 Four-state motion classification (Boulanger-derived)

Source: Boulanger, Seifert, Hérault & Coeurjolly (2015), Section IV-A — exact original terminology, adapted from IMU sensors to 2D pose-derived velocity (method: Beltrán et al.'s RGB video z-score approach, not Boulanger's cusum method — see `DECISIONS.md` D-003 for why).

**Per-joint moving/static classification** (pelvis proxy = hip midpoint; limbs = both wrists, both ankles):
```
z_j(t) = ( v_j(t) − mean(v_j) ) / std(v_j)     [computed within-clip, per joint]
moving_j(t) = 1  if z_j(t) > threshold_z   else 0
```
`threshold_z` is an empirical value — do not hardcode a guess; sweep candidate values on test footage per the methodology in `DECISIONS.md` D-004.

**Combine into the four exclusive states** (exact Boulanger definitions, Section IV-A):
| State | Pelvis | ≥1 limb moving |
|---|---|---|
| Immobility | immobile | no |
| Postural Regulation | moving | no |
| Hold Interaction | immobile | yes |
| Traction | moving | yes |

Apply minimum-duration/hysteresis smoothing to prevent frame-to-frame flicker (methodology precedent: Maschek & Schedl's empirical 0.5s duration sweep for their hold-usage confirmation task — same *type* of methodology, not the same threshold value, since that 0.5s was tuned for a different problem; this project's duration threshold must be swept independently).

### 4.5 Smoothness — Log Dimensionless Jerk (LDLJ)

Standard form (Balasubramanian et al.'s widely used velocity/jerk-based smoothness metric — **verify exact constants against the primary source before implementing**, the form below is the general shape, not guaranteed letter-perfect):
```
DJ = − (t_f − t_0)^3 / v_peak^2  ·  ∫_{t0}^{tf} | d²v(t)/dt² |² dt
LDLJ = − ln( −DJ )
```
**Implementation note (D-006 addendum, 2026-11-01):** the exponent of the duration term is 3 (the paper prints 5; only 3 is dimensionless, checked in `tests/test_smoothness.py`). `metrics.compute_ldlj` and `metrics.compute_sparc` (spectral arc length, same paper) are implemented; SPARC's first-run parameters are the authors' reference-code defaults (`metrics.SPARC_REFERENCE_DEFAULTS`: amp_th 0.05, 10 Hz, padlevel 4; not project-tuned, to be swept in 5.1a; D-006 addendum).

Applied per movement segment to the velocity profile of a chosen signal — recommend starting with CoM velocity (whole-body smoothness) as the primary signal, with per-limb LDLJ as a secondary/optional metric.

---

## 5. Suggested module boundaries

```
pose_extraction.py       — wraps ViTPose inference + single-person tracking
occlusion_handling.py    — three-tier gap-filling (§3)
metrics.py                — velocity, displacement, CoM, LDLJ (§4)
state_classifier.py       — four-state z-score classifier (§4.4)
behaviour_interpretation.py — thresholds → descriptors
feedback_generator.py     — descriptors → text report
output.py                 — video overlay, graphs, report assembly
hold_detection.py          — fine-tuned YOLOv8n-seg hold localiser (segmentation, three classes, D-022) + mask-based HSV colour-matching (§8)
hold_contact.py            — keypoint-to-hold contact timeline, hold-to-hold segmentation, route definition/progress (§8.6–8.7, D-018, D-019); blocked until Phase 4 and the hold detector are done
```

Training/data-prep for the hold detector is **not** a runtime pipeline module — see §8's own suggested location, kept separate from this list the same way `validation/`'s scripts are.

## 6. Explicitly out of scope for this file
See `PROPOSAL.md` §7 — do not add model fine-tuning/training (except the single hold-detector exception in §8, D-017), real-time processing, a learned feedback generator, or 3D lifting to this architecture without a corresponding scope change logged there first. Hold detection, and the hold-relative layer built on it (§8.6–8.7), are no longer out of scope — see §8. Distance-to-wall (any depth quantity) remains out of scope; per-move comparison (§8.8) is a stretch feature.

---

## 7. Known-groups validation (D-015)

Not part of the core pipeline (stages 1–7 in §1) — this is a separate validation workflow, run alongside pipeline development, that checks calibrated thresholds against literature-predicted patterns rather than personal judgment. See `DECISIONS.md` D-015 for full rationale, sources, and the explicit limitation statement.

**Prerequisite:** requires CoM (§4.3), velocity (§4.1), and four-state classification (§4.4) to be implemented — not just pose extraction. Do not attempt this before those stages exist.

**Inputs required per clip:** climber ID, self-reported experience level, route grade (if known), date/gym.

**Per-clip outputs required:**
1. `% time pelvis-immobile` (Immobility + Hold Interaction) vs. `% time pelvis-moving` (Postural Regulation + Traction)
2. `% time in Hold Interaction` (approximation of exploratory/performatory ratio — see D-015 for the stated limitation on this being an approximation, not Boulanger's exact metric)

**Process:** sweep candidate `threshold_z` values (§4.4) across all clips; for each candidate, compute the two stats above per clip and compare across experience groups. Select the threshold that produces the cleanest separation in the literature-predicted direction — this doubles as the D-004 threshold selection step, not a separate pass.

**Suggested location:** keep this as a standalone script (e.g. `validation/known_groups_eval.py`), outside the core module boundaries in §5 — same treatment as the existing ViTPose validation script, since it's a one-off validation workflow, not a pipeline component the main system depends on at runtime.

**Explicitly not part of this check:** CoM distance-to-wall (depth-axis, not measurable with a single perpendicular 2D camera — see D-015 correction).

---

## 8. Hold detection and route/grade assignment (D-017, D-022)

Reverses D-009 — see `DECISIONS.md` D-017 for full rationale, limitations, and sources; see D-022 for the segmentation/three-class change described below. Two-step hybrid: a fine-tuned three-class segmentation detector localises holds, then classical HSV colour-matching assigns each detected hold to a route/grade. By itself this stage does **not** produce hold-relative feedback (e.g. "you hesitated at hold 4") — linking the pose/metric timeline to individual holds is the separate contact-timeline layer in §8.6 (D-018, in scope since 2026-10-07, build blocked on its dependencies). This section covers *where holds are* and *which route they belong to*, as a one-off per-clip annotation, not a per-frame tracked quantity.

### 8.1 Cadence — once per clip, not once per frame

Holds are static and the camera is fixed and perpendicular for the duration of a clip (D-008) — unlike the climber, they don't move frame to frame. Running hold detection on every frame the way pose estimation does would be pure wasted computation. Instead: sample a small number of frames spread across the clip (exact count TBD, start with ~5–10 and adjust empirically), run the detector on each, and merge detections across those frames (cluster by IoU overlap on each detection's mask-derived bounding box, D-022, keep the highest-confidence mask per cluster) into one hold layout for the whole clip. Sampling multiple frames rather than one is specifically to recover holds the climber's body occludes in any single frame — a real failure mode given a bouldering wall densely covered in holds and a climber moving in front of them.

**Not yet validated:** the sampling count and the IoU-merge threshold are both engineering heuristics, not literature values — no literature source, validate empirically on own footage before relying on them, same honesty standard as D-007's occlusion tiers.

### 8.2 Detector — YOLOv8n-seg instance segmentation, three classes (D-022)

**Model:** YOLOv8n-seg (`ultralytics`), fine-tuned from the pretrained COCO checkpoint already vendored in this repo (`validation/weights/yolov8n.pt` is the *person*-detection checkpoint — the hold detector is a **separate fine-tuned checkpoint**, not a reuse of that file; do not overwrite it), with **three classes**:
- `hold` — every real hold, including coloured volumes and holds mounted on volumes.
- `descent_hold` — red-arrow-marked downclimbing-only holds; ignored in analytics.
- `volume` — grey, always-on wall volumes; never a route member or finish hold.

Class index order is whatever the Roboflow export's `data.yaml` says — read it at train/inference time, never assumed or hardcoded (see `training/check_seg_labels.py`).

**Training data:** polygon-annotated frames from this project's own gym footage (`footage/test/` clips, or dedicated still photos of the wall), annotated in Roboflow using Smart Select (model-assisted polygon annotation, D-017) and exported in YOLO **segmentation** format (polygon labels, not boxes — a box-type line in the export is a data error, see `training/check_seg_labels.py`). Number of images/annotations needed: TBD — start small (a few dozen frames across different lighting/angles of the same gym) and assess whether detection quality is sufficient before investing in more.

**Training entry point:** `ultralytics`' own `model.train(data=..., epochs=..., ...)` API on the exported dataset — a few dozen epochs from the pretrained checkpoint is the normal starting point for fine-tuning a small custom segmentation model; exact epoch count/hyperparameters TBD, tune empirically and log the final choice as a `DECISIONS.md` sub-entry (D-017b) once training actually happens, per CLAUDE.md rule 9 (no invented numbers). No accuracy/mAP figure exists yet for this model — see D-022's open questions.

### 8.3 Colour-matching — classical HSV, not learned

For each detected `hold` (D-022; `descent_hold` and `volume` are not colour-matched to a route): crop the region and compute a representative colour from the pixels **inside the segmentation mask only**, not the bounding box (D-022 — a box would include background and, for irregular holds, neighbouring-hold pixels; an eroded central region of the mask is a reasonable starting sample, exact sampling method still TBD, validate against real crops before finalising), then compare against this gym's known route-colour palette using HSV distance (hue is circular — use circular distance, not a flat difference) and assign the nearest-matching route, or "unassigned" if the distance exceeds a threshold.

**Explicit placeholder — do not fabricate:** the actual route-colour palette for this gym (which HSV ranges correspond to which routes/grades) is not recorded anywhere in this repo yet. Per `DECISIONS.md` D-017 and `CLAUDE.md` rule 9, this must come from the author's own knowledge of their gym, not be guessed. Represent it in code as `GYM_COLOUR_PALETTE = None  # TBD, see DECISIONS.md D-017a` until supplied, and log the actual palette as D-017a once gathered. The match-distance threshold is similarly TBD, to be swept empirically rather than guessed (same spirit as D-004, though D-004 itself does not currently enumerate this threshold — log it as its own entry, D-017c, rather than silently folding it into D-004's scope).

### 8.4 Data contract

| Input | Output |
|---|---|
| A handful of sampled frames from a clip (reused from Video Input, not re-decoded) + `GYM_COLOUR_PALETTE` config | Per-clip list of `{class ("hold"/"descent_hold"/"volume"), mask (polygon), bbox (derived from the mask's bounding rectangle, D-022), route_label (or "unassigned"; "volume"/"descent_hold" are never route members), detector_confidence, colour_distance}`, one entry per detected hold |

**Where this feeds:** primarily `Output` (overlay detected holds + route colour on the annotated video, per `ARCHITECTURE.md` §1's Output stage) and, optionally, the `route grade (if known)` input already required by §7's known-groups validation — this can auto-fill that field once implemented, rather than relying on manual entry, though that wiring isn't built yet.

### 8.5 Suggested location

Runtime inference (`hold_detection.py`) is a core module per §5. Training/data-prep (annotation export handling, the `model.train(...)` call, checkpoint management) is **not** a runtime pipeline component — keep it as a one-off script (e.g. `training/train_hold_detector.py`), analogous to how `validation/`'s scripts sit outside the core module boundaries. Do not import training code from `hold_detection.py` or vice versa.

### 8.6 Contact timeline and hold-to-hold segmentation (D-018)

| Input | Output |
|---|---|
| Per-joint time-series with a provenance flag per frame (observed / interpolated tier 1–2 / stale tier 3, §3), four-state labels (§4.4), per-clip hold layout (§8.4) | Touch events `{hold_id, limb, start_frame, end_frame, route_label}`; per-clip share of the timeline that rests on observed or short-gap keypoints |

- A contact is decided by a wrist or ankle keypoint falling in, or within a small margin of, a hold box (margin TBD, empirical). Contacts that depend on **stale (tier-3) keypoints are recorded as unknown, never guessed.** ViTPose-L gives no fingertip/toe keypoints (D-012, D-016), so wrist/ankle proximity is a coarse contact signal — measure its accuracy on own footage before trusting anything built on it.
- **Segmentation:** the climb is cut into intervals between successive contact events. Existing metrics (CoM velocity and displacement, four-state fractions, LDLJ from §4.5) are computed per segment as well as per clip. **LDLJ is reported only above a minimum segment duration (TBD, swept per D-004)**, and dynamic segments are reported as such, because its reading is not equivalent between static and ballistic moves.
- **Derived measures (no new model):** climb time = first to last contact; pace = contact events per second; pre-climb pause = first frame with a detected climber to first contact; dwell = contact duration per hold; flight time = gap between a limb's release and its next contact; foot usage ratio = share of contact events made by ankles; foot readjustment = same-ankle release and re-contact on the same hold within a window (TBD); balance proxy = horizontal offset of the CoM from the centre of the supporting contact points (normalisation TBD). The last two have no literature source — validate empirically.
- **Hold-ID stability risk:** IDs come from the §8.1 sampled-frame IoU merge; if that merge is noisy the per-hold timeline is too. Validate before relying on it.

### 8.7 Route definition and progress (D-019, updated 2026-10-21 for the three-class detector — D-022)

Route membership = `hold`-class objects (D-022) whose colour-matched label equals the route the climber touches, spatially clustered, taking the cluster the climber contacts (assumes same-colour problems do not overlap on this wall — to validate). `volume` and `descent_hold` objects are excluded from route membership entirely and are never the finish hold; `descent_hold` is ignored in analytics altogether. Start holds = the first one or two holds the climber's **hands** touch (one if both hands share a hold) — foot contacts do not count toward start. Finish hold = the topmost route-coloured `hold` touched by a **hand**, assuming completion. Progress = route holds touched by hand and the furthest hold reached by hand; foot-only contacts are logged in the timeline (§8.6) but do not advance progress; a failed attempt is reported as progress short of the finish. Volume contacts are logged as real contacts (§8.6) but never count toward progress — no reduced weight is applied, they simply don't count (D-022). A contact resting on stale tier-3 keypoints (§3, D-018's provenance rule) stays unknown and must not advance progress. The gym's small silver round start/finish tags are not relied on. Ordering for "furthest hold" by height fails on traverses (rule TBD). Missed holds shorten the route and overstate progress.

### 8.8 Per-move attempt comparison — stretch (D-020)

Not part of the core pipeline. Within a clip, hold identity comes from §8.1. Across sessions, alignment by a plane homography is allowed (D-067); within a clip D-008 is unchanged, and DTW stays out. The homography and hold correspondence are found automatically, with no manual input and no four-corner fallback (D-071): the primary method is whole-wall image matching with the climber masked out, and the detected hold layout (colour-constrained, robust fit; D-070) is a check on that match (D-071 addendum). Whole-wall matching is planned and **untested**: no real pair of wall views from two camera positions exists in the repo. Hold-centre matching **failed** on all 32 real candidate pairs in job 4 (D-070; colour-calibration close-ups, not wall views). Where matching fails, the app says so and compares only the measures below that need no alignment. Time-based, four-state-fraction and dimensionless measures (LDLJ, path length over straight-line distance between holds) compare across sessions without calibration; pixel-valued displacement and velocity do not. The homography is exact only for points on the wall plane — climber keypoints are warped approximately. Feedback wording stays comparative (D-010, D-015).
