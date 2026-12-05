#!/bin/bash
# Host tests of the CU and DU code on the sources of the evaluated build, without radio; one arm of the group
# reestablishment runs on the control src/oai/variants/no-requalification.patch.
#   bash run.sh                                   # every group
#   bash run.sh adapter_suite context_binding     # only the named groups
# Needs Linux, gcc with AddressSanitizer and UndefinedBehaviorSanitizer, python3, and the patched tree that
# src/oai/apply.sh writes (EBAR_OAI, default <package>/src/oai/tree).  Writes below EBAR_HOST_WORK (default
# /tmp/ebar_host_tests): work/ (builds) and results/ (one directory of outputs per group, and summary.txt with
# one line per check: the value obtained and the expected value, which is written in this script; for replanning_cost
# it is read from results/replanning_cost/rep1 of the package).
set -u
HT=$(cd "$(dirname "$0")" && pwd)
PKG=$(cd "$HT/../.." && pwd)
SRC=$(cd "${EBAR_OAI:-$PKG/src/oai/tree}" && pwd) || { echo "EBAR_OAI not found; run src/oai/apply.sh first"; exit 2; }
NR=$SRC/openair2/RRC/NR
# The adapter compiles the re-planning module with #include "nr_ebar_room.c".  The groups build copies of the adapter
# in their own directories, so the tree's directory is put on the include path; gcc searches CPATH after every -I
# directory, so no file that a test supplies is replaced.
export CPATH=$NR${CPATH:+:$CPATH}
WORK=${EBAR_HOST_WORK:-/tmp/ebar_host_tests}; W=$WORK/work; OUT=$WORK/results
HA=$HT/harness
[ "$(cd "$WORK" 2>/dev/null && pwd)" = "$HT" ] && { echo "EBAR_HOST_WORK is this directory; the stored results/ would be overwritten"; exit 2; }
mkdir -p "$W" "$OUT"; export TMPDIR=$W
SUM=$OUT/summary.txt; : > "$SUM"
SEL=" ${*:-all} "
want(){ [ "$SEL" = " all " ] || [[ "$SEL" == *" $1 "* ]]; }
CF="-std=gnu11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-misleading-indentation -pthread"
last(){ grep -E "$1" "$2" 2>/dev/null | tail -1 | sed -E "s/.*($1).*/\1/"; }
chk(){ local st=DIFF; [ "$2" = "$3" ] && st=SAME; printf '%-4s %-44s got: %s | expected: %s\n' "$st" "$1" "$2" "$3" | tee -a "$SUM"; }
E1H="nr_ebar_e1x4_glue.h nr_ebar_e1_evidence.h"
grep -q 'cell.version+1!=candidate.version)rc=DL_BAD_VERSION' "$NR/nr_ebar_deadline_oai.c" || { echo "the tree lacks the installation version check"; exit 2; }
gcc --version | head -1; python3 --version

# the handler of the F1 UE Context Modification Response, located by its signature
EBAR_R2_FIRST=$(grep -n '^static void rrc_CU_process_ue_context_modification_response(' "$NR/rrc_gNB.c" | cut -d: -f1)
EBAR_R2_LAST=$(awk -v f="$EBAR_R2_FIRST" 'NR>f && /^}/ {print NR; exit}' "$NR/rrc_gNB.c")
export EBAR_R2_FIRST EBAR_R2_LAST
export EBAR_HOST_OVERLAY=$HA EBAR_ADAPTER_RUNNER=$HA/run_adapter_suite.sh EBAR_GLUE_STUB=$HT/context_binding/glue_stub.c EBAR_TOOLS=$HA
export EBAR_OAI=$SRC EBAR_OAI_SRC=$SRC
unset OAI_EBAR_DL_RESUME_AFTER_RELEASE OAI_EBAR_R_RELEASE_STATE OAI_EBAR_R_T7_FIX OAI_EBAR_R_SC_INSTANCE OAI_EBAR_R_RS_AGE_FLOOR OAI_EBAR_RS_AGEING OAI_EBAR_R_RETIRE OAI_EBAR_E1X_REQUIRE_UP OAI_EBAR_E1X_MODE

# portable package: the drivers with the production files of the tree, and the host with the host edit
P=$W/portable; rm -rf "$P"; cp -a "$HT/portable" "$P"
for f in nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_deadline_oai.c nr_ebar_deadline_oai.h nr_ebar_deadline_rollback_gate.h \
         nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_sc_exchange.h nr_ebar_target_h1_state.c nr_ebar_target_h1_state.h \
         nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h $E1H; do cp "$NR/$f" "$P/stub/$f"; done
cp "$HA/nr_rrc_defs.h" "$HA/host_glue.c" "$P/stub/"
mkdir -p "$P/tests"; cp -a "$NR/tests/adapter" "$P/tests/adapter"
python3 "$HA/host_knobs.py" "$P/tests/adapter/test_nr_ebar_deadline_oai.c" > /dev/null
mut(){ local d=$W/mut/$1; mkdir -p "$d"; cp "$NR/$2" "$d/$2"; python3 "$HA/mutate.py" "$1" "$d/$2" --report "$d/$1.json" >&2 || return 1; echo "$d/$2"; }
G(){ mkdir -p "$OUT/$1"; echo "$OUT/$1"; }

if want adapter_suite; then
  O=$(G adapter_suite); sh "$HA/run_adapter_suite.sh" "$NR" > "$O/adapter_suite.log" 2>&1
  chk adapter_suite "$(last 'checks=[0-9]+ failures=[0-9]+ scenarios=[0-9]+' "$O/adapter_suite.log")" "checks=252 failures=0 scenarios=49"
fi
if want rule_removal; then
  O=$(G rule_removal)
  ( cd "$HT/rule_removal" && EBAR_PORTABLE_DIR=$P python3 build_ablation.py --out "$O" ) > "$O/rule_removal.log" 2>&1
  chk rule_removal "$(python3 -c "import json,sys;v=json.load(open(sys.argv[1]))['variants'];print(' '.join(k+':'+x['lines'][-1] for k,x in v.items()))" "$O/ABLATION_RESULT.json" 2>&1)" \
      "baseline:VARIANT baseline A1_violation=0 A3_violation=0 ABLATE_A1:VARIANT ABLATE_A1 A1_violation=1 A3_violation=0 ABLATE_A3:VARIANT ABLATE_A3 A1_violation=0 A3_violation=1"
fi
if want response_tags; then
  O=$(G response_tags)
  ( cd "$HT/response_tags" && python3 build_and_run.py --out "$O" ) > "$O/response_tags.log" 2>&1
  chk response_tags "$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print('overall_pass=%s failing=%s'%(d['overall_pass'],[c['name'] for c in d['checks'] if not c['pass']]))" "$O/RESULT.json" 2>&1)" "overall_pass=True failing=[]"
fi
if want context_binding; then
  O=$(G context_binding); m=$(mut no-context-binding nr_ebar_deadline_oai.c)
  for arm in with without; do
    d=$W/cb_$arm; rm -rf "$d"; mkdir -p "$d"; F="$NR/nr_ebar_deadline_oai.c"; D="-DLSID_PATCHED -DLSID_V2 -DLSID_V3"
    [ $arm = without ] && { F=$m; D=""; }
    cp -R "$NR/tests/adapter/stub/." "$d/"; cp "$HA/nr_rrc_defs.h" "$HA/host_glue.c" "$d/"
    for f in nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_deadline_oai.h \
             nr_ebar_deadline_rollback_gate.h nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h $E1H; do cp "$NR/$f" "$d/"; done
    cp "$F" "$d/nr_ebar_deadline_oai.c"; cp "$NR/tests/adapter/production_f1_entry.inc" "$d/"
    sed 's/^int main(int argc,char \*\*argv) {/int stock_main(int argc,char **argv) {/' "$NR/tests/adapter/test_nr_ebar_deadline_oai.c" > "$d/test_cb.c"
    cat "$HT/context_binding/lsid_tests.inc" >> "$d/test_cb.c"
    ( cd "$d" && gcc $CF $D -I "$d" -o t test_cb.c nr_ebar_deadline.c nr_ebar_r_claims.c host_glue.c 2> build.err; ./t > run.out 2>&1 )
    cp "$d/run.out" "$O/context_binding_$arm.out"; cp "$d/build.err" "$O/context_binding_$arm.build.err"
  done
  chk context_binding.with "$(last 'LSID checks=[0-9]+ failures=[0-9]+' "$O/context_binding_with.out")" "LSID checks=76 failures=0"
  chk context_binding.without "$(last 'LSID checks=[0-9]+ failures=[0-9]+' "$O/context_binding_without.out")" "LSID checks=28 failures=7"
  chk context_binding.adapter_suite_with "$(last 'ADAPTER_DESTINATION checks=[0-9]+ failures=[0-9]+' "$O/context_binding_with.out")" "ADAPTER_DESTINATION checks=252 failures=0"
  chk context_binding.adapter_suite_without "$(last 'ADAPTER_DESTINATION checks=[0-9]+ failures=[0-9]+' "$O/context_binding_without.out")" "ADAPTER_DESTINATION checks=252 failures=0"
fi
pair(){ # group generator test-source mutated-file production-file define
  local d=$W/$1 O; O=$(G "$1")
  for m in without with; do
    local f=$4 D=""; [ $m = with ] && { f=$5; D=$6; }
    rm -rf "$d/$m"; mkdir -p "$d/$m"; python3 "$2" "$f" "$d/$m" > "$O/${1}_${m}_extract.log" 2>&1 || { echo "extraction failed: $1 $m" | tee -a "$SUM"; return 1; }
    cp "$3" "$d/$m/"
    ( cd "$d/$m" && gcc -std=gnu11 -O1 -g -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -fsanitize=address,undefined \
        -fno-sanitize-recover=undefined $D -I. "$(basename "$3")" -o t 2> build.err; ASAN_OPTIONS=detect_leaks=1 ./t > run.out 2>&1 )
    cp "$d/$m/run.out" "$O/${1}_$m.out"; cp "$d/$m/build.err" "$O/${1}_$m.build.err"
  done
}
if want release_request_check; then
  pair release_request_check "$HT/release_request_check/gen_release_request_host.py" "$HT/release_request_check/test_rel_req.c" \
       "$(mut no-release-request-check rrc_gNB.c)" "$NR/rrc_gNB.c" -DRR1_PATCHED
  O=$OUT/release_request_check
  chk release_request_check.without "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/release_request_check_without.out")" "checks=16 failed=6"
  chk release_request_check.with "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/release_request_check_with.out")" "checks=18 failed=0"
fi
if want release_complete_check; then
  pair release_complete_check "$HT/release_complete_and_dispatch_checks/gen_release_complete_host.py" "$HT/release_complete_and_dispatch_checks/test_rel_cplt.c" \
       "$(mut no-release-complete-check rrc_gNB.c)" "$NR/rrc_gNB.c" -DRC1_PATCHED
  O=$OUT/release_complete_check
  chk release_complete_check.without "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/release_complete_check_without.out")" "checks=20 failed=7"
  chk release_complete_check.with "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/release_complete_check_with.out")" "checks=22 failed=0"
fi
if want dispatch_check; then
  pair dispatch_check "$HT/release_complete_and_dispatch_checks/gen_dispatch_host.py" "$HT/release_complete_and_dispatch_checks/test_ho_trigger.c" \
       "$(mut no-dispatch-refusal rrc_gNB_mobility.c)" "$NR/rrc_gNB_mobility.c" -DND1_PATCHED
  O=$OUT/dispatch_check
  chk dispatch_check.without "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/dispatch_check_without.out")" "checks=9 failed=4"
  chk dispatch_check.with "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/dispatch_check_with.out")" "checks=10 failed=0"
fi
if want release_handling; then
  O=$(G release_handling); d=$W/release_handling; rm -rf "$d"; mkdir -p "$d"; C=$HT/release_handling/harness
  cp -R "$C/stub/." "$d/"
  for f in nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline_rollback_gate.h \
           nr_ebar_deadline_oai.c nr_ebar_deadline_oai.h nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h $E1H; do cp "$NR/$f" "$d/"; done
  cp "$HA/e1_glue_off_release_handling.c" "$d/"; python3 "$C/extract.py" "$NR" "$d/extracted.inc" "$d/extracted.json" > "$O/extract.log" 2>&1
  cp "$C/host.c" "$C/scen.c" "$C/scen_t7.c" "$C/scen_faults.c" "$C/scen_more_faults.c" "$d/"
  ( cd "$d" && gcc $CF -fno-sanitize-recover=undefined -Wno-unused-variable -Wno-unused-but-set-variable -DRELEASE_STATE '-DSCEN_FILE="scen.c"' \
      -I"$d" -o host host.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) > "$O/build.log" 2>&1
  S="t7_nd1_timer t7_query_timer t7_xid_timer t7_drb_timer t7_hoctx_timer t7_nd1_telnet t7_query_telnet t7_xid_telnet
     t7_xid_timer_victim t7_nd1_timer_victim t7_query_telnet_victim t7_xid_sctimer scw_before scw_after dup_reuse dup_noreuse rst0 lostq rv_tgtdup rv_tgtlost rv_scdulost"
  declare -A ENVS=( [off]="" [on]="OAI_EBAR_R_RELEASE_STATE=1" [t7notab]="OAI_EBAR_R_T7_FIX=1" [t7on]="OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1"
                    [sc]="OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1"
                    [floor]="OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_R_RS_AGE_FLOOR=1"
                    [sc_ageing]="OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_RS_AGEING=1"
                    [floor_ageing]="OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_R_RS_AGE_FLOOR=1 OAI_EBAR_RS_AGEING=1" )
  declare -A EXPECT=( [off]="120 checks, 22 failed" [on]="120 checks, 17 failed" [t7notab]="120 checks, 7 failed"
                      [t7on]="120 checks, 4 failed" [sc]="120 checks, 1 failed" [floor]="120 checks, 1 failed"
                      [sc_ageing]="120 checks, 1 failed" [floor_ageing]="120 checks, 1 failed" )
  for mo in off on t7notab t7on sc floor sc_ageing floor_ageing; do
    f=$O/release_handling_$mo.out; : > "$f"
    for s in $S dup_tretshort lostq_tretshort; do
      echo "################ $s  [$mo]" >> "$f"
      env -u OAI_EBAR_R_TRET_MS ASAN_OPTIONS=detect_leaks=0:abort_on_error=0 UBSAN_OPTIONS=print_stacktrace=1 ${ENVS[$mo]} timeout 120 "$d/host" "$s" >> "$f" 2>&1
      echo "exit=$?" >> "$f"
    done
    chk "release_handling.$mo" "$(grep -h '^RESULT' "$f" | grep -v 'scenario=dup_tretshort\|scenario=lostq_tretshort' | sed -E 's/.*checks=([0-9]+) failed=([0-9]+)/\1 \2/' | awk '{c+=$1;g+=$2} END{print c" checks, "g" failed"}')" "${EXPECT[$mo]}"
  done
  for mo in sc floor sc_ageing floor_ageing; do
    exp="checks=7 failed=0"; [ $mo = sc_ageing ] && exp="checks=7 failed=2"   # ageing without the floor: the AMF's second command is sent while the DU serves the first
    chk "release_handling.dup_tretshort.$mo" "$(awk '/^################ dup_tretshort/{f=1} /^################ lostq_tretshort/{f=0} f && /^RESULT/' "$O/release_handling_$mo.out" | head -1 | sed -E 's/.*(checks=[0-9]+ failed=[0-9]+)/\1/')" "$exp"
    chk "release_handling.lostq_tretshort.$mo" "$(awk '/^################ lostq_tretshort/{f=1} f && /^RESULT/' "$O/release_handling_$mo.out" | head -1 | sed -E 's/.*(checks=[0-9]+ failed=[0-9]+)/\1/')" "checks=7 failed=0"
  done
  # further scenarios, each file built into its own host, run with the five switches of the image environment
  IMG="OAI_EBAR_E1_SINGLE=1 OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_R_RS_AGE_FLOOR=1"
  for x in no_ageing target_context target_setup move_before_refresh; do
    cp "$C/scen_$x.c" "$d/"
    ( cd "$d" && gcc $CF -fno-sanitize-recover=undefined -Wno-unused-variable -Wno-unused-but-set-variable -DRELEASE_STATE "-DSCEN_FILE=\"scen_$x.c\"" \
        -I"$d" -o "host_$x" host.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) > "$O/build_$x.log" 2>&1
  done
  img_run(){ # output host scenario [extra switch]
    echo "################ $3  [image switches${4:+ $4}]" >> "$1"
    env -u OAI_EBAR_R_TRET_MS -u OAI_EBAR_RS_AGEING ASAN_OPTIONS=detect_leaks=0:abort_on_error=0 UBSAN_OPTIONS=print_stacktrace=1 $IMG ${4:-} timeout 120 "$d/$2" "$3" >> "$1" 2>&1
    echo "exit=$?" >> "$1"
  }
  tot(){ grep -h '^RESULT' "$1" | sed -E 's/.*checks=([0-9]+) failed=([0-9]+)/\1 \2/' | awk '{n++;c+=$1;g+=$2} END{print n" scenarios, "c" checks, "g" failed"}'; }
  f=$O/release_handling_no_ageing.out; : > "$f"; for s in noage_key noage_amf; do img_run "$f" host_no_ageing $s; done
  chk release_handling.no_ageing "$(tot "$f")" "2 scenarios, 33 checks, 0 failed"
  f=$O/release_handling_ageing.out; : > "$f"; for s in noage_key noage_amf; do img_run "$f" host_no_ageing $s OAI_EBAR_RS_AGEING=1; done
  chk release_handling.ageing "$(tot "$f")" "2 scenarios, 20 checks, 0 failed"
  f=$O/release_handling_target_context.out; : > "$f"
  for s in abandon_ord_tgt_after abandon_ord_tgt_first abandon_ord_tgt_missing complete_ord abandon_task; do img_run "$f" host_target_context $s; done
  chk release_handling.target_context "$(tot "$f")" "5 scenarios, 37 checks, 0 failed"
  f=$O/release_handling_target_setup.out; : > "$f"
  for s in ord_unanswered_at_timeout ord_late_answer ord_late_answer_reused ord_completed ord_reuse_refused ord_epoch_end \
           task_unanswered_at_failure task_late_answer task_completed task_reuse_refused task_epoch_end; do img_run "$f" host_target_setup $s; done
  chk release_handling.target_setup "$(tot "$f")" "11 scenarios, 112 checks, 0 failed"
  f=$O/release_handling_move_before_refresh.out; : > "$f"
  for s in carried_takeover_only carried move_then_takeover move_then_dedicated refused_takeover_only refused \
           second_move_admitted second_move_capacity two_moves move_after_planned_start move_not_completed \
           move_not_completed_late_answer; do img_run "$f" host_move_before_refresh $s; done
  chk release_handling.move_before_refresh "$(tot "$f")" "12 scenarios, 81 checks, 0 failed"
  # re-planning of other UEs' reservations; EBAR_ROOM_TEST_SEAM lets virtual time pass between the decision and the
  # check at the commit instant
  cp "$C/scen_replanning.c" "$d/"
  ( cd "$d" && gcc $CF -fno-sanitize-recover=undefined -Wno-unused-variable -Wno-unused-but-set-variable -DRELEASE_STATE -DEBAR_ROOM_TEST_SEAM \
      '-DSCEN_FILE="scen_replanning.c"' -I"$d" -o host_replanning host.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) > "$O/build_replanning.log" 2>&1
  f=$O/release_handling_replanning.out; : > "$f"
  for s in mk_takeover mk_takeover_off mk_move_first mk_move_first_off mk_ordinary mk_ordinary_off mk_no_plan mk_no_plan_off \
           mk_frozen mk_margin mk_commit_pass mk_commit_elapsed mk_commit_takeover_refused mk_commit_watchdog mk_commit_guard \
           mk_shape_r7_10 mk_shape_d6 mk_shape_ride; do
    echo "################ $s  [image switches]" >> "$f"
    env -u OAI_EBAR_R_TRET_MS -u OAI_EBAR_RS_AGEING -u OAI_EBAR_T_NO_RIDE_UE -u OAI_EBAR_T_NO_RIDE_N -u OAI_EBAR_T_NO_MAKE_ROOM \
        ASAN_OPTIONS=detect_leaks=0:abort_on_error=0 UBSAN_OPTIONS=print_stacktrace=1 $IMG timeout 120 "$d/host_replanning" "$s" >> "$f" 2>&1
    echo "exit=$?" >> "$f"
  done
  chk release_handling.replanning "$(tot "$f")" "18 scenarios, 119 checks, 0 failed"
  # with no plan, the refusal line is the one written with re-planning off (time and session removed)
  rl(){ awk -v s="$1" '$0 ~ "^#+ "s"  " {f=1; next} /^exit=/ {f=0} f && /^  ## line:/' "$f" | sed -E 's/t_ns=[0-9]+ //; s/session=[0-9]+ //'; }
  chk release_handling.replanning_no_plan_line "$( [ -n "$(rl mk_no_plan)" ] && [ "$(rl mk_no_plan)" = "$(rl mk_no_plan_off)" ] && echo same || echo differs)" "same"
  bash "$HT/release_handling/release_state/run_release_state.sh" > "$O/release_state.out" 2>&1
  chk release_handling.release_state "$(last 'checks=[0-9]+ failed=[0-9]+' "$O/release_state.out")" "checks=72 failed=0"
fi
if want install_command; then
  # the parser of the CI command that installs a refresh, built as its CMake test target builds it
  O=$(G install_command)
  gcc -std=gnu11 -Wall -Wextra -Werror -I"$SRC" -o "$W/telnetsrv_ci_parse_test" "$SRC/common/utils/telnetsrv/tests/telnetsrv_ci_parse_test.c" > "$O/build.log" 2>&1 \
    && "$W/telnetsrv_ci_parse_test" > "$O/run.out" 2>&1
  chk install_command "rc=$?" "rc=0"
fi
if want e1_evidence; then
  O=$(G e1_evidence); d=$W/e1; rm -rf "$d"; mkdir -p "$d"; cp "$HT/e1_evidence/test_e1_evidence.c" "$NR/nr_ebar_e1_evidence.c" "$NR/nr_ebar_e1_evidence.h" "$d/"
  { echo "## build"; ( cd "$d" && cc -std=c99 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -o test_e1_evidence test_e1_evidence.c nr_ebar_e1_evidence.c ); echo "build rc=$?"
    echo "## run"; ( cd "$d" && ./test_e1_evidence -v ); echo "run rc=$?"; } > "$O/HOST_TEST_RESULT.txt" 2>&1
  chk e1_evidence "$(last 'SUMMARY cases=[0-9]+ failed=[0-9]+' "$O/HOST_TEST_RESULT.txt")" "SUMMARY cases=27 failed=0"
fi
if want portable; then
  O=$(G portable)
  for s in current_contract release_resume; do
    L=$O/portable_$s.log
    gcc -std=gnu11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -pthread -I "$P/stub" "$P/$s.c" "$P/stub/nr_ebar_deadline.c" \
        "$P/stub/nr_ebar_r_claims.c" "$P/stub/host_glue.c" -o "$W/port_$s" > "$L" 2>&1
    env -u OAI_EBAR_DL_RESUME_AFTER_RELEASE "$W/port_$s" >> "$L" 2>&1
  done
  { echo "record,mode,req,k,c,order,q,target,move_total,sc_total,refusals,phase"; grep '^PHASE,' "$O/portable_current_contract.log"; } > "$O/phase_grid.csv"
  chk portable.current_contract "$(last 'ALL checks=[0-9]+ failures=[0-9]+' "$O/portable_current_contract.log")" "ALL checks=1453 failures=0"
  chk portable.release_resume "$(last 'ALL checks=[0-9]+ failures=[0-9]+' "$O/portable_release_resume.log")" "ALL checks=1475 failures=0"
  chk portable.phase_grid_rows "$(grep -c '^PHASE,' "$O/phase_grid.csv")" "360"
fi
if want core_unit; then
  O=$(G core_unit)
  for v in off on; do
    D=""; [ $v = on ] && D=-DOAI_EBAR_XN_ROLLBACK
    gcc $CF $D -I "$SRC" -I "$NR" -o "$W/core_unit_$v" "$NR/tests/test_nr_ebar_deadline.c" "$NR/nr_ebar_deadline.c" > "$O/core_unit_build_$v.log" 2>&1 \
      && "$W/core_unit_$v" > "$O/core_unit_$v.out" 2>&1
    chk "core_unit.rollback_$v" "$(grep -h -o 'TOTAL [0-9]*' "$O/core_unit_$v.out" | tail -1)/FAIL=$(grep -c '^FAIL ' "$O/core_unit_$v.out")" "TOTAL 77/FAIL=0"
  done
  gcc $CF -I "$SRC" -I "$NR" -o "$W/target_h1" "$NR/tests/rrc_ebar_target_h1_state_test.c" "$NR/nr_ebar_target_h1_state.c" > "$O/target_h1_build.log" 2>&1 \
    && "$W/target_h1" > "$O/target_h1.out" 2>&1; chk target_h1_state "rc=$?" "rc=0"
fi
if want replanning_unit; then
  # the tree's unit test of the re-planning module, plain (-O2 -Werror) and with the sanitizers, and the module alone
  O=$(G replanning_unit)
  gcc -std=gnu11 -O2 -Wall -Wextra -Werror -o "$W/replanning_unit" "$NR/tests/test_nr_ebar_room.c" "$NR/nr_ebar_room.c" "$NR/nr_ebar_deadline.c" > "$O/build.log" 2>&1 \
    && "$W/replanning_unit" > "$O/replanning_unit.out" 2>&1; echo "exit=$?" >> "$O/replanning_unit.out"
  gcc -std=gnu11 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -Wall -Wextra -Werror -o "$W/replanning_unit_san" \
      "$NR/tests/test_nr_ebar_room.c" "$NR/nr_ebar_room.c" "$NR/nr_ebar_deadline.c" > "$O/build_sanitizers.log" 2>&1 \
    && "$W/replanning_unit_san" > "$O/replanning_unit_sanitizers.out" 2>&1; echo "exit=$?" >> "$O/replanning_unit_sanitizers.out"
  env -u CPATH gcc -std=c11 -Wall -Wextra -Werror -c -o "$W/nr_ebar_room.o" "$NR/nr_ebar_room.c" > "$O/build_module_alone.log" 2>&1; echo "exit=$?" >> "$O/build_module_alone.log"
  chk replanning_unit "$(last 'RESULT checks=[0-9]+ failures=[0-9]+' "$O/replanning_unit.out") $(tail -1 "$O/replanning_unit.out")" "RESULT checks=261 failures=0 exit=0"
  chk replanning_unit.sanitizers "$(last 'RESULT checks=[0-9]+ failures=[0-9]+' "$O/replanning_unit_sanitizers.out") $(tail -1 "$O/replanning_unit_sanitizers.out")" "RESULT checks=261 failures=0 exit=0"
  chk replanning_unit.module_alone "$(tail -1 "$O/build_module_alone.log")" "exit=0"
fi
if want containment_witness; then
  O=$(G containment_witness)
  ( cd "$HT/containment_witness" && EBAR_PORTABLE_DIR=$P python3 build_and_run.py --out "$O" ) > "$O/containment_witness.log" 2>&1
  chk containment_witness "$(grep -h -o 'WITNESS checks=[0-9]* failures=[0-9]* OFF_broke=[0-9] ON_broke=[0-9] pass=[0-9]' "$O/WITNESS_RESULT.json" | tail -1)" "WITNESS checks=10 failures=0 OFF_broke=1 ON_broke=0 pass=1"
fi
if want install_window; then
  O=$(G install_window)
  ( cd "$HT/install_window" && python3 build_and_run.py --out "$O" ) > "$O/install_window.log" 2>&1
  python3 -c "
import json,sys
for k,v in json.load(open(sys.argv[1]))['variants'].items():
  print(k,'rc=',v['witness_rc']); [print('  ',l) for l in v['witness_stdout']]; print('  suite:',v['suite_result'])
" "$O/RESULT.json" > "$O/summary.txt" 2>&1
  chk install_window.without "$(grep -A1 '^without_check' "$O/summary.txt" | grep -o 'broken=1 capacity_stop_only=1' | head -1)" "broken=1 capacity_stop_only=1"
  chk install_window.with "$(grep -A1 '^with_check' "$O/summary.txt" | grep -o 'ue1_phase_after_install=not_running' | head -1)" "ue1_phase_after_install=not_running"
  chk install_window.suite_both_variants "$(grep -o 'checks=[0-9]* failures=[0-9]* scenarios=[0-9]*' "$O/summary.txt" | sort | uniq -c | sed -E 's/^ *//')" "2 checks=252 failures=0 scenarios=49"
fi
fb(){ # tag adapter core defines
  local d=$W/directed_$1; rm -rf "$d"; mkdir -p "$d"
  cp -R "$NR/tests/adapter/stub/." "$d/"; cp "$HA/nr_rrc_defs.h" "$HA/host_glue.c" "$EBAR_GLUE_STUB" "$d/"
  for f in nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline.h nr_ebar_deadline_oai.h nr_ebar_deadline_rollback_gate.h \
           nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h $E1H; do cp "$NR/$f" "$d/"; done
  cp "$2" "$d/nr_ebar_deadline_oai.c"; cp "$3" "$d/nr_ebar_deadline.c"
  for f in test_nr_ebar_deadline_oai.c production_f1_entry.inc test_task_containment.c test_time_profile.c test_security_qualification.c; do cp "$NR/tests/adapter/$f" "$d/"; done
  python3 "$HA/add_iw_fixture.py" "$d/test_nr_ebar_deadline_oai.c" > /dev/null; python3 "$HA/host_knobs.py" "$d/test_nr_ebar_deadline_oai.c" > /dev/null
  cp "$HT/directed/directed_tests.c" "$HT/directed/core_accumulate_first.c" "$d/"
  ( cd "$d" && gcc $CF $4 -I "$d" -o fb directed_tests.c nr_ebar_deadline.c nr_ebar_r_claims.c host_glue.c 2> fb.build.err
    ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 ./fb > fb.out 2>&1 )
  cp "$d/fb.out" "$OUT/directed/directed_$1.out"
}
if want directed; then
  O=$(G directed); s(){ last 'scenarios=[0-9]+ checks=[0-9]+ failures=[0-9]+' "$1"; }
  nov=$(mut no-install-version-check nr_ebar_deadline_oai.c); noc=$(mut no-per-ue-containment nr_ebar_deadline.c)
  fb evaluated "$NR/nr_ebar_deadline_oai.c" "$NR/nr_ebar_deadline.c" ""
  fb no_version_check_control "$nov" "$NR/nr_ebar_deadline.c" "-DNO_VERSION_CHECK"
  fb no_version_check "$nov" "$NR/nr_ebar_deadline.c" ""
  fb no_containment "$NR/nr_ebar_deadline_oai.c" "$noc" "-DNO_CONTAINMENT"
  chk directed.evaluated "$(s "$O/directed_evaluated.out")" "scenarios=51 checks=786 failures=0"
  chk directed.no_version_check_control "$(s "$O/directed_no_version_check_control.out")" "scenarios=2 checks=19 failures=0"
  chk directed.no_version_check "$(s "$O/directed_no_version_check.out")" "scenarios=51 checks=786 failures=7"
  chk directed.no_containment "$(s "$O/directed_no_containment.out")" "scenarios=57 checks=874 failures=35"
  d=$W/directed_evaluated
  ( cd "$d" && gcc $CF -I . -o acc core_accumulate_first.c nr_ebar_deadline.c && ./acc > acc.out 2>&1 ); cp "$d/acc.out" "$O/core_accumulate_first.out"
  chk directed.core_accumulate_first "$(s "$O/core_accumulate_first.out")" "scenarios=3 checks=32 failures=0"
  ( cd "$d" && gcc $CF -I . -o tc test_task_containment.c nr_ebar_deadline.c nr_ebar_r_claims.c host_glue.c glue_stub.c && ./tc -v > tc.out 2>&1 ); cp "$d/tc.out" "$O/task_containment.out"
  chk directed.task_containment "$(last 'TASK_CONTAINMENT_ADAPTER cases=[0-9]+ checks=[0-9]+ failures=[0-9]+' "$O/task_containment.out")" "TASK_CONTAINMENT_ADAPTER cases=9 checks=88 failures=0"
  ( cd "$d" && gcc $CF -I . -o tp test_time_profile.c nr_ebar_deadline.c nr_ebar_r_claims.c host_glue.c && ./tp > tp.out 2>&1 ); cp "$d/tp.out" "$O/time_profile.out"
  chk directed.time_profile "$(grep -o 'scenarios=[0-9]* checks=[0-9]* failures=[0-9]*' "$O/time_profile.out" | tail -1)" "scenarios=36 checks=169 failures=0"
fi
if want failure_entry_benchmark; then
  O=$(G failure_entry_benchmark); export EBAR_HOST_WORK=$WORK; rm -rf "$W/benchmark"
  ( cd "$HT/failure_entry_benchmark" && python3 run_benchmark.py --prepare && python3 run_benchmark.py ) > "$O/failure_entry_benchmark.log" 2>&1
  cp "$W/benchmark/"{SUMMARY.json,ENVIRONMENT.json,sanity_accumulation.csv,timed_accumulation.csv} "$O/" 2>/dev/null
  chk failure_entry_benchmark "$(grep -h -o 'BENCHMARK_COMPLETE [0-9]* [0-9]*' "$O/failure_entry_benchmark.log" | tail -1)" "BENCHMARK_COMPLETE 76000 38"
fi
if want scalability; then
  O=$(G scalability); rm -rf "$O/raw"    # run_scalability.sh stops when its output directory exists
  ( cd "$HT/scalability" && EBAR_SCAL_OUT="$O/raw" bash run_scalability.sh final ) > "$O/scalability.log" 2>&1
  chk scalability.unit_test_builds_77_of_77 "$(grep -h '"kind":"unit_test"' "$O/raw/status.jsonl" | grep -c '"pass_lines":77')" "15"
  chk scalability.adapter_suite_all_sizes "$(grep -h '"suite":"test_nr_ebar_deadline_oai"' "$O/raw/status.jsonl" | sed -E 's/.*"last_line":"ADAPTER_DESTINATION ([^"]*)".*/\1/' | sort | uniq -c | sed -E 's/^ *//')" "6 checks=252 failures=0 scenarios=49"
fi
if want replanning_cost; then
  # the check compares the cases and their decisions with results/ of the package
  O=$(G replanning_cost); rm -f "$O"/*.jsonl "$O/ENV.txt"
  bash "$HT/replanning_cost/run_cost.sh" "$O" > "$O/replanning_cost.log" 2>&1
  sig(){ python3 -c "
import json,sys
for l in open(sys.argv[1]):
  d=json.loads(l)
  if 'case' in d: print(d['case'], *[f'{k}={d[k]}' for k in ('outcome','tries','moves','records','bookings') if k in d], end='; ')
  elif 'search_cells' in d: print('search', d['search_cells'], d['refused_for_capacity'], d['largest_set_size'], end='; ')
" "$1" 2>&1; }
  for x in replanning_module adapter_with_rule adapter_without_rule; do
    chk "replanning_cost.$x" "$(sig "$O/$x.jsonl")" "$(sig "$HT/results/replanning_cost/rep1/$x.jsonl")"
  done
fi
# The release-handling host with the re-planning module, for the groups below: rh_prep <dir> <RRC directory>
# copies the stubs, the files of that directory and the RRC bodies extracted from it into <dir>.
rh_prep(){
  local d=$1 nr=$2 C=$HT/release_handling/harness; rm -rf "$d"; mkdir -p "$d"; cp -R "$C/stub/." "$d/"
  for f in nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline_rollback_gate.h \
           nr_ebar_deadline_oai.c nr_ebar_deadline_oai.h nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h \
           $E1H nr_ebar_room.c nr_ebar_room.h; do cp "$nr/$f" "$d/"; done
  cp "$HA/e1_glue_off_release_handling.c" "$C/host.c" "$C/scen_t7.c" "$C/scen_faults.c" "$C/scen_more_faults.c" "$d/"
  python3 "$C/extract.py" "$nr" "$d/extracted.inc" "$d/extracted.json" > "$d/extract.log" 2>&1
}
# a copy of the tree's RRC directory with one control patch of src/oai/variants applied: ctl_nr <name> -> directory
ctl_nr(){
  local c=$W/ctl_$1 VP=$PKG/src/oai/variants/$1.patch; rm -rf "$c"; mkdir -p "$c/openair2/RRC"; cp -R "$NR" "$c/openair2/RRC/"
  for f in $(grep '^+++ b/' "$VP" | sed 's#^+++ b/##'); do mkdir -p "$c/$(dirname "$f")"; [ -e "$c/$f" ] || cp "$SRC/$f" "$c/$f"; done
  ( cd "$c" && git apply --whitespace=nowarn -p1 "$VP" ) >&2 || return 1
  echo "$c/openair2/RRC/NR"
}
RHF="-fno-sanitize-recover=undefined -Wno-unused-variable -Wno-unused-but-set-variable -DRELEASE_STATE -DEBAR_ROOM_TEST_SEAM"
IMG="OAI_EBAR_E1_SINGLE=1 OAI_EBAR_R_RELEASE_STATE=1 OAI_EBAR_R_T7_FIX=1 OAI_EBAR_R_SC_INSTANCE=1 OAI_EBAR_R_RS_AGE_FLOOR=1"
scen_tot(){ grep -h '^RESULT' "$1" | sed -E 's/.*checks=([0-9]+) failed=([0-9]+).*/\1 \2/' | awk '{n++;c+=$1;g+=$2} END{print n" scenarios, "c" checks, "g" failed"}'; }
nonzero(){ grep -c '^exit=[1-9]' "$1"; }
if want reestablishment; then
  # requalification of a waiting refresh after an RRC re-establishment, on the evaluated sources
  # (-DWITH_REQUALIFICATION) and on the control without requalification (variants/no-requalification.patch);
  # the switches of the Xn takeover and of the collection of failures are unset
  O=$(G reestablishment)
  for arm in evaluated no_requalification; do
    nr=$NR; X="-DWITH_REQUALIFICATION"; [ $arm = no_requalification ] && { nr=$(ctl_nr no-requalification 2> "$O/patch.log"); X=""; }
    d=$W/reest_$arm; rh_prep "$d" "$nr"; cp "$HT/release_handling/harness/scen_reestablishment.c" "$d/"
    ( cd "$d" && gcc $CF $RHF $X '-DSCEN_FILE="scen_reestablishment.c"' -I"$d" -o host host.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) > "$O/build_$arm.log" 2>&1
    f=$O/reestablishment_$arm.out; : > "$f"
    for s in reest_dedicated reest_dedicated_other_du reest_unqualified_fenced reest_takeover; do
      echo "################ $s  [image switches]" >> "$f"
      env -u OAI_EBAR_T_NO_MAKE_ROOM -u OAI_EBAR_XN_TAKEOVER -u OAI_EBAR_ARMED_FAILURE_FREE ASAN_OPTIONS=detect_leaks=0:abort_on_error=0 $IMG timeout 120 "$d/host" "$s" >> "$f" 2>&1
      echo "exit=$?" >> "$f"
    done
  done
  chk reestablishment.evaluated "$(scen_tot "$O/reestablishment_evaluated.out"), exit!=0: $(nonzero "$O/reestablishment_evaluated.out")" "4 scenarios, 21 checks, 0 failed, exit!=0: 0"
  chk reestablishment.no_requalification "$(scen_tot "$O/reestablishment_no_requalification.out"), exit!=0: $(nonzero "$O/reestablishment_no_requalification.out")" "4 scenarios, 20 checks, 0 failed, exit!=0: 0"
fi
# The Xn takeover and the collection of failures before authorization: the release-handling host with the hook
# models of add_xn_hooks.py and the two path-switch members that rrc_gNB_path_switch.h adds to the stub.
XN_SCEN="$(for e in refused send_failed expired; do for t in before_admitted before_not_admitted after_admitted late_admitted late_not_admitted past_last_authorize; do printf 'rearm_%s_%s ' $e $t; done; done)
  committed_no_arrival committed_reestablishment confirmed_settlement pair_check_xn pair_check_f1_dedicated pair_check_f1_takeover
  pair_check_serving_cell step_order xn_gate_without_vertical_switch xn_gate_with_vertical_switch ack_not_dispatched
  ack_not_dispatched_path_gone pair_check_unknown pending_reinstall_is_task reinstall_transient settle_by_instance
  expiry_before_core take_refused_rearm n2_trigger_keeps_registry kept_start_refused_reinstall expiry_beyond_jitter
  expiry_tick_late_by_jitter failure_in_expiry_window failed_after_arrival_released failed_after_arrival_retry"
XN_ARMS="step_order committed_reestablishment pair_check_xn ack_not_dispatched"
COL_SCEN="collected_reoffer collected_no_reoffer collected_ue_gone committed_not_collected reported_before_collection"
xn_build(){ # build: normal | arms | small -> $W/xn_<build>/host
  local d=$W/xn_$1 X="-DEBAR_PARTB_HOST_HOOKS"; [ -x "$d/host" ] && return 0
  [ $1 = arms ] && X="$X -DEBAR_PARTB_TEST_ARMS"; [ $1 = small ] && X="$X -DEBAR_MAT_MAX=2 -DEBAR_HOST_SMALL_REGISTRY"
  rh_prep "$d" "$NR"
  python3 - "$d/nr_rrc_defs.h" <<'PY'
import sys; p=sys.argv[1]; t=open(p).read(); a='  bool pending_security_indication_present;\n} nr_test_path_switch_t;'
assert t.count(a)==1; open(p,'w').write(t.replace(a,'  bool pending_security_indication_present;\n  bool xn_source_released;\n  bool xn_source_release_retry;\n} nr_test_path_switch_t;'))
PY
  python3 "$HT/release_handling/harness/add_xn_hooks.py" "$d/host.c" "$d/host_xn.c" > /dev/null; cp "$HT/release_handling/harness/scen_xn_takeover.c" "$d/"
  ( cd "$d" && gcc $CF $RHF $X '-DSCEN_FILE="scen_xn_takeover.c"' -I"$d" -o host host_xn.c nr_ebar_deadline.c nr_ebar_r_claims.c e1_glue_off_release_handling.c ) > "$d/build.log" 2>&1
}
xn_run(){ # output build arm scenarios...
  local f=$1 b=$2 a=$3; shift 3
  for s in "$@"; do
    echo "################ $s" >> "$f"
    env ARM=$a ASAN_OPTIONS=detect_leaks=0:abort_on_error=0 $IMG timeout 120 "$W/xn_$b/host" "$s" >> "$f" 2>&1; echo "exit=$?" >> "$f"
  done
}
if want xn_takeover || want failure_collection; then
  unset OAI_EBAR_XN_TAKEOVER OAI_EBAR_ARMED_FAILURE_FREE OAI_EBAR_XN_VERTICAL_NH OAI_EBAR_XN_PREP_HOLD_MS OAI_EBAR_T_HOLD_DISPATCH_UE OAI_EBAR_T_HOLD_DISPATCH_N
  for b in normal arms small; do xn_build $b; done
fi
if want xn_takeover; then
  O=$(G xn_takeover); for b in normal arms; do cp "$W/xn_$b/build.log" "$O/build_$b.log"; done
  f=$O/xn_takeover.out; : > "$f"; xn_run "$f" normal 0 $XN_SCEN
  chk xn_takeover "$(scen_tot "$f"), exit!=0: $(nonzero "$f")" "43 scenarios, 263 checks, 0 failed, exit!=0: 0"
  f=$O/xn_takeover_arms.out; : > "$f"; xn_run "$f" arms 1 $XN_ARMS
  chk xn_takeover.arms "$(scen_tot "$f"), exit!=0: $(nonzero "$f")" "4 scenarios, 18 checks, 0 failed, exit!=0: 0"
  # OAI_EBAR_XN_VERTICAL_NH has no effect with the takeover: the same sequence of EBAR_DL events with it unset and set
  # (time, session, ticket and the boot line's vertical_switch= field removed)
  f=$O/xn_vertical_switch.out; : > "$f"; n=0; same=0
  norm(){ grep -oE 'EBAR_DL event=[A-Z_0-9]+[^|]*' | sed -E 's/ t_ns=[0-9]+//g; s/ session=[0-9]+//g; s/vertical_switch=[0-9]/vertical_switch=X/; s/ ticket=[0-9]+//'; }
  for s in rearm_refused_before_admitted rearm_send_failed_after_admitted rearm_expired_before_not_admitted committed_no_arrival \
           committed_reestablishment confirmed_settlement pair_check_xn pair_check_f1_takeover step_order ack_not_dispatched ack_not_dispatched_path_gone; do
    a=$(env ARM=0 ASAN_OPTIONS=detect_leaks=0 $IMG "$W/xn_normal/host" "$s" 2>&1 | norm)
    o=$(env ARM=0 ASAN_OPTIONS=detect_leaks=0 $IMG OAI_EBAR_XN_VERTICAL_NH=1 "$W/xn_normal/host" "$s" 2>&1); rc=$?
    b=$(printf '%s\n' "$o" | norm); r1=$(printf '%s\n' "$o" | grep -E '^RESULT' | sed 's/ build=.*checks/ checks/')
    n=$((n+1)); v=different; [ -n "$a" ] && [ "$a" = "$b" ] && { same=$((same+1)); v=same; }
    echo "$s: event sequence unset vs set: $v; with the variable set: $r1 exit=$rc" >> "$f"
  done
  chk xn_takeover.vertical_switch "$same of $n same, $(grep -c 'failed=0 exit=0$' "$f") passed" "11 of 11 same, 11 passed"
fi
if want failure_collection; then
  O=$(G failure_collection); cp "$W/xn_small/build.log" "$O/build_small.log"
  f=$O/failure_collection.out; : > "$f"; xn_run "$f" normal 0 $COL_SCEN; xn_run "$f" small 0 registry_full
  chk failure_collection "$(scen_tot "$f"), exit!=0: $(nonzero "$f")" "6 scenarios, 42 checks, 0 failed, exit!=0: 0"
  f=$O/failure_collection_arms.out; : > "$f"; xn_run "$f" arms 1 committed_not_collected
  chk failure_collection.arms "$(scen_tot "$f"), exit!=0: $(nonzero "$f")" "1 scenarios, 3 checks, 0 failed, exit!=0: 0"
fi
if want xn_answer; then
  # which answers the two Xn answer handlers of the source RRC act on (the tree's rrc_gNB_xnap_answer.h)
  O=$(G xn_answer)
  gcc -std=gnu11 -Wall -Wextra -O1 -I"$NR" -o "$W/xn_answer" "$HT/release_handling/harness/xn_answer_host.c" > "$O/build.log" 2>&1
  f=$O/xn_answer.out; : > "$f"
  for s in tokened_answer_vs_open_f1 tokened_answer_vs_open_n2 untokened_answer_vs_open_takeover other_token_vs_open_takeover \
           own_token_vs_open_takeover untokened_answer_vs_open_plain_xn tokened_answer_vs_open_plain_xn; do
    echo "################ $s" >> "$f"; "$W/xn_answer" "$s" >> "$f" 2>&1; echo "exit=$?" >> "$f"
  done
  chk xn_answer "$(scen_tot "$f"), exit!=0: $(nonzero "$f")" "7 scenarios, 21 checks, 0 failed, exit!=0: 0"
fi
if want du_release_match; then
  # the DU's matching of a UE Context Release Command by both F1AP identifiers: the tree's unit test, plain and with
  # the sanitizers
  O=$(G du_release_match); T=$SRC/openair2/LAYER2/NR_MAC_gNB/tests/test_ebar_du_release_match.c
  gcc -std=gnu11 -Wall -Wextra -Werror -I"$SRC" -o "$W/du_release_match" "$T" > "$O/build.log" 2>&1 && "$W/du_release_match" > "$O/du_release_match.out" 2>&1
  echo "exit=$?" >> "$O/du_release_match.out"
  gcc -std=gnu11 -fsanitize=address,undefined -fno-sanitize-recover=undefined -Wall -Wextra -Werror -I"$SRC" -o "$W/du_release_match_san" "$T" > "$O/build_sanitizers.log" 2>&1 \
    && "$W/du_release_match_san" > "$O/du_release_match_sanitizers.out" 2>&1; echo "exit=$?" >> "$O/du_release_match_sanitizers.out"
  chk du_release_match "$(last 'RESULT checks=[0-9]+ failures=[0-9]+' "$O/du_release_match.out") $(tail -1 "$O/du_release_match.out")" "RESULT checks=9 failures=0 exit=0"
  chk du_release_match.sanitizers "$(last 'RESULT checks=[0-9]+ failures=[0-9]+' "$O/du_release_match_sanitizers.out") $(tail -1 "$O/du_release_match_sanitizers.out")" "RESULT checks=9 failures=0 exit=0"
fi
echo "summary: $SUM"
