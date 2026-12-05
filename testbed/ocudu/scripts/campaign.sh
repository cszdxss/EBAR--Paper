#!/bin/bash
# Execute the plan in order.
#   bash campaign.sh [first_line [last_line [norepeat]]]
# The plan is the scenario and label columns of experiments/second_stack/plan.tsv (PLAN_SOURCE=<file> selects another
# file with the same columns); it is written as lines scenario <TAB> label <TAB> options to $EBAR_S2_OUT/plan_lines.tsv.
# Identity of a run: scenario + label + options (scripts/manifest_key.py).  A run whose identity is already in
# $EBAR_S2_OUT/MANIFEST.jsonl is skipped, so the script can be started again after an interruption.  Without
# "norepeat", each run of the range that did not complete its procedure is run a second time with the label suffix "r";
# the analysis reads the runs with status OK.  To stop cleanly between two runs: create the file STOP in $EBAR_S2_OUT.
# DRY_RUN=1 prints what would be done and runs nothing.
HERE=$(cd "$(dirname "$0")" && pwd); TB=$(dirname "$HERE")
[ -f "$HERE/local.env" ] && . "$HERE/local.env"
D=${EBAR_S2_OUT:-$TB/out}; export EBAR_S2_OUT=$D
mkdir -p $D
MAN=${MANIFEST_FILE:-$D/MANIFEST.jsonl}
SRCPLAN=${PLAN_SOURCE:-$TB/../../experiments/second_stack/plan.tsv}
PLANNAME=plan_lines.tsv
PLAN=$D/$PLANNAME
tail -n +2 "$SRCPLAN" | awk -F'\t' -v OFS='\t' '{print $2, $3, $7}' > $PLAN
FIRST=${1:-1}; LAST=${2:-999999}
mkdir -p ${EBAR_STACK_ROOT:-/tmp}/console
python3 $HERE/manifest_key.py check $PLAN > /dev/null || { echo "ABORT: the plan has two lines with one identity"; python3 $HERE/manifest_key.py check $PLAN; exit 2; }
status_of(){ python3 $HERE/manifest_key.py status "$MAN" "$1" "$2" "$3"; }      # exit code 1: not in the manifest
N=0; BAD=0
while IFS=$'\t' read -r S L OPTS; do
  N=$((N+1)); [ $N -lt $FIRST ] && continue; [ $N -gt $LAST ] && break
  [ -f $D/STOP ] && { echo "STOP file found before run $N"; exit 0; }
  [ -f $D/HALTED ] && { echo "HALTED file found before run $N: $(cat $D/HALTED)"; exit 4; }
  if ST=$(status_of "$S" "$L" "$OPTS"); then echo "$(date -u +%H:%M:%SZ) $N $S $L [$OPTS]: already in the manifest ($ST), skipped"; continue; fi
  if [ -n "$DRY_RUN" ]; then echo "$N $S $L [$OPTS]: would run"; continue; fi
  EBAR_PLAN=$PLANNAME EBAR_PLAN_LINE=$N EBAR_ATTEMPT=1 bash $HERE/run_one.sh "$S" "$L" $OPTS > ${EBAR_STACK_ROOT}/console/plan_${L}_${S}.out 2>&1 < /dev/null
  ST=$(status_of "$S" "$L" "$OPTS") || ST="no record"
  echo "$(date -u +%H:%M:%SZ) $N $S $L [$OPTS]: $ST"
  # three runs in a row that did not complete their procedure: the test bed is not in order; halt and leave the reason
  if [ "$ST" = "OK" ]; then BAD=0; else BAD=$((BAD+1)); fi
  if [ $BAD -ge 3 ]; then echo "three runs in a row did not complete their procedure; last: line $N $S $L ($ST) at $(date -u +%Y-%m-%dT%H:%M:%SZ)" > $D/HALTED; echo "HALT after line $N"; exit 4; fi
done < $PLAN
echo "PLAN_SEGMENT_DONE $PLANNAME $FIRST-$LAST"
[ "$3" = "norepeat" ] && exit 0
N=0
while IFS=$'\t' read -r S L OPTS; do
  N=$((N+1)); [ $N -lt $FIRST ] && continue; [ $N -gt $LAST ] && break
  [ -f $D/STOP ] && { echo "STOP file found"; exit 0; }
  ST=$(status_of "$S" "$L" "$OPTS") || continue
  [ "$ST" = "OK" ] && continue
  status_of "$S" "${L}r" "$OPTS" > /dev/null && continue
  if [ -n "$DRY_RUN" ]; then echo "$N $S ${L}r [$OPTS]: would repeat (first run: $ST)"; continue; fi
  EBAR_PLAN=$PLANNAME EBAR_PLAN_LINE=$N EBAR_ATTEMPT=2 bash $HERE/run_one.sh "$S" "${L}r" $OPTS > ${EBAR_STACK_ROOT}/console/plan_${L}r_${S}.out 2>&1 < /dev/null
  echo "$(date -u +%H:%M:%SZ) repeat $S ${L}r [$OPTS]: $(status_of "$S" "${L}r" "$OPTS")"
done < $PLAN
echo "REPEATS_DONE $PLANNAME $(date -u +%Y-%m-%dT%H:%M:%SZ)"
