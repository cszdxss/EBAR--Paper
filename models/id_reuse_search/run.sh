#!/bin/bash
# Build the checker and run every configuration, without and with the Release Complete check.
# Raw outputs: runs/without_release_complete_check/<name>.txt (17 configurations, RC1=0) and
# runs/with_release_complete_check/<name>.txt (12 configurations, RC1=1); one summary line per run
# in SUMMARY.txt of each directory.  The raw outputs replace the stored ones (run a copy to keep them); a run of
# one configuration appends its line to the SUMMARY.txt files.
#   usage (Linux, gcc):  bash run.sh               # all configurations
#                        bash run.sh A4_strict     # one configuration by name (both series)
set -u
M="$(cd "$(dirname "$0")" && pwd)"
cd "$M" || exit 1
BIN=$(mktemp)
gcc -O2 -Wall -Wextra -Wno-misleading-indentation -o "$BIN" reuse_check.c || { echo "build failed"; exit 1; }
TMO=${TMO:-5400}
STRICT="DUREUSE=0 BEGIN_AFTER_REL=0"

WITHOUT=(
 "A1_default                       MAXFAIL=1"
 "A2_no_du_id_reuse                MAXFAIL=1 DUREUSE=0"
 "A3_no_begin_after_rel            MAXFAIL=1 BEGIN_AFTER_REL=0"
 "A4_strict                        MAXFAIL=1 $STRICT"
 "A5_strict_single_path            MAXFAIL=1 $STRICT OTHERPATH=0"
 "A6_default_no_failure            MAXFAIL=0"
 "A7_strict_ngap_by_object         MAXFAIL=1 $STRICT NGAPNUM=0"
 "N1_without_release_request_check MAXFAIL=1 $STRICT RR1=0"
 "N2_crel_ignores_du_id            MAXFAIL=1 $STRICT MUT_CREL_NODU=1"
 "N3_crel_checks_holder            MAXFAIL=1 $STRICT MUT_CREL_HOLDER=1"
 "N4_settle_at_setup               MAXFAIL=1 $STRICT MUT_SETTLE_AT_SETUP=1"
 "B1_strict_assoc_number_reused    MAXFAIL=1 $STRICT AR=1"
 "B3_strict_two_failures           MAXFAIL=2 $STRICT OTHERPATH=0"
 "N5_ack_without_match             MAXFAIL=2 $STRICT OTHERPATH=0 MUT_ACK_ANY=1"
 "B2_strict_unordered              MAXFAIL=1 $STRICT OTHERPATH=0 ORD=0"
 "B5_ordered_du_id_reuse           MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0"
 "B4_unordered_du_id_reuse         MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0"
)
WITH=(
 "A1_default                       MAXFAIL=1"
 "A2_no_du_id_reuse                MAXFAIL=1 DUREUSE=0"
 "A3_no_begin_after_rel            MAXFAIL=1 BEGIN_AFTER_REL=0"
 "A4_strict                        MAXFAIL=1 $STRICT"
 "A5_strict_single_path            MAXFAIL=1 $STRICT OTHERPATH=0"
 "A6_default_no_failure            MAXFAIL=0"
 "A7_strict_ngap_by_object         MAXFAIL=1 $STRICT NGAPNUM=0"
 "B1_strict_assoc_number_reused    MAXFAIL=1 $STRICT AR=1"
 "B3_strict_two_failures           MAXFAIL=2 $STRICT OTHERPATH=0"
 "B2_strict_unordered              MAXFAIL=1 $STRICT OTHERPATH=0 ORD=0"
 "B5_ordered_du_id_reuse           MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0"
 "B4_unordered_du_id_reuse         MAXFAIL=1 BEGIN_AFTER_REL=0 OTHERPATH=0 ORD=0"
)
ONLY=${1:-}

series() {  # directory, RC1 value, configurations...
  dir=$1; rc=$2; shift 2
  mkdir -p "$dir"
  [ -z "$ONLY" ] && : > "$dir/SUMMARY.txt"
  for c in "$@"; do
    name=${c%% *}; params="$(echo ${c#* }) RC1=$rc"
    if [ -n "$ONLY" ] && [ "$ONLY" != "$name" ]; then continue; fi
    out="$dir/$name.txt"
    { echo "# reuse of the CU UE identifier -- configuration $name"
      echo "# command: ./reuse_check $params TRACES=1 QTRACES=1"; } > "$out"
    /usr/bin/time -f "# elapsed=%es maxrss=%MkB" timeout "$TMO" "$BIN" $params TRACES=1 QTRACES=1 >> "$out" 2>&1
    rcode=$?
    echo "# exit=$rcode" >> "$out"
    printf "%-34s exit=%d | %s | %s\n" "$name" "$rcode" "$(grep -m1 '^search:' "$out" | cut -d' ' -f2-4)" \
      "$(grep -m1 '^result:' "$out" | sed 's/ *\[counts.*//')" | tee -a "$dir/SUMMARY.txt"
  done
}
series runs/without_release_complete_check 0 "${WITHOUT[@]}"
series runs/with_release_complete_check 1 "${WITH[@]}"
rm -f "$BIN"
