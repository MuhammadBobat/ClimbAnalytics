# 6.3 Robustness: degraded copies of four clips (overnight job 4, part 3)

Exploratory, not pre-registered. Settings and the control are logged as D-069 (proposed). Nothing here is a test,
and no pass level was set.

## What ran

- **Clips:** IMG_2412, IMG_2416, IMG_2417, IMG_2419 (IMG_2420 left out, as the brief says). Originals were checked
  against the SHA-256 values in `evaluation/3.1/output_full_lock1/manifest.txt` before copying.
- **Copies (`make_copies.sh`):** ffmpeg, 8-bit H.264 CRF 18, `-fps_mode passthrough`, no audio. Six conditions per
  clip, so 24 runs:
  - `reencode`: no filter. This is a control added by this job: the originals are 10-bit HLG HEVC, so every copy also
    changes codec and bit depth. The control separates that change from the degradation itself.
  - `half_res`: half width and height.
  - `darker_1stop`: RGB times 0.7071 (one stop).
  - `blur`: Gaussian blur, sigma 3 px.
  - `half_fps`: every second frame kept.
  - `crop85`: central 85% of width and height.
- **Chain (`chain.py`, same code as part 2):** `validate_vitpose.py` preset `yolov8l-pose-gate0.5` (D-050) →
  `fill_gaps(tier2_mirror=False)` → `compute_com_working` → `classify_clip(z 1.0, 0.2 s)` → pelvis speed summary and
  plateaus (0.35 torso lengths/s, 3 s). Runner scripts: `run_pose.sh`, then `run_chain_all.sh`.
- **Baseline:** part 2's results (`baseline_chain.json`, a copy of `evaluation/body_measures_run/chain_results.json`
  on branch `body-measures-1226`).
- **Bands:** `noise_floor_app-overnight_e2150d6.json`, copied by `git show` from `app/config/noise_floor.json` on
  branch `app-overnight` (commit e2150d6), read only. These bands measure pose noise only. They were never set for
  video degradation.
- **Comparison (`compare.py`):** writes `robustness_comparison.csv` (216 rows: 4 clips × 6 conditions × 9 measures),
  `robustness_summary.csv` (per condition and measure: the number of clips outside the band, against the baseline and
  against the control, plus the range of differences) and `not_run.txt` ("none").

## Time cap

The pose runs started at 20:34 (the copy step started then too). The 3-hour cap fell at 23:34, during IMG_2419. That
clip was in progress, so it was finished, as the brief allows, and no clip was left unstarted.

IMG_2419 `crop85` failed on the first attempt (exit 1, 67 s). The cause was a network name lookup failing while the
model's config was fetched from Hugging Face. The model was already cached, so the run was repeated once with
`HF_HUB_OFFLINE=1` and finished at 23:52 (exit 0, 307 s). The failed log is kept as
`pose/crop85/IMG_2419/log_attempt1_network_fail.txt`; the retry is recorded in `pose/retry_log.txt`.

All 24 runs finished.

## Results

Each clip is compared with its own baseline. Numbers are in `robustness_summary.csv` and `robustness_comparison.csv`.
Sample size: 4 clips, one run each, so a count like "4 of 4" is four single runs, not a rate.

- **Re-encode control:** every banded measure stayed inside its band on all 4 clips. The codec and bit-depth change
  alone does not move the measures outside the pose-noise bands.
- **Half frame rate:** the largest effect.
  - Median and p90 hip speed were outside the band on 4 of 4 clips, always lower.
  - Calmer-moments share was outside on 3 of 4.
  - A likely mechanism, not checked: the fixed frame-count rules (the 20-frame gap tier, smoothing windows) cover
    twice the time at 15 fps (D-069).
- **Blur:** median hip speed was outside on 4 of 4, always lower; p90 on 2 of 4; total pause time on 2 of 4;
  calmer-moments share on 1 of 4.
- **Half resolution:** median hip speed was outside on 3 of 4; p90 on 2 of 4; calmer-moments share on 1 of 4.
- **85% crop:** calmer-moments share was outside on 2 of 4; median and p90 hip speed on 1 of 4 each against the
  baseline.
- **One stop darker:** median hip speed was outside on 1 of 4 against the baseline. p90 was inside on all 4 against
  the baseline but outside on 2 of 4 against the control.
- **Pause count:** the band is 0, which is not a usable threshold, so only the raw difference is reported. It ranged
  from -1 to 0 in every condition.
- **Tracked share** (frames with a pose row over all frames) was 1.0 in every run, baselines included. As defined it
  cannot show a change.
  - Added in its place: the observed joint share (joint-frames the pose model saw over all joint-frames, no band).
  - The baseline is 0.988 to 0.995. Copies differ from it by -0.0043 to +0.0016.
- **Unknown share** has no band in `noise_floor.json`, so only differences are reported.
  - IMG_2417's baseline has 63 unknown frames (62 "limbs_undetermined"). Every copy has far fewer: 32 in the
    re-encode control and 1 or 2 in the others. That count is sensitive to the re-encode itself, not to the
    degradations.
  - Elsewhere, the 85% crop raised unknown share on IMG_2412 (+0.011) and IMG_2416 (+0.027), and blur raised it on
    IMG_2419 (+0.013).

## What this cannot show

- One level of each degradation on four clips of one climber, one gym and one camera. There is no dose-response and
  no between-climber spread.
- The bands come from pose noise on the original clips. "Outside the band" means larger than repeat-run pose noise. It
  does not mean the measure is wrong or that the change matters to a climber.
- The copies are synthetic. Real low light adds sensor noise and motion blur, which a colour scale and a Gaussian
  blur do not reproduce.

## Conditions not tested

- Real low light (sensor noise), motion blur from movement, and camera shake.
- Low bitrate or heavy compression (all copies are CRF 18).
- Colour casts, backlight and mixed lighting.
- Other frame rates (only half rate was tried), resolutions below half, and stronger crops.
- Other people in shot, and any change of camera angle or distance (D-008 assumes a fixed, perpendicular camera).
- IMG_2420, which was left out by the brief.
- Lateral sway, which was not computed (as the brief says).

## Files kept and removed

Committed:
- scripts
- `baseline_chain.json`
- the noise-floor copy
- `results/*.json`
- the three CSV and TXT outputs
- this README
- `pose/<cond>/<clip>/summary.csv` and `run_info.txt`

Not committed:
- keypoint, flag and lock CSVs
- the video copies, which are deleted after the run
