#!/usr/bin/env python3
"""Table of the same planned start, main regimes, from ../results/comparison.json (standard library only).

  python -B same_due_table.py [OUTDIR]    -> OUTDIR/SAME_DUE_TABLE.md (default: ../results)

Planned start 1100 ms (900 ms for D = 1.6 s), totals over the 40 test traces: keys confirmed by d / dedicated
synchronizations / satisfied targets; last column: WC-SB - TC in dedicated synchronizations with its 95% interval.
Scheme keys of comparison.json: S2 = TC, S3s = RC, WC = WC, WCSB = WC-SB.  The regime D = 2.1 s is in the table of all regimes only.
"""
import json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console

here = pathlib.Path(__file__).resolve().parent
C = json.loads((here.parent / "results" / "comparison.json").read_text(encoding="utf-8"))
ROWS = [("R0", "Base"), ("R1", "Long-tailed service times"), ("R2_K1", "$K=C_{\\mathrm{start}}=1$"), ("K4", "$K=C_{\\mathrm{start}}=4$"),
        ("R3_load", "A key every 400 ms (OFFERED keys, REQUESTS requests)"), ("P10", "11% of the keys with a qualifying request"),
        ("P04", "5% of the keys with a qualifying request"), ("D1600", "$D=1.6$ s")]
fd = lambda x: f"{x['total']:+d} ({x['lo']:+d} … {x['hi']:+d})".replace("-", "−")
O = ["*Trace-driven simulation at a planned start of 1100 ms (900 ms for $D=1.6$ s), totals over 40 traces: "
     "keys confirmed by $d$ / dedicated synchronizations / satisfied targets. The last column is the paired difference in "
     "dedicated synchronizations with its 95% interval.*", "",
     "| Regime | TC | RC | WC | WC-SB | WC-SB − TC |", "|---|---|---|---|---|---|"]
for rg, lab in ROWS:
    g = "1100" if "1100" in C[rg]["fixed"] else "900"
    c = C[rg]["fixed"][g]
    cell = lambda k: f"{c[k]['confirmed']} / {c[k]['dedicated']} / {c[k]['targets']}"
    O.append(f"| {lab.replace('OFFERED', str(c['S2']['offered'])).replace('REQUESTS', str(c['S2']['requests']))} | {cell('S2')} | {cell('S3s')} | {cell('WC')} | {cell('WCSB')} | {fd(c['paired']['wcsb_d'])} |")
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "results"
out.mkdir(parents=True, exist_ok=True)
(out / "SAME_DUE_TABLE.md").write_text("\n".join(O) + "\n", encoding="utf-8", newline="\n")
print("SAME_DUE_TABLE.md written")
