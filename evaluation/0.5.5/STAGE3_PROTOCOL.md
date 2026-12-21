# Step 0.5.5 stage 3: can a colour rule separate grey volumes from holds? (D-034) — protocol

Written 2026-12-21 and committed and pushed **before** any rule was computed and before any volume colour statistic
was looked at. Tests the colour-rule half of D-034 (proposed, not adopted; this file changes no status). The
settings below are fixed now, by the assistant, within the family choices the author made before seeing any volume
statistic. Every setting with no literature source is marked **no literature source: engineering heuristic,
validate empirically**. No citation is given because none was checked. Decision text for the log is in
`STAGE3_DECISION_DRAFT.md` (not in `DECISIONS.md`, which holds another session's uncommitted work).
Environment: the NumPy 2.3.2 environment (`~/venvs/climbanalytics-np232`, D-038, proposed; PROTOCOL B7).

## 1. Units and the colour measure

- **One unit = one polygon** (one object). The rule sees only that object's pixels; no position, size, shape,
  neighbour or photo information.
- **Colour of a unit** = median of S and of V (OpenCV `COLOR_BGR2HSV`, 8-bit, S and V 0–255) over the unit's sample
  pixels in the sRGB copy of the photo (`training/calibration_photos/srgb/`, addendum A2), exactly as
  `colour_stats.photo_stats` does. Median hue (circular mean, as in A5) and CIELAB L*, a*, b* medians are also
  written, for the plots and the tables only; **neither is a feature of either rule family**.
- **Sample pixels = the object's polygon, eroded by 5 px** (`hold_detection.DEFAULT_MASK_ERODE_PX`, the same kernel as
  `compute_mask_pixel_counts`). The 5 px margin is an **unvalidated placeholder**, applied here at full photo size
  (a much smaller share of a close-up object than of a hold in a video frame). An object whose sample is empty after
  erosion is excluded and listed; no un-eroded fallback.
- **Volume pixels:** the author's corrected polygons (`training/calibration_photos/volumes_corrected_v1`,
  export classes mapped by name as in addendum B1: `Volumes` -> volume, `Hold` -> hold), scaled to the pack photo size
  (3024 x 4032). Each pixel belongs to the **smallest-area polygon covering it** (the D-022 draft overlap rule, as in
  `volume_mask_check.owner_map`), so every hold polygon that overlaps a volume takes its pixels from the volume
  *before* the volume's sample is taken; the volume's remaining pixels are then eroded by 5 px. No overlap
  threshold is used (any overlap takes the pixels).
- **Hold polygons on the volume photos:** the same rule: a hold's pixels are the pixels for which it is the smallest
  polygon, eroded by 5 px.

## 2. Classes

- **Volume** = the author's volume polygons: 23 in 22 photos (IMG_3705 skipped, B3). By the existing split (seed
  20261221): rule-setting 14 volumes in 13 photos (11 groups), rule-checking 9 volumes in 9 photos (7 groups); counts
  after mechanical exclusions are reported.
- **Not volume** =
  (a) **holds on volume photos**: the author's `Hold` polygons: rule-setting 51, rule-checking 31 (before
  exclusions);
  (b) **the selected hold object in each colour photo**: arm B's central mask by the Stage 1 rule (addendum A4, same
  checkpoint, confidence, erosion and no-mask exclusion), for **white, every coloured group and black**.
  Which photos count: in the rule-setting set the photos `central_review_final.csv` marks usable (addendum C: the
  author's list; **flagged-mixed photos are included**, because the runtime rule would see them too; the
  "flagged removed" version is reported as a sensitivity row only, never used to fit). In the rule-checking set: all
  photos with a central mask, minus the photos the author marks as wrong-area on the numbered sheets (section 5).
- **Groups reported** (every figure per group, section 4): `volume`, `holds on volumes`, `white`, `black`,
  and each coloured group (`green blue pink red purple yellow orange`).
- **Black is included**, as its own group marked **"different camera, originals not available"** (MANIFEST.md,
  addendum B4). It is used in fitting (rule-setting set) and in the single checking run, and **is always on its own
  row**, so a failure is visible. **A black result cannot separate camera effects from real colour differences, so
  it is provisional** until the author retakes black on their iPhone; that retake is a **planned confirmation set,
  to be run with the frozen rule** (not part of this protocol's single run, no refit).
- Photos of one hold, and holds on one volume photo, are not independent. The unit is still the polygon (author's
  instruction); the number of groups (`split.csv` group ids) behind every count is reported next to it.

## 3. Candidate rules, fixed now

Both families call an object **volume** or **not volume**. The positive class is volume. All fitting uses the
rule-setting set only. Fitting is done once, by the script, with no manual choice of `t`, weights or boundary.

**Family A: one feature, median saturation `S`.** Rule: **volume if S <= t**.
- Candidate cut-offs: the midpoints between consecutive distinct values of the per-unit `S` over all rule-setting
  units.
- Criterion: **maximise balanced accuracy** = (volume recall + not-volume specificity) / 2, each class counted by
  units. Reason (assistant): volumes are about a tenth of the units, so plain accuracy would favour "never
  volume". No literature source: engineering heuristic, validate empirically.
- Ties: if several candidates reach the same maximum, `t` = the midpoint of the smallest and the largest tied
  candidate. No literature source: engineering heuristic, validate empirically.
- If the rule-setting set cannot reach a balanced accuracy above 0.5 the fit still reports its `t`; nothing is
  changed.

**Family B: two features, median saturation `S` and median value `V`, a linear boundary from logistic
regression.** Settings, all assistant choices, **no literature source: engineering heuristic, validate
empirically**:
- Features `S/255` and `V/255`, no further scaling.
- Model: `P(volume) = 1 / (1 + exp(-(w1*S/255 + w2*V/255 + b)))`; fitted by minimising
  `0.5 * (w1^2 + w2^2) + C * sum_i c_i * logloss_i` with `C = 1.0`, intercept not penalised, class weights
  `c = n / (2 * n_class)` (so both classes carry equal total weight). These are the defaults of scikit-learn's
  `LogisticRegression(C=1.0, class_weight='balanced')`; scikit-learn is not in the locked environment, so the same
  objective is solved with NumPy (Newton-Raphson, start at zero, stop when the largest change in a parameter is
  below 1e-10 or at 100 iterations; the script reports convergence and the unit tests check the solver against a
  case with a known answer). No new dependency.
- Rule: **volume if P(volume) >= 0.5**, i.e. `w1*S/255 + w2*V/255 + b >= 0`. The 0.5 threshold is a default, not
  tuned.

Not part of either family and **not done in this stage**: any hue feature, any matching of colours (pink against
red and so on), any cut-off for colour matching (a later stage), any change to the detector, any retraining, any
edit of `hold_detection.py`.

## 4. What is reported (counts first, rates second)

For each of Family A and Family B, on the rule-setting set (fit; **optimistic, because the rule was fitted on
these units**) and, later, once on the rule-checking set:
- **Volumes called volume** (n of N), **volumes missed** (n of N);
- **non-volumes called volume** (n of N) **broken down by group**: white, black, each coloured group, holds on
  volumes, and also the total over (a) and (b);
- for each figure the number of **units** and the number of **groups** behind it; a rate is never printed without
  its count;
- black is a separate row in every table and in every plot, never merged into "coloured";
- the rule-setting fit also gives the fitted `t` (A) and `w1, w2, b` (B), and the colour table per unit
  (`stage3_units_rule_setting.csv`).
No confidence interval, accuracy claim or "success" statement is made by the assistant; success is the author's
rule (section 7).

## 5. The rule-checking set

- Colour photos: the rule-checking photos of `split.csv` for every colour folder and black (73 photos: black 8,
  blue 8, green 8, orange 8, pink 10, purple 8, red 9, white 6, yellow 8). Selection by the **same central-mask rule,
  mechanically** (addendum A4: arm B, centre pixel, smallest mask, no nearest-mask search, no fallback; an emptied
  eroded sample excludes the photo). No flag "mixed" is assigned in the checking set.
- Numbered sheets in the same format as before (`sheets/checking_<colour>.jpg`, one per colour, black on its own
  sheet, tile number plus file name, outline of the sampled pixels; gitignored). The key is
  `sheet_numbers_checking.csv`. The author marks the **wrong-area photos** (sample not on the photographed hold)
  **before the rule is run**; those photos are excluded and listed. Nothing else is excluded.
- The volume and hold polygons on the volume photos are the author's own and are used as drawn; there is no sheet
  for them.
- **No rule output, no colour statistic and no volume statistic of the checking set is shown or computed** until
  the author has sent the wrong-area list and the success rule is written (section 7). The sheets are drawings of
  the detector's masks only.

## 6. Single run

The rule is fitted and frozen on the rule-setting set (`stage3_frozen_rules.json`, committed before the checking
set is touched), then run **once** on the rule-checking set. Nothing is re-fitted on the checking set. Anything
chosen after seeing the checking results is marked **not pre-registered**. Reporting a result against a success
rule written after the numbers is not allowed.

## 6b. Closed (2026-12-21)

Stage 3 was **stopped by the author after the rule-setting numbers were seen** (so the stop is not pre-registered); the rule is not adopted and the rule-checking set was never used (no rule run, no colour statistic). `DECISIONS.md` D-039, D-040. Nothing below was written after that point.

## 7. Success rule

**To be written by the author before the checking run.** (Empty on purpose. The assistant does not write it.)

## 8. What this stage cannot show

- The rule-setting numbers are fitted data. The rule-checking set is small (9 volumes in 9 photos) and from one
  gym and one phone, apart from black (different camera). Photos of one object are not independent.
- The 5 px erosion is unvalidated; sampled areas in close-up photos are larger than at runtime, and the colour of
  a hold seen in a whole-wall video frame (HLG/HDR, not handled, A2) is not tested here.
- Only the author's polygons and arm B's central masks are used; the detector's own volume/hold proposals on
  unseen footage are not tested.
- The result for black cannot separate camera effects from colour until black is retaken.
- Nothing here validates D-034, D-022's meaning of "volume", or any threshold at runtime.
