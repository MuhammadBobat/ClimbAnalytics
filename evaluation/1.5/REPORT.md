# E1 report: detector / tracker / pose search

**Exploratory, post hoc, not pre-registered.** Written for the author. Plan and pass mark: `PLAN.md` (committed in 9cf1c6f before any result). Nothing outside `evaluation/1.5/` was edited. No Ego-Exo4D frames were viewed or stored; caches and videos stay in `~/lab22-data/exp/`.

## Short answer

- **No combination passes the pass mark exactly as pre-registered** (gap <= 20, zero switch flags, zero tracked frames in the seated-person cluster, on both takes): 0 of 3024. The cause is criterion 3 on Minnesota, where the "cluster" the rule finds is probably not a seated person (see "The Minnesota cluster"). I report the pre-stated fallback below, but its top rows are not usable: they are trackers that sit on the seated person.
- **Post hoc relaxed mark** (not pre-registered; chosen after seeing the results): criteria 1 to 3 on Uniandes, criteria 1 and 2 on Minnesota. 263 of 3024 combinations pass. Only one tracking-rule family passes: the gated lock of `person_lock.py` (T1) with a gate of 0.5 box heights (or 1.0). The legacy rule (T0, 0 of 144) and ByteTrack (T2, 0 of 288) never pass. The current gate of 0.25 (D-027) locks onto the seated person for the whole Uniandes window with several detectors.
- **Recommendation: YOLOv8l-pose weights at 640 used as a person-box detector (boxes only) + the gated lock with gate 0.5 + ViTPose-L, optionally with the previous-skeleton box.** On the two takes: tracked share 0.980 (Uniandes) and 1.000 (Minnesota), longest gap 8 and 0, no switch flags, no tracked frames in the Uniandes cluster. With the previous-skeleton box both takes reach 1.000 with no gap. The current pipeline's detector and lock (YOLOv8n at 640, D-027 values) tracks 0.000 of the Uniandes window and 0.718 of Minnesota's. On the five own clips nothing gets worse.
- All of this rests on proxies (no ground truth exists) and the gate value was chosen on the same two takes it is scored on. See Limits.

## Counts (the dissertation must state these)

- **3024 stage A combinations** = 36 detector configs x 84 tracking-rule settings, each scored on both takes (`ledger.csv`, one row per combination and take; `combos.csv`, one row per combination).
  - 36 detector configs: YOLOv8 n/s/m/l, YOLO11 n/s/m/l and YOLO12 n/s/m/l at 640 and 1280 (24); YOLOv8-pose n/s/m/l at 640 and 1280, used as person-box detectors (8); RT-DETR-l and -x at 640 (2); YOLOX-m and -x at 640 through rtmlib (2).
  - 84 rule settings per detector: T0 legacy (4: conf 0.25 or 0.5, first box by confidence or tallest); T1 gated lock (72: conf 0.25 or 0.5, gate 0.25, 0.5 or 1.0 box heights, rescue tier on or off, release none/30/90 frames, first box by confidence or tallest; size check 1.75 and K=10 fixed); T2 ByteTrack (8: high threshold 0.25 or 0.5, buffer 30 or 90, first box by confidence or tallest).
- **Stage B: 10 pose runs** on 4 chosen track definitions (A, B, C, BASE): ViTPose-L, RTMW-x whole-body (133 keypoints, first 17 used), YOLOv8l-pose keypoints end to end, and the previous-skeleton box with ViTPose-L and with RTMW.
- **Own clips: 2 runs** (A + ViTPose-L plain, and with the previous-skeleton box), each on five clips.
- **Total: 3036 combinations tried** (3024 + 10 + 2). Selection among them used the same two takes, so the number matters for how optimistic the result is.
- Skipped: RTMDet. rtmlib ships no RTMDet person model, so its YOLOX person detector was used instead (it gives no confidence scores, see Limits). Nothing else failed to install or load, and the watchdog killed nothing (`ledger_stageA_runs.csv`, `ledger_stageB_runs.csv`).

## Ground truth

`~/lab22-data/labels/`, `label_climber.py` and `score_lock.py` do not exist, and neither does `claude/PROJECT_PLAN.md`. **Proxies only.** A "tracked" frame means a box was output, not that it is on the climber. Pose accuracy against ground truth is untested (D-010). Confidence scales differ between models, so the 0.3 joint line is not comparable across them.

## The Minnesota cluster (criterion 3) and why it was relaxed

The rule finds the seated-person cluster from boxes outside the climb window only. For Minnesota that is frames 599 to 969 (the climb start is unknown, so nothing before 599 was used). It finds one stationary cluster there (`clusters_minnesota.csv`). Every good tracker is inside that cluster for about 190 to 260 window frames. For one good tracker (YOLOv8l at 1280, gated) the in-cluster frames are two runs inside the climb (281 to 536, and 557), and the cluster centre sits at 36% of the frame height from the top, not at floor level. That fits the climber's own wall position that the climber returns to after the climb, rather than a seated person. I did not view any frame, so this is an inference from coordinates only. The author had said Minnesota may have no seated person. As written, the criterion fails all 3024 combinations, which says nothing about them, so the ranking below scores Minnesota on criteria 1 and 2 only. **This is a post hoc change.**

Uniandes: 7 stationary clusters from frames outside 336 to 1462 (`clusters_uniandes.csv`). I cannot tell from numbers which is the author's seated person; the criterion counts tracked frames in any of them. A tracker sitting in one for the whole window shows 1127 seated frames. That happens for all 144 legacy settings, 258 of 288 ByteTrack settings, and the gated lock with gate 0.25 on several detectors.

## Tables (generated by make_report_tables.py; also in tables.md)

### Counts

- Stage A: 36 detector configs x 84 tracking-rule settings = 3024 combinations (each scored on both takes).
- Pre-registered pass mark (all three criteria, both takes): **0 of 3024 pass.**
- Post hoc relaxed mark (criteria 1-3 on Uniandes; criteria 1-2 on Minnesota, see report): 263 of 3024 pass.

Combinations failing each criterion (a combination can fail several): m_gap=1044, m_seat=3014, u_gap=1644, u_seat=1894, u_sw=49

Post hoc relaxed passers by tracking-rule family (T0 legacy, T1 gated lock, T2 ByteTrack): T0: 0 of 144, T1: 263 of 2592, T2: 0 of 288

### Pre-stated fallback ranking (criteria passed, then coverage, then run time): top 6

| detector | rule | criteria passed | cov Uniandes | cov Minnesota | Uniandes seated frames | Minnesota seated frames | det ms |
|---|---|---|---|---|---|---|---|
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=30 acq=conf | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=30 acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=90 acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=30 acq=conf | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |

### One line per detector config (post hoc relaxed mark)

| detector | best relaxed passer (mean coverage / det ms) | if none: best candidate by mean coverage with the Uniandes seated criterion met, and what failed |
|---|---|---|
| rtdetrl_640 | none | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=conf (cov 1.000): uni 1127 seated frames |
| rtdetrx_640 | PASS: T1 gated cm=0.5 g0=0.5 s=1.75 c=0.1 N=None acq=tall (0.986 / 159.4 ms) | |
| yolo11l_1280 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.915): uni 1 gaps>20 (longest 33) |
| yolo11l_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.831): uni 5 gaps>20 (longest 59) |
| yolo11m_1280 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.858): uni 2 gaps>20 (longest 26) |
| yolo11m_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.893): uni 1 gaps>20 (longest 24) |
| yolo11n_1280 | none | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=conf (cov 0.860): uni 1127 seated frames; min 2 gaps>20 (longest 88) |
| yolo11n_640 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.289): uni 11 gaps>20 (longest 165); min 5 gaps>20 (longest 183) |
| yolo11s_1280 | none | T1 gated cm=0.5 g0=1.0 s=1.75 c=0.1 N=None acq=tall (cov 0.687): uni 7 gaps>20 (longest 205) |
| yolo11s_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.678): uni 7 gaps>20 (longest 48); min 2 gaps>20 (longest 50) |
| yolo12l_1280 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.988): uni 1 gaps>20 (longest 26) |
| yolo12l_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.878): uni 1 gaps>20 (longest 32) |
| yolo12m_1280 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=None N=None acq=conf (0.883 / 187.8 ms) | |
| yolo12m_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.834): uni 2 gaps>20 (longest 24); min 1 gaps>20 (longest 56) |
| yolo12n_1280 | none | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=conf (cov 0.965): uni 1127 seated frames |
| yolo12n_640 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=tall (cov 0.590): uni 11 gaps>20 (longest 91); min 2 gaps>20 (longest 30) |
| yolo12s_1280 | PASS: T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (0.942 / 78.8 ms) | |
| yolo12s_640 | none | T1 gated cm=0.5 g0=1.0 s=1.75 c=0.1 N=None acq=tall (cov 0.912): uni 2 switch flags; min 2 gaps>20 (longest 40) |
| yolov8l_1280 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.910): uni 1 gaps>20 (longest 24) |
| yolov8l_640 | PASS: T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (0.948 / 57.9 ms) | |
| yolov8lpose_1280 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (0.988 / 219.6 ms) | |
| yolov8lpose_640 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (0.990 / 63.0 ms) | |
| yolov8m_1280 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.876): uni 3 gaps>20 (longest 58) |
| yolov8m_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.879): uni 4 gaps>20 (longest 52) |
| yolov8mpose_1280 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.941): uni 1 gaps>20 (longest 21) |
| yolov8mpose_640 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (0.934 / 37.6 ms) | |
| yolov8n_1280 | none | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=conf (cov 0.985): uni 1127 seated frames |
| yolov8n_640 | none | T1 gated cm=0.5 g0=0.5 s=1.75 c=0.1 N=None acq=conf (cov 0.360): uni 3 gaps>20 (longest 982); min 2 gaps>20 (longest 79) |
| yolov8npose_1280 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.852): uni 3 gaps>20 (longest 62) |
| yolov8npose_640 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.684): uni 8 gaps>20 (longest 250) |
| yolov8s_1280 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.779): uni 7 gaps>20 (longest 89) |
| yolov8s_640 | none | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=conf (cov 0.964): uni 1127 seated frames; min 1 gaps>20 (longest 27) |
| yolov8spose_1280 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf (0.913 / 52.8 ms) | |
| yolov8spose_640 | none | T1 gated cm=0.25 g0=1.0 s=1.75 c=0.1 N=None acq=conf (cov 0.734): uni 6 gaps>20 (longest 106) |
| yoloxm_640 | PASS: T1 gated cm=0.25 g0=0.5 s=1.75 c=None N=None acq=conf (0.964 / 302.5 ms) | |
| yoloxx_640 | none | T1 gated cm=0.25 g0=0.5 s=1.75 c=None N=30 acq=conf (cov 0.984): uni 1 gaps>20 (longest 30) |

### Stage B (pose on the tracked boxes; both takes; window frames)

| run | take | tracked share | longest gap | gaps>20 | switch flags | seated frames | trunk presence | jitter median | jitter p95 | pose ms |
|---|---|---|---|---|---|---|---|---|---|---|
| A_vit | uniandes | 0.980 | 8 | 0 | 0 | 0 | 0.975 | 0.0258 | 0.1335 | 127.8 |
| A_vit | minnesota | 1.000 | 0 | 0 | 0 | 259 | 1.000 | 0.0159 | 0.0491 | 127.6 |
| A_rtm | uniandes | 0.980 | 8 | 0 | 0 | 0 | 0.980 | 0.0282 | 0.3031 | 160.7 |
| A_rtm | minnesota | 1.000 | 0 | 0 | 0 | 259 | 1.000 | 0.0149 | 0.0511 | 181.0 |
| A_yp | uniandes | 0.979 | 8 | 0 | 0 | 0 | 0.937 | 0.0458 | 0.3529 | 231.2 |
| A_yp | minnesota | 1.000 | 0 | 0 | 0 | 259 | 1.000 | 0.0183 | 0.0568 | 228.1 |
| B_vit | uniandes | 0.977 | 9 | 0 | 0 | 0 | 0.954 | 0.0260 | 0.1337 | 145.1 |
| B_vit | minnesota | 0.995 | 3 | 0 | 0 | 192 | 0.995 | 0.0159 | 0.0484 | 146.7 |
| B_rtm | uniandes | 0.977 | 9 | 0 | 0 | 0 | 0.977 | 0.0287 | 0.3548 | 175.0 |
| B_rtm | minnesota | 0.995 | 3 | 0 | 0 | 192 | 0.995 | 0.0151 | 0.0513 | 177.1 |
| C_vit | uniandes | 0.868 | 19 | 0 | 0 | 0 | 0.864 | 0.0240 | 0.1207 | 142.6 |
| C_vit | minnesota | 1.000 | 0 | 0 | 0 | 257 | 1.000 | 0.0158 | 0.0486 | 149.7 |
| C_rtm | uniandes | 0.868 | 19 | 0 | 0 | 0 | 0.868 | 0.0258 | 0.2458 | 177.9 |
| C_rtm | minnesota | 1.000 | 0 | 0 | 0 | 257 | 1.000 | 0.0151 | 0.0498 | 177.3 |
| BASE_vit | uniandes | 0.000 | 1127 | 1 | 0 | 0 | 0.000 | nan | nan | 128.6 |
| BASE_vit | minnesota | 0.718 | 79 | 2 | 0 | 149 | 0.718 | 0.0156 | 0.0507 | 130.3 |
| A_vit_sk | uniandes | 1.000 | 0 | 0 | 0 | 0 | 0.998 | 0.0264 | 0.1442 | 147.8 |
| A_vit_sk | minnesota | 1.000 | 0 | 0 | 0 | 240 | 1.000 | 0.0154 | 0.0486 | 147.2 |
| A_rtm_sk | uniandes | 1.000 | 0 | 0 | 0 | 0 | 1.000 | 0.0287 | 0.3573 | 176.4 |
| A_rtm_sk | minnesota | 1.000 | 0 | 0 | 0 | 242 | 1.000 | 0.0154 | 0.0496 | 176.9 |

### Own clips (whole clip = window; current = validation/output_full_lock1)

| clip | combination | frames | tracked share | longest gap | gaps>20 | switch flags | trunk presence | jitter median | jitter p95 |
|---|---|---|---|---|---|---|---|---|---|
| IMG_2412 | current | 718 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0138 | 0.0460 |
| IMG_2412 | OWN_A_vitpose | 718 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0136 | 0.0443 |
| IMG_2412 | OWN_A_vitpose_sk | 718 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0136 | 0.0461 |
| IMG_2416 | current | 917 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0143 | 0.0377 |
| IMG_2416 | OWN_A_vitpose | 917 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0135 | 0.0351 |
| IMG_2416 | OWN_A_vitpose_sk | 917 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0140 | 0.0356 |
| IMG_2417 | current | 980 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0111 | 0.0374 |
| IMG_2417 | OWN_A_vitpose | 980 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0107 | 0.0369 |
| IMG_2417 | OWN_A_vitpose_sk | 980 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0114 | 0.0370 |
| IMG_2419 | current | 850 | 0.998 | 2 | 0 | 0 | 0.998 | 0.0147 | 0.0543 |
| IMG_2419 | OWN_A_vitpose | 850 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0143 | 0.0530 |
| IMG_2419 | OWN_A_vitpose_sk | 850 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0151 | 0.0533 |
| IMG_2420 | current | 2421 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0109 | 0.0379 |
| IMG_2420 | OWN_A_vitpose | 2421 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0098 | 0.0348 |
| IMG_2420 | OWN_A_vitpose_sk | 2421 | 1.000 | 0 | 0 | 0 | 1.000 | 0.0106 | 0.0376 |

### Clusters
- clusters_uniandes.csv: 7 cluster(s)
- clusters_minnesota.csv: 1 cluster(s)


## The top three (numbers from the tables above)

All three use the gated lock T1 (size check 1.75, K=10, rescue tier 0.1, no release) and ViTPose-L. Windows: Uniandes 336 to 1462; Minnesota 0 to 598 (start unknown).

1. **A_vit_sk: YOLOv8l-pose (boxes only) at 640, conf 0.25, gate 0.5, then the previous skeleton's box (expanded 25%), falling back to the lock's box.** Tracked share 1.000 and 1.000; longest gap 0 and 0; 0 gaps over 20; 0 switch flags; 0 frames in the Uniandes cluster; trunk presence 0.998 and 1.000; jitter median 0.0264 and 0.0154 torso lengths per frame, 95th percentile 0.1442 and 0.0486; detector 61 to 65 ms and ViTPose-L about 148 ms per frame on this Mac, so about 0.21 s per frame. Own clips: unchanged except IMG_2419, where two frames missing in the current run are present.
2. **A_vit: same detector and lock, the lock's box straight to ViTPose-L.** Tracked share 0.980 and 1.000; longest gap 8 and 0; 0 gaps over 20; 0 switch flags; 0 Uniandes cluster frames; trunk presence 0.975 and 1.000; jitter median 0.0258 and 0.0159, p95 0.1335 and 0.0491; ViTPose-L about 128 ms per frame. Own clips: as above.
3. **B_vit: RT-DETR-x at 640, conf 0.5, gate 0.5, tallest box on acquisition.** Tracked share 0.977 and 0.995; longest gap 9 and 3; 0 gaps over 20; 0 switch flags; 0 Uniandes cluster frames; trunk presence 0.954 and 0.995; jitter median 0.0260 and 0.0159; detector about 159 ms per frame, about 2.5 times slower than A for a slightly lower result. Listed only because it is the passer from a different detector family; it adds nothing else.

Other stage B findings: **RTMW-x** (A_rtm, A_rtm_sk, B_rtm) has equal trunk presence but a 95th-percentile jitter 2.3 to 2.7 times that of ViTPose-L on Uniandes (0.303 to 0.357 against 0.134 to 0.144) and is slower here (CPU ONNX, 161 to 181 ms). **YOLOv8l-pose keypoints end to end** (A_yp) have lower trunk presence on Uniandes (0.937) and higher jitter (median 0.0458). Neither beats ViTPose-L on these proxies. The cheaper detector C (YOLOv8m-pose at 640, 38 ms) passes the relaxed mark at the detection stage, but its longest Uniandes gap is 19 frames, one short of the limit, and its tracked share is 0.868, so I do not recommend it. BASE is the current pipeline's detector and lock on the same takes.

## Combinations that failed, one line each

The per-detector lines are in "One line per detector config" above (best relaxed-mark candidate or the reason none passed). By rule family, from `combos.csv`:
- **T0 legacy:** all 144 settings sit on a seated-person cluster for the whole Uniandes window (1127 frames); 66 also have gaps over 20.
- **T2 ByteTrack:** 258 of 288 settings sit on the seated cluster in Uniandes (149 of them also have gaps over 20); the other 30 fail by gaps over 20.
- **T1 gated lock, gate 0.25:** fails by sitting on the seated person (several detectors, 1127 frames) or by gaps over 20.
- **Non-pose YOLOv8/11/12 at 1280:** often miss the climber for 21 to 33 frames, a marginal fail (for example YOLO11-l 33, YOLO12-l 26, YOLOv8-l 24).
- **YOLOv8n at 640 (the D-011 choice):** no passing setting; its best relaxed-mark candidate has 3 Uniandes gaps over 20 (longest 982 frames) and Minnesota gaps up to 79 frames.
- **YOLOX:** the cache has no confidence scores, so its rows are not interpretable (see Limits).

## Where this contradicts logged decisions (nothing edited)

- **D-011 (YOLOv8n at 640 as the box source):** on these two takes it is the wrong detector. BASE tracks 0.000 of the Uniandes window and 0.718 of Minnesota; no setting of it passes. YOLOv8l-pose weights at 640 do, at about 7 times the detector time (61 to 65 ms against 8.7 ms).
- **D-024 / D-027 (lock rule and gate 0.25):** with a better detector, gate 0.25 locks the seated person for the whole window; gate 0.5 (or 1.0 on two detectors) does not. This run does not show the lock rule is wrong, but it shows 0.25 is too tight on these takes. Replacing the lock by ByteTrack does worse (D-024 option 5).
- **D-002 (ViTPose-L):** nothing here argues against it. It has the lowest jitter and equal or better trunk presence against RTMW-x and YOLOv8l-pose keypoints. This says nothing about accuracy (D-010).
- **D-030 (20-frame limit):** used as the pass mark; with the recommended combination no window gap exceeds 8.
- **D-008 (fixed camera):** not tested. **Fine-tuning:** not tested, and not needed on this evidence, since pretrained weights keep the climber for the whole window. If misses show up on new takes, a detector fine-tune would be a scope decision for you.

## Limits

- **No ground truth.** A tracker can score 1.000 on the wrong person (the seated person) and pass criteria 1 and 2; criterion 3 only catches this where a stationary cluster was found. A slow drift to another person is invisible to the jump flag, and the previous-skeleton box is the rule most exposed to it.
- **Selection on the test data.** Rule family, gate and detector were picked on the same two takes they are scored on (3024 combinations). Expect worse on new takes. Two takes, one climb each; Minnesota's climb start is unknown; the Uniandes window is the author's observation.
- **The relaxed mark is post hoc.** The pre-registered result is 0 of 3024.
- **The cluster rule is crude** (greedy, 0.3 box heights, 100 frames, conf 0.3). Uniandes yields 7 clusters, probably including non-seated people and objects. Minnesota's single cluster is probably not a seated person.
- **YOLOX (rtmlib) gives no confidence scores** (every box has conf 1.0), so all confidence-based rules (cut-offs, rescue tier, "highest confidence" acquisition) are meaningless for it; ignore its "pass" (YOLOX-m). Confidence scales also differ between YOLO and RT-DETR, so one 0.25/0.5 cut means different things.
- **Run times** are medians per frame on this Mac, one process at a time (MPS for ultralytics and ViTPose, CPU ONNX for RTMW), relative only. In the previous-skeleton run the detector still ran on every frame; skipping it while the skeleton is good was not measured.
- Resuming a previous-skeleton run restarts the skeleton chain from the lock's box; no run here was resumed.
- Only detection, tracking and pose were varied; hold detection and downstream metrics were not run.

## Own clips (step 6)

Chosen combination: A, plain and with the previous-skeleton box, against the current results in `validation/output_full_lock1/` (read only); see the own-clips table above, `own_clips_OWN_A_vitpose.csv` and `own_clips_OWN_A_vitpose_sk.csv` (the table shows the previous-skeleton rows; the plain rows are in the first CSV). All five clips have a box and pose on every frame (the current run misses two frames of IMG_2419), no gap and no switch flag, trunk presence 1.000, and median jitter within 0.0012 torso lengths of the current run on every clip. The own clips cannot show the failure this experiment is about; they only show the change does no harm there.

## Deleted

Model weights not needed any more: `rtdetr-l.pt`, `yolo11{n,s,m,l}.pt`, `yolo12{n,s,m,l}.pt`, `yolov8n-pose.pt`, `yolov8s-pose.pt` (in `~/lab22-data/exp/weights/`), and the YOLOX ONNX models in `~/.cache/rtmlib/`. Kept: `yolov8l-pose.pt`, `yolov8m-pose.pt`, `rtdetr-x.pt` and the RTMW-x ONNX. The box caches (43 MB), tracks, pose outputs and logs are kept in `~/lab22-data/exp/`; the venv `~/venvs/e1-detectors` is kept. Free disk after the run: about 25 GB (30 GB at the start). The project environment was not changed (ViTPose-L ran in it, read only).

## Draft D-entry (text only; DECISIONS.md not edited)

> **D-0xx: Person-box detector, lock gate and previous-skeleton box (proposed; exploratory, post hoc; would supersede the detector part of D-011 and the gate value of D-027).**
> **Decision:** use YOLOv8l-pose weights (person boxes only) at 640 as the upstream box source; keep the D-027 gated lock but raise the gate from 0.25 to 0.5 box heights (size check 1.75, K=10, rescue 0.1 unchanged); ViTPose-L unchanged; optionally use the previous skeleton's extent expanded by 25% as the next frame's box (fall back to the lock's box when fewer than 6 joints are at or above 0.3).
> **Why:** E1 (evaluation/1.5/REPORT.md): YOLOv8n at 640 with D-027 tracks 0.000 of the Uniandes climb window and 0.718 of Minnesota's; the recommended combination tracks 0.980 and 1.000 (1.000 and 1.000 with the skeleton box), longest gap 8 (0), no switch flags, none in the Uniandes cluster. Own clips: no change except two frames of IMG_2419 recovered.
> **Source:** no literature source: engineering heuristic, checked empirically on two takes only, by proxies.
> **Status:** proposed. Not validated: no ground truth; gate chosen on the scored takes; 3036 combinations tried; the pre-registered pass mark was passed by none (0 of 3024) and the relaxed mark is post hoc. Needs the author's clicked labels before any upgrade.
> **Cost:** detector 61 to 65 ms per frame instead of 8.7 ms on this Mac.

## Notes-ready paragraph for docs/DISSERTATION_NOTES.md (not edited, per the task)

E1, 2026-12-23: exploratory, post hoc, not pre-registered. 3036 detector/tracker/pose combinations were scored on two Ego-Exo4D cam03 takes (proxies only, no ground truth) and on five own clips. Plan and pass mark were committed first (9cf1c6f). Under the pre-registered pass mark 0 of 3024 stage A combinations passed; a post hoc relaxed mark (Minnesota cluster criterion dropped) passed 263. Results: `evaluation/1.5/` (`ledger.csv`, `combos.csv`, `stageB.csv`, `own_clips_*.csv`). Any new D-entry is proposed. Cannot show: whether the box is on the climber (no labels), or generalisation beyond two takes and one own-clip gym. References (ultralytics YOLOv8/11/12, RT-DETR, RTMW via rtmlib, ViTPose): not re-verified in this run, not recorded.

## Reproduce

`run_stage_a.py` (caches), `eval_stage_a.py` (replay and metrics), `run_stage_b.py` (tracks and pose), `pose_eval.py`, `run_own.sh` and `own_clips.py eval`, `make_report_tables.py` (tables). `test_e1lib.py` checks the metric and the lock replay on synthetic tracks (the replay equals `person_lock.select_climber_box` on random boxes). Every stage resumes from its caches.
