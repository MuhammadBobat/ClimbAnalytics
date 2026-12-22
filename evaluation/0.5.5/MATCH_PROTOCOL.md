# Step 0.5.5 stage 4: route-colour matching (D-017a, D-017c) — protocol

Written 2026-12-22 and committed **before any new colour statistic was computed**. Exploratory throughout (not a
headline result). Status of every `DECISIONS.md` entry stays `proposed`. Choices marked **assistant choice** have no
literature source: engineering heuristics, to be validated empirically. Stage 1 statistics (`colour_stats.md`, notes
item 29) were seen before this was written; nothing below was fitted on them.

## 1. Data rules
- **Masks (author's answer, 2026-12-22):** the author-reviewed arm-B central masks (addendum C: `central_masks.json`
  with `central_review_final.csv`), not detector output used raw. No author-drawn polygons exist for the colour folders.
- **Set rules:** every rule, cut-off and reference is set on **rule_setting** photos only (`split.csv`; groups, not
  photos, are the unit). `colour_match.py` asserts every unit is rule_setting. **rule_checking is not touched** until the
  rule is frozen and committed, and the two sets are never mixed.
- **The 22 volume photos are a detector test set (D-043):** not tuned on. They enter only the single grey-rejection
  check in section 6, after freezing, for colour only.
- **Black** (friend's camera, originals not available) is reported apart in every table and never pooled.
- Photos are the sRGB copies (`training/calibration_photos/srgb/`, addendum A2). HDR video is not handled.

## 2. Sampling: calibration against runtime (code reading, no statistic)
| # | Difference found | Resolution (assistant choice) |
|---|---|---|
| 1 | Runtime `match_colour` takes the **plain median of H**, wrong across the 0/180 wrap (red, pink). Stage 1 used the circular mean. | Matching uses the **circular mean** of pixel hue (angles 2H). `hold_detection` gets one shared function used by calibration and runtime. |
| 2 | Runtime falls back to the un-eroded mask if erosion empties it; stage 1 excluded the photo. | Keep the runtime fallback, flag it, report the count. |
| 3 | Runtime distance is Euclidean in H, S, V to range midpoints. | Replaced by hue-only circular distance, plus the saturation gate (section 4). |
| 4 | 5 px erosion removes a much smaller share of a 3024x4032 close-up hold than of a hold in a video frame. | Primary stays 5 px (the runtime value, unvalidated). Sensitivity: 0 px, and a proportional erosion (5 px scaled by the mask's sqrt-area over the median sqrt-area of the author's own v5 `hold` polygons; geometry only). |
| 5 | Photos are SDR sRGB; the clips are 10-bit HLG BT.2020. | Not handled. A limit. |
| 6 | Pixel set. | Calibration calls `hold_detection.compute_mask_pixel_counts` and the shared hue function, so the pixel sets are identical by construction. A unit test checks it. |

## 3. Unit and classes
- **Per-photo values** from the eroded mask pixels (OpenCV HSV, H 0-179, S and V 0-255): circular mean hue; median S;
  median V. **Group value** (a group = one physical hold, `split.csv`): circular mean of its photos' hues, median of
  its photos' S and V. References are fitted on groups so each hold counts once.
- **Classes:** green, white, blue, **pink_red**, purple, yellow, orange. **Pink and red are merged** (stage 1: their
  hue ranges both cross 0/180 and overlap). The merged class reports the band **V2-V5**, the union of pink V2-V5 and
  red V3-V5 (equal to pink's), so no band narrower than the data support is given (D-017a). Limit: a pink route and a
  red route cannot be told apart by colour; D-019's spatial clustering would have to. The pink against red hue
  confusion is still reported, as description only.

## 4. The rule (two variants, both frozen together)
**Hue branch.** Reference μ_c = circular mean of class c's group hues. Radius r_c = the largest leave-one-group-out
distance of a class-c group to μ_c computed without that group (no margin). A hue h goes to the nearest μ_c by
circular distance (period 180) if that distance is at most r_c, otherwise **unassigned**.

**Gated rule (primary; author's change, 2026-12-22: hue is noise at low saturation).**
- If S < s\*, the object is achromatic: **white if V ≥ v\***, otherwise **unassigned** (grey and black). Otherwise it
  goes to the hue branch, where white is not a class.
- **s\*:** the cut-off on group median S maximising balanced accuracy of white groups (achromatic) against all
  chromatic groups of the other classes; ties go to the midpoint of the tied range (the stage 3 Family A tie rule).
  Fitted on rule-setting only; black not used.
- **v\*:** the smallest white group median V in rule-setting, no margin. **Limit:** rule-setting holds no grey and no
  usable black to separate against, so v\* is a floor from white alone; whether it keeps grey out is only tested in
  section 6.

**No-gate variant (comparison).** Hue only, white a hue class, same μ and r rules. White's hue is noise, so a poor
result is expected; it is kept to show what the gate changes.

## 5. Rule-setting report (exploratory fit, not a test)
- μ_c, r_c, s\*, v\*, group counts per class; the black rule-setting photos shown apart under both variants (no black
  reference is fitted).
- **Leave-one-group-out:** every parameter (s\*, v\*, μ_c, r_c) is refitted without the left-out group; each group is
  scored correct, wrong class, or unassigned. Per class counts.
- **What leave-one-group-out cannot show (stated in the report):** every rule-setting object belongs to a route
  colour, so it can show own-class acceptance and wrong-class errors only. **It cannot show rejection** of grey or
  off-palette objects.
- Sensitivities: flagged photos removed; clipped pixels (any channel = 255) removed, with the clipped share per photo
  reported (stage 1: orange and yellow saturation may be clipped); erosion 0 px and proportional (section 2, row 4).
- No threshold is chosen after seeing these results; any later change is "not pre-registered".

## 6. Grey-rejection check (once, after freezing; author's permission, 2026-12-22; evaluation only)
- **Units:** the author's `Volumes` polygons in the corrected export (`volumes_corrected_v1`, 22 photos); pixels owned
  by a mounted `Hold` polygon are removed (smallest polygon wins, `volume_mask_check.py`), eroded 5 px, sRGB copies.
- **Grey marks:** before the run a numbered sheet of the volume polygons is drawn (drawing only, no colour computed).
  The author marks any volume that is not grey; unmarked volumes count as grey. Not-grey volumes are reported apart.
- **Criterion (stated before the run):** per variant, the number of grey units left unassigned out of the grey units,
  with every assigned unit listed with its class. The gated rule "rejected grey on this set" only if **every** grey
  unit is unassigned. Nothing is tuned on it.
- Limits: few volumes; one wall, one phone; the photos are also a detector test set (D-043), used here for colour only.

## 7. Rule-checking (once, after the freeze)
Run only on rule-checking photos whose arm-B central masks the author has reviewed by eye under addendum C rules
(39 of 73 have a mask at all, `central_masks_checking.csv`). Counts per class: correct, wrong class, unassigned; black
apart. A pre-stated description, not a pass/fail test, unless the author writes a success rule here before the run:

**Author's success rule:** *(empty; to be written by the author before the rule-checking run)*

## 8. Order
1. This protocol, D-017c draft and notes item 36 committed (no statistic). 2. Code and synthetic tests. 3. Sampling
check and rule-setting fit, committed with the frozen rule. 4. Grey sheet only. 5. Author's two inputs (grey marks,
rule-checking mask review). 6. The two single runs.
