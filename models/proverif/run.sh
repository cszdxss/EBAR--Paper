#!/bin/sh
# Run every ProVerif model and compare each query's result with the expected outcome.
#   sh run.sh              uses `proverif` on PATH
#   PROVERIF=/path/to/proverif sh run.sh
# Writes results/<model>.log, results/RESULTS.txt (all RESULT lines) and results/CHECK.txt
# (the comparison with EXPECTED.txt).  Exits with status 0 when every result matches.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
pv=${PROVERIF:-proverif}
out=$here/results
mkdir -p "$out"
: > "$out/RESULTS.txt"
"$pv" -help >/dev/null 2>&1 || { echo "proverif not found (set PROVERIF)" >&2; exit 2; }
"$pv" -help 2>&1 | head -1 | cut -d. -f1-2 > "$out/CHECK.txt"
for m in keysep \
         attribution_R2_protected attribution_R2_noreplay attribution_R2_unprotected attribution_noR2_protected \
         confirm_fresh confirm_known confirm_reused; do
  "$pv" "$here/$m.pv" > "$out/$m.log" 2>&1
  grep '^RESULT' "$out/$m.log" | sed "s/^/$m: /" >> "$out/RESULTS.txt"
done
fail=0
while IFS='|' read -r model query expect; do
  [ -z "$model" ] && continue
  case "$model" in \#*) continue ;; esac
  line=$(grep "^$model: RESULT .*$query" "$out/RESULTS.txt" | head -1 || true)
  case "$line" in
    *"is $expect."*) msg="ok    $model  $query  -> $expect" ;;
    *) msg="FAIL  $model  $query  expected $expect, got: ${line:-no result}"; fail=1 ;;
  esac
  echo "$msg"
  echo "$msg" >> "$out/CHECK.txt"
done < "$here/EXPECTED.txt"
exit $fail
