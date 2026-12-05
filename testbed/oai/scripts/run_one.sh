#!/bin/bash
# One run on the OpenAirInterface test bed, with F1-C, E1, Xn and N2 inside IPsec.
#   bash run_one.sh <SCENARIO> <label> [options ...]
# Options go to the driver, except:
#   --pause-before-s N     wait N seconds first
#   --ran-image SYMBOL     EVAL (default) = EBAR_IMAGE, any other S = EBAR_IMG_S (scripts/local.env)
#   --fixture NAME         late|setuphold|noride|noride99|nomkroom|reestue|drb2|duci|holddispatch|xnrefuse|xnnoarrival|
#                          holdxn|holdxnue: a fixture $EBAR_STACK_ROOT/fixture/RFX_* (case below) instead of RFX
# Writes runs/<tag>/ (with ipsec.json and ipsec_guard.txt from scripts/ipsec_guard.py), a line in STARTED.jsonl at the
# start and in MANIFEST.jsonl and IPSEC.jsonl at the end. A run with a start and no end was interrupted.
# campaign.sh sets EBAR_PLAN, EBAR_PLAN_LINE and EBAR_ATTEMPT; a run started by hand has none.
# EBAR_E1_GATE=1 (scripts/local.env) turns the E1 completion rule on, as --e1-gate does.
# EBAR_COMPOSE_PROJECT names the compose project (default ebarxn-abc); the container names are fixed (ebarxn-*).
HERE=$(cd "$(dirname "$0")" && pwd); D=$(dirname "$HERE")
[ -f "$HERE/local.env" ] && . "$HERE/local.env"
: "${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT (scripts/local.env.example)}"
ROOT=$EBAR_STACK_ROOT
LOCK=${EBAR_RADIO_LOCK:-$ROOT/RADIO_LOCK.d}
EBAR_RADIO_LIB=${EBAR_RADIO_LIB:-$D/lib}
EBAR_COMPOSE_PROJECT=${EBAR_COMPOSE_PROJECT:-ebarxn-abc}
EBAR_IPSEC_IMAGE=${EBAR_IPSEC_IMAGE:-nicolaka/netshoot:v0.14}
export EBAR_STACK_ROOT EBAR_PRIVATE EBAR_RADIO_LIB EBAR_E1_GATE EBAR_COMPOSE_PROJECT EBAR_IPSEC_IMAGE PYTHONDONTWRITEBYTECODE=1
SCEN="$1"; LABEL="$2"; shift 2
OPTS="$*"; PAUSE=0; ARGS=(); RANIMG=EVAL; FIXT=
while [ $# -gt 0 ]; do
  if [ "$1" = "--pause-before-s" ]; then PAUSE=$2; shift 2
  elif [ "$1" = "--ran-image" ]; then RANIMG=$2; shift 2
  elif [ "$1" = "--fixture" ]; then FIXT=$2; shift 2
  else ARGS+=("$1"); shift; fi
done
if [ "$RANIMG" = EVAL ]; then IMAGE=${EBAR_IMAGE:-ebar-ran}; else V="EBAR_IMG_$RANIMG"; IMAGE=${!V}; fi
if [ -z "$IMAGE" ] || ! docker image inspect "$IMAGE" > /dev/null 2>&1; then
  echo "ABORT: no image for '$RANIMG' (scripts/local.env) or image '$IMAGE' not found; not started"; exit 6
fi
case "$FIXT" in
  "") unset EBAR_FIXTURE_DIR ;;
  late) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_LATE ;;
  setuphold) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_SETUPHOLD ;;
  noride) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_NORIDE ;;         # OAI_EBAR_T_NO_RIDE_UE=2
  noride99) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_NORIDE99 ;;     # and OAI_EBAR_T_NO_RIDE_N=99
  nomkroom) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_NOMKROOM ;;     # OAI_EBAR_T_NO_MAKE_ROOM=1
  reestue) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_REEST_UE ;;      # UE2's CI line
  drb2) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_DRB2 ;;             # UE2's CI line; source DU without same-cell sync
  duci) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_DUCI ;;             # CI line of the three target DUs
  holddispatch) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_HOLDDISPATCH ;;  # OAI_EBAR_T_HOLD_DISPATCH_UE=2
  xnrefuse) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_XNREFUSE ;;     # the other gNB refuses its next Handover Request
  xnnoarrival) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_XNNOARRIVAL ;;  # UE2 ignores its second handover command
  holdxn) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_HOLDXN ;;         # the same hold switch (ARMFAIL_*)
  holdxnue) export EBAR_FIXTURE_DIR=$ROOT/fixture/RFX_HOLDXNUE ;;     # the same and UE2's CI line
  *) echo "ABORT: unknown fixture '$FIXT'"; exit 6 ;;
esac
# both UE services run XN_UE_IMAGE, the evaluated build's RAN image (scripts/local.env)
if [ -z "$XN_UE_IMAGE" ] || ! docker image inspect "$XN_UE_IMAGE" > /dev/null 2>&1; then
  echo "ABORT: XN_UE_IMAGE '${XN_UE_IMAGE}' not set or not found (scripts/local.env); not started"; exit 6
fi
export XN_UE_IMAGE
mkdir -p $ROOT/run_copy $ROOT/console $ROOT/logs $ROOT/ipsec $D/runs
[ "$PAUSE" -gt 0 ] && sleep $PAUSE
until mkdir $LOCK 2>/dev/null; do
  echo "$(date -u +%H:%M:%SZ) radio lock held by: $(cat $LOCK/owner 2>/dev/null); waiting"; sleep 60
done
echo run_one > $LOCK/owner
release(){ rm -rf $LOCK; echo "$(date -u +%H:%M:%SZ) lock released"; }
trap release EXIT
if docker ps --format '{{.Names}}' | grep -qE '^ebarxn-'; then echo "ABORT: test-bed containers already up"; exit 3; fi
# helpers left by an interrupted run (names ebarp-*, started only by ipsec_guard.py)
for c in $(docker ps -a --format '{{.Names}}' | grep '^ebarp-'); do echo "WARN: removing leftover IPsec helper $c"; docker rm -f "$c" >/dev/null 2>&1; done
TAG="${SCEN}_${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)"
# the driver, the library and the gNB configuration are copied to the native work root for the run (the test bed may
# live on a Windows path); the driver imports the copied library, whose fixture/conf is the copied configuration
rm -rf $ROOT/run_copy/driver $ROOT/run_copy/lib $ROOT/run_copy/fixture
cp -r $D/driver $D/lib $ROOT/run_copy/; mkdir -p $ROOT/run_copy/fixture; cp -r $D/fixture/conf $ROOT/run_copy/fixture/
export EBAR_RADIO_LIB=$ROOT/run_copy/lib
T0=$(date -u +%Y-%m-%dT%H:%M:%SZ); LOAD0=$(cut -d' ' -f1-3 /proc/loadavg)
IMG=$IMAGE
python3 $HERE/record.py start "$D/STARTED.jsonl" "$TAG" "$SCEN" "$LABEL" "$IMG" "$T0" "$OPTS" "$EBAR_PLAN" "$EBAR_PLAN_LINE" "$EBAR_ATTEMPT" "$LOAD0"
echo "$(date -u +%H:%M:%SZ) START $TAG image=$IMG options: $OPTS"
cd $ROOT
# the guard follows the docker events before the driver starts; without it the run is not started
G=$ROOT/ipsec/$TAG; mkdir -p $G
python3 -B $HERE/ipsec_guard.py "$TAG" "$G" > $ROOT/console/$TAG.ipsec 2>&1 &
GPID=$!
for i in $(seq 1 150); do [ -f $G/READY ] && break; kill -0 $GPID 2>/dev/null || break; sleep 0.2; done
if [ -f $G/READY ]; then
  timeout 1500 python3 $ROOT/run_copy/driver/e2e_driver.py --scenario "$SCEN" --image "$IMG" --tag "$TAG" "${ARGS[@]}" > $ROOT/console/$TAG.console 2>&1; RC=$?
else
  echo "IPsec guard not ready; the driver is not started" > $ROOT/console/$TAG.console; RC=5
fi
# nothing of this run may stay up: bring down the compose project of the staged fixture
if docker ps -a --format '{{.Names}}' | grep -q '^ebarxn-'; then
  echo "WARN: containers left; compose down"
  docker compose -p "$EBAR_COMPOSE_PROJECT" -f $ROOT/_scratch/execute/fixture/RFX/compose.yaml --profile evidence down --volumes --remove-orphans --timeout 10 >/dev/null 2>&1
fi
# stop the guard: it reads the counters from the namespaces its helpers still hold, then removes the helpers
touch $G/STOP
for i in $(seq 1 600); do kill -0 $GPID 2>/dev/null || break; sleep 0.2; done
if kill -0 $GPID 2>/dev/null; then echo "WARN: IPsec guard still running after 120 s; terminating it"; kill -TERM $GPID; sleep 20; kill -0 $GPID 2>/dev/null && kill -KILL $GPID; fi
wait $GPID 2>/dev/null
for c in $(docker ps -a --format '{{.Names}}' | grep '^ebarp-'); do docker rm -f "$c" >/dev/null 2>&1; done
release; trap - EXIT
A="$D/runs/$TAG"; mkdir -p "$A"
cp -f $ROOT/logs/$TAG/* "$A/" 2>/dev/null; cp -f $ROOT/console/$TAG.console "$A/driver_console.txt"
# the guard's record and console
cp -f $G/ipsec.json "$A/ipsec.json" 2>/dev/null; cp -f $ROOT/console/$TAG.ipsec "$A/ipsec_guard.txt" 2>/dev/null
IPRES=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('verdict'))" "$A/ipsec.json" 2>/dev/null || echo NO_RECORD)
gzip -f "$A"/*.log 2>/dev/null
T1=$(date -u +%Y-%m-%dT%H:%M:%SZ); LOAD1=$(cut -d' ' -f1-3 /proc/loadavg)
STATUS=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('status'))" "$A/result.json" 2>/dev/null || echo NO_RESULT)
# Counting rule (README.md):
#   OK                    set_up: true (written by the driver when the tested phase begins) and every pair protected
#   SET_UP_NOT_PROTECTED  set up, IPsec result not PROTECTED (UNVERIFIED, NO_RECORD); campaign.sh runs the line again
#   NOT_SET_UP            moved to not_set_up/ (reason: result.json set_up_reason); campaign.sh runs the line again
# After the time-out (exit 124) the driver's result.json from the set-up instant stays and gets driver_ended_by_timeout.
DRV_STATUS=$STATUS
if [ "$RC" = 124 ] && [ -f "$A/result.json" ]; then
  python3 -c "import json,sys;p=sys.argv[1];r=json.load(open(p));r['driver_ended_by_timeout']=True;r.setdefault('status','INCOMPLETE');json.dump(r,open(p,'w'),indent=2,default=str)" "$A/result.json"
fi
SETUP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('set_up') is True)" "$A/result.json" 2>/dev/null || echo False)
if [ "$SETUP" = True ] && [ "$IPRES" = PROTECTED ]; then STATUS=OK
elif [ "$SETUP" = True ]; then STATUS=SET_UP_NOT_PROTECTED
else STATUS=NOT_SET_UP; mkdir -p "$D/not_set_up"; mv "$A" "$D/not_set_up/$TAG"; A="$D/not_set_up/$TAG"; fi
echo "driver status $DRV_STATUS, set up $SETUP, IPsec $IPRES, driver exit $RC" > "$A/counting.txt"
python3 $HERE/record.py end "$D/MANIFEST.jsonl" "$TAG" "$SCEN" "$LABEL" "$IMG" "$T0" "$T1" "$RC" "$STATUS" "$OPTS" "$EBAR_PLAN" "$EBAR_PLAN_LINE" "$EBAR_ATTEMPT" "$LOAD0" "$LOAD1"
python3 -c "import json,sys;print(json.dumps(dict(zip(('tag','status','ipsec_result','plan_line','attempt'),sys.argv[1:]))))" "$TAG" "$STATUS" "$IPRES" "$EBAR_PLAN_LINE" "$EBAR_ATTEMPT" >> "$D/IPSEC.jsonl"
echo "$(date -u +%H:%M:%SZ) end of $TAG: exit code $RC, status $STATUS, IPsec $IPRES; $(tail -1 $ROOT/console/$TAG.console | cut -c1-160)"
