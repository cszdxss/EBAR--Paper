#!/bin/bash
# Runs the split-event set-up model in all 32 configurations.  Usage (Linux): bash run_setup.sh [work dir]
# Scratch files go to the work directory (default: a new temporary directory).  Writes RESULTS.txt (one
# line per configuration) and trails/<configuration>.trail.txt for violations next to this script; they replace
# the stored RESULTS.txt and trails (run a copy to keep them).
set -u
SRC="$(cd "$(dirname "$0")" && pwd)"; WORK="${1:-$(mktemp -d)}"; SPIN=${SPIN:-spin}
mkdir -p "$WORK" "$SRC/trails"; : > "$SRC/RESULTS.txt"; rm -f "$SRC"/trails/*.trail.txt
row() {  # settle duearly async mode
  s="$1"; e="$2"; y="$3"; mode="$4"; name="settle${s}_duearly${e}_async${y}.$mode"; d="$WORK/$name"; rm -rf "$d"; mkdir -p "$d"
  cp "$SRC/setup.pml" "$d/"; cd "$d"; defs="-DSETTLE=$s -DDUEARLY=$e -DASYNC=$y"
  $SPIN -a $defs setup.pml > spin.log 2>&1
  if [ "$mode" = safety ]; then
    gcc -O1 -w -DSAFETY -DNOCLAIM -DMEMLIM=1500 -o pan pan.c && ./pan -m100000 -E -i > pan.log 2>&1
  else
    gcc -O1 -w -DMEMLIM=1500 -o pan pan.c && ./pan -m100000 -E -a -f -N progress > pan.log 2>&1
  fi
  errs=$(grep -o "errors: [0-9]*" pan.log | tail -1); states=$(grep -o "[0-9]* states, stored" pan.log | head -1)
  what=""
  if ls *.trail > /dev/null 2>&1; then
    t="$SRC/trails/$name.trail.txt"
    $SPIN -t -p $defs setup.pml > trail.raw 2>&1
    grep -E "proc +[0-9]+ \((CU|DU|ENV)" trail.raw | grep -v "lose_all\|empty(" > "$t"
    what="$(grep -o "assertion violated\|acceptance cycle" pan.log | head -1); trail $(wc -l < "$t") lines"
  fi
  echo "$name | $defs | $errs | $states | $what" >> "$SRC/RESULTS.txt"
}
for mode in safety progress; do for s in 0 1 2 3; do for e in 0 1; do for y in 0 1; do row $s $e $y $mode; done; done; done; done
cat "$SRC/RESULTS.txt"
