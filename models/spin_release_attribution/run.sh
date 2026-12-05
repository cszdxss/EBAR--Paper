#!/bin/bash
# Copy the generator and runner to the work directory and run the matrix there
# (Linux, SPIN 6.5.2, gcc):
#   bash run.sh [--jobs N] [--only SUBSTR]
# Results: $EBAR_RUNS/release_complete/out/{RESULTS.json,trails/}; each row also
# caches runs/<row>/result.json, so a rerun resumes.  Copy back with collect.sh.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
M2=${EBAR_RUNS:-/tmp/ebar_runs}/release_complete
mkdir -p $M2/runs $M2/out
cp "$HERE/gen_attr.py" "$HERE/run_matrix.py" "$HERE/make_tables.py" $M2/
cd $M2
python3 $M2/run_matrix.py "$@" > $M2/matrix.log 2>&1
