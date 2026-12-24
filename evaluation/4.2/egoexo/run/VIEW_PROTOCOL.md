# Viewing check of the trial takes (D-061 item 14; post hoc QC, NOT pre-registered; written 2026-12-24 BEFORE the second viewing)

Purpose: before the full run, decide from a random sample whether the whole-take outputs of this dataset are usable. The sample is 10 of the 33 trial
takes drawn by `choose_view_set.py` (seed 20261225, rule committed in `d0c07ba` before the draw; the four takes already watched are excluded). The list
numbers are in the private folder only. The tick sheet is `~/lab22-data/run/view_tick_sheet.csv`; it holds list numbers and times only.

## What to do per take (files: `~/lab22-data/view/take_<n>_labelled.mp4`, started with `bash view_takes.sh set2`)
Green box = the box the pipeline followed; red box = a box the lock refused; frame number and time are on the picture. Play the clip, use the jump-to
times, then tick (use the codes only):
- **(i) complete climb in view:** Y = from the first move on the wall to the finish (or fall), N = not (no climb, or part of it out of view).
- **(ii) box stays on the climber:** Y = the green box is on the climber for the whole climb; P = for part of it; N = for most of it it is not; U = cannot tell.
- **(iii) other person wrongly followed:** Y = the green box is on someone who is not the climber at any time; N = never.
- **first frame it goes wrong:** the frame number on the picture where (ii) first fails or (iii) first happens (blank if neither).

## The rule (fixed before watching; no literature source, engineering heuristic; the gate numbers of RUNBOOK E are NOT changed by it)
A take is **good** if (i) = Y, (ii) = Y and (iii) = N. Takes with (i) = N are counted as "no climb in view" and are not a lock failure.
- **NOT USABLE** (as a climbing dataset): fewer than 5 of the 10 takes have (i) = Y.
- **USABLE AS IS:** at least 5 takes have (i) = Y, at least 80% of those are good, and no take has (iii) = Y.
- **LOCK FIX NEEDED:** anything else (the dataset may be usable after a fix; a fix is a new, post hoc decision and is tested as stated in D-061 item 14).
The four takes watched earlier are not pooled in (they were picked as the worst by counts). With 10 takes the share is imprecise (for example 8 of 10
good has a 95% Wilson interval of about 0.49 to 0.94), so this is a decision rule, not an estimate. The go decision for the full run stays with the author.
