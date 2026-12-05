#!/bin/bash
# Full re-run of the burst study (Linux, python3, gcc).  About 2 min on 2 cores (131,400 runs).
# Compiles the account code in ../../../account_code.
#   bash reproduce.sh
set -e
D="$(cd "$(dirname "$0")" && pwd)"
export COORD_BUILD=${COORD_BUILD:-/tmp/ebar_traces_build}
export PYTHONDONTWRITEBYTECODE=1
export CNN_WORKERS=${CNN_WORKERS:-2}
cd "$D/../../bench"
python3 -B -c 'import schemes as S; print(S.build(3100))'     # builds $COORD_BUILD/bridge_on.so
export BURST_SO=${BURST_SO:-$COORD_BUILD/bridge_on.so}
cd "$D"
python3 -B burst.py validate        # must end with VALIDATION PASSED
python3 -B burst.py run             # ../data/burst.json.gz
cd "$D/../.." && python3 -B comparison/scripts/acceptance_table.py > /dev/null && cd burst && python3 -B check.py
