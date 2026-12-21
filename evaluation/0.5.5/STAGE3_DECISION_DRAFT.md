**CLOSED 2026-12-21: Stage 3 was stopped by the author and the rule not adopted; the logged form is DECISIONS.md D-039 (and D-040). This draft is kept as written before the rule-setting numbers.**

## D-039 (DRAFT, not yet in DECISIONS.md; to be pasted there once that file has no other session's uncommitted changes)
**Date:** 2026-12-21
**Decision (author's design; settings by the assistant):** test the colour-rule half of D-034 with two pre-fixed rule families on the author's calibration photos: Family A (volume if median saturation <= t, t chosen by maximum balanced accuracy on the rule-setting units) and Family B (logistic regression on median saturation and value, C = 1.0, balanced class weights, threshold 0.5). Unit = one polygon; sample = polygon eroded 5 px (unvalidated, D-022); black included as its own group, "different camera, originals not available", always reported on its own and provisional until retaken. Fit on the rule-setting set; run **once** on the rule-checking set, after the author writes the success rule and sends the wrong-area photo list; nothing re-fitted. Full settings: `evaluation/0.5.5/STAGE3_PROTOCOL.md`. D-034 itself is unchanged and not adopted.
**Rationale:** D-034 evidence 2 showed that a box around the volume colours does not separate volumes from holds on three channels at once; whether a rule on saturation (or saturation and value) does is the open question. The two families were chosen by the author before any volume statistic was seen.
**Source(s):** no literature source: engineering heuristic, validate empirically (balanced-accuracy criterion, tie rule, C = 1.0, class weights, 0.5 threshold, 5 px erosion, smallest-polygon-wins). No citation given or checked.
**Limits:** see `STAGE3_PROTOCOL.md` section 8.
**Status:** proposed.
