#!/bin/bash
# Submit arm B2 (DECISIONS.md D-042): arm B repeated exactly (same data hold_054a.tar / data_b.yaml, same D-017b
# settings, seed 0), to measure run-to-run variation. Run once on the CSF login node from ~/scratch/hold_054a.
# One job and two resume-on-failure follow-ups; then one CPU test job (evaluate_arms.py --arms B2, own test photos).
set -e
R=$HOME/scratch/hold_054a
cd $R
PART=gpuL; IMGSZ=1024; WORKERS=4
BASE=$R/weights/yolov8n-seg.pt
ids="" cond=""
for i in 1 2 3; do
    d=""
    [ $i -gt 1 ] && d=$cond
    j=$(sbatch --parsable -p $PART -n 6 --mem=40G -t 04:00:00 -J hold_b2_$i --export=ALL \
          ${d:+--dependency=$d} --kill-on-invalid-dep=yes \
          jobs/csf_arm.sh b2 data_b.yaml $BASE 100 $IMGSZ $WORKERS)
    cond="${cond:+$cond,}afternotok:$j"
    ids="${ids:+$ids:}$j"
done
EVAL=$(sbatch --parsable --dependency=afterany:$ids -J hold_eval_b2 -o logs/%x.%j.out -p multicore_small -n 4 -t 0-1 \
        --export=ALL jobs/csf_eval_b2.sh $IMGSZ)
printf 'B2=%s\nEVAL=%s\n' $ids $EVAL | tee submitted_jobs_b2.txt
