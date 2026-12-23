#!/bin/sh
# E1 step 6: own-clip re-run of the chosen combination (A = yolov8l-pose boxes at 640 + T1 gated lock g0=0.5 + ViTPose-L,
# plain and with the previous-skeleton box). Resumable: finished units are skipped inside the python scripts.
cd "$(dirname "$0")/../.."
E1=~/venvs/e1-detectors/bin/python
L=~/lab22-data/exp/logs
$E1 evaluation/1.5/own_clips.py cache > $L/own_cache.out 2>&1
$E1 evaluation/1.5/own_clips.py tracks "T1 gated cm=0.25 g0=0.5 s=1.75 c=0.1 N=None acq=conf" > $L/own_tracks.out 2>&1
$E1 evaluation/1.5/own_clips.py pose vitpose > $L/own_pose_vit.out 2>&1
$E1 evaluation/1.5/own_clips.py pose vitpose sk > $L/own_pose_vit_sk.out 2>&1
echo finished >> $L/own_done.txt
