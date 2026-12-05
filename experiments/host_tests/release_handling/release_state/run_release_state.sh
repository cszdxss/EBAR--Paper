#!/bin/bash
# Release-table host test.  Compiles test_release_state.c against the release table and the claim registry of the
# tree and runs it.
#   usage: EBAR_OAI_SRC=<patched OpenAirInterface tree> bash run_release_state.sh
set -u
D="$(cd "$(dirname "$0")" && pwd)"
NR=${EBAR_OAI_SRC:?set EBAR_OAI_SRC to the patched OpenAirInterface tree}/openair2/RRC/NR
T=${TMPDIR:-/tmp}/test_release_state_$$
gcc -std=gnu11 -O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all \
    -I "$NR" "$D/test_release_state.c" "$NR/nr_ebar_r_claims.c" -o "$T" || { echo "build failed"; exit 1; }
"$T"; rc=$?
rm -f "$T"
exit $rc
