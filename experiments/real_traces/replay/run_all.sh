#!/bin/bash
# The replay from the records to the tables.  Usage: bash run_all.sh [WORKERS]   (default 2 worker processes)
# Needs the record files of all six data set classes in ../data/records (README.md: data sets).
# The table steps alone: python3 -B make_tables.py; python3 -B start_sweep.py --tables;
# python3 -B openireland.py --tables; python3 -B digest.py.
set -e
cd "$(dirname "$0")"
W=${1:-2}
export PYTHONDONTWRITEBYTECODE=1
python3 -B selftest.py
for c in on first off; do
  for s in A B; do
    python3 -B run_replay.py --config $c --stage $s --workers $W
  done
done
python3 -B make_tables.py
python3 -B start_sweep.py --workers $W
python3 -B openireland.py --workers $W
python3 -B digest.py
