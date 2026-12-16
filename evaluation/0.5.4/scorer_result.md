# Scorer's result for the 20 blind B-versus-C sheets (counting rule applied)

Scored 2026-12-16 by the author's Claude chat. Rule: `evaluation/0.5.4/counting_rule.md`
(commit 9080b14). Per-frame verdicts in P1/P2 terms were committed in 6bd9818 before the
mapping was applied. Mapping: `evaluation/0.5.4/panel_key.csv` (committed in 1e0ae13 before
any sheet was rendered), read by the scorer after 6bd9818. B is P1 in 11 of the 20 frames.

## Totals (rule item 5)

| Verdict | Frames |
|---|---|
| B better (9) | F01, F02, F03, F04, F07, F08, F15, F16, F17 |
| C better (3) | F12, F13, F19 |
| Tie (7) | F06, F09, F10, F11, F14, F18, F20 |
| Cannot tell (1) | F05 |

Two-sided sign test on the 12 frames with a winner: p = 0.146 (descriptive only; frames
from one clip are not independent).

Frames flagged per category (a body, b missed, c merged, d ragged, e wrong class), counted
once per frame per arm:

| Arm | a | b | c | d | e |
|---|---|---|---|---|---|
| B | 12 | 7 | 2 | 5 | 9 |
| C | 18 | 10 | 0 | 7 | 5 |

## Recommendation (rule item 6)

B is better in 9 frames and C in 3, a difference of 6, which is at least 4. Under the rule,
B is recommended. The threshold of 4 was the assistant's arbitrary choice fixed in advance.

Sensitivity (not part of the rule): the verdicts the scorer marked as depending on its reading
are F02, F05, F08, F13, F19 and F20. If F02 went to C, B would lead 8 to 4 and the rule would
still recommend B. If F02 went to C AND F08 became a tie, B would lead 7 to 4, a difference
of 3, and the rule would give "no difference on this evidence". Any single change keeps
the recommendation.

## What the category counts suggest (descriptive, not scored)

C has more frames with body parts detected (18 against 12) and more missed holds and ragged
outlines. B has more wrong-class frames (9 against 5) and the only merged-neighbour frames
(2). The wrong-class difference is the one that matters for the volume definition problem
(the external `volume` class includes coloured volumes), and a merged hold-and-volume class
would remove it.

## Limits (rule item 7)

Climber frames only, which the climber-free design will not use; one judge who has seen the
sheets and knows the holds; 20 frames of 5 clips; free text interpreted by the scorer, with
two garbled sentences (F13, F20); no ground truth; no severity weights. Precision, recall
and mAP do not enter this scoring.
