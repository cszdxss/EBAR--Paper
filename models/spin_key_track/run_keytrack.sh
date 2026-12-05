#!/bin/bash
# Runs every row of the key-track model.  Usage (Linux): bash run_keytrack.sh [work dir]
# Scratch files go to the work directory (default: a new temporary directory).  Writes RESULTS.txt (one
# line per row and mode) and trails/<row>.<mode>.trail.txt for violations next to this script; they replace the
# stored RESULTS.txt and trails (run a copy to keep them).
set -u
SRC="$(cd "$(dirname "$0")" && pwd)"; WORK="${1:-$(mktemp -d)}"; SPIN=${SPIN:-spin}
mkdir -p "$WORK" "$SRC/trails"; : > "$SRC/RESULTS.txt"; rm -f "$SRC"/trails/*.trail.txt
row() {  # name, defines, mode (safety|k3)
  name="$1"; defs="$2"; mode="$3"; d="$WORK/$name.$mode"; rm -rf "$d"; mkdir -p "$d"; cp "$SRC/keytrack.pml" "$d/"; cd "$d"
  $SPIN -a $defs keytrack.pml > spin.log 2>&1
  if [ "$mode" = safety ]; then
    gcc -O1 -w -DSAFETY -DNOCLAIM -DMEMLIM=1500 -o pan pan.c && ./pan -m100000 -E -i > pan.log 2>&1
  else
    gcc -O1 -w -DMEMLIM=1500 -o pan pan.c && ./pan -m100000 -E -a -f -N k3 > pan.log 2>&1
  fi
  errs=$(grep -o "errors: [0-9]*" pan.log | tail -1); states=$(grep -o "[0-9]* states, stored" pan.log | head -1)
  what=""
  if ls *.trail > /dev/null 2>&1; then
    t="$SRC/trails/$name.$mode.trail.txt"
    $SPIN -t -p $defs keytrack.pml > trail.raw 2>&1
    grep -E "proc +[0-9]+ \((CU|UE|NET|MON)" trail.raw | sed -E 's/^ *[0-9]+:\s+proc +[0-9]+ \(([A-Z]+):[0-9]+\) keytrack.pml:([0-9]+).*\[(.*)\]$/\1 L\2: \3/' > "$t"
    what=$(grep -o "assertion violated[^\n]*\|acceptance cycle" pan.log | head -1)
    steps=$(wc -l < "$t")
    what="$what; trail $steps steps; violated line: $(grep -n "assert" trail.raw | tail -1 | sed -E 's/.*keytrack.pml:([0-9]+).*/L\1/')"
  fi
  echo "$name | $mode | $defs | $errs | $states | $what" >> "$SRC/RESULTS.txt"
}
for mode in safety k3; do
  row baseline        "-DRETIRE=0"                         $mode
  row retire          "-DRETIRE=1 -DLISTEN=0"              $mode
  row listen_retire   "-DRETIRE=1 -DLISTEN=1"              $mode
  row baseline_retry  "-DRETIRE=0 -DRETRY=1"               $mode
  row retire_reestH   "-DRETIRE=1 -DLISTEN=0 -DREESTH=1"   $mode
  row retire_reestV   "-DRETIRE=1 -DLISTEN=0 -DREESTV=1"   $mode
  row listen_reestH   "-DRETIRE=1 -DLISTEN=1 -DREESTH=1"   $mode
  row baseline_reestV "-DRETIRE=0 -DREESTV=1"              $mode
done
cat "$SRC/RESULTS.txt"
