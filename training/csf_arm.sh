#!/bin/bash --login
# One arm of step 0.5.4a (DECISIONS.md D-017b, D-031). Partition, cores, memory,
# time, job name and dependency are given on the sbatch command line
# (training/csf_submit.sh).
# Usage: sbatch [options] csf_arm.sh <run_name> <data_yaml_name> <base_weights> <epochs> <imgsz> <workers>
#SBATCH -G 1
#SBATCH -o logs/%x.%j.out
set -e
NAME=$1 DATA=$2 BASE=$3 EPOCHS=$4 IMGSZ=$5 WORKERS=$6
R=${HOLD_ROOT:-$HOME/scratch/hold_054a}
export YOLO_CONFIG_DIR=$R/yolo_cfg YOLO_OFFLINE=true YOLO_AUTOINSTALL=false MPLCONFIGDIR=$R/mpl
echo "JOB $SLURM_JOB_ID $NAME node=$SLURMD_NODENAME partition=$SLURM_JOB_PARTITION cpus=$SLURM_NTASKS start=$(date -Is)"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader

# A run that diverged or ran out of memory is never retried.
if [ ! -e $R/runs/$NAME.STOPPED ] && [ -f $R/runs/$NAME.status ]; then
    for j in $(awk '$2=="start"{print $3}' $R/runs/$NAME.status); do
        if sacct -j $j -X -n -o State | grep -q OUT_OF_ME; then echo "job $j: out of host memory" > $R/runs/$NAME.STOPPED; fi
    done
fi
if [ -e $R/runs/$NAME.STOPPED ]; then echo "STOPPED arm, not retried: $(cat $R/runs/$NAME.STOPPED)"; exit 0; fi
# Fine-tuning needs its first stage to have finished.
case $BASE in
    */runs/*) if [ ! -e "${BASE%/weights/*}/DONE" ]; then echo "first stage did not finish; nothing to do"; exit 0; fi ;;
esac

# Data on the node's local disk, reached through a path that is the same for
# every job of this arm, so a resumed run finds it where the checkpoint says.
tar -xf $R/data/hold_054a.tar -C $TMPDIR
# HOLD_DELTA (arm BV, D-040): replace the own train photos and the train list by the delta archive
if [ -n "$HOLD_DELTA" ]; then rm -rf $TMPDIR/combined/own/train; tar -xf $R/data/$HOLD_DELTA -C $TMPDIR; fi
mkdir -p $R/link && ln -sfn $TMPDIR/combined $R/link/$NAME
cd $R/weights   # ultralytics' AMP check looks for yolo26n.pt in the working directory
echo "$(date -Is) start $SLURM_JOB_ID" >> $R/runs/$NAME.status
rc=0
$R/env/bin/python -u $R/jobs/train_hold_detector.py --data $R/link/$NAME/$DATA --base-weights $BASE \
    --epochs $EPOCHS --patience $EPOCHS --imgsz $IMGSZ --batch 16 --workers $WORKERS --seed ${HOLD_SEED:-0} --device 0 \
    --project-dir $R/runs --run-name $NAME --auto-resume --no-copy || rc=$?
echo "$(date -Is) end $SLURM_JOB_ID exit=$rc" >> $R/runs/$NAME.status
LOG=$R/logs/$SLURM_JOB_NAME.$SLURM_JOB_ID.out
if [ $rc -ne 0 ] && { [ $rc -eq 137 ] || grep -qE "DIVERGED|NaN persisted|out of memory|OutOfMemoryError" $LOG; }; then
    echo "job $SLURM_JOB_ID exit=$rc: divergence or out of memory, see $LOG" > $R/runs/$NAME.STOPPED
fi
exit $rc
