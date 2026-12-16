# Scorer's per-frame verdicts for the 20 blind B-versus-C sheets, in P1/P2 terms

Scored 2026-12-16 by the author's Claude chat (not Claude Code) under
`evaluation/0.5.4/counting_rule.md` (commit 9080b14), reading the author's text
from `evaluation/0.5.4/judgements_author_verbatim.md` (commit 9b4ce5b). The scorer
had not seen the panel key or the unblinded table when writing this. Verdicts are in
P1/P2 terms only. Because the P1/P2 order is random per frame, no total in P terms means
anything; B and C totals come only after the author's mapping is applied.

## Conventions the scorer applied (stated before the mapping is known)

- (a) body: counted once per panel per frame, however many body parts. Another person's
  head in the background counts as (a).
- "misses / does not detect a volume" with no mention of a class = (b) missed. "Treats a
  volume (or a coloured hold) as a hold / volume" = (e) wrong class.
- A partly detected volume mask, an extra false polygon (for example on the floor or on top
  of a hold) and a hold split into two detections are (f) other: recorded, not scored.
- Where the text says "both", the category is flagged for both panels. Remarks the author
  called unimportant (a volume cut off by the frame edge, the hold under the climber's hand
  in F03) were still flagged because the text states them; they are the same on both panels
  where they appear.
- No severity weights (rule 3): a panel with many body parts detected counts the same as
  one with a single body part.

## Verdicts

| Frame | P1 flags | P2 flags | Verdict | Basis |
|---|---|---|---|---|
| F01 | a, b | none | P2 | explicit: "P2 wins here" |
| F02 | b | a, e | P2 | explicit: P2 "still better than P1" (counts alone would favour P1) |
| F03 | a, b | b | P2 | counts |
| F04 | a | a, e | P1 | counts |
| F05 | a, b, e | a, b | cannot tell | author: "Not sure which is better here" (counts alone would favour P2) |
| F06 | a, b | a, b | tie | counts |
| F07 | a, e | e | P2 | explicit: "P2 is cleaner here" |
| F08 | b | a, b | P1 | counts; author wrote "they look quite equal", then listed P2's leg |
| F09 | a | a | tie | counts |
| F10 | a | a | tie | counts |
| F11 | a | e | tie | counts |
| F12 | a, d | a, b, e | P1 | counts |
| F13 | a, b, e | a, b | P2 | counts; low confidence, the "they both miss" sentence is garbled |
| F14 | a | a | tie | counts |
| F15 | d | a, d, e | P1 | counts |
| F16 | a, d, e | b, e | P2 | counts |
| F17 | a, d | a, d, e | P1 | counts |
| F18 | a, c, d | a, b, d | tie | counts |
| F19 | b, d | c, d, e | P1 | counts; author said P1 had "significantly more squiggly lines" (no severity in the rule) |
| F20 | a, d, e | a, b, d | tie | counts; one sentence in the text is garbled |

## Verdicts that depend on the scorer's reading (author may dispute before the mapping)

F02 (explicit words overrule counts), F05 (treated as cannot tell), F08 (author said
"quite equal"), F13 (garbled sentence), F19 (severity not counted), F20 (garbled sentence).

## Not done here

No B or C totals, no recommendation. Those need the author's P1/P2 to B/C mapping.
