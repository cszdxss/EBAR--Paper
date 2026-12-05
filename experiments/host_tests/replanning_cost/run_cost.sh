#!/bin/bash
# Cost of a handover admission that re-plans reservations of other UEs.
#   bash run_cost.sh [OUT_DIR]          build, then time once (default OUT_DIR $EBAR_HOST_WORK/results/replanning_cost)
#   bash run_cost.sh build BIN_DIR      build the three timing programs into BIN_DIR only
#   bash run_cost.sh time BIN_DIR OUT   time once with the programs in BIN_DIR, into OUT
# Environment: EBAR_OAI (patched tree, default <package>/src/oai/tree), EBAR_HOST_WORK (default /tmp/ebar_host_tests),
# CPU (the logical CPU the timed programs are pinned to, default 2), REPS (timed calls per case, default 20000),
# SEARCH (random cells searched at the compiled bound, default 4000).
# Timed programs: gcc -O2 -march=native (the optimization flags of the evaluated image), no sanitizer; every case
# gets 1,000 unrecorded warm-up calls, then REPS timed calls (a call longer than 0.5 ms: 3 warm-up calls and as many
# timed calls as fit in 2 s, at least 21).
# Writes to OUT:
#   replanning_module.jsonl     ebar_room_admit() alone (bench_replanning.c): the test-bed shapes and cells at the
#                               compiled bound (32 records, 8 bookings), one JSON object per case
#   adapter_with_rule.jsonl     handover admissions through the CU adapter of the tree (scen_bench_admission.c on the
#                               release-handling host)
#   adapter_without_rule.jsonl  the same through the adapter with re-planning removed (without_rule.patch)
#   ENV.txt                     CPU, pinned CPU, compiler, load average before and after
set -u
HERE=$(cd "$(dirname "$0")" && pwd); HT=$(cd "$HERE/.." && pwd); PKG=$(cd "$HT/../.." && pwd)
WORK=${EBAR_HOST_WORK:-/tmp/ebar_host_tests}
CPU=${CPU:-2}; REPS=${REPS:-20000}; SEARCH=${SEARCH:-4000}
IMG="OAI_EBAR_E1_SINGLE=1 OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_R_RS_AGE_FLOOR=1"
TF="-std=gnu11 -O2 -march=native"

build() { # BIN_DIR
  local B=$1 SRC NR C=$HT/release_handling/harness d v
  SRC=$(cd "${EBAR_OAI:-$PKG/src/oai/tree}" && pwd) || { echo "EBAR_OAI not found; run src/oai/apply.sh first"; return 2; }
  NR=$SRC/openair2/RRC/NR
  rm -rf "$B"; mkdir -p "$B/module" "$B/with_rule" "$B/without_rule"
  cp "$NR/nr_ebar_room.c" "$NR/nr_ebar_room.h" "$NR/nr_ebar_deadline.c" "$NR/nr_ebar_deadline.h" "$HERE/bench_replanning.c" "$B/module/"
  ( cd "$B/module" && env -u CPATH gcc $TF -Wall -Wextra -Werror -o bench_replanning bench_replanning.c nr_ebar_room.c nr_ebar_deadline.c ) || { echo "module benchmark: build failed"; return 1; }
  for v in with_rule without_rule; do
    d=$B/$v; cp -R "$C/stub/." "$d/"
    for f in nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline_rollback_gate.h \
             nr_ebar_deadline_oai.c nr_ebar_deadline_oai.h nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h \
             nr_ebar_e1x4_glue.h nr_ebar_e1_evidence.h; do cp "$NR/$f" "$d/"; done
    if [ $v = with_rule ]; then cp "$NR/nr_ebar_room.c" "$NR/nr_ebar_room.h" "$d/"
    else patch -s -p1 -d "$d" < "$HERE/without_rule.patch" || { echo "without_rule.patch does not apply"; return 1; }; fi
    cp "$HT/harness/e1_glue_off_release_handling.c" "$C/host.c" "$C/scen_t7.c" "$C/scen_faults.c" "$C/scen_more_faults.c" "$HERE/scen_bench_admission.c" "$d/"
    python3 "$C/extract.py" "$NR" "$d/extracted.inc" "$d/extracted.json" > "$d/extract.log" 2>&1 || { echo "extract.py failed"; return 1; }
    ( cd "$d" && env -u CPATH gcc $TF -pthread -w -DRELEASE_STATE '-DSCEN_FILE="scen_bench_admission.c"' -I. -o host \
        host.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) || { echo "$v: host build failed"; return 1; }
  done
  echo "flags=$TF" > "$B/BUILD.txt"; gcc --version | head -1 >> "$B/BUILD.txt"
}
timing() { # BIN_DIR OUT
  local B=$1 O=$2 v s
  mkdir -p "$O"
  { echo "date_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"; echo "pinned_cpu=$CPU"
    cat "$B/BUILD.txt"; echo "loadavg_before=$(cut -d' ' -f1-3 /proc/loadavg)"; echo "docker_running=$(docker ps -q 2>/dev/null | wc -l)"; } > "$O/ENV.txt"
  ( cd "$B/module" && taskset -c "$CPU" ./bench_replanning --reps "$REPS" --search "$SEARCH" ) > "$O/replanning_module.jsonl" || { echo "module benchmark failed"; return 1; }
  for v in with_rule without_rule; do
    : > "$O/adapter_$v.jsonl"
    for s in admitted testbed no_plan; do
      ( cd "$B/$v" && env -u OAI_EBAR_T_NO_MAKE_ROOM BENCH_REPS="$REPS" $IMG taskset -c "$CPU" ./host $s ) | grep '^{' >> "$O/adapter_$v.jsonl"
    done
  done
  echo "loadavg_after=$(cut -d' ' -f1-3 /proc/loadavg)" >> "$O/ENV.txt"
}
case "${1:-}" in
  build) build "$2" ;;
  time) timing "$2" "$3" ;;
  *) O=${1:-$WORK/results/replanning_cost}; B=$WORK/work/replanning_cost
     build "$B" || exit 1; timing "$B" "$O" || exit 1
     cat "$O/replanning_module.jsonl" "$O/adapter_with_rule.jsonl" "$O/adapter_without_rule.jsonl" ;;
esac
