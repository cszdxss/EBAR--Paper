#!/usr/bin/env python3
"""What each scheme tells its caller at acceptance, and when a failure becomes known.

Reads (no runs):
  burst  ../../burst/data/burst.json.gz  (N UEs with the same o, K = C_start = 2,
         bounded service times, scenario A = no further handover of the group before d; 40 test seeds)
  R1     ../data/archives/R1.json.gz          (stored long-tailed traces)
  lift   ../data/contract_emulation.json      (contract_emulation.py: the emulation of EBAR
         with the UE fence lifted T ms after a failure, an approximation of the retirement of the test-bed implementation)
  wcs    ../data/wc_s/R1.json.gz              (WC-S run)
Per scheme: offered keys; accepted at o; refused at o; accepted and confirmed by d; accepted and not confirmed by d
with the mean time after o at which each such key is known to have failed; mobility targets satisfied; requests
delayed at least once; account stops / over-committed traces.

python -B acceptance_table.py [OUTDIR] -> OUTDIR/ACCEPTANCE_TABLE.md, OUTDIR/acceptance.json (default ../results)
"""
import gzip, json, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BURST = HERE.parents[1] / "burst" / "data" / "burst.json.gz"
R1 = HERE.parent / "data" / "archives" / "R1.json.gz"
REV = HERE.parent / "data" / "contract_emulation.json"
WCS = HERE.parent / "data" / "wc_s" / "R1.json.gz"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "results"
MD = []; JS = {}
CATS = ("no_start_by_latest_start", "not_started_by_due_plus_J", "held_unconfirmed_at_a_plus_L", "unconfirmed_at_d")
CAT_LAB = {"no_start_by_latest_start": "no start by the latest authorization", "not_started_by_due_plus_J": "not started by due + J",
           "held_unconfirmed_at_a_plus_L": "still held at start + L", "unconfirmed_at_d": "not confirmed at d"}


def p(*a):
    MD.append(" ".join(str(x) for x in a))


def agg(rs):
    seeds = sorted(rs)
    f = lambda x: sum(rs[s][x] for s in seeds)
    miss = {}; det = {}; detn = {}
    for s in seeds:
        for c, v in rs[s]["misses"].items():
            miss[c] = miss.get(c, 0) + v
        for c, v in rs[s]["detect"].items():
            det[c] = det.get(c, 0) + v
        for c, v in rs[s]["detect_n"].items():
            detn[c] = detn.get(c, 0) + v
    ex = [e for s in seeds for e in rs[s]["exposure"]]
    late = {c: (miss.get(c, 0), round(det[c] / detn[c]) if detn.get(c) else None) for c in CATS if miss.get(c)}
    n_late = sum(v[0] for v in late.values())
    known = round(sum(det.get(c, 0) for c in late) / sum(detn.get(c, 0) for c in late)) if n_late else None
    off = f("offered_keys"); ref = miss.get("refused_at_o", 0)
    other = off - f("timely_keys") - ref - n_late
    return dict(n_traces=len(seeds), offered=off, accepted=f("accepted_keys"), refused_at_o=ref, confirmed=f("timely_keys"),
                accepted_not_confirmed=n_late, late=late, late_known_mean_ms=known, other_unserved=other,
                dedicated=f("dedicated"), targets=f("satisfied_targets"), requests=f("offered_requests"),
                requests_delayed=f("requests_delayed"), stops=f("stop"), ms_above_K=f("ms_above_K"), slots_over_C=f("slots_over_C"),
                reserved_start_found_K_busy=sum(rs[s]["viol"].get("reserved_start_found_K_busy", 0) for s in seeds),
                mean_delay=round(statistics.mean(ex)) if ex else None, max_delay=max(ex) if ex else None)


def line(lab, par, a, promise):
    late = "; ".join(f"{n} {CAT_LAB[c]} (known {t} ms after o)" for c, (n, t) in a["late"].items()) or "0"
    p(f"| {lab} | {par} | {promise} | {a['accepted']} | {a['refused_at_o']} | {a['confirmed']} | {late} | {a['targets']} / {a['requests']} | {a['requests_delayed']} | {a['stops']} |")


HEAD = ("| Scheme | Setting | Checked when the task is accepted | Accepted at o | Refused at o (known at o) | Confirmed by d | Accepted, not confirmed by d (when known) | Targets satisfied / requests | Requests delayed | Traces with an account stop (EBAR) or an over-committed claim family (RC) |\n"
        "|---|---|---|---:|---:|---:|---|---:|---:|---:|")
PROMISE = {"S2": "nothing; no capacity is reserved", "S3": "the new claim fits RC's reservations where it overlaps (local check)",
           "S4": "the complete claim family fits (account core)", "S4S": "the complete claim family fits; candidate due times", "WC-S": "the complete claim family fits; candidate due times",
           "lift": "as EBAR; UE context retired 2 s after a committed failure (emulation)"}


def main():
    with gzip.open(BURST, "rt") as f:
        B = json.load(f)
    p("# Acceptance, refusal and failure notice per scheme (synthetic traces, existing archives)\n")
    p("## 1. Burst of N = 12 simultaneous fresh NHs, K = C_start = 2, bounded service times, no later handover of the group (40 test seeds, 480 keys)\n")
    p(HEAD)
    for lab, nm, par in (("TC, own setting", "S2", 300), ("TC", "S2", 1100), ("RC, own setting", "S3", [100, 1]),
                         ("WC, own setting", "S4", 1700), ("WC-S, own setting", "S4S", 100), ("WC-S", "S4S", 1100)):
        rs = B[f"A|12|0|test|{nm}|{json.dumps(par)}"]; a = agg(rs)
        JS.setdefault("burst_N12_A", {})[f"{nm}|{json.dumps(par)}"] = a
        line(lab, par, a, PROMISE[nm])
    p("\nNo scheme had more than K procedures executing or more than C_start starts in a slot in this cell "
      f"(ms above K: {sum(v['ms_above_K'] for v in JS['burst_N12_A'].values())}; slots over C_start: {sum(v['slots_over_C'] for v in JS['burst_N12_A'].values())}).\n")

    with gzip.open(R1, "rt") as f:
        d = json.load(f)
    with gzip.open(WCS, "rt") as f:
        w = json.load(f)
    p("## 2. Long-tailed service times, every scheme at the same preferred due 2300 ms, no candidate dues (40 test traces, 2400 keys)\n")
    p(HEAD)
    for lab, nm, key in (("TC", "S2", "test|S2|2300"), ("RC without candidate due times", "S3", "test|S3|[2300, 0]"), ("WC", "S4", "test|S4|2300")):
        a = agg(d["rows"][key]); JS.setdefault("R1_2300", {})[nm] = a
        line(lab, 2300, a, PROMISE[nm])
    a = agg(w["rows"]["test|WCS|2300"]); JS["R1_2300"]["WC-S"] = a
    line("WC-S", 2300, a, PROMISE["WC-S"])
    rv = json.loads(REV.read_text())
    for k in ("emu|R1|2300|None", "lift|R1|2300|2000"):
        t = rv[k]["total"]; JS["R1_2300"][k] = t
    t = rv["lift|R1|2300|2000"]["total"]; e = rv["emu|R1|2300|None"]["total"]
    late = sum(t.get("miss:" + c, 0) for c in CATS)
    p(f"| Emulation of the contract, UE context retired after 2 s | 2300 | {PROMISE['lift']} | {t['acc']} | {t.get('miss:refused_at_o', 0)} | {t['timely']} | "
      f"{late} ({t.get('miss:not_started_by_due_plus_J', 0)} not started by due + J, {t.get('miss:held_unconfirmed_at_a_plus_L', 0)} held at start + L, {t.get('miss:unconfirmed_at_d', 0)} at d) | {t['tgt']} / 2364 | n/a | {t['stop']} |")
    p(f"\nThe emulation without retirement gives {e['timely']} keys, {e['ded']} dedicated, {e['tgt']} targets; "
      f"the account core gives {JS['R1_2300']['S4']['confirmed']} / {JS['R1_2300']['S4']['dedicated']} / {JS['R1_2300']['S4']['targets']}. "
      f"With the 2 s retirement: {t['timely']} keys, {t['ded']} dedicated, {t['tgt']} targets, and {t['retire']} UE contexts released "
      f"({100 * t['retire'] / 2400:.1f}% of the 2400 keys). RC found all K units busy at a reserved start "
      f"{JS['R1_2300']['S3']['reserved_start_found_K_busy']} times.")
    (OUT / "ACCEPTANCE_TABLE.md").write_text("\n".join(MD) + "\n", encoding="utf-8")
    (OUT / "acceptance.json").write_text(json.dumps(JS, indent=1), encoding="utf-8")
    print("\n".join(MD))


if __name__ == "__main__":
    main()
