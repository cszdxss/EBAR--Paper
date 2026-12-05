#!/bin/sh
# Run every CryptoVerif model listed in EXPECTED.txt, save the full outputs, and compare each result
# with EXPECTED.txt.
#   sh run.sh                                   uses `cryptoverif` on PATH
#   CRYPTOVERIF=/path/to/cryptoverif sh run.sh
# CryptoVerif finds its library (default.ocvl) next to the executable.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cv=${CRYPTOVERIF:-cryptoverif}
out=$here/results
mkdir -p "$out"
case "$cv" in */*) cv=$(CDPATH= cd -- "$(dirname -- "$cv")" && pwd)/$(basename -- "$cv") ;; esac
"$cv" -help >/dev/null 2>&1 || { echo "cryptoverif not found (set CRYPTOVERIF)" >&2; exit 2; }
# Models are run from this directory by file name, so that file positions in warnings carry no path.
cd "$here"

# Models in the order of their first appearance in EXPECTED.txt.
models=$(grep -v '^#' "$here/EXPECTED.txt" | grep -v '^[[:space:]]*$' | cut -d'|' -f1 | awk '!seen[$0]++')

"$cv" -help 2>&1 | head -1 > "$out/VERSION.txt"
: > "$out/RESULTS.txt"
for m in $models; do
  t0=$(date +%s)
  "$cv" "$m.ocv" > "$out/$m.log" 2>&1 || echo "$m: cryptoverif exited with status $?" >> "$out/RESULTS.txt"
  t1=$(date +%s)
  grep '^RESULT' "$out/$m.log" | sed "s/^/$m: /" >> "$out/RESULTS.txt" || true
  grep -q '^All queries proved\.' "$out/$m.log" && echo "$m: All queries proved." >> "$out/RESULTS.txt" || true
  echo "$m: wall time $((t1 - t0)) s" >> "$out/RESULTS.txt"
done

# A proved query gets its own line "RESULT Proved <query> up to probability ...".
# Failed queries are listed together: "RESULT Could not prove <q1>; <q2>."
# The comparison lines are printed and also saved in results/CHECK.txt.
: > "$out/CHECK.txt"
say() { echo "$1"; echo "$1" >> "$out/CHECK.txt"; }
fail=0
n=0
while IFS='|' read -r model query expect; do
  [ -z "$model" ] && continue
  case "$model" in \#*) continue ;; esac
  case "$query" in *[!A-Za-z0-9_\ ,]*) echo "unsupported character in query '$query'" >&2; exit 2 ;; esac
  case "$expect" in
    proved)    pat="^$model: RESULT Proved $query up to probability" ;;
    notproved) pat="^$model: RESULT Could not prove (.*; )?$query[;.]" ;;
    *) echo "bad expectation '$expect' for $model" >&2; exit 2 ;;
  esac
  n=$((n + 1))
  if grep -Eq "$pat" "$out/RESULTS.txt"; then
    say "ok    $model  $query  -> $expect"
  else
    got=$(grep "^$model: RESULT [PC]" "$out/RESULTS.txt" | grep -F "$query" | head -1 || true)
    [ -n "$got" ] || got=$(grep "^$model: RESULT [PC]" "$out/RESULTS.txt" | head -1 || true)
    say "FAIL  $model  $query  expected $expect, got: ${got:-no result}"
    fail=1
  fi
done < "$here/EXPECTED.txt"
if [ $fail -eq 0 ]; then say "all $n results match EXPECTED.txt"; else say "some results differ from EXPECTED.txt"; fi
exit $fail
