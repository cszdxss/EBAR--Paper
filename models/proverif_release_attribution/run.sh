#!/bin/bash
# Run the given models (default: every .pv here) with ProVerif 2.05 and compare their RESULT lines
# with EXPECTED.txt.
#   bash run.sh [--gen] [model ...]          uses `proverif` on PATH
#   PROVERIF=/path/to/proverif bash run.sh
# --gen first writes every generated model into this directory with the seven generators (the stored .pv files
# again, unchanged, and table_expiry_resent_two_ctx_per_ue_stream, which is not stored).
# Environment: TIMEOUT (seconds per model, default 1200; a model listed in TIMEOUTS.txt gets the time-out
# given there), MEMLIMIT_KB (virtual memory per model,
# default 6291456 = 6 GiB), OUTDIR (default results/).
# Writes OUTDIR/<model>.log (full ProVerif output), OUTDIR/<model>.time ("exit=<status> wall=<s>")
# and OUTDIR/CHECK.txt (one line per model: ok or FAIL).  Exits with 0 when every model matches.
here=$(cd "$(dirname "$0")" && pwd)
pv=${PROVERIF:-proverif}
tmo=${TIMEOUT:-1200}
mem=${MEMLIMIT_KB:-6291456}
out=${OUTDIR:-$here/results}
mkdir -p "$out"
"$pv" -help >/dev/null 2>&1 || { echo "proverif not found (set PROVERIF)" >&2; exit 2; }
if [ "$1" = "--gen" ]; then
  shift
  for g in gen_rules_bounded gen_table_bounded gen_table_holders gen_rules_chain gen_rules_holders \
           gen_du_drop_two_ctx gen_du_drop_holders; do
    python3 -I -B "$here/$g.py" || exit 1
  done
fi
models="$*"
[ -z "$models" ] && models=$(cd "$here" && ls *.pv | sed 's/\.pv$//')
"$pv" -help 2>&1 | head -1 | cut -d. -f1-2 > "$out/CHECK.txt"
fail=0
for m in $models; do
  if [ ! -f "$here/$m.pv" ]; then
    echo "FAIL  $m  no model file (run with --gen)" | tee -a "$out/CHECK.txt"; fail=1; continue
  fi
  start=$(date +%s.%N)
  t=$(awk -v m="$m" '$1 == m { print $2 }' "$here/TIMEOUTS.txt" 2>/dev/null)
  ( ulimit -v "$mem"; timeout "${t:-$tmo}" "$pv" "$here/$m.pv" ) > "$out/$m.log" 2>&1
  rc=$?
  end=$(date +%s.%N)
  awk -v m="$m" -v rc="$rc" -v s="$start" -v e="$end" \
      'BEGIN { printf "%s exit=%s wall=%.1fs\n", m, rc, e - s }' > "$out/$m.time"
  cat "$out/$m.time"
  got=$(grep '^RESULT' "$out/$m.log" | sed "s/^/$m: /")
  exp=$(grep "^$m: " "$here/EXPECTED.txt")
  [ -z "$got" ] && got="$m: no RESULT line"
  if [ -z "$exp" ]; then
    msg="FAIL  $m  not in EXPECTED.txt"; fail=1
  elif [ "$got" = "$exp" ] && [ "$got" = "$m: no RESULT line" ]; then
    msg="ok    $m  no RESULT line, as recorded (exit=$rc)"
  elif [ "$got" = "$exp" ]; then
    msg="ok    $m  $(echo "$got" | wc -l) RESULT line(s) as expected"
  else
    msg="FAIL  $m  RESULT lines differ from EXPECTED.txt"; fail=1
    echo "$got" > "$out/$m.got"
  fi
  echo "$msg" | tee -a "$out/CHECK.txt"
done
exit $fail
