#!/bin/bash
# Copies RESULTS.json, the trails and two example generated models from the work
# directory ($EBAR_RUNS/release_complete) into this directory and rewrites tables.md.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
M=${EBAR_RUNS:-/tmp/ebar_runs}/release_complete
cp $M/out/RESULTS.json "$D/"
rm -rf "$D/trails"; cp -r $M/out/trails "$D/trails"
cp $M/runs/T1_norep_none_P1/m.pml "$D/rel_attr_T1_norep_P1.pml"
cp $M/runs/T2b_norep_none_P1/m.pml "$D/rel_attr_T2b_norep_P1.pml"
python3 "$D/make_tables.py" "$D/RESULTS.json" > "$D/tables.md"
ls "$D"
