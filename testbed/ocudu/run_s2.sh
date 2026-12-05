#!/bin/bash
# run_s2.sh <SCENARIO> <TAG> : one run on the second stack. Called by scripts/run_one.sh, which holds the radio lock.
# Bring-up (cell PCI 1 serving, source gNB cell PCI 3 strongest), attach and echo check, the scenario's steps,
# graceful down; then the stored files and result.json in $EBAR_STACK_ROOT/logs/<TAG>/.
# Every scenario first hands the UE over from the source gNB (PCI 3) to cell PCI 1 over Xn, so that the CU holds a
# fresh {NH, NCC} from the Path Switch Request Acknowledge; then:
#   S2_A   switch 0 (upstream key rule): handover to cell PCI 2
#   S2_B   switch 1: intra-cell handover in PCI 1 (key change in the serving cell)
#   S2_C   switch 1: handover to cell PCI 2, which carries the key change
#   S2_EC  switch 1, external controller with due time 30 s; handover to PCI 2 before the due time
#   S2_EB  switch 1, external controller with due time 8 s; no handover, the due time is reached first
# Steps: sleep:<s>  gain:<g0,g1,g2> (downlink gains of PCI 1, 2, 3 in dB)  xho:<pci> (Xn handover ordered at the
# source gNB)  ho:<pci> (handover ordered at the CU)  ctrl:<due s> (start the controller).
HERE="$(cd "$(dirname "$0")" && pwd)"
SCEN=$1; TAG=$2
ROOT=${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT}; : "${EBAR_S2_ROOT:?set EBAR_S2_ROOT}"
W=$ROOT/s2_work/$TAG; L=$ROOT/logs/$TAG
export GNBX=1 CS1=24,24
INITGAIN=-24,-30,-12
PRE="sleep:3 gain:-12,-30,-12 sleep:5 xho:1 sleep:10"
case "$SCEN" in
  S2_A)  SW=0; STEPS="$PRE gain:-12,-12,-80 sleep:5 ho:2 sleep:10" ;;
  S2_B)  SW=1; STEPS="$PRE gain:-12,-30,-80 sleep:5 ho:1 sleep:10" ;;
  S2_C)  SW=1; STEPS="$PRE gain:-12,-12,-80 sleep:5 ho:2 sleep:10" ;;
  S2_EC) SW=1; STEPS="sleep:3 gain:-12,-30,-12 sleep:5 ctrl:30 xho:1 sleep:10 gain:-12,-12,-80 sleep:5 ho:2 sleep:12" ;;
  S2_EB) SW=1; STEPS="sleep:3 gain:-12,-30,-12 sleep:5 ctrl:8 xho:1 sleep:5 gain:-12,-30,-80 sleep:20" ;;
  *) echo "unknown scenario $SCEN"; exit 2 ;;
esac
mkdir -p $W $L; chmod 700 $ROOT/s2_work $W
TB="bash $HERE/testbed.sh"
EV=$W/events.txt; : > $EV
ev() { echo "$(date +%s.%N) $*" >> $EV; }
STATUS=OK; ERR=""
fail() { [ "$STATUS" = OK ] && { STATUS=FAILED; ERR="$1"; }; echo "FAILED: $1"; }
echo "$TAG: $SCEN switch=$SW steps: $STEPS"

ev "up"
if $TB up $TAG $SW $INITGAIN; then
  if $TB attach $TAG 180; then ev "attached"; else fail "UE not attached (no PDU session or no echo reply)"; fi
else
  fail "test bed did not come up"
fi
CPID=""
if [ $STATUS = OK ]; then
  for st in $STEPS; do
    k=${st%%:*}; v=${st#*:}
    case $k in
      sleep) ev "sleep $v"; sleep $v ;;
      gain)  ev "gain $v"; $TB gain $v > /dev/null || { fail "step $st: broker did not answer"; break; } ;;
      ctrl)  ev "controller started due=${v}s after arming"; bash $HERE/controller.sh $TAG $v > /dev/null 2>&1 & CPID=$! ;;
      ho)
        line=$(grep -E "Slot decisions pci=[0-9]+ .*(DL|UL): ue=[0-9]+ (c-)?rnti=0x[0-9a-f]+" $W/du.log | tail -1)
        spci=$(echo "$line" | sed -E 's/.*Slot decisions pci=([0-9]+).*/\1/')
        rnti=$(echo "$line" | sed -E 's/.*(c-)?rnti=(0x[0-9a-f]+).*/\2/')
        [ -n "$line" ] || { fail "step $st: serving cell and RNTI not found in the DU log"; break; }
        ev "ho serving_pci=$spci rnti=$rnti target=$v"
        $TB cu $TAG "ho $spci $rnti $v 00101 7" ;;
      xho)
        rnti=$(grep -oE "c-rnti=0x[0-9a-f]+" $W/gnbx.log | tail -1 | cut -d= -f2)
        [ -n "$rnti" ] || { fail "step $st: RNTI not found in the source gNB log"; break; }
        ev "xn-ho from gNB-X pci=3 rnti=$rnti target=$v"
        $TB gnbx $TAG "ho 3 $rnti $v 00101 7" ;;
      *) fail "unknown step $st"; break ;;
    esac
  done
  [ $STATUS = OK ] && ev "steps done"
fi
if [ -n "$CPID" ]; then
  for i in $(seq 1 75); do kill -0 $CPID 2>/dev/null || break; sleep 0.2; done
  if kill -0 $CPID 2>/dev/null; then kill $CPID 2>/dev/null; ev "controller stopped"; else ev "controller finished"; fi
fi
ev "down"
$TB down || fail "test bed not down"
python3 $HERE/collect.py $W $L $SCEN $TAG $SW $STATUS "$ERR"
