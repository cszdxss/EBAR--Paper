#!/bin/bash
# controller.sh <TAG> <DUE seconds> : external decision controller for one UE and one pending key change.
#  ARMED     when the CU logs "stored unused NH" (the Path Switch Acknowledge carried a fresh {NH, NCC}); due = now + DUE.
#  CARRIED   if, before the due time, the CU dispatches an intra-CU handover that takes the NH into use (CU patch):
#            the dedicated procedure is cancelled.
#  DEDICATED at the due time if still armed: the controller orders an intra-cell handover (same PCI), i.e. a key
#            change in the serving cell.
#  DONE      when the CU has logged the vertical derivation and the target routine finished; the controller records
#            the UE Context Release Complete of the source context that follows.
# Writes $EBAR_STACK_ROOT/s2_work/<TAG>/controller.log (times: seconds since the epoch).
HERE="$(cd "$(dirname "$0")" && pwd)"
TAG=$1; DUE=$2
R=${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT}/s2_work/$TAG; L=$R/controller.log
[ -d $R ] || { echo "no run directory for tag $TAG"; exit 2; }
log() { echo "$(date +%s.%N) $*" >> $L; }
: > $L
state=IDLE
t_end=$(( $(date +%s) + 150 ))
while [ $(date +%s) -lt $t_end ]; do
  case $state in
    IDLE)
      if grep -q "stored unused NH" $R/cu.log 2>/dev/null; then
        state=ARMED; due=$(( $(date +%s) + DUE )); log "ARMED due_in=${DUE}s ($(grep -m1 'stored unused NH' $R/cu.log | cut -c1-160))"
      fi ;;
    ARMED)
      if grep -q "key=vertical-from-unused-NH" $R/cu.log 2>/dev/null; then
        state=CARRIED; log "CARRIED by an intra-CU handover before due; dedicated procedure cancelled: $(grep -m1 'key=vertical-from-unused-NH' $R/cu.log | cut -c1-200)"
      elif [ $(date +%s) -ge $due ]; then
        line=$(grep -E "Slot decisions pci=[0-9]+ .*(DL|UL): ue=[0-9]+ (c-)?rnti=0x[0-9a-f]+" $R/du.log | tail -1)
        spci=$(echo "$line" | sed -E 's/.*Slot decisions pci=([0-9]+).*/\1/'); rnti=$(echo "$line" | sed -E 's/.*(c-)?rnti=(0x[0-9a-f]+).*/\2/')
        bash $HERE/testbed.sh cu $TAG "ho $spci $rnti $spci 00101 7" > /dev/null
        state=DEDICATED; log "DUE reached: dedicated intra-cell key change issued (ho $spci $rnti $spci)"
      fi ;;
    CARRIED|DEDICATED)
      if grep -A40 "vertical derivation from unused NH" $R/cu.log 2>/dev/null | grep -q 'Target Routine" finished successfully'; then
        ev=$(grep -A40 "vertical derivation from unused NH" $R/cu.log | grep -m1 "UEContextReleaseComplete" | cut -c1-120)
        log "DONE ($state): $(grep -m1 'vertical derivation from unused NH' $R/cu.log | cut -c1-200)"
        log "evidence: $ev"; exit 0
      fi
      if grep -A40 "vertical derivation from unused NH" $R/cu.log 2>/dev/null | grep -q 'Target Routine" failed'; then
        log "FAILED ($state): NH spent, no re-arm"; exit 1
      fi ;;
  esac
  sleep 0.2
done
log "controller timeout in state $state"
