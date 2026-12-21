#!/bin/bash
# Submit arm BV (DECISIONS.md D-040): arm B's settings (D-017b) on arm B's dataset with the own train photos replaced by hold_bv_delta.tar. Run once on the CSF login
# node from ~/scratch/hold_054a (same environment, weights and job scripts as the 0.5.4a arms). One job and two
# follow-ups that run only if the one before failed and resume from the last checkpoint (at most 2 resubmissions).
# Then one CPU job tests the arm once (evaluate_arms.py --arms BV, only on the own test photos).
set -e
R=$HOME/scratch/hold_054a
cd $R
export HOLD_DELTA=hold_bv_delta.tar
PART=gpuL; IMGSZ=1024; WORKERS=4
BASE=$R/weights/yolov8n-seg.pt
ids="" cond=""
for i in 1 2 3; do
    d=""
    [ $i -gt 1 ] && d=$cond
    j=$(sbatch --parsable -p $PART -n 6 --mem=40G -t 04:00:00 -J hold_bv_$i --export=ALL \
          ${d:+--dependency=$d} --kill-on-invalid-dep=yes \
          jobs/csf_arm.sh bv data_bv.yaml $BASE 100 $IMGSZ $WORKERS)
    cond="${cond:+$cond,}afternotok:$j"
    ids="${ids:+$ids:}$j"
done
EVAL=$(sbatch --parsable --dependency=afterany:$ids -J hold_eval_bv -o logs/%x.%j.out -p multicore_small -n 4 -t 0-1 \
        --export=ALL jobs/csf_eval_bv.sh $IMGSZ)
printf 'BV=%s\nEVAL=%s\n' $ids $EVAL | tee submitted_jobs_bv.txt
