#!/usr/bin/env python3
"""Tables of the corridor scenario from corridor_cells.csv -> CORRIDOR_TABLES.md, in DIR (default results/).
python -B summarize.py [DIR]"""
import csv, sys
from pathlib import Path

OUTD = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent / "results"
rows = list(csv.DictReader(open(OUTD / "corridor_cells.csv", encoding="utf-8")))
P = ["ED-S", "WD", "TC", "RC", "WC", "WC-SB"]
AB = {"ED-S": "EDS", "WD": "WD", "TC": "TC", "RC": "RC", "WC": "WC", "WC-SB": "WCSB"}


def cells(phase, rule):
    out = {}
    for r in rows:
        if r["phase"] == phase and r["rule"] in (rule, "-"):
            out.setdefault((int(r["N"]), int(r["S"]), int(r["T0"]), float(r["q"]), int(r["K"]), int(r["D"])), {})[r["policy"]] = r
    return out


def i(r, k):
    v = r[k]
    return int(float(v)) if v not in ("", None) else 0


def line(c, d, lab, full=True):
    e = d["ED-S"]; w = d["WC"]
    sv = i(e, "dedicated") - i(w, "dedicated")
    s = [lab]
    s.append(f"{i(e,'dedicated')}")
    s.append(f"{i(d['WD'],'confirmed')}/{i(d['WD'],'dedicated')}")
    for p in ("TC", "RC", "WC", "WC-SB"):
        r = d[p]; s.append(f"{i(r,'confirmed')}/{i(r,'dedicated')}/{i(r,'known_at_o')}")
    if full:
        s.append(f"{sv} ({100*sv/max(1,i(e,'dedicated')):.0f}%)")
    s.append(" / ".join(str(i(d[p], "req_delayed")) for p in P))
    s.append(" / ".join(str(i(d[p], "req_never")) for p in P))
    if full:
        s.append(" / ".join(str(d[p]["req_delay_p95"] or "-") for p in P))
    return "| " + " | ".join(s) + " |"


HDR_A = ("| cell | ED-S ded | WD conf/ded | TC conf/ded/ref@o | RC conf/ded/ref@o | WC conf/ded/ref@o | WC-SB conf/ded/ref@o |"
         " req delayed EDS/WD/TC/RC/WC/WCSB | req never authorized (same order) |\n|" + "---|" * 9)
HDR = ("| cell | ED-S ded | WD conf/ded | TC conf/ded/ref@o | RC conf/ded/ref@o | WC conf/ded/ref@o | WC-SB conf/ded/ref@o | WC saving vs ED-S |"
       " req delayed EDS/WD/TC/RC/WC/WCSB | req never authorized (same order) | req delay p95 ms (same order) |\n|" + "---|" * 11)

L = []
A = cells("A", "a")
if A:
    n0 = next(iter(A.values()))["WC"]["offered"]
    L += [f"## Phase A: N = 24, S = 5 s, start rule (a), the latest planned start D - 0.52 s; {n0} keys and {2*int(n0)} handover requests per cell (40 test traces)", "",
          "conf = keys confirmed by d; ded = dedicated synchronizations; ref@o = keys refused at o (caller knows at o). "
          "The saving against ED-S and the 95th percentile of the request delay of each cell are in corridor_cells.csv.", "", HDR_A]
    for c in sorted(A, key=lambda c: (c[2], c[3] * -1, c[5], c[4])):
        L.append(line(c, A[c], f"T0 {c[2]/1000:g} q {c[3]:g} D {c[5]/1000:g} K {c[4]}", full=False))
for rule in ("a", "b"):
    B = cells("B", rule)
    if not B:
        continue
    L += ["", f"## Phase B (one at a time around N 24, S 5, T0 11.3, q 1, K 4, D 15), start rule ({rule})", "", HDR]
    for c in B:
        L.append(line(c, B[c], f"N {c[0]} S {c[1]/1000:g} T0 {c[2]/1000:g} q {c[3]:g} K {c[4]} D {c[5]/1000:g}"))
    L += ["", "planned starts (ms) WD/TC/RC/WC/WC-SB: " + "; ".join(f"N{c[0]} S{c[1]//1000} T{c[2]/1000:g} q{c[3]:g} K{c[4]} D{c[5]//1000}: " +
                                                       "/".join(B[c][p]["due"] for p in P[1:]) for c in B)]
# ED-S occupancy right after a group arrival, and key delay
L += ["", "## ED-S: per group, time from the first arrival to the release of the last dedicated refresh (mean / max ms), time in it with all K permits held (mean / max ms); key delay mean/p95", "",
      "| phase | cell | span mean | span max | all-K-held mean | all-K-held max | key delay mean/p95 | req delayed ED-S vs WC vs TC | req p95 ED-S/WC/TC | req max ED-S/WC/TC |", "|---|---|---|---|---|---|---|---|---|---|"]
for ph, rule in (("A", "a"), ("B", "a")):
    for c, d in sorted(cells(ph, rule).items()):
        if ph == "A" and not (c[2] == 11300 and c[3] == 1.0 and c[5] == 15000):
            continue
        e = d["ED-S"]
        L.append(f"| {ph} | N {c[0]} S {c[1]/1000:g} T0 {c[2]/1000:g} q {c[3]:g} K {c[4]} D {c[5]/1000:g} | {e['grp_span_mean']} | {e['grp_span_max']} | {e['grp_sat_mean']} | {e['grp_sat_max']} | "
                 f"{e['key_delay_mean']}/{e['key_delay_p95']} | {e['req_delayed']} / {d['WC']['req_delayed']} / {d['TC']['req_delayed']} | "
                 f"{e['req_delay_p95']}/{d['WC']['req_delay_p95']}/{d['TC']['req_delay_p95']} | {e['req_delay_max']}/{d['WC']['req_delay_max']}/{d['TC']['req_delay_max']} |")
# checks
bad = [(r["phase"], r["policy"], r["N"], r["T0"], r["q"], r["K"], r["D"]) for r in rows if i(r, "ms_above_K") or i(r, "ue_overlap") or i(r, "slots_over_C")]
nc = [(r["phase"], r["policy"], r["rule"], r["N"], r["T0"], r["q"], r["K"], r["D"], r["accepted_not_confirmed"]) for r in rows if i(r, "accepted_not_confirmed")]
L += ["", f"## Checks: rows with ms above K / per-UE overlap / start slots over C_start: {len(bad)}",
      "; ".join(f"phase {x[0]} {x[1]} N {x[2]} T0 {x[3]} q {x[4]} K {x[5]} D {x[6]}" for x in bad[:10]),
      "", f"## Rows with accepted refreshes not confirmed by d: {len(nc)}", "",
      "| phase | policy | start rule | N | T0 (ms) | q | K | D (ms) | accepted, not confirmed |", "|---|---|---|---|---|---|---|---|---|"]
L += [f"| {x[0]} | {x[1]} | ({x[2]}) | {x[3]} | {x[4]} | {x[5]} | {x[6]} | {x[7]} | {x[8]} |" for x in nc]
(OUTD / "CORRIDOR_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
print("\n".join(L))
