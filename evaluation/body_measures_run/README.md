# Body-measure run on the five own clips (overnight job 4, part 2)

**Exploratory, not pre-registered.** Nothing here is a test or a validated value. No status in `DECISIONS.md` is changed.

## What ran (2026-12-26, branch `body-measures-1226`, from main `e919e78`)

- Clips: `footage/test/IMG_2412, 2416, 2417, 2419, 2420.MOV` (main checkout, read only). SHA-256 checked equal to `evaluation/3.1/output_full_lock1/manifest.txt` after they were restored from iCloud (see below).
- Environment: `~/venvs/climbanalytics-np232` (D-038), device mps.
- Pose: `validation/validate_vitpose.py --preset yolov8l-pose-gate0.5 --no-overlay` (D-050) into `pose/` (keypoint CSVs are not committed; `pose/summary.csv` and `pose/run_info.txt` are). **The five keypoint CSVs are byte-identical to `validation/output_full_frozen_d050/`** (checked with `cmp`), so this run reproduces the frozen pose output exactly.
- Chain (`chain.py`, settings passed explicitly, no pipeline code edited): `metrics.load_keypoints_csv` padded to the frame count → `occlusion_handling.fill_gaps(OcclusionParams(tier2_mirror=False))` (D-030, D-051) → `metrics.compute_com_working` (male table, D-026; coverage only) → `state_classifier.classify_clip(z 1.0, 0.2 s)` (D-004a) → `absolute_immobility.speed_summary` and `plateau_stops(0.35 torso, 3 s)` (D-036, D-060). No lateral sway.
- Tables: `tables.py` → `per_clip_summary.csv`, `TABLES.md`. Raw output: `chain_results.json`.

## Results (file paths; the numbers are in `TABLES.md`)

1. **Torso length across frames** (`TABLES.md`, first table): per clip the number of frames used (all four trunk joints observed: every frame in every clip), median, quartiles, IQR / median, min, max, and the count and share of frames more than 20% from the clip median. The 20% is a reporting band only; no threshold is set and no frame is dropped.
   - IMG_2412: 1 of 718 frames beyond 20% (below the median). IMG_2416, 2417, 2419: 0 of 917, 980 and 850.
   - IQR / median ranges 0.060 to 0.148 over the four clips.
2. **D-036 summary** (`TABLES.md`, second table): observed and filled steps (0 filled steps in every clip: no trunk gap, as in D-051), pelvis speed median, mean, p25, p75, p90 and path over duration, plateau count, total and share of clip.
3. **Classifier unknown frames by reason** (`TABLES.md`, third table): `first_frame` 1 per clip (the first frame has no step) and `limbs_undetermined` 4 (IMG_2412) and 62 (IMG_2417); every other reason 0. State counts are in the same table.
   - **Postural regulation (hips moving, no limb moving) has 0 frames in all five clips.** Not explained here. One possible reading, not checked: at z 1.0 a frame with fast hips nearly always has a limb above its own cut-off too.
4. **IMG_2420 is reported separately** (`TABLES.md`, last section) and is not a valid speed or position measure (D-052). Its torso length has 106 of 2,421 frames more than 20% above the median (0 below). That is consistent with the zoom recorded in D-052, but this run does not show it.

## What this cannot show

- No ground truth: none of these values is shown to be right. The torso length changes with body rotation and foreshortening (D-036), and the spread above mixes that with pose error.
- Speeds rest on the slow camera drift that all own clips carry (D-008 addendum, D-052).
- Four clips, one climber, one gym.

## Incident during the run

The repository sits in an iCloud-synced Desktop folder. During the run macOS evicted IMG_2412, 2416 and 2417 to iCloud (files marked `dataless`, 0 bytes on disk). The pose run had already read them. They were restored with `brctl download`, their SHA-256 matches the 3.1 manifest, and the chain read only the keypoint CSVs and the clips' metadata (from scratch copies).
