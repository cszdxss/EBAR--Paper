#!/bin/bash
# Run the plan line by line.
#   bash campaign.sh [first_line [last_line [norepeat]]]
#   PLAN_FILE=plans/my_plan.tsv (relative to testbed/oai) selects another plan than plans/plan.tsv
# A plan line is scenario <TAB> label [<TAB> options]; options may include --ran-image and --fixture (run_one.sh).
# A line whose run (scenario + label + options, scripts/manifest_key.py) is in the manifest is skipped. Without
# "norepeat", a run with status NOT_SET_UP or SET_UP_NOT_PROTECTED is repeated once with the label suffix "r".
# Stops with the reason when scripts/check_e1_chain.py finds a confirmed key without the evidence of its executor, or
# when the IPsec result is LEAK. DRY_RUN=1 prints what would be done and runs nothing.
HERE=$(cd "$(dirname "$0")" && pwd); D=$(dirname "$HERE")
[ -f "$HERE/local.env" ] && . "$HERE/local.env"
MAN=${MANIFEST_FILE:-$D/MANIFEST.jsonl}; IPS=$D/IPSEC.jsonl
PLANNAME=${PLAN_FILE:-plans/plan.tsv}
PLAN=$D/$PLANNAME
FIRST=${1:-1}; LAST=${2:-999999}
mkdir -p ${EBAR_STACK_ROOT:-/tmp}/console
python3 $HERE/manifest_key.py check $PLAN > /dev/null || { echo "ABORT: the plan has two lines with one identity"; python3 $HERE/manifest_key.py check $PLAN; exit 2; }
images_of_range(){ awk -F'\t' -v a=$FIRST -v b=$LAST 'NR>=a && NR<=b {n=split($3,w," "); r="EVAL"; for(i=1;i<n;i++) if(w[i]=="--ran-image") r=w[i+1]; print r}' $PLAN | sort -u; }
if [ -z "$DRY_RUN" ]; then
  [ "$EBAR_E1_GATE" = 1 ] || { echo "ABORT: EBAR_E1_GATE is not 1 (scripts/local.env)"; exit 2; }
  for I in $(images_of_range); do
    if [ "$I" = EVAL ]; then T=${EBAR_IMAGE:-ebar-ran}; else V="EBAR_IMG_$I"; T=${!V}; fi
    [ -n "$T" ] && docker image inspect "$T" > /dev/null 2>&1 || { echo "ABORT: image $I (${T:-not set in local.env}) not found"; exit 2; }
  done
  docker image inspect "${EBAR_IPSEC_IMAGE:-nicolaka/netshoot:v0.14}" >/dev/null 2>&1 || { echo "ABORT: IPsec helper image not present"; exit 2; }
  # the work root's fixtures must be the stored ones (fixture/RFX*, written by fixture/make_fixture.py), with the IPsec
  # wait and XN_UE_IMAGE for both UE services
  FX=$(cd $D/fixture && ls -d RFX* 2>/dev/null)
  [ -n "$FX" ] || { echo "ABORT: no stored fixture in $D/fixture"; exit 2; }
  for F in $FX; do
    cmp -s $D/fixture/$F/compose.yaml $EBAR_STACK_ROOT/fixture/$F/compose.yaml \
      || { echo "ABORT: the work root's fixture $F differs from the stored one (fixture/make_fixture.py)"; exit 2; }
    [ "$(grep -c 'ebar_ipsec_ready' $EBAR_STACK_ROOT/fixture/$F/compose.yaml 2>/dev/null)" = 8 ] \
      && [ "$(grep -c 'XN_UE_IMAGE' $EBAR_STACK_ROOT/fixture/$F/compose.yaml 2>/dev/null)" = 2 ] \
      || { echo "ABORT: $EBAR_STACK_ROOT/fixture/$F is not the fixture with the IPsec wait and XN_UE_IMAGE (fixture/make_fixture.py)"; exit 2; }
    # every fixture sets the vertical switch at our CU, on unless a control turns it off (PB_XN_VERTICAL=0)
    [ "$(grep -c 'OAI_EBAR_XN_VERTICAL_NH: "${PB_XN_VERTICAL:-1}"' $EBAR_STACK_ROOT/fixture/$F/compose.yaml)" = 1 ] \
      || { echo "ABORT: $F does not set OAI_EBAR_XN_VERTICAL_NH once at our CU (fixture/make_fixture.py)"; exit 2; }
  done
  grep -q 'OAI_EBAR_T_NO_RIDE_UE: "2"' $EBAR_STACK_ROOT/fixture/RFX_NORIDE/compose.yaml \
    && grep -q 'OAI_EBAR_T_NO_RIDE_N: "99"' $EBAR_STACK_ROOT/fixture/RFX_NORIDE99/compose.yaml \
    && grep -q 'OAI_EBAR_T_NO_MAKE_ROOM: "1"' $EBAR_STACK_ROOT/fixture/RFX_NOMKROOM/compose.yaml \
    && grep -q 'OAI_EBAR_T_HOLD_DISPATCH_UE: "2"' $EBAR_STACK_ROOT/fixture/RFX_HOLDDISPATCH/compose.yaml \
    && grep -q 'OAI_EBAR_T_HOLD_DISPATCH_UE: "2"' $EBAR_STACK_ROOT/fixture/RFX_HOLDXN/compose.yaml \
    && grep -q 'OAI_EBAR_T_XN_REFUSE_HO_N: "1"' $EBAR_STACK_ROOT/fixture/RFX_XNREFUSE/compose.yaml \
    && grep -q 'OAI_EBAR_UE_IGNORE_HO_NTH: "2"' $EBAR_STACK_ROOT/fixture/RFX_XNNOARRIVAL/compose.yaml \
    || { echo "ABORT: a fixture lacks its test switch (fixture/make_fixture.py)"; exit 2; }
  docker image inspect "$XN_UE_IMAGE" > /dev/null 2>&1 || { echo "ABORT: XN_UE_IMAGE '${XN_UE_IMAGE}' not found (scripts/local.env)"; exit 2; }
fi
status_of(){ python3 $HERE/manifest_key.py status "$MAN" "$1" "$2" "$3"; }      # exit code 1: not in the manifest
e1_chain(){   # stop when the run just made confirmed a key without the evidence of its executor
  local out; out=$(python3 -B $HERE/check_e1_chain.py "$MAN" "$1" "$2" "$3"); local rc=$?
  if [ $rc -eq 1 ]; then echo "STOP after line $4: $out"; exit 4; fi
  [ $rc -ne 0 ] && echo "   E1 chain not checked: $out"
  return 0
}
ipsec_of(){   # the IPsec result of the run just made (last line of IPSEC.jsonl, if it belongs to that run)
  local v st tag mtag mst
  read -r v st tag <<< "$(tail -1 $IPS 2>/dev/null | python3 -c "import json,sys;d=json.loads(sys.stdin.read());print(d['ipsec_result'],d['status'],d['tag'])" 2>/dev/null)"
  read -r mtag mst <<< "$(tail -1 $MAN | python3 -c "import json,sys;d=json.loads(sys.stdin.read());print(d['tag'],d.get('status'))" 2>/dev/null)"
  [ "$tag" = "$mtag" ] || { v=NO_RECORD; tag=$mtag; }
  echo "   IPsec: ${v:-no result} ($tag)"
  if [ "$v" = LEAK ]; then echo "STOP after line $1: plain SCTP at a CU-CP in $tag (runs/$tag/ipsec.json)"; exit 4; fi
  return 0
}
repeated(){ [ "$1" = NOT_SET_UP ] || [ "$1" = SET_UP_NOT_PROTECTED ]; }
N=0
while IFS=$'\t' read -r S L OPTS; do
  N=$((N+1)); [ $N -lt $FIRST ] && continue; [ $N -gt $LAST ] && break
  if ST=$(status_of "$S" "$L" "$OPTS"); then echo "$(date -u +%H:%M:%SZ) $N $S $L [$OPTS]: already in the manifest ($ST), skipped"; continue; fi
  if [ -n "$DRY_RUN" ]; then echo "$N $S $L [$OPTS]: would run"; continue; fi
  EBAR_PLAN=$PLANNAME EBAR_PLAN_LINE=$N EBAR_ATTEMPT=1 bash $HERE/run_one.sh "$S" "$L" $OPTS > ${EBAR_STACK_ROOT}/console/plan_${L}_${S}.out 2>&1 < /dev/null
  ST=$(status_of "$S" "$L" "$OPTS") || ST="no record"
  echo "$(date -u +%H:%M:%SZ) $N $S $L [$OPTS]: $ST"
  if [ "$ST" = "no record" ]; then tail -3 ${EBAR_STACK_ROOT}/console/plan_${L}_${S}.out | sed 's/^/   /'
  else e1_chain "$S" "$L" "$OPTS" "$N"; ipsec_of "$N"; fi
done < $PLAN
echo "PLAN_SEGMENT_DONE $PLANNAME $FIRST-$LAST"
[ "$3" = "norepeat" ] && exit 0
N=0
while IFS=$'\t' read -r S L OPTS; do
  N=$((N+1)); [ $N -lt $FIRST ] && continue; [ $N -gt $LAST ] && break
  ST=$(status_of "$S" "$L" "$OPTS") || continue
  repeated "$ST" || continue
  status_of "$S" "${L}r" "$OPTS" > /dev/null && continue
  if [ -n "$DRY_RUN" ]; then echo "$N $S ${L}r [$OPTS]: would repeat (status of the first run: $ST)"; continue; fi
  EBAR_PLAN=$PLANNAME EBAR_PLAN_LINE=$N EBAR_ATTEMPT=2 bash $HERE/run_one.sh "$S" "${L}r" $OPTS > ${EBAR_STACK_ROOT}/console/plan_${L}r_${S}.out 2>&1 < /dev/null
  ST2=$(status_of "$S" "${L}r" "$OPTS") || ST2="no record"
  echo "$(date -u +%H:%M:%SZ) repeat $S ${L}r [$OPTS]: $ST2"
  [ "$ST2" = "no record" ] || { e1_chain "$S" "${L}r" "$OPTS" "$N"; ipsec_of "$N"; }
done < $PLAN
echo "REPEATS_DONE $PLANNAME $(date -u +%Y-%m-%dT%H:%M:%SZ)"
