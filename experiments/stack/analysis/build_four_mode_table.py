#!/usr/bin/env python3
"""Write <results>/FOUR_MODE_TABLE.md: the four-mode table of the main design, the within-round differences and the
runs of every round, from four_modes.json of e2e_summarize.py.

    python -B build_four_mode_table.py [results directory]          default: results

Differences of the per-interval means and the query totals are computed from its values as in key_numbers.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign_runs as VV
S = ROOT / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
four = json.loads((S / "four_modes.json").read_text(encoding="utf-8"))
P = four["main_design"]; R = P["per_round"]; M = P.get("means", {}); C = P.get("contrast", {}); G = P["counts"]
MODES = ("ED", "WD", "MR", "WC")
COLS = [("key", "Key delay $q-o$"), ("iul", "UE2 interruption"), ("sync", "UE2 synchronizations"), ("proc", "Procedures"),
        ("tgt2", "UE2 target delay"), ("ctx", "UE2 context bytes"), ("tgt1", "UE1 target delay")]
CU = [("tcp", "Complete verified at the CU-CP ($t_{cp}$)"), ("te1", "E1 answer attributed ($t_{e1}$)"),
      ("tup", "New key applied at the CU-UP")]
num = lambda v: "–" if v is None else (f"{v:.1f}" if isinstance(v, float) and not float(v).is_integer() else f"{v:.0f}" if isinstance(v, float) else f"{int(v)}")
strata = sorted({k.split("/")[0] for k in M}, key=lambda s: -int(s))
n = {s: M[f"{s}/WC"]["key"]["rounds"] for s in strata}


def mean_cell(c, q):
    return num(c[q]["mean"]) + (f" (n={c[q]['n']})" if c[q]["n"] != c[q]["rounds"] else "")


md = ["# Four-mode table of the main design", "",
      f"{G['runs']} runs, {G['rounds_used']} rounds."
      + (f" Rounds whose runs differ in configuration: {', '.join(P['rounds_mixed_configuration'])}." if P["rounds_mixed_configuration"] else ""), "",
      "*One accepted refresh executed in four ways ($K=C_{\\mathrm{start}}=2$): means over the rounds of each query interval ("
      + ", ".join(f"{n[s]} at {s} ms" for s in strata) + "). UE2 is the refreshed UE and UE1 the other UE; interruption is the sum of $I_{\\mathrm{UL}}$ "
      "over UE2's synchronizations after $o$; times in ms.*", "",
      "| Query interval | Mode | " + " | ".join(t for _, t in COLS) + " |", "|" + "---|" * (len(COLS) + 2)]
for s in strata:
    for m in MODES:
        c = M[f"{s}/{m}"]
        md.append(f"| {s} | {m} | " + " | ".join(mean_cell(c, q) for q, _ in COLS) + " |")
md += ["", "*The three times of the refresh at the CU, means over the same rounds, ms from $o$.*", "",
       "| Query interval | Mode | " + " | ".join(t for _, t in CU) + " |", "|" + "---|" * (len(CU) + 2)]
for s in strata:
    for m in MODES:
        c = M[f"{s}/{m}"]
        md.append(f"| {s} | {m} | " + " | ".join(mean_cell(c, q) for q, _ in CU) + " |")
md += ["", "*Differences within a round over all rounds: the value of the first mode minus that of the second mode in the same round (mean, 95% paired $t$ interval, range; rounds in which the difference has the sign of the mean).*", "",
       "| Difference | Quantity | Rounds | Mean | 95% interval | Range | Same sign |", "|---|---|---|---|---|---|---|"]
READ = [("WD-WC", [("sum_I_UL_ms", "UE2 interruption (ms)"), ("syncs_after_o", "UE2 synchronizations"), ("procedures_0_5s", "procedures"),
                   ("refreshed_context_bytes", "UE2 context bytes"), ("refreshed_target_delay_ms", "UE2 target delay (ms)"),
                   ("t_key_confirmed_ms", "key delay (ms)"), ("second_target_delay_ms", "UE1 target delay (ms)")]),
        ("WC-ED", [("t_key_confirmed_ms", "key delay (ms)")]),
        ("ED-WC", [("sum_I_UL_ms", "UE2 interruption (ms)"), ("refreshed_context_bytes", "UE2 context bytes"), ("second_target_delay_ms", "UE1 target delay (ms)")]),
        ("MR-WC", [("sum_I_UL_ms", "UE2 interruption (ms)"), ("t_key_confirmed_ms", "key delay (ms)"), ("refreshed_context_bytes", "UE2 context bytes"),
                   ("second_target_delay_ms", "UE1 target delay (ms)")])]
for d, qs in READ:
    for f, t in qs:
        c = C.get(f"{d} {f}")
        if not c:
            continue
        if "lo" in c:
            md.append(f"| {d.replace('-', ' − ')} | {t} | {c['n']} | {num(c['mean'])} | {num(c['lo'])} to {num(c['hi'])} | {num(c['min'])} to {num(c['max'])} | {c['same_sign']} of {c['n']} |")
        else:
            md.append(f"| {d.replace('-', ' − ')} | {t} | {c['n']} | {num(c.get('mean'))} | – | – | – |")
md += ["", "*Key-delay differences per query interval: the mean of the first mode minus that of the second mode over the rounds of the interval (ms).*", "",
       "| Difference | " + " | ".join(f"{s} ms ({n[s]} rounds)" for s in strata) + " |", "|---|" + "---|" * len(strata)]
for name, a, b in (("WC − ED", "WC", "ED"), ("MR − WC", "MR", "WC"), ("WD − WC", "WD", "WC")):
    md.append(f"| {name} | " + " | ".join(num(round(M[f'{s}/{a}']['key']['mean'] - M[f'{s}/{b}']['key']['mean'], 1)) for s in strata) + " |")
tot = {k: sum(R[L][m][k] for L in R for m in MODES) for k in ("queries_sent", "queries_accepted", "queries_completed")}
md += ["", f"Query workload of UE1 over the {4 * len(R)} runs: {tot['queries_sent']} queries sent, {tot['queries_accepted']} accepted, "
       f"{tot['queries_completed']} completed (per run and mode: `SUMMARY.md`, section 1).", ""]
md += ["## Runs behind the table", "", "Every mean is over the runs of its mode in the rounds of its query interval; every difference is taken within a round. "
       "`TABLE_TRACE.csv` gives the value of every run for every cell; `figures/round_differences.json` the differences per round.", "",
       "| Round | Query interval/phase | $K$ | ED | WD | MR | WC |", "|---|---|---|---|---|---|---|"]
for L in sorted(R):
    md.append(f"| {L} | {R[L]['WC']['query_sent']} | {R[L]['WC']['K']} | " + " | ".join(f"`{R[L][m]['tag']}`" for m in MODES) + " |")
if P.get("notes"):
    md += ["", *[f"- {x}" for x in P["notes"]]]
(S / "FOUR_MODE_TABLE.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md))
