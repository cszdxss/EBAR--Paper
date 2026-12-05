#!/bin/bash
# One run on the second RAN implementation.
#   bash run_one.sh <SCENARIO> <label> [--pause-before-s N]
# The run is entered in $EBAR_S2_OUT/STARTED.jsonl before it begins and, when it ends, archived under
# $EBAR_S2_OUT/runs/<tag>/ and entered in $EBAR_S2_OUT/MANIFEST.jsonl, whatever its outcome. A run with a start and no
# end was interrupted. EBAR_S2_OUT defaults to ../out (next to this directory).
# The campaign script passes the plan file, the plan line and the attempt (EBAR_PLAN, EBAR_PLAN_LINE, EBAR_ATTEMPT);
# a run started by hand has none of them.
HERE=$(cd "$(dirname "$0")" && pwd); TB=$(dirname "$HERE")
[ -f "$HERE/local.env" ] && . "$HERE/local.env"
: "${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT (scripts/local.env.example)}"
ROOT=$EBAR_STACK_ROOT
OUTD=${EBAR_S2_OUT:-$TB/out}
LOCK=${EBAR_RADIO_LOCK:-$ROOT/RADIO_LOCK.d}
export EBAR_STACK_ROOT EBAR_S2_ROOT PYTHONDONTWRITEBYTECODE=1
SCEN="$1"; LABEL="$2"; shift 2
OPTS="$*"; PAUSE=0
while [ $# -gt 0 ]; do
  if [ "$1" = "--pause-before-s" ]; then PAUSE=$2; shift 2; else shift; fi
done
mkdir -p $ROOT/run_copy $ROOT/console $ROOT/logs $OUTD/runs
[ "$PAUSE" -gt 0 ] && sleep $PAUSE
until mkdir $LOCK 2>/dev/null; do
  echo "$(date -u +%H:%M:%SZ) radio lock held by: $(cat $LOCK/owner 2>/dev/null); waiting"; sleep 60
done
echo second-stack > $LOCK/owner
release(){ rm -rf $LOCK; echo "$(date -u +%H:%M:%SZ) lock released"; }
trap release EXIT
if docker ps --format '{{.Names}}' | grep -qE '^(ebarxn-|mc-)'; then echo "ABORT: test-bed containers already up"; exit 3; fi
TAG="${SCEN}_${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)"
rm -rf $ROOT/run_copy/testbed
mkdir -p $ROOT/run_copy/testbed
cp -r $TB/*.sh $TB/*.py $TB/configs $ROOT/run_copy/testbed/
T0=$(date -u +%Y-%m-%dT%H:%M:%SZ); LOAD0=$(cut -d' ' -f1-3 /proc/loadavg)
IMG=${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest}
python3 $HERE/record.py start "$OUTD/STARTED.jsonl" "$TAG" "$SCEN" "$LABEL" "$IMG" "$T0" "$OPTS" "$EBAR_PLAN" "$EBAR_PLAN_LINE" "$EBAR_ATTEMPT" "$LOAD0"
echo "$(date -u +%H:%M:%SZ) START $TAG image=$IMG options: $OPTS"
cd $ROOT
timeout 1500 bash $ROOT/run_copy/testbed/run_s2.sh "$SCEN" "$TAG" > $ROOT/console/$TAG.console 2>&1; RC=$?
# nothing of this run may stay up
if docker ps -a --format '{{.Names}}' | grep -q '^mc-'; then
  echo "WARN: second-stack containers left; removing them"
  bash $ROOT/run_copy/testbed/testbed.sh down >/dev/null 2>&1
fi
release; trap - EXIT
A="$OUTD/runs/$TAG"; mkdir -p "$A"
cp -f $ROOT/logs/$TAG/* "$A/" 2>/dev/null; cp -f $ROOT/console/$TAG.console "$A/driver_console.txt"
gzip -f "$A"/*.log 2>/dev/null
T1=$(date -u +%Y-%m-%dT%H:%M:%SZ); LOAD1=$(cut -d' ' -f1-3 /proc/loadavg)
STATUS=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('status'))" "$A/result.json" 2>/dev/null || echo NO_RESULT)
python3 $HERE/record.py end "$OUTD/MANIFEST.jsonl" "$TAG" "$SCEN" "$LABEL" "$IMG" "$T0" "$T1" "$RC" "$STATUS" "$OPTS" "$EBAR_PLAN" "$EBAR_PLAN_LINE" "$EBAR_ATTEMPT" "$LOAD0" "$LOAD1"
echo "$(date -u +%H:%M:%SZ) end of $TAG: exit code $RC, status $STATUS; $(tail -1 $ROOT/console/$TAG.console | cut -c1-160)"
