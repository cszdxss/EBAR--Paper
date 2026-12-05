#!/usr/bin/env python3
"""The numbers of the four-mode rounds of the main design (means, within-round differences, interruption, margins,
query workload, schedule) and q - a over all confirming runs (a: the instant the CU-CP authorizes the refresh's
execution, OPPORTUNITY_AUTHORIZED or FALLBACK_AUTHORIZED; q: its KEY_CONFIRMED), computed from results/four_modes.json and results/runs.jsonl.

    python -B key_numbers.py [results directory]     prints the numbers and writes <results>/key_numbers.json

Run e2e_summarize.py first.
"""
import json
import statistics as st
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign_runs as VV
SUM = Path(__file__).resolve().parent.parent / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
four = json.loads((SUM / "four_modes.json").read_text(encoding="utf-8"))
rows = [json.loads(x) for x in (SUM / "runs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
MODES = ("ED", "WD", "MR", "WC")
P = four["main_design"]; R = P["per_round"]
out = {}


def say(k, v):
    out[k] = v
    print(f"{k}: {v}")


iv = {i: [L for L in sorted(R) if R[L]["WC"]["query_interval_ms"] == i] for i in (50, 25)}
say("rounds complete / rounds", f"{P['rounds_complete']} / {P['rounds']}  (runs {P['runs']}; mixed {P['rounds_mixed_configuration']})")
say("rounds per query interval", {i: len(v) for i, v in iv.items()})
print("\nMeans per query interval and mode")
for k, v in P.get("means", {}).items():
    say("means " + k, {q: (c["mean"], c["n"]) for q, c in v.items()})

print("\nWithin-round differences (mean, 95% t interval, range, rounds with the sign of the mean)")
for k, v in P["contrast"].items():
    say("contrast " + k, {x: v.get(x) for x in ("n", "mean", "lo", "hi", "min", "max", "same_sign")})

print("\nKey-delay differences of the per-interval means (per query interval)")
t4 = P.get("means", {})
if t4:
    for name, a, b in (("WC - ED", "WC", "ED"), ("MR - WC", "MR", "WC"), ("WD - WC", "WD", "WC")):
        say("key delay " + name + " per interval", {i: round(t4[f"{i}/{a}"]["key"]["mean"] - t4[f"{i}/{b}"]["key"]["mean"], 1) for i in (50, 25) if f"{i}/{a}" in t4})

print("\nInterruption")
say("refresh I_UL (ED, WD, MR)", P.get("refresh_I_UL"))
say("handover I_UL per mode", P.get("handover_I_UL"))
hd = {m: [R[L]["WC"]["handover_I_UL_ms"] - R[L][m]["handover_I_UL_ms"] for L in R] for m in ("ED", "WD", "MR")}
say("handover I_UL, WC minus mode, mean per round", {m: round(st.mean(v), 1) for m, v in hd.items()})

tags = {R[L][m]["tag"] for L in R for m in MODES}
q = [r for r in rows if r["tag"] in tags]                       # the runs behind the table
say("four-mode runs", len(q))
say("key confirmed before the deadline", f"{sum(r['margin_to_deadline_ms'] is not None and r['margin_to_deadline_ms'] > 0 for r in q)} of {len(q)}")
say("smallest margin to the deadline (ms)", min(r["margin_to_deadline_ms"] for r in q if r["margin_to_deadline_ms"] is not None))
say("both targets reached", f"{sum(r['refreshed_target_delay_ms'] is not None and r['second_target_delay_ms'] is not None for r in q)} of {len(q)}")
say("procedures per mode", {m: sorted({r["procedures_0_5s"] for r in q if r["mode"] == m}) for m in MODES})
say("synchronizations of the refreshed UE per mode", {m: sorted({r["sync_kinds"] for r in q if r["mode"] == m}) for m in MODES})
say("outcome as designed", f"{sum(bool(r['outcome_as_designed']) for r in q)} of {len(q)}")
say("q - a over all confirming runs of the plans", four.get("q_minus_a_all"))
qq = [r["q_minus_a_ms"] for r in q if r.get("q_minus_a_ms") is not None]
say("q - a over the four-mode runs (n, max)", (len(qq), max(qq)))
er = [r for r in q if r.get("emulator_rate_min") is not None]
say("emulator pace, simulated ms per wall-clock ms (min, median of medians, max)",
    (min(r["emulator_rate_min"] for r in er), round(st.median(r["emulator_rate_median"] for r in er), 3), max(r["emulator_rate_max"] for r in er)))
say("queries: sent, accepted, completed (totals)", (sum(r["queries_sent"] for r in q), sum(r["queries_accepted"] for r in q), sum(r["queries_completed"] for r in q)))
say("schedule kept within 20 ms", f"{sum((r.get('schedule_max_lateness_ms') or 0) <= 20 for r in q)} of {len(q)}; largest {max(r.get('schedule_max_lateness_ms') or 0 for r in q)} ms")
say("install after o (median, max ms)", (round(st.median(r["install_ms"] for r in q), 1), max(r["install_ms"] for r in q)))
for name, key in (("Four modes, one moving UE (K = 1)", "one_ue_k1"), ("Four modes with a 45 s pause before each run", "control_with_pause")):
    B = four.get(key) or {}
    if B.get("contrast"):
        print(); print(name)
        say(key + " rounds complete / rounds", f"{B['rounds_complete']} / {B['rounds']}")
        for k, v in B.get("means", {}).items():
            say(key + " means " + k, {q2: (c["mean"], c["n"]) for q2, c in v.items()})
        for k, v in B["contrast"].items():
            say(key + " contrast " + k, {x: v.get(x) for x in ("n", "mean", "lo", "hi", "min", "max", "same_sign")})
(SUM / "key_numbers.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
