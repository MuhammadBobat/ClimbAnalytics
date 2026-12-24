# BACKEND_NOTES.md

Back-end build notes for the local app (`app/CONTRACT.md` v0.1). Written 2026-12-24, in order of the build steps B1 to B9.
Nothing here is a research result. Every setting comes from the decisions named; nothing is tuned.

## Environments

- Pipeline: `~/venvs/climbanalytics-np232` (Python 3.14.7, NumPy 2.3.2, D-038). Never modified.
- App: `~/venvs/climbanalytics-app`, a new venv made for the app. It sees the np232 packages through a `.pth` file that points at the np232 `site-packages` (read only), and adds `fastapi 0.168.4`, `uvicorn 0.58.0`, `python-multipart 0.0.37`, `pytest 9.2.0` (and their dependencies). NumPy is the np232 one (2.3.2). Chosen over a full copy of the venv (copying breaks the absolute paths inside a venv, and torch alone is several GB; 14 GB of disk free at the start).
- Pose runs as a subprocess of `~/venvs/climbanalytics-np232/bin/python` (`validation/validate_vitpose.py`, unedited), with `HF_HUB_OFFLINE=1`.

## B1. Coordinate space of the keypoints (checked from numbers, no frame viewed)

Facts read with `ffprobe` and OpenCV on `footage/test/IMG_2412.MOV` (the same tag is on all five own clips):

| Fact | Value |
|---|---|
| Stored stream size (ffprobe) | 1920 wide x 1080 high |
| Rotation tag (display matrix, ffprobe `rotation`) | -90 (a 90 degree clockwise turn to display upright) |
| OpenCV `CAP_PROP_ORIENTATION_META` / `CAP_PROP_ORIENTATION_AUTO` | 90 / 1 (auto-rotation on) |
| OpenCV `CAP_PROP_FRAME_WIDTH` x `HEIGHT` | 1080 x 1920 |
| Shape of a decoded frame | (1920, 1080, 3), i.e. 1080 wide, 1920 high |
| Frame count, OpenCV against ffprobe `nb_frames` | 718 and 718 |

Keypoint ranges in the committed-pipeline outputs (`validation/output_full_frozen_d050/*_keypoints.csv`, D-050 pipeline), joint x and y over all rows:

| Clip | x range (px) | y range (px) |
|---|---|---|
| IMG_2412 | -1.06 to 1015.49 | 184.27 to 1595.24 |
| IMG_2417 | 80.78 to 699.56 | 123.65 to 1755.65 |
| IMG_2420 | 106.81 to 1080.12 | 175.78 to 1903.49 |

**Result.** Because OpenCV applies the rotation tag on decode, `validate_vitpose.py` sees the upright frame, and every keypoint, box and CoM is in **upright pixels: 1080 wide, 1920 high, x right, y down, origin top left**. Every y value exceeds the stored height of 1080 (up to 1903), so the keypoints cannot be in the stored 1920x1080 space. This is the contract's `coordinate_space: "upright_pixels"`. `rotation_deg_applied` is 90 (the tag says -90; the applied turn is 90 clockwise). Small excursions outside the frame (x -1.06, 1080.12) are the pose model's own output and are not clipped.

`play.mp4` is made by ffmpeg, which also applies the tag by default, so its frame size is 1080x1920 and matches the keypoints. This is checked in B2 by reading the size of `play.mp4`.

### Tier values (`occlusion_handling.Flag`) found on real clips

Counts of joint-frames over the 12 gap-filled body joints (`fill_gaps`, default parameters, so the trunk mirror is off, D-051):

| Clip | observed | tier2 | tier3 | unavailable | tier1 |
|---|---|---|---|---|---|
| IMG_2412 | 8,516 | 96 | 0 | 4 | 0 |
| IMG_2417 | 11,615 | 84 | 61 | 0 | 0 |
| IMG_2420 | 28,934 | 118 | 0 | 0 | 0 |

Values the function reports: `observed`, `tier1`, `tier2`, `tier3`, `unavailable`. `tier1` is never assigned in production (D-030). `fill_gaps` covers only the 12 body joints (shoulders, elbows, wrists, hips, knees, ankles). **The five face points (nose, eyes, ears) are not gap-filled by the pipeline** and have no flag.

`frames.csv` tier codes (a clarification of contract section 4, which says only "0 means observed"): `0` observed, `1` tier1 (legacy, never seen), `2` tier2, `3` tier3, `4` unavailable. Face points: tier empty, position only where observed (confidence at or above the pipeline's occlusion threshold). Full list of values actually found in the full run is added under B8.
