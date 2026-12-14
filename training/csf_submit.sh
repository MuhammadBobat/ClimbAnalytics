#!/bin/bash
# Submit the three arms and the test job of step 0.5.4a (DECISIONS.md D-017b,
# D-031). Run once on the CSF login node from ~/scratch/hold_054a.
#
# Each arm has one job and two follow-ups that run only if the one before failed
# and resume from the last checkpoint (at most 2 resubmissions). Two chains run
# side by side (B, then A; C stage 1, then C stage 2), so at most 2 GPUs are used.
set -e
R=$HOME/scratch/hold_054a
cd $R
PART=gpuL; IMGSZ=1024; WORKERS=4
BASE=$R/weights/yolov8n-seg.pt

chain() {  # <name> <data> <base> <epochs> <time> <dependency-of-first-job or "">
    local name=$1 data=$2 base=$3 epochs=$4 limit=$5 dep=$6 ids="" cond="" i j
    for i in 1 2 3; do
        local d=$dep
        [ $i -gt 1 ] && d=$cond
        j=$(sbatch --parsable -p $PART -n 6 --mem=40G -t $limit -J hold_${name}_$i \
              ${d:+--dependency=$d} --kill-on-invalid-dep=yes \
              jobs/csf_arm.sh $name $data $base $epochs $IMGSZ $WORKERS)
        cond="${cond:+$cond,}afternotok:$j"
        ids="${ids:+$ids:}$j"
    done
    echo "$ids"
}

B=$(chain b data_b.yaml $BASE 100 04:00:00 "")
C1=$(chain c1 data_c1.yaml $BASE 100 03:30:00 "")
A=$(chain a data_a.yaml $BASE 2000 02:30:00 afterany:$B)
C2=$(chain c2 data_a.yaml $R/runs/c1/weights/best.pt 2000 02:30:00 afterany:$C1)
EVAL=$(sbatch --parsable --dependency=afterany:$A:$B:$C2 jobs/csf_eval.sh $IMGSZ)
printf 'B=%s\nC1=%s\nA=%s\nC2=%s\nEVAL=%s\n' $B $C1 $A $C2 $EVAL | tee submitted_jobs.txt
