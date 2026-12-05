#!/bin/bash
# Run one script of the bench in Linux at low priority.  Usage: bash run.sh script.py [args]
# Builds in $COORD_BUILD (default /tmp/ebar_traces_build); writes only next to this file.
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D" || exit 1
export COORD_BUILD=${COORD_BUILD:-/tmp/ebar_traces_build}
export PYTHONDONTWRITEBYTECODE=1
export CNN_WORKERS=${CNN_WORKERS:-2}
exec nice -n 19 python3 -B "$@"
