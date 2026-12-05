#!/usr/bin/env bash
# run_scalability.sh -- EBAR resource-account scalability study.
#
#   bash run_scalability.sh short     # few repetitions, for trying the script
#   bash run_scalability.sh final     # full run (about 9 minutes)
#   EBAR_SCAL_KEEP=DIR EBAR_SCAL_TIMING=0 bash run_scalability.sh final   # builds and checks only; keeps the
#                                     # timing binaries in DIR (bench_v<N>)
#   bash run_scalability.sh time DIR OUT   # timing only, with the binaries kept in DIR, into OUT
#
# Copies the sources it needs from EBAR_OAI (default: the package's src/oai/tree) into a mktemp directory under
# /tmp, deleted on exit.  Writes only into $EBAR_SCAL_OUT (default: raw_<mode>/ next to this script) and stops
# when that exists.  The modes final and short also need EBAR_HOST_OVERLAY (../harness) and EBAR_GLUE_STUB
# (../context_binding/glue_stub.c); run.sh scalability and timing_session.sh set both and EBAR_SCAL_OUT.
# Builds the core and the adapter's stub-based test host only.  Summary and figure: analyze.py.
set -uo pipefail
MODE=${1:-}
SIZES0=${SIZES:-"32 64 128 256 512 1024"}
if [ "$MODE" = time ]; then   # timing only: the kept binaries, pinned to CPU (default 2)
  BIN=$2; OUTD=$3; mkdir -p "$OUTD" || exit 3
  for N in $SIZES0; do
    t0=$(date +%s); taskset -c "${CPU:-2}" "$BIN/bench_v$N" --bench > "$OUTD/bench_v$N.jsonl" 2> "$OUTD/bench_v$N.err"; rc=$?
    echo "{\"kind\":\"bench_run\",\"N\":$N,\"exit\":$rc,\"wall_s\":$(( $(date +%s)-t0 )),\"cpu\":${CPU:-2}}" >> "$OUTD/status.jsonl"
  done
  exit 0
fi
case "$MODE" in final|short) ;; *) echo "usage: run_scalability.sh final|short | time BINDIR OUTDIR" >&2; exit 64;; esac
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${EBAR_OAI:-$HERE/../../../src/oai/tree}
COMMIT=final
SIZES=${SIZES:-"32 64 128 256 512 1024"}
CPU=${CPU:-2}
RAW=${EBAR_SCAL_OUT:-$HERE/raw_$MODE}
utc(){ date -u +%Y-%m-%dT%H:%M:%SZ; }
log(){ echo "$(utc) [$MODE] $*" >> "$RAW/RUNLOG.txt"; echo "$(utc) [$MODE] $*"; }
status(){ echo "$1" >> "$RAW/status.jsonl"; }

if [ -e "$RAW" ]; then echo "$RAW exists; move it aside first (attempts are never overwritten)" >&2; exit 3; fi
mkdir -p "$RAW"
WORK=$(mktemp -d /tmp/ebar_scal_run_XXXXXX)
cleanup(){ rm -rf "$WORK"; log "deleted $WORK"; }
trap cleanup EXIT
log "start; work=$WORK sizes=[$SIZES] cpu=$CPU"

# ---------------------------------------------------------------- 1. copy the sources (read-only)
mkdir -p "$WORK/src"
FILES="openair2/RRC/NR/nr_ebar_deadline.c openair2/RRC/NR/nr_ebar_deadline.h
 openair2/RRC/NR/nr_ebar_deadline_rollback_gate.h openair2/RRC/NR/tests/test_nr_ebar_deadline.c
 openair2/RRC/NR/nr_ebar_deadline_oai.c openair2/RRC/NR/nr_ebar_deadline_oai.h
 openair2/RRC/NR/nr_ebar_f1_lifecycle.c openair2/RRC/NR/nr_ebar_f1_lifecycle.h
 openair2/RRC/NR/nr_ebar_sc_exchange.h openair2/RRC/NR/tests/adapter openair2/F1AP/f1ap_ebar_mod_queue.h
 openair2/RRC/NR/nr_ebar_r_claims.c openair2/RRC/NR/nr_ebar_r_claims.h openair2/RRC/NR/nr_ebar_release_state.h
 openair2/RRC/NR/nr_ebar_e1x4_glue.h openair2/RRC/NR/nr_ebar_e1_evidence.h"
if ! (cd "$SRC" && cp -R --parents $FILES "$WORK/src/"); then
  log "ABORT: copying the sources from $SRC failed"; exit 4; fi
log "copied the sources of the tree from $SRC"
NR=$WORK/src/openair2/RRC/NR
(cd "$WORK/src" && find . -type f | sort) > "$RAW/inputs.txt"

# ---------------------------------------------------------------- 2. machine
{
  echo "utc: $(utc)"; uname -a | awk '{$2="host"; print}'; echo; lscpu; echo; free -m; echo; gcc --version | head -1
  echo "nproc: $(nproc)"; cat /etc/os-release | head -4
} > "$RAW/machine.txt" 2>&1

# ---------------------------------------------------------------- 3. -D probe on the unmodified header
if gcc -std=gnu11 -Wall -DEBAR_DL_MAX=64 -DEBAR_DL_ORD_MAX=16 -I "$NR" -o "$WORK/probe_define" "$HERE/probe_define.c" 2> "$RAW/define_probe_build.log"; then
  "$WORK/probe_define" > "$RAW/define_probe.jsonl"
else
  echo '{"kind":"define_probe","build_failed":true}' > "$RAW/define_probe.jsonl"
fi
if gcc -std=gnu11 -Werror -DEBAR_DL_MAX=64 -I "$NR" -o "$WORK/probe_define_werror" "$HERE/probe_define.c" 2> "$RAW/define_probe_werror.log"; then w=0; else w=1; fi
status "{\"kind\":\"define_probe_werror\",\"build_fails_with_Werror\":$w}"
log "define probe: $(cat "$RAW/define_probe.jsonl")"

UT_FLAGS="-std=gnu11 -O2 -g -Wall -Wextra"
SAN="-std=gnu11 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer"
ADP="-std=gnu11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-misleading-indentation -pthread"
export ASAN_OPTIONS=detect_leaks=1:halt_on_error=1:verify_asan_link_order=0   # stdbuf preloads libstdbuf (setvbuf only)
export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1

# patch_header <dir> <N> <ORD>: copy the three core files, change only the two #define lines
patch_header(){
  local d=$1 n=$2 ord=$3 c1 c2
  mkdir -p "$d"
  cp "$NR/nr_ebar_deadline.c" "$NR/nr_ebar_deadline.h" "$NR/nr_ebar_deadline_rollback_gate.h" "$d/"
  # the header is stored with CRLF line ends: keep the CR, change only the number
  sed -i -e "s/^#define EBAR_DL_MAX 32\([[:space:]]*\)\$/#define EBAR_DL_MAX $n\1/" \
         -e "s/^#define EBAR_DL_ORD_MAX 8\([[:space:]]*\)\$/#define EBAR_DL_ORD_MAX $ord\1/" "$d/nr_ebar_deadline.h"
  c1=$(grep -cE "^#define EBAR_DL_MAX $n[[:space:]]*\$" "$d/nr_ebar_deadline.h")
  c2=$(grep -cE "^#define EBAR_DL_ORD_MAX $ord[[:space:]]*\$" "$d/nr_ebar_deadline.h")
  if [ "$c1" != 1 ] || [ "$c2" != 1 ] || ! cmp -s "$NR/nr_ebar_deadline.c" "$d/nr_ebar_deadline.c"; then
    log "ABORT: patch check failed $d ($c1 $c2)"; exit 5; fi
}
# ut_run <tag> <incdir> <N> <ORD> <cflags> <default|big stack> <rollback off|on>
# Builds and runs the tree's unit test, unchanged, against the given header copy.
ut_run(){
  local tag=$1 inc=$2 n=$3 ord=$4 cf=$5 stk=$6 rb=$7 def="" exe log rc passes total ff so
  [ "$rb" = on ] && def="-DOAI_EBAR_XN_ROLLBACK"
  exe=$WORK/ut_$tag; log=$RAW/ut_$tag.log
  if gcc $cf $def -I "$inc" -o "$exe" "$NR/tests/test_nr_ebar_deadline.c" "$inc/nr_ebar_deadline.c" 2> "$RAW/ut_build_$tag.log"; then
    if [ "$stk" = big ]; then (ulimit -s 1048576 && stdbuf -oL -eL "$exe") > "$log" 2>&1; rc=$?
    else stdbuf -oL -eL "$exe" > "$log" 2>&1; rc=$?; fi
    passes=$(grep -c '^PASS ' "$log"); total=$(grep -o 'TOTAL [0-9]*' "$log" | cut -d' ' -f2); total=${total:-null}
    ff=$(grep -m1 -o 'test_nr_ebar_deadline.c:[0-9]*: [a-z_0-9]*: Assertion' "$log" | sed 's/: Assertion//')
    so=$(grep -c "stack-overflow" "$log"); ub=$(grep -c "runtime error" "$log")
    status "{\"kind\":\"unit_test\",\"tag\":\"$tag\",\"N\":$n,\"ord_max\":$ord,\"rollback\":\"$rb\",\"cflags\":\"$cf\",\"stack\":\"$stk\",\"build\":\"ok\",\"exit\":$rc,\"pass_lines\":$passes,\"total_line\":$total,\"first_failed_assertion\":\"$ff\",\"asan_stack_overflow_lines\":$so,\"ubsan_runtime_error_lines\":$ub}"
  else
    status "{\"kind\":\"unit_test\",\"tag\":\"$tag\",\"N\":$n,\"ord_max\":$ord,\"rollback\":\"$rb\",\"cflags\":\"$cf\",\"stack\":\"$stk\",\"build\":\"failed\"}"
  fi
}

# ---------------------------------------------------------------- 4. per-size builds + tests
for N in $SIZES; do
  ORD=$((N/4)); V=$WORK/v$N
  patch_header "$V/inc" "$N" "$ORD"
  patch_header "$V/inc8" "$N" 8          # record table raised, ordinary table left at 8
  diff -u --label a/openair2/RRC/NR/nr_ebar_deadline.h --label b/openair2/RRC/NR/nr_ebar_deadline.h "$NR/nr_ebar_deadline.h" "$V/inc/nr_ebar_deadline.h" > "$RAW/header_v$N.diff"; dl=$(grep -c '^[-+][^-+]' "$RAW/header_v$N.diff")
  status "{\"kind\":\"patch\",\"N\":$N,\"ord_max\":$ORD,\"changed_diff_lines\":$dl,\"core_c_identical\":true}"

  # 4a. unmodified unit test, both CMake variants, at ORD=N/4 and at ORD=8; --grid decision table
  ut_run "v${N}_rboff" "$V/inc" "$N" "$ORD" "$UT_FLAGS" default off
  ut_run "v${N}_rbon" "$V/inc" "$N" "$ORD" "$UT_FLAGS" default on
  if [ "$N" != 32 ]; then
    ut_run "v${N}_ord8_rboff" "$V/inc8" "$N" 8 "$UT_FLAGS" default off
    ut_run "v${N}_ord8_rbon" "$V/inc8" "$N" 8 "$UT_FLAGS" default on
  fi
  if [ -x "$WORK/ut_v${N}_rboff" ]; then
    "$WORK/ut_v${N}_rboff" --grid > "$WORK/grid_$N.txt"; gl=$(wc -l < "$WORK/grid_$N.txt")
    [ -f "$WORK/grid_first.txt" ] || cp "$WORK/grid_$N.txt" "$WORK/grid_first.txt"
    same=false; cmp -s "$WORK/grid_$N.txt" "$WORK/grid_first.txt" && same=true
    status "{\"kind\":\"grid\",\"N\":$N,\"lines\":$gl,\"identical_to_first_size\":$same}"
  fi

  # 4b. benchmark harness (timing build: -O2 -march=native as the evaluated image, no sanitizers) and its check mode
  (cd "$V" && gcc -std=gnu11 -O2 -march=native -fstack-usage -Wall -Wextra -I inc -c inc/nr_ebar_deadline.c -o core.o) 2> "$RAW/bench_build_v$N.log"
  gcc -std=gnu11 -O2 -march=native -Wall -Wextra -I "$V/inc" -c "$HERE/bench.c" -o "$V/bench.o" 2>> "$RAW/bench_build_v$N.log"
  gcc -o "$V/bench" "$V/bench.o" "$V/core.o" 2>> "$RAW/bench_build_v$N.log"
  [ -n "${EBAR_SCAL_KEEP:-}" ] && mkdir -p "$EBAR_SCAL_KEEP" && cp "$V/bench" "$EBAR_SCAL_KEEP/bench_v$N"
  cp "$V/core.su" "$RAW/core_v$N.su" 2>/dev/null
  if [ -x "$V/bench" ]; then
    "$V/bench" --check > "$RAW/check_v$N.jsonl" 2> "$RAW/check_v$N.err"; rc=$?
    status "{\"kind\":\"harness_check\",\"N\":$N,\"sanitizer\":false,\"exit\":$rc}"
  else
    status "{\"kind\":\"harness_check\",\"N\":$N,\"build\":\"failed\"}"
  fi

  # 4c. adapter host: the tree's stub-based suites, built as tests/adapter/run.sh builds them
  A=$V/adapter; mkdir -p "$A"; cp -R "$NR/tests/adapter/stub/." "$A/"
  cp "$EBAR_HOST_OVERLAY/nr_rrc_defs.h" "$EBAR_HOST_OVERLAY/host_glue.c" "$EBAR_GLUE_STUB" "$A/"   # final overlay
  cp "$NR/nr_ebar_r_claims.c" "$NR/nr_ebar_r_claims.h" "$NR/nr_ebar_release_state.h" "$NR/nr_ebar_e1x4_glue.h" "$NR/nr_ebar_e1_evidence.h" "$A/"
  cp "$V/inc/nr_ebar_deadline.h" "$V/inc/nr_ebar_deadline.c" "$V/inc/nr_ebar_deadline_rollback_gate.h" \
     "$NR/nr_ebar_f1_lifecycle.c" "$NR/nr_ebar_f1_lifecycle.h" "$NR/nr_ebar_deadline_oai.c" "$NR/nr_ebar_deadline_oai.h" "$A/"
  for T in test_nr_ebar_deadline_oai test_task_containment; do
    X=""; [ "$T" = test_task_containment ] && X="$A/glue_stub.c"
    if gcc $ADP -I "$A" -o "$A/$T" "$NR/tests/adapter/$T.c" "$A/nr_ebar_deadline.c" "$A/nr_ebar_r_claims.c" "$A/host_glue.c" $X 2> "$RAW/adapter_build_${T}_v$N.log"; then
      "$A/$T" > "$RAW/adapter_${T}_v$N.log" 2>&1; rc=$?
      last=$(tail -1 "$RAW/adapter_${T}_v$N.log" | tr -d '"\\' | cut -c1-160)
      status "{\"kind\":\"adapter_suite\",\"suite\":\"$T\",\"N\":$N,\"build\":\"ok\",\"exit\":$rc,\"last_line\":\"$last\"}"
    else
      status "{\"kind\":\"adapter_suite\",\"suite\":\"$T\",\"N\":$N,\"build\":\"failed\"}"
    fi
  done
  # 4d. adapter table census + stack frames (no sanitizer, -O2, -fstack-usage)
  if (cd "$A" && gcc -std=gnu11 -O2 -w -pthread -fstack-usage -I "$A" -I "$NR/tests/adapter" -c "$HERE/probe_adapter.c" -o probe_adapter.o) 2> "$RAW/adapter_probe_build_v$N.log" \
     && gcc -std=gnu11 -O2 -w -pthread -I "$A" -o "$A/probe_adapter" "$A/probe_adapter.o" "$V/core.o" "$A/nr_ebar_r_claims.c" "$A/host_glue.c" 2>> "$RAW/adapter_probe_build_v$N.log"; then
    "$A/probe_adapter" > "$RAW/adapter_sizes_v$N.jsonl" 2>&1
    cp "$A/probe_adapter.su" "$RAW/adapter_v$N.su" 2>/dev/null
  else
    echo "{\"kind\":\"adapter_sizes\",\"N\":$N,\"build_failed\":true}" > "$RAW/adapter_sizes_v$N.jsonl"
  fi
  log "N=$N built; $(tail -n 10 "$RAW/status.jsonl" | tr '\n' ' ' | cut -c1-600)"
done

# ---------------------------------------------------------------- 5. ASan+UBSan at the largest size
NL=${SIZES##* }; ORDL=$((NL/4)); V=$WORK/v$NL; N0=${SIZES%% *}
ut_run "san_v${N0}_rboff" "$WORK/v$N0/inc" "$N0" "$((N0/4))" "$SAN" default off          # control at the smallest size
ut_run "san_v${NL}_rboff" "$V/inc" "$NL" "$ORDL" "$SAN" default off
ut_run "san_v${NL}_rboff_bigstack" "$V/inc" "$NL" "$ORDL" "$SAN" big off
ut_run "san_v${NL}_rbon_bigstack" "$V/inc" "$NL" "$ORDL" "$SAN" big on
ut_run "san_v${NL}_ord8_rboff_bigstack" "$V/inc8" "$NL" 8 "$SAN" big off
ut_run "san_v${NL}_ord8_rbon_bigstack" "$V/inc8" "$NL" 8 "$SAN" big on
if gcc $SAN -I "$V/inc" -o "$V/bench_san" "$HERE/bench.c" "$V/inc/nr_ebar_deadline.c" 2> "$RAW/san_bench_build.log"; then
  "$V/bench_san" --check > "$RAW/san_check_v$NL.jsonl" 2> "$RAW/san_check_v$NL.err"; rc=$?
  status "{\"kind\":\"harness_check\",\"N\":$NL,\"sanitizer\":\"asan+ubsan\",\"exit\":$rc}"
else status "{\"kind\":\"harness_check\",\"N\":$NL,\"sanitizer\":\"asan+ubsan\",\"build\":\"failed\"}"; fi
log "sanitizer stage done: $(tail -n 7 "$RAW/status.jsonl" | tr '\n' ' ')"

# ---------------------------------------------------------------- 6. timing (single thread, pinned)
if [ "$MODE" = short ]; then BARGS="--budget 0.02 --minreps 3 --maxreps 200"; else BARGS=""; fi
[ "${EBAR_SCAL_TIMING:-1}" = 0 ] && SIZES=""
for N in $SIZES; do
  t0=$(date +%s)
  taskset -c "$CPU" "$WORK/v$N/bench" --bench $BARGS > "$RAW/bench_v$N.jsonl" 2> "$RAW/bench_v$N.err"; rc=$?
  status "{\"kind\":\"bench_run\",\"N\":$N,\"exit\":$rc,\"wall_s\":$(( $(date +%s)-t0 )),\"args\":\"$BARGS\",\"cpu\":$CPU}"
  log "bench N=$N exit=$rc wall=$(( $(date +%s)-t0 ))s"
done
log "done"
