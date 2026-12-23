## Counts

- Stage A: 36 detector configs x 84 tracking-rule settings = 3024 combinations (each scored on both takes).
- Pre-registered pass mark (all three criteria, both takes): **0 of 3024 pass.**
- Post hoc relaxed mark (criteria 1-3 on Uniandes; criteria 1-2 on Minnesota, see report): 263 of 3024 pass.

Combinations failing each criterion (a combination can fail several): m_gap=1044, m_seat=3014, u_gap=1644, u_seat=1894, u_sw=49

Post hoc relaxed passers by tracking-rule family (T0 legacy, T1 gated lock, T2 ByteTrack): T0: 0 of 144, T1: 263 of 2592, T2: 0 of 288

## Pre-stated fallback ranking (criteria passed, then coverage, then run time): top 6

| detector | rule | criteria passed | cov Uniandes | cov Minnesota | Uniandes seated frames | Minnesota seated frames | det ms |
|---|---|---|---|---|---|---|---|
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=None acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=30 acq=conf | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=30 acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.25 s=1.75 c=0.1 N=90 acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=tall | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |
| yolov8npose_640 | T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=30 acq=conf | 2 | 1.000 | 1.000 | 1127 | 249 | 9.8 |

## One line per detector config (post hoc relaxed mark)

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

## Stage B (pose on the tracked boxes; both takes; window frames)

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

## Own clips (whole clip = window; current = validation/output_full_lock1)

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

## Clusters
- clusters_uniandes.csv: 7 cluster(s)
- clusters_minnesota.csv: 1 cluster(s)
