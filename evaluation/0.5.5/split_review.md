# Split review (step 0.5.5), 2026-12-21

`split_photos.py` run once at commit `a2b1a13` (protocol committed and pushed first), seed 20261221. Counts:
`split_summary.csv`; per photo: `split.csv`; every within-folder pair: `pairs.csv`. No folder fell below the warning
level of 5 groups per set (orange rule-checking is exactly 5 groups, 8 photos).

All 30 joins came from homography inliers (>= 100); none from pHash (<= 10). Some joins are, by eye, neighbouring
holds on a shared stretch of wall (for example orange IMG_3596 with IMG_3598), which keeps them together (the safe side).

**Pairs below the cut-off that the assistant looked at by eye** (`sheets/near_cutoff_pairs.jpg`, not in git; the 12
non-joined pairs with most inliers). By eye, not measured:

| pair | inliers | assistant's view | sets now |
|---|---|---|---|
| green IMG_3532 / IMG_3534 | 95 | looks like the **same hold** (same shape and orientation) | 3532 rule-checking, 3534 rule-setting |
| green IMG_3545 / IMG_3546 | 75 | possibly the same hold at another distance; cannot tell | 3545 rule-setting (group with 3543, 3544), 3546 rule-checking |
| pink IMG_3660 / IMG_3661 | 71 | possibly the same hold at another angle; cannot tell | 3660 rule-checking, 3661 rule-setting |
| the other 9 | 65 to 92 | look like different holds | |

These three pairs cross the two sets. Per `PROTOCOL.md` §2 the grouping is not changed here: **the author decides**
whether they are the same hold. If so, the fix that keeps the seeded procedure is to join them and re-run the same
script with the same seed (recorded as an addendum), not to move photos by hand. No colour statistic has been computed,
so nothing has leaked either way.

## Author's decision and re-run (2026-12-21)

The author chose to join the three pairs above as the same hold each (green IMG_3532/3534, green IMG_3545/3546, pink
IMG_3660/3661). They were added to `AUTHOR_JOINS` in `split_photos.py` and the split was re-run with the same seed
20261221. Each pair is now in one set (3532/3534 rule-checking; 3545/3546 and 3660/3661 rule-setting). Green and pink
change because their group lists changed (16 photos move between sets: 11 green, 5 pink); other folders are identical.
Green: 14 photos / 8 groups rule-setting, 8 / 7 rule-checking; pink: 16 / 10 and 10 / 9. No folder is below 5 groups per
set. Still no colour statistic had been computed when this was done.
