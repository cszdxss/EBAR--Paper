#!/bin/bash
# Full re-run of the study of further starts and ED-S (Linux, python3, gcc).
# Compiles the account code in ../../../account_code.
#   bash reproduce.sh [OUTDIR]      (default OUTDIR: a new directory ./rerun; ../data is not overwritten)
# 1. selfcheck_harness.py: the bench reproduces the stored rows of the trace study exactly;
# 2. experiments.py: the totals of every policy (../../bench/results/<regime>.json; compare with ../data/totals_*.json);
# 3. run_eds_study.py: per-trace data of the policies of the ED-S tables (compare with ../data/*.json);
# 4. ../check.py on the stored data.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$D/rerun}"; mkdir -p "$OUT"
export COORD_BUILD=${COORD_BUILD:-/tmp/ebar_traces_build}
export PYTHONDONTWRITEBYTECODE=1
cd "$D/../../bench"
python3 -B selfcheck_harness.py                 # must print SELFCHECK PASSED
python3 -B experiments.py R0_bounded R1_tail R2_tight_capacity R3_heavy_load
cd "$D"
python3 -B run_eds_study.py "$OUT" > "$OUT/verify_output.txt"
cd "$D/.." && python3 -B check.py
