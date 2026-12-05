#!/bin/bash
# Print one trace block from a raw output:
#   bash show_trace.sh <series directory> <configuration> "<text contained in the block header>"
# e.g. bash show_trace.sh runs/without_release_complete_check A4_strict "P-b  Release Complete"
f="$1/$2.txt"; [ -f "$f" ] || { echo "no such run: $f"; exit 1; }
awk -v pat="$3" '
  /^  (shortest trace to|first witness of): /{ p = (index($0, pat) > 0) }
  /^# elapsed/{ p = 0 }
  p' "$f"
