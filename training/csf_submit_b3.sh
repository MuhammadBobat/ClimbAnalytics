#!/bin/bash
# Submit arm B3 (DECISIONS.md D-048): arm B repeated exactly (same data hold_054a.tar / data_b.yaml, same D-017b
# settings, seed 1 via HOLD_SEED), to measure seed variation. Run once on the CSF login node from ~/scratch/hold_054a.
# One job and two resume-on-failure follow-ups; then one CPU test job (evaluate_arms.py --arms B3, own test photos).
set -e
R=$HOME/scratch/hold_054a
cd $R
PART=gpuL; IMGSZ=1024; WORKERS=4
BASE=$R/weights/yolov8n-seg.pt
ids="" cond=""
for i in 1 2 3; do
    d=""
    [ $i -gt 1 ] && d=$cond
    j=$(sbatch --parsable -p $PART -n 6 --mem=40G -t 04:00:00 -J hold_b3_$i --export=ALL,HOLD_SEED=1 \
          ${d:+--dependency=$d} --kill-on-invalid-dep=yes \
          jobs/csf_arm.sh b3 data_b.yaml $BASE 100 $IMGSZ $WORKERS)
    cond="${cond:+$cond,}afternotok:$j"
    ids="${ids:+$ids:}$j"
done
EVAL=$(sbatch --parsable --dependency=afterany:$ids -J hold_eval_b3 -o logs/%x.%j.out -p multicore_small -n 4 -t 0-1 \
        --export=ALL jobs/csf_eval_b3.sh $IMGSZ)
printf 'B3=%s\nEVAL=%s\n' $ids $EVAL | tee submitted_jobs_b3.txt
