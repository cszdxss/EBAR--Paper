#!/usr/bin/env python3
"""Check of the table of carried refreshes and the counts stated with it (refusal codes of WC at o in the base
regime), against data/bench_funnel.json.

  python -B check.py            (standard library only; about 1 s)

data/bench_funnel.json holds, per configuration (regime | intra-DU share | rule set | due time), the bench totals of
the run and the classification of every accepted refresh written by scripts/bench_adapter.py and scripts/funnel.py.
The table uses the base regime ("R0_bounded"), intra-DU share 0.0 and rule set RS2 (both kinds of intra-CU
handover may carry the refresh, as in the trace generator).  Outcome codes: 1 = no handover before d, 2 = only after
the latest authorization, 7 = after the refresh was committed or completed, Qx = request not qualified,
5 = request validity too short, 6 = the account refused the replacement.
"""
import json, re, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
FUN = json.loads((HERE / "data" / "bench_funnel.json").read_text(encoding="utf-8"))["configs"]
CMP = json.loads((HERE.parent / "comparison" / "results" / "comparison.json").read_text(encoding="utf-8"))
FAIL = []


def say(ok, item, exp=None, got=None):
    if ok:
        print(f"OK {item}")
    else:
        FAIL.append(item)
        print(f"DIFF {item} expected {exp} got {got}")


def tokens(s):
    return [float(t) if "." in t else int(t) for t in (m.replace("−", "-").replace(",", "") for m in re.findall(r"[−+-]?\d[\d,]*(?:\.\d+)?", str(s)))]


fz = {g: FUN[f"R0_bounded|0.0|RS2|{g}"] for g in ("900", "1100", "2580")}
ok = True
for g, c in fz.items():                     # the assertions of comparison_tables.py
    f = c["funnel"]; ff = f["funnel"]; lr = f["loss_reasons"]
    ok &= c["bench"]["accepted_keys"] == ff["A"] and c["bench"]["rides"] == ff["C"] == ff["Q"]
    ok &= ff["A"] == ff["C"] + sum(lr.values()) and set(lr) <= {"1", "2", "7", "Qx", "5", "6"}
    ok &= sum(f["obligations_refused"].values()) == 2400 - ff["A"] and set(f["obligations_refused"]) <= {"ue_busy_or_obligation_pending", "capacity"}
    if g in CMP["R0"]["fixed"]:
        ok &= (CMP["R0"]["fixed"][g]["WC"]["confirmed"], CMP["R0"]["fixed"][g]["WC"]["carried"]) == (ff["A"], ff["C"])
say(ok, "store|bench_funnel.json: every accepted refresh has one outcome; totals equal the bench and ../comparison (WC, base regime)")

G = {}
pc = lambda a, b: f"{100 * a / b:.1f}%"
for g, c in fz.items():
    ff = c["funnel"]["funnel"]; lr = c["funnel"]["loss_reasons"]; n = ff["A"]
    cell = lambda k: f"{lr.get(k, 0)} ({pc(lr.get(k, 0), n)})"
    for h, v in (("Accepted", n), ("Carried", f"{ff['C']} ({pc(ff['C'], n)})"), ("No handover before $d$", cell("1")), ("Only after the latest authorization", cell("2")),
                 ("After the refresh was committed or completed", cell("7")), ("Request not qualified", cell("Qx")), ("Request validity too short", cell("5")),
                 ("Account refused", cell("6"))):
        G[f"carried|{g}|{h}"] = v
f11 = fz["1100"]["funnel"]; f25 = fz["2580"]["funnel"]
G.update({
    "summary|carried_1100": [f11["funnel"]["C"], f11["funnel"]["A"]], "summary|carried_2580": [f25["funnel"]["C"], f25["funnel"]["A"]],
    "summary|no_handover_1100": f11["loss_reasons"]["1"], "summary|after_commit_1100": f11["loss_reasons"]["7"], "summary|refused_1100": f11["loss_reasons"].get("6", 0),
    "further_counts|carried_1100": [f11["funnel"]["C"], f11["funnel"]["A"]], "further_counts|no_handover_1100": f11["loss_reasons"]["1"], "further_counts|after_commit_1100": f11["loss_reasons"]["7"],
    "further_counts|refused_1100": f11["loss_reasons"].get("6", 0), "further_counts|after_commit_2580": f25["loss_reasons"]["7"], "further_counts|carried_2580": [f25["funnel"]["C"], f25["funnel"]["A"]],
    "further_counts|refused_busy_or_open": f11["obligations_refused"].get("ue_busy_or_obligation_pending", 0),
    "base_refusals|refused_busy_or_open": f11["obligations_refused"].get("ue_busy_or_obligation_pending", 0),
    "base_refusals|refused_capacity": sum(v for k, v in f11["obligations_refused"].items() if k != "ue_busy_or_obligation_pending"),
    "further_counts|requests_needing_handover": [f11["request_level"]["potential_procedures"], fz["1100"]["bench"]["offered_requests"]],
    "further_counts|outstanding_pct": round(100 * f11["funnel"]["O"] / f11["funnel"]["A"], 1),
})
EXP = json.loads((HERE / "table_values.json").read_text(encoding="utf-8"))
for e in EXP:
    if e["id"] not in G:
        say(False, e["id"], e["expected"], "no value computed"); continue
    got, exp = G[e["id"]], e["expected"]
    gt = tokens(got) if isinstance(got, str) else got
    ok = ((gt if isinstance(gt, list) else [gt]) == exp) if isinstance(exp, list) else (((gt == [exp]) if isinstance(gt, list) else gt == exp))
    say(ok, e["id"], exp, gt)
print(f"{len(EXP)} expected values, {len(FAIL)} differences")
sys.exit(1 if FAIL else 0)
