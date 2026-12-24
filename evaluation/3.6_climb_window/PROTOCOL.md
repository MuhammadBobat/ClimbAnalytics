# 3.6 climb window: protocol (exploratory, not pre-registered), written before any comparison with the author's frames

Written 2026-12-24, before `compare.py` exists. What was looked at before this file: coarse 60-frame traces of ankle, hip and wrist height per clip
(`explore_distributions.py`) and run-length tables of "feet off the floor" (`dist_stats.py`), both without the author's frame numbers on screen,
though the author's frames for the two Ego-Exo4D takes were in the task text and so were known. Cut-off values were then computed by `cutoffs.py`
from the clips' own signals (`cutoffs.json`, `cutoffs_log.csv`); the quantile levels are conventions with no literature source.

Data: five own clips and two Ego-Exo4D takes (called take_1 and take_2), frozen D-050 keypoints, D-030 gap filling (observed and tier2 positions only).
IMG_2420 is excluded from every cut-off (the camera pans, D-008) and shown only as a marked excluded case. Units: torso length (clip median).

Rule (fixed here):
- A foot is *in frame* if both ankles have a usable position and the person box does not touch the bottom image edge (box bottom < 0.99 x image height).
- Floor: median of the lower ankle's image y over the first 30 in-frame frames, then re-estimated from the 30 in-frame frames just before the found START, repeated until stable (max 10).
- Both feet off the floor: lower ankle higher than floor + H_OFF torsos. START = first frame of the first run of N_STAY consecutive in-frame off-floor frames. Frames without a usable foot position break the run (tier3 gaps, out of frame).
- END (a): first frame of the minimum pelvis y after START (and, separately, of the minimum mean-wrist y). END (b): first frame of the first run of N_HOLD frames in which the wrist-wrist distance is at most D_PAIR and the mean wrist height is in the clip's top decile (Q_TOP). END (c): last frame.
- Cut-offs: see `cutoffs.json`. Gap to the author's frames is reported as-is; the rule is not changed after seeing it. Anything added after the comparison is labelled "post hoc".
