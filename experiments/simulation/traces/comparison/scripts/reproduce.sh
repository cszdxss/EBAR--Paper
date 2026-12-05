#!/bin/bash
# Full re-run of the comparison of TC, RC, WC, WC-S and WC-SB over the nine regimes (Linux, python3, gcc).
# Compiles the account code in ../../../account_code.
# Writes ../data/archives, ../data/wc_s, ../data/wc_sb, ../data/contract_emulation.json and ../results.
# About 9 min on 2 cores, 18 min on one.
#   bash reproduce.sh
set -e
D="$(cd "$(dirname "$0")" && pwd)"
RUN="bash $D/../../bench/run.sh"
$RUN "$D/../../bench/selfcheck_schemes.py"      # must end with SELFCHECK PASSED
$RUN "$D/run_study.py"                          # ../data/archives/<regime>.json.gz (TC, RC, WC, ED-S, ...)
$RUN "$D/wc_s_run.py"                           # ../data/wc_s/<regime>.json.gz; also RECONCILE.txt, the comparison it prints (not stored)
$RUN "$D/wc_sb_run.py"                          # ../data/wc_sb/<regime>.json.gz, VALIDATE.txt
$RUN "$D/contract_emulation.py"                 # ../data/contract_emulation.json (last row of the long-tail table)
cd "$D"
python3 -B compare_cost.py > /dev/null          # ../results/comparison.json, COMPARISON_TABLES.md
python3 -B rc_with_ebar_choices.py > /dev/null  # ../results/rc_with_ebar_choices.json
python3 -B acceptance_table.py > /dev/null      # ../results/acceptance.json (needs ../../burst/data/burst.json.gz)
python3 -B same_due_table.py
python3 -B comparison_tables.py
