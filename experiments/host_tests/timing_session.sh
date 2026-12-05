#!/bin/bash
# The timing session of the groups scalability and replanning_cost: the timing programs are built once, then run
# three times in a row (repetition r: scalability, then the re-planning cost), each repetition kept in full.
#   bash timing_session.sh build ROOT     build and check (scalability's correctness builds included) into ROOT
#   bash timing_session.sh run ROOT OUT   three repetitions with the programs in ROOT, into OUT/scalability/raw/rep<r>
#                                         and OUT/replanning_cost/rep<r>; OUT/ENV.txt
#   python3 scalability/analyze.py session OUT/scalability/raw      # RESULTS.json (reported values) and the figure
#   python3 replanning_cost/summarize.py OUT/replanning_cost       # REPORTED.json
# Runs of several sessions are put together by placing their rep folders side by side as rep1..repN (scalability
# with the build's files in raw/) and running the same two scripts over them.
# The session is meant for an otherwise idle host: restart the VM after the build, start it when the 1-minute load
# average is below 0.2, with no container running.  Every timed program runs on CPU 2 (CPU to change it).
# Environment: EBAR_OAI (patched tree, default <package>/src/oai/tree).
set -u
HT=$(cd "$(dirname "$0")" && pwd); PKG=$(cd "$HT/../.." && pwd)
SRC=$(cd "${EBAR_OAI:-$PKG/src/oai/tree}" && pwd) || { echo "EBAR_OAI not found"; exit 2; }
export EBAR_OAI=$SRC CPATH=$SRC/openair2/RRC/NR EBAR_HOST_OVERLAY=$HT/harness EBAR_GLUE_STUB=$HT/context_binding/glue_stub.c
export CPU=${CPU:-2}
case "${1:-}" in
build)
  R=$2; mkdir -p "$R" || exit 1
  [ -e "$R/scal_build" ] && { echo "$R/scal_build exists"; exit 3; }
  EBAR_SCAL_KEEP=$R/bin/scalability EBAR_SCAL_TIMING=0 EBAR_SCAL_OUT=$R/scal_build bash "$HT/scalability/run_scalability.sh" final > "$R/scal_build.log" 2>&1 || exit 1
  bash "$HT/replanning_cost/run_cost.sh" build "$R/bin/replanning_cost" > "$R/cost_build.log" 2>&1 || { tail -3 "$R/cost_build.log"; exit 1; }
  ls "$R/bin/scalability" "$R/bin/replanning_cost"
  ;;
run)
  R=$2; O=$3; mkdir -p "$O/scalability/raw" "$O/replanning_cost" || exit 1
  E=$O/ENV.txt
  { echo "cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"; echo "kernel=$(uname -r)"; gcc --version | head -1
    echo "flags=-std=gnu11 -O2 -march=native (timed programs), no sanitizer"; echo "pinned_cpu=$CPU"
    echo "calls=1000 warm-up + 20000 timed per case; above 0.5 ms per call: 3 warm-up + as many as fit in 2 s, at least 21"
    echo "containers_running=$(docker ps -q 2>/dev/null | wc -l)"; } > "$E"
  for r in 1 2 3; do
    echo "rep$r start $(date -u +%H:%M:%SZ) s_since_vm_start=$(cut -d' ' -f1 /proc/uptime) loadavg=$(cut -d' ' -f1-3 /proc/loadavg)" >> "$E"
    bash "$HT/scalability/run_scalability.sh" time "$R/bin/scalability" "$O/scalability/raw/rep$r"
    bash "$HT/replanning_cost/run_cost.sh" time "$R/bin/replanning_cost" "$O/replanning_cost/rep$r"
    echo "rep$r end $(date -u +%H:%M:%SZ) s_since_vm_start=$(cut -d' ' -f1 /proc/uptime) loadavg=$(cut -d' ' -f1-3 /proc/loadavg)" >> "$E"
  done
  cat "$E"
  ;;
*) echo "usage: timing_session.sh build ROOT | run ROOT OUT" >&2; exit 64;;
esac
