#!/usr/bin/env python3
"""Turn the raw outputs of one series into a table (events x configurations) -> <dir>/TABLE.md.
Reads the raw outputs only:
    python3 tabulate.py runs/without_release_complete_check
    python3 tabulate.py runs/with_release_complete_check"""
import re, glob, os, sys

if len(sys.argv) != 2:
    sys.exit(__doc__)
d = sys.argv[1]
runs = {}
for path in sorted(glob.glob(os.path.join(d, "*.txt"))):
    name = os.path.basename(path)[:-4]
    if name in ("SUMMARY",):
        continue
    txt = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"^search: distinct_states=(\d+) distinct_transitions=(\d+) max_depth=(\d+) terminal_states=(\d+) overflow_hits=(\d+) \((.*?)\)", txt, re.M)
    if not m:
        continue
    cfg = re.search(r"^# command: \./reuse_check (.*?) TRACES", txt, re.M)
    ev = {}
    for line in re.findall(r"^  (?:VIOLATION|ok|reached|unreached) +(\d+)  (.*)$", txt, re.M):
        ev[line[1].strip()] = int(line[0])
    runs[name] = dict(states=int(m.group(1)), trans=int(m.group(2)), depth=int(m.group(3)), term=int(m.group(4)),
                      ovf=int(m.group(5)), status=m.group(6), cfg=cfg.group(1) if cfg else "", ev=ev,
                      incomplete="INCOMPLETE" in txt)
if not runs:
    sys.exit("no runs found")
names = list(runs)
events = []
for r in runs.values():
    for k in r["ev"]:
        if k not in events:
            events.append(k)
out = ["# Reuse of the CU UE identifier -- events by configuration (written by tabulate.py from the raw outputs)", "",
       "Counts are distinct transitions on which the event fires (terminal observations: states). 0 = not reached.", "",
       "| configuration | parameters | distinct states | distinct transitions | max depth | terminal | overflow | search |",
       "|---|---|---|---|---|---|---|---|"]
for n in names:
    r = runs[n]
    out.append(f"| {n} | `{r['cfg']}` | {r['states']:,} | {r['trans']:,} | {r['depth']} | {r['term']:,} | {r['ovf']} | {r['status']} |")
out += ["", "| event | " + " | ".join(n.split("_")[0] for n in names) + " |", "|---|" + "---|" * len(names)]
for e in events:
    out.append("| " + e + " | " + " | ".join(f"{runs[n]['ev'].get(e, 0):,}" if runs[n]['ev'].get(e, 0) else "0" for n in names) + " |")
open(os.path.join(d, "TABLE.md"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("\n".join(out))
