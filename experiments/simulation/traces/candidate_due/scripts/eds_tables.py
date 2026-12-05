#!/usr/bin/env python3
"""Tables of ED, ED-S and the waiting modes from the stored per-trace data (standard library only).

  python -B eds_tables.py [OUTDIR]    -> OUTDIR/EDS_TABLES.md (default: ../results)

Totals from ../data/per_trace.json; paired differences and intervals from ../data/paired_stats.json (both written by
run_eds_study.py; ../check.py recomputes the intervals from per_trace.json); the key-by-key table from
../data/key_level_R0.json.  Policy keys: ED, ED-S, WD@900, MR@900, MRF@900 (MR-flex), WC@900, WC@1500 and WC@2300
(WC at the planned start chosen on the training traces, from ../data/totals_*.json); R0_bounded = bounded service
times, R1_tail = long-tailed service times.
"""
import collections, json, pathlib, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console

here = pathlib.Path(__file__).resolve().parent
D = here.parent / "data"
PT = json.loads((D / "per_trace.json").read_text(encoding="utf-8"))
PS = json.loads((D / "paired_stats.json").read_text(encoding="utf-8"))["contrasts"]
KL = json.loads((D / "key_level_R0.json").read_text(encoding="utf-8"))
R0, R1 = "R0_bounded", "R1_tail"
W0 = json.loads((D / f"totals_{R0}.json").read_text(encoding="utf-8"))["tuned"]["WC"]      # 1500
tot = lambda reg, n, f: sum(r[f] for r in PT[f"{reg}|{n}"].values())
stops = lambda reg, n: sum(r["first_broken_ms"] is not None for r in PT[f"{reg}|{n}"].values())
at_end = lambda reg, n: sum(bool(r["broken_at_end"]) for r in PT[f"{reg}|{n}"].values())
O = ["*Bounded service times, totals over the 40 test traces.*", "",
     "| Mode | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Refreshes carried by a handover | Mean key delay $q-o$ (ms) |",
     "|---|---|---|---|---|---|---|"]
for lab, n in (("ED", "ED"), ("ED-S", "ED-S"), ("WD", "WD@900"), ("MR", "MR@900"), ("MR-flex", "MRF@900"), ("WC, 900 ms", "WC@900"), (f"WC, {W0} ms", f"WC@{W0}")):
    O.append(f"| {lab} | {tot(R0, n, 'timely_keys')} | {tot(R0, n, 'satisfied_targets')} | {tot(R0, n, 'procedures')} | {tot(R0, n, 'dedicated')} | "
             f"{tot(R0, n, 'rides')} | {tot(R0, n, 'key_delay_sum') / tot(R0, n, 'key_delay_n'):.1f} |")


def pc(o, m):
    o = o[m]
    if m == "mean_key_delay":
        return f"{o['mean']:+.1f} ({o['ci95_mean'][0]:.1f} to {o['ci95_mean'][1]:.1f})".replace("-", "−")
    lo, hi = round(o["ci95_total"][0]), round(o["ci95_total"][1])
    return "0" if (o["total"], lo, hi) == (0, 0, 0) else f"{o['total']:+d} ({lo} to {hi})".replace("-", "−")


O += ["", "*Bounded service times: paired differences over the 40 traces, totals with 95% intervals.*", "",
      "| Difference | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Mean key delay (ms) |", "|---|---|---|---|---|---|"]
for lab, a, b in (("ED-S − ED", "ED-S", "ED"), (f"WC, {W0} ms − ED-S", f"WC@{W0}", "ED-S"), ("WC, 900 ms − ED-S", "WC@900", "ED-S"), ("MR-flex − ED-S", "MRF@900", "ED-S")):
    o = PS[f"{R0}|{a}|{b}"]
    O.append(f"| {lab} | " + " | ".join(pc(o, m) for m in ("timely_keys", "satisfied_targets", "procedures", "dedicated", "mean_key_delay")) + " |")
w = PS[f"{R0}|WC@{W0}|ED-S"]
O += ["", f"WC at {W0} ms against ED-S: {w['procedures']['percent_fewer']:.1f}% fewer physical procedures "
      f"({w['procedures']['percent_fewer_ci95'][0]:.1f} to {w['procedures']['percent_fewer_ci95'][1]:.1f}) and "
      f"{w['dedicated']['percent_fewer']:.1f}% fewer dedicated synchronizations ({w['dedicated']['percent_fewer_ci95'][0]:.1f} to "
      f"{w['dedicated']['percent_fewer_ci95'][1]:.1f}); fewer dedicated synchronizations in {w['dedicated']['negative']} of 40 traces, "
      f"fewer satisfied targets in {w['satisfied_targets']['negative']}, a longer mean key delay in {w['mean_key_delay']['positive']}."]

# ---- key by key, ED against ED-S (bounded service times)
CAP, BUSY = 5, 8          # account refusal for capacity (rc 5) and the runner's refusal for a busy UE (rc 8)
c = collections.Counter(); moved = []; cap40 = 0
for k, a in KL.items():
    if not k.startswith("ED|"):
        continue
    b = KL["ED-S|" + k[3:]]
    for kid, x in a.items():
        y = b[kid]
        c[(x["rc"], y["rc"])] += 1
        if y["rc"] == 0 and y["due"] != 40:
            moved.append((x, y))
        cap40 += x["rc"] == CAP and y["rc"] == 0 and y["due"] == 40
ed = collections.Counter(); [ed.update({a: v}) for (a, b), v in c.items()]
mv0 = [(x, y) for x, y in moved if x["rc"] == 0]
O += ["", "*ED against ED-S key by key, bounded service times, the 2400 keys of the 40 test traces. Offset: ED-S's planned start minus $o$.*", "",
      "| Keys | Number | Detail |", "|---|---|---|",
      f"| refused by ED for capacity | {ed[CAP]} | {c[(CAP, 0)]} of them admitted by ED-S |",
      f"| refused by ED because the UE executes a handover | {ed[BUSY]} | {c[(BUSY, 0)]} of them admitted by ED-S |",
      f"| admitted by ED, refused by ED-S because the UE executes a handover | {c[(0, BUSY)]} | |",
      f"| started by ED-S later than $o+40$ ms | {len(moved)} | offset median {round(statistics.median(y['due'] for x, y in moved))} ms, largest {max(y['due'] for x, y in moved)} ms |",
      f"| of these, refused by ED | {sum(x['rc'] != 0 for x, y in moved)} | {sum(x['rc'] == CAP for x, y in moved)} for capacity, {sum(x['rc'] == BUSY for x, y in moved)} for a busy UE |",
      f"| of these, started by ED at $o+40$ ms | {len(mv0)} | confirmed after {round(statistics.mean(y['delay'] for x, y in mv0))} ms on average under ED-S, "
      f"{round(statistics.mean(x['delay'] for x, y in mv0))} ms under ED |",
      f"| refused by ED for capacity, started by ED-S at $o+40$ ms | {cap40} | |"]

O += ["", "*Long-tailed service times, totals over the 40 test traces.*", "",
      "| Mode | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Traces with an account stop | Traces stopped at the end | FAILED tasks |",
      "|---|---|---|---|---|---|---|---|"]
for lab, n in (("ED", "ED"), ("ED-S", "ED-S"), ("WD", "WD@900"), ("MR", "MR@900"), ("MR-flex", "MRF@900"), ("WC", "WC@900"), ("WC, 2300 ms", "WC@2300")):
    O.append(f"| {lab} | {tot(R1, n, 'timely_keys')} | {tot(R1, n, 'satisfied_targets')} | {tot(R1, n, 'procedures')} | {tot(R1, n, 'dedicated')} | "
             f"{stops(R1, n)} | {at_end(R1, n)} | {tot(R1, n, 'tasks_failed')} |")
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here.parent / "results"
out.mkdir(parents=True, exist_ok=True)
(out / "EDS_TABLES.md").write_text("\n".join(O) + "\n", encoding="utf-8", newline="\n")
print("EDS_TABLES.md written")
