#!/bin/bash
# Full re-run of the record of carried refreshes (Linux, python3, gcc).
# About 9 min on one core.  Compiles ../../../account_code.
#   bash reproduce.sh [regime ...]     (default: all regimes of the bench; the table needs R0_bounded)
# 1. ../../bench/experiments.py: the bench's tuned settings per regime (../../bench/results/<regime>.json),
#    from which the adapter takes WC's tuned due;
# 2. bench_adapter.py: the event records ($EV) and ../data/bench_funnel.json;
# 3. ../check.py.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
export COORD_BUILD=${COORD_BUILD:-/tmp/ebar_traces_build}
export PYTHONDONTWRITEBYTECODE=1
EV=${EV:-/tmp/ebar_carried_events}
cd "$D/../../bench"
python3 -B experiments.py "$@"
cd "$D"
python3 -B bench_adapter.py "$EV" ../data/bench_funnel.json "$@"
cd .. && python3 -B check.py
