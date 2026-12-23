# E1 labelled scoring

**Exploratory, post hoc, not pre-registered.** The labels cover about 58 frames on two takes (uniandes: 35 clicks, 3 skips, sitter marked, minnesota: 18 clicks, 2 skips, sitter not marked), all by one labeller (the author). No threshold was set and none is applied: only shares and counts are reported. No frames or ids appear here. The rule is in the header of `score_labels.py`, written before the labels were read.

A click inside a box means the pelvis is in the box, not that the box is on the right person in every case; the sitter point is one click per take.

| run | take | click frames | missing | on climber | on sitter only | neither | both (in on-climber) | skip frames with a box | of those, box contains the sitter mark | click distance median / p90 (box heights) |
|---|---|---|---|---|---|---|---|---|---|---|
| BASE_vit | uniandes | 35 | 35 (1.000) | 0 (0.000) | 0 (0.000) | 0 (0.000) | 0 | 0 of 3 | 0 | n/a / n/a |
| A_vit_sk | uniandes | 35 | 0 (0.000) | 34 (0.971) | 0 (0.000) | 1 (0.029) | 0 | 3 of 3 | 0 | 0.398 / 0.517 |
| A_vit | uniandes | 35 | 0 (0.000) | 34 (0.971) | 0 (0.000) | 1 (0.029) | 0 | 3 of 3 | 0 | 0.421 / 0.462 |
| B_vit | uniandes | 35 | 0 (0.000) | 33 (0.943) | 0 (0.000) | 2 (0.057) | 0 | 3 of 3 | 0 | 0.444 / 0.492 |
| BASE_vit | minnesota | 18 | 7 (0.389) | 11 (0.611) | 0 (0.000) | 0 (0.000) | 0 | 2 of 2 | n/a (no sitter marked) | 0.080 / 0.208 |
| A_vit_sk | minnesota | 18 | 0 (0.000) | 18 (1.000) | 0 (0.000) | 0 (0.000) | 0 | 2 of 2 | n/a (no sitter marked) | 0.050 / 0.229 |
| A_vit | minnesota | 18 | 0 (0.000) | 18 (1.000) | 0 (0.000) | 0 (0.000) | 0 | 2 of 2 | n/a (no sitter marked) | 0.050 / 0.283 |
| B_vit | minnesota | 18 | 0 (0.000) | 18 (1.000) | 0 (0.000) | 0 (0.000) | 0 | 2 of 2 | n/a (no sitter marked) | 0.086 / 0.289 |

Skip frames: by the author's account (added after the first run, post hoc) the 3 Uniandes skips are the climber on the floor with only the top half visible and the 2 Minnesota skips are the climber walking up to the wall, so they are the climber, not a wrong person.

Runs: `BASE_vit` = current pipeline: YOLOv8n at 640 + D-027 gated lock (gate 0.25) + ViTPose-L; `A_vit_sk` = YOLOv8l-pose boxes at 640 + gated lock (gate 0.5) + previous-skeleton box + ViTPose-L; `A_vit` = YOLOv8l-pose boxes at 640 + gated lock (gate 0.5) + ViTPose-L; `B_vit` = RT-DETR-x at 640 + gated lock (gate 0.5, tallest on acquisition) + ViTPose-L.

Tracked box = the box the pose model was run on, kept only if at least 6 joints reached confidence 0.3. Source files: `labelled_scores.csv` (same numbers), pose runs in `~/lab22-data/exp/pose/` (outside the repo).
