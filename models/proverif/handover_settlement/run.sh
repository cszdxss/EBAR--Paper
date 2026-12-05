#!/bin/bash
# Run the given models (default: every .pv here) with ProVerif 2.05.
#   bash run.sh [model ...]                  uses `proverif` on PATH
#   PROVERIF=/path/to/proverif bash run.sh
# Writes results/<model>.log (full output with attack traces) and results/<model>.time, and prints
# the RESULT lines.  Each model runs with a 3000 s time-out.
here=$(cd "$(dirname "$0")" && pwd)
pv=${PROVERIF:-proverif}
out=${OUTDIR:-$here/results}
mkdir -p "$out"
models="$*"
[ -z "$models" ] && models=$(cd "$here" && ls *.pv | sed 's/\.pv$//')
for m in $models; do
  start=$(date +%s.%N)
  timeout 3000 "$pv" "$here/$m.pv" > "$out/$m.log" 2>&1
  rc=$?
  end=$(date +%s.%N)
  awk -v m="$m" -v rc="$rc" -v s="$start" -v e="$end" 'BEGIN { printf "%s exit=%s wall=%.1fs\n", m, rc, e - s }' > "$out/$m.time"
  cat "$out/$m.time"
  grep '^RESULT' "$out/$m.log" | sed "s/^/$m: /"
done
