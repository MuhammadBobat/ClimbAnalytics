Written in the author's Claude chat on 2026-12-15 before the scorer saw the judgements. The key was opened in commit 1786c31. This file is committed afterwards, and the scorer has not seen the panel key.

COUNTING RULE (written 2026-12-15 in the Claude chat, before the key was opened and before the
scorer saw the judgements). The scorer is the Claude chat, not Claude Code.
1. Issue categories, taken from the author's own words: (a) body: a part of the climber detected as a
   hold or volume; (b) missed: a real hold, including a mounted screw-on hold, with no outline;
   (c) merged: neighbouring holds folded into one polygon, mostly into a volume; (d) ragged: a
   squiggly or messy outline; (e) wrong class: a hold called a volume or descent hold, or the
   reverse; (f) other: recorded, not scored.
2. A category is flagged for a panel only if the text says so for that panel (or "both"). If the text
   does not say which panel, it is flagged for neither.
3. Frame verdict: if the author names a panel as better, or one as worse overall, that panel wins or
   loses (explicit words beat counts). Otherwise the panel with fewer flagged categories (a to e) is
   better; equal is a tie. If the text gives no basis, the verdict is "cannot tell". No severity
   weights; each category counts once per frame.
4. Per-frame verdicts are written in P1/P2 terms and committed before the key is applied.
5. Totals: frames where B is better, C is better, tie, cannot tell; frames flagged per category per
   arm. A sign test on the frames with a winner is reported as a descriptive number only (frames from
   one clip are not independent).
6. Recommendation: an arm is recommended only if it is better in more frames AND by at least 4 of the 20
   frames (4 is the assistant's arbitrary choice, fixed before seeing data). Otherwise: "no difference
   on this evidence". Precision, recall and mAP do not enter this scoring.
7. Limits printed with the result: climber frames only; one judge who has seen the sheets and knows
   the holds; 20 frames of 5 clips; free text interpreted by the scorer; no ground truth.

This file was added in commit 9080b14.
