#!/bin/sh
# Adapter suite build with the release table and E1 glue linked.  Usage: sh run_adapter_suite.sh <openair2/RRC/NR dir> [-v]
# Differences from the tree's openair2/RRC/NR/tests/adapter/run.sh:
#   - nr_ebar_release_state.h, nr_ebar_e1x4_glue.h and nr_ebar_e1_evidence.h are linked next to the adapter,
#     which includes them,
#   - the stub nr_rrc_defs.h is replaced by overlay nr_rrc_defs.h (fields and types the adapter reads),
#   - overlay host_glue.c is linked (RB_FOREACH iterator, aborts if reached; E1 evidence switch-off entry points).
# Same compiler flags; the sources are symlinked, not copied.
set -e
nr=$(cd "${1:?usage: run_adapter_suite.sh <openair2/RRC/NR dir> [-v]}" && pwd); shift
ovl=$(cd "$(dirname "$0")" && pwd)
here=$nr/tests/adapter
work=${TMPDIR:-/tmp}/ebar_adapter_tests.$$
trap 'rm -rf "$work"' EXIT
mkdir -p "$work"
cp -R "$here/stub/." "$work/"
cp "$ovl/nr_rrc_defs.h" "$work/nr_rrc_defs.h"
for f in nr_ebar_f1_lifecycle.c nr_ebar_f1_lifecycle.h nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_deadline_oai.c nr_ebar_deadline_oai.h nr_ebar_deadline_rollback_gate.h nr_ebar_r_claims.c nr_ebar_r_claims.h nr_ebar_release_state.h nr_ebar_e1x4_glue.h nr_ebar_e1_evidence.h; do
  ln -s "$nr/$f" "$work/$f"
done
${CC:-gcc} -std=gnu11 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fsanitize=address,undefined -Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-misleading-indentation -pthread -Wno-unused-function -Wno-misleading-indentation -pthread   -I "$work" -o "$work/adapter_tests"   "$here/test_nr_ebar_deadline_oai.c" "$work/nr_ebar_deadline.c" "$work/nr_ebar_r_claims.c" "$ovl/host_glue.c"
"$work/adapter_tests" "$@"
