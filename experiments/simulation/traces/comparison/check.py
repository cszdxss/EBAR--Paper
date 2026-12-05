#!/usr/bin/env python3
"""Check of the comparison tables (regimes, same preferred due time, all configurations, commitments, own
settings, long tails) against the stored data.

  python -B check.py            (standard library only; about 20 s)

1. Recomputes, from the per-trace archives in data/ (archives/, wc_s/, wc_sb/), the totals of every scheme at every
   preferred due time of the nine regimes (113 configurations) and at each scheme's training-selected setting, with
   the functions of scripts/compare_cost.py, and compares them with results/comparison.json.
2. Recomputes the 95% intervals of the tables (the bootstrap of compare_cost.py: 10,000 resamples of whole traces,
   random.Random(20260924), mean of a resample as sum/len) and compares them with results/comparison.json.
3. Recomputes the count of RC with EBAR's handling choices against WC (every trace) and the rows of the long-tail table
   (archives and data/contract_emulation.json).
4. Compares every number of table_values.json with the recomputed values.
Prints `OK <item>` or `DIFF <item> expected ... got ...`; exit code 0 only if everything matches.
"""
import json, random, re, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))
import compare_cost as CC        # noqa: E402  load, row, tune, tot (per-trace archives -> totals)
import acceptance_table as AT    # noqa: E402  agg (per-trace rows -> row of the long-tail table)

REG = CC.REGIMES
TEST = CC.TEST
BOUNDED = [r for r in REG if r != "R1"]
FAIL = []


def say(ok, item, exp=None, got=None):
    if ok:
        print(f"OK {item}")
    else:
        FAIL.append(item)
        print(f"DIFF {item} expected {exp} got {got}")


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed); k = len(diffs)
    means = sorted(sum(rng.choices(diffs, k=k)) / k for _ in range(n))
    return means[round((n - 1) * .025)], means[round((n - 1) * .975)]


CC.boot = boot                   # CC.diff() calls the module's boot


def tokens(s):
    out = []
    for m in re.finditer(r"no search|search|[−+-]?\d[\d,]*(?:\.\d+)?", str(s)):
        t = m.group(0)
        if "search" in t:
            out.append(t); continue
        t = t.replace("−", "-").replace(",", "")
        out.append(float(t) if "." in t else int(t))
    return out


# ---------------------------------------------------------------- 1. totals from the per-trace archives
STORED = json.loads((HERE / "results" / "comparison.json").read_text(encoding="utf-8"))
C = {}; ROWS = {}; ARCH = {}
for rg in REG:
    d = CC.load(rg); ARCH[rg] = d
    C[rg] = {"fixed": {}, "tuned": {}, "D": d["D"], "p_opp_test": d["p_opp_test"], "grid": d["grid"]}
    for g in d["grid"]:
        R = {}
        for key, nm, par in (("S2", "S2", g), ("S3n", "S3", [g, 0]), ("S3core", "S3core", [g, 0]), ("WC", "S4", g), ("S3s", "S3", [g, 1]),
                             ("WCS", "WC-S", g), ("WCSB", "WC-SB", g), ("S3wc", "S3wc", g)):
            R[key] = CC.row(d, nm, par)
            if key != "S3wc":
                C[rg]["fixed"].setdefault(str(g), {})[key] = CC.tot(R[key])
        ROWS[(rg, str(g))] = R
    for nm in ("S0", "S2", "S3", "S3core", "S4", "WC-S", "WC-SB"):
        par = None if nm == "S0" else CC.tune(d, nm)
        if nm in d["tuned"]:
            assert par == d["tuned"][nm], (rg, nm)
        rs = CC.row(d, nm, par)
        C[rg]["tuned"][nm] = dict(setting=par, **CC.tot(rs))
        ROWS[(rg, "tuned", nm)] = rs
same = all(C[rg]["fixed"][g][k] == {f: v for f, v in STORED[rg]["fixed"][g][k].items()} for rg in REG for g in C[rg]["fixed"] for k in C[rg]["fixed"][g]) \
    and all(C[rg]["tuned"][n] == STORED[rg]["tuned"][n] for rg in REG for n in C[rg]["tuned"])
say(same and sum(len(C[rg]["fixed"]) for rg in REG) == 113, "store|comparison.json totals (113 configurations, own settings) = recomputation from per-trace archives")

# ---------------------------------------------------------------- 2. quoted intervals
def g_of(rg):
    return "1100" if "1100" in C[rg]["fixed"] else "900"


P = {}
for rg in REG:
    R = ROWS[(rg, g_of(rg))]
    P[(rg, "fixed")] = {k: CC.diff(R[a], R["S2"], f) for k, a, f in (("wcsb_c", "WCSB", "timely_keys"), ("wcsb_d", "WCSB", "dedicated"), ("wcsb_t", "WCSB", "satisfied_targets"))}
    tp = {}
    for a, b in (("WC-SB", "S2"), ("S4", "S2"), ("S4", "S0")):
        tp[f"{a}-{b}"] = {f: CC.diff(ROWS[(rg, "tuned", a)], ROWS[(rg, "tuned", b)], f) for f in ("timely_keys", "dedicated", "satisfied_targets")}
    P[(rg, "tuned")] = tp
ok = all(P[(rg, "fixed")][k] == STORED[rg]["fixed"][g_of(rg)]["paired"][k] for rg in REG for k in ("wcsb_c", "wcsb_d", "wcsb_t")) and \
    all(P[(rg, "tuned")][k] == STORED[rg]["tuned_paired"][k] for rg in REG for k in P[(rg, "tuned")])
say(ok, "store|bootstrap intervals of the tables = recomputation (seed 20260924, 10,000 resamples)")

# ---------------------------------------------------------------- derived counts (as comparison_tables.py)
def versus_tc(key):
    ded = conf = both = all3 = perkey = 0
    for rg in REG:
        for c in C[rg]["fixed"].values():
            a, t = c[key], c["S2"]
            d_, k_ = a["dedicated"] < t["dedicated"], a["confirmed"] >= t["confirmed"]
            ded += d_; conf += k_; both += d_ and k_; all3 += d_ and k_ and a["targets"] >= t["targets"]
            perkey += a["dedicated"] * t["confirmed"] < t["dedicated"] * a["confirmed"]
    return ded, conf, both, all3, perkey


over = lambda key: sum(x[key]["max_delay"] > int(g) + 520 for rg in BOUNDED for g, x in C[rg]["fixed"].items())
NB = sum(len(C[rg]["fixed"]) for rg in BOUNDED)
F4 = ("timely_keys", "satisfied_targets", "dedicated", "procedures")
same4 = lambda a, b: all(a[s][f] == b[s][f] for s in TEST for f in F4)
eq_tr = [(rg, g) for (rg, g), R in ((k, v) for k, v in ROWS.items() if len(k) == 2) if same4(R["WCSB"], R["S3s"])]
rc_wc_tot = [(rg, g) for (rg, g), R in ((k, v) for k, v in ROWS.items() if len(k) == 2)
             if all(sum(R["S3wc"][s][f] for s in TEST) == sum(R["WC"][s][f] for s in TEST) for f in F4)]
rc_wc_tr = [(rg, g) for (rg, g), R in ((k, v) for k, v in ROWS.items() if len(k) == 2) if same4(R["S3wc"], R["WC"])]
RECOUNT = json.loads((HERE / "results" / "rc_with_ebar_choices.json").read_text(encoding="utf-8"))
say((len(rc_wc_tot), len(rc_wc_tr)) == (RECOUNT["totals_equal"], RECOUNT["traces_equal"]), "store|rc_with_ebar_choices.json = recomputation")
an = {}
for key in ("S2", "S3s", "S3n", "WC", "WCS", "WCSB"):
    b = [C[rg]["fixed"][g][key]["accepted_not_confirmed"] for rg in BOUNDED for g in C[rg]["fixed"]]
    an[key] = (sum(x > 0 for x in b), len(b), sum(b))
late = {}
for tag, regs in (("bounded", BOUNDED), ("bounded_K2", [r for r in BOUNDED if r != "R2_K1"])):
    cf = [c for rg in regs for c in C[rg]["fixed"].values() if c["S2"]["accepted_not_confirmed"] > 0]
    late[tag] = dict(n=len(cf), **{k: dict(confirmed=sum(c[k]["confirmed"] for c in cf), refused_at_o=sum(c[k]["refused_at_o"] for c in cf),
                                            late=sum(c[k]["accepted_not_confirmed"] for c in cf)) for k in ("S2", "WCSB")})
dom = {rg: [sum(c["WCSB"]["dedicated"] < c["S2"]["dedicated"] and c["WCSB"]["confirmed"] >= c["S2"]["confirmed"] for c in C[rg]["fixed"].values()), len(C[rg]["fixed"])] for rg in REG}
rc_b = sum(c["S3s"]["dedicated"] < c["S2"]["dedicated"] and c["S3s"]["confirmed"] >= c["S2"]["confirmed"] for rg in BOUNDED for c in C[rg]["fixed"].values())
validate = re.findall(r"on (\d+) of (\d+) \(planned start, trace\) pairs", (HERE / "data" / "wc_sb" / "VALIDATE.txt").read_text(encoding="utf-8"))

# long-tail table (long-tailed service times, 2300 ms) from the archive and the emulation record
r1 = ARCH["R1"]["rows"]
D6 = {"TC": AT.agg(r1["test|S2|2300"]), "RC": AT.agg(r1["test|S3|[2300, 0]"]), "WC": AT.agg(r1["test|S4|2300"])}
EMU = json.loads((HERE / "data" / "contract_emulation.json").read_text(encoding="utf-8"))


def emu_total(rows):          # the tot() of scripts/contract_emulation.py
    t = {}
    for r in rows:
        for f in ("timely", "ded", "tgt", "proc", "acc", "aboveK", "overC", "overlap", "stop", "held_timely", "held_conf_after_L"):
            t[f] = t.get(f, 0) + r[f]
        if r["retire"] is not None:
            t["retire"] = t.get("retire", 0) + r["retire"]
        for pre, src in (("miss:", "miss"), ("start_rc:", "key_fail_rc"), ("accept_rc:", "accept_rc"), ("viol:", "viol")):
            for k, v in r[src].items():
                t[pre + k] = t.get(pre + k, 0) + v
    return t


lift = emu_total(EMU["lift|R1|2300|2000"]["per_trace"]); emu = emu_total(EMU["emu|R1|2300|None"]["per_trace"])
say(lift == EMU["lift|R1|2300|2000"]["total"] and emu == EMU["emu|R1|2300|None"]["total"], "store|contract_emulation.json totals = sum of its per-trace rows")
ACC = json.loads((HERE / "results" / "acceptance.json").read_text(encoding="utf-8"))
say(all(json.loads(json.dumps(D6[k])) == ACC["R1_2300"][s] for k, s in (("TC", "S2"), ("RC", "S3"), ("WC", "S4"))), "store|acceptance.json (R1, 2300 ms) = recomputation")
CATS = ("no_start_by_latest_start", "not_started_by_due_plus_J", "held_unconfirmed_at_a_plus_L", "unconfirmed_at_d")

# ---------------------------------------------------------------- values of every expected item
fd = lambda x: f"{x['total']:+d} ({x['lo']:+d} … {x['hi']:+d})"
G = {}
COLS5 = {"TC": "S2", "RC": "S3s", "RC without candidate due times": "S3n", "WC": "WC", "WC-SB": "WCSB"}
NAME = {"R0": "Base", "R1": "Long-tailed service times", "R2_K1": "K=1", "K4": "K=4", "R3_load": "A key every 400 ms", "P10": "11% qualifying",
        "P04": "5% qualifying", "D2100": "D=2.1 s", "D1600": "D=1.6 s"}
for rg in REG:
    c = C[rg]["fixed"][g_of(rg)]; pp = P[(rg, "fixed")]
    for col, k in COLS5.items():
        G[f"same_due_main|{rg}|{col}"] = f"{c[k]['confirmed']} / {c[k]['dedicated']} / {c[k]['targets']}"
        G[f"same_due|{rg}|{col}"] = f"{c[k]['confirmed']} / {c[k]['dedicated']} / {c[k]['targets']} / {c[k]['requests_delayed']}"
    G[f"same_due_main|{rg}|WC-SB − TC"] = fd(pp["wcsb_d"])
    G[f"same_due|{rg}|WC-SB − TC: confirmed"] = fd(pp["wcsb_c"]); G[f"same_due|{rg}|WC-SB − TC: dedicated"] = fd(pp["wcsb_d"]); G[f"same_due|{rg}|WC-SB − TC: targets"] = fd(pp["wcsb_t"])
    G[f"regimes|{rg}|Share of keys with a qualifying request"] = f"{C[rg]['p_opp_test']:.3f}"
    t = C[rg]["tuned"]; tp = P[(rg, "tuned")]
    st = lambda v: (f"{v[0]}{', search' if v[1] else ', no search'}" if isinstance(v, list) else str(v))
    cell = lambda n: f"{st(t[n]['setting'])} / {t[n]['confirmed']} / {t[n]['dedicated']} / {t[n]['targets']} / {t[n]['mean_delay']:.0f}"
    for col, n in (("TC", "S2"), ("RC", "S3"), ("WC", "S4"), ("WC-S", "WC-S"), ("WC-SB", "WC-SB")):
        G[f"own_settings|{rg}|{col}"] = cell(n)
    G[f"own_settings|{rg}|WC-SB − TC: dedicated"] = fd(tp["WC-SB-S2"]["dedicated"]); G[f"own_settings|{rg}|WC − TC: dedicated"] = fd(tp["S4-S2"]["dedicated"])
    G[f"own_settings|{rg}|WC − TC: confirmed"] = fd(tp["S4-S2"]["timely_keys"])
for key, lab in (("S3s", "RC"), ("S3n", "RC without candidate due times"), ("WCSB", "WC-SB"), ("WCS", "WC-S"), ("WC", "WC")):
    v = versus_tc(key)
    for h, x in zip(("Fewer dedicated synchronizations than TC", "At least as many keys confirmed", "Both", "Both, and at least as many targets", "Fewer dedicated per confirmed key"), v):
        G[f"all_configs|{lab}|{h}"] = x
for key, lab in (("S2", "TC"), ("S3s", "RC"), ("S3n", "RC without candidate due times"), ("WC", "WC"), ("WCS", "WC-S"), ("WCSB", "WC-SB")):
    G[f"not_confirmed|{lab}|Configurations with such keys"] = f"{an[key][0]} of {an[key][1]}"; G[f"not_confirmed|{lab}|Such keys"] = an[key][2]
for lab, a in D6.items():
    for h, f in (("Taken on", "accepted"), ("Refused at $o$", "refused_at_o"), ("Confirmed by $d$", "confirmed"), ("Taken on, not confirmed", "accepted_not_confirmed"),
                 ("Dedicated", "dedicated"), ("Satisfied targets", "targets")):
        G[f"long_tail_2300|{lab}|{h}"] = a[f]
    G[f"long_tail_2300|{lab}|Traces with an account stop (WC) or an over-committed claim family (RC)"] = f"{a['stops']} of 40"; G[f"long_tail_2300|{lab}|UE contexts released"] = "–"
lt = sum(lift.get("miss:" + c, 0) for c in CATS)
for h, v in (("Taken on", lift["acc"]), ("Refused at $o$", lift.get("miss:refused_at_o", 0)), ("Confirmed by $d$", lift["timely"]), ("Taken on, not confirmed", lt),
             ("Dedicated", lift["ded"]), ("Satisfied targets", lift["tgt"]), ("Traces with an account stop (WC) or an over-committed claim family (RC)", f"{lift['stop']} of 40"),
             ("UE contexts released", lift["retire"])):
    G[f"long_tail_2300|Emulation|{h}"] = v
r0 = C["R0"]; f0 = r0["fixed"]["1100"]; t0 = r0["tuned"]; vs = versus_tc("WCSB"); wc_vs = versus_tc("WC")
over_c = {"TC": over("S2"), "RC": over("S3s"), "RCn": over("S3n"), "WC-S": over("WCS"), "WC-SB": over("WCSB"), "WC": over("WC")}
pct = lambda rg: round(100 * -P[(rg, "tuned")]["S4-S0"]["dedicated"]["total"] / C[rg]["tuned"]["S0"]["dedicated"], 1)
fewq = lambda rg: [-P[(rg, "tuned")]["S4-S0"]["dedicated"]["total"], -P[(rg, "tuned")]["S4-S0"]["dedicated"]["hi"], -P[(rg, "tuned")]["S4-S0"]["dedicated"]["lo"],
                   pct(rg), C[rg]["tuned"]["S0"]["dedicated"], -P[(rg, "tuned")]["S4-S0"]["satisfied_targets"]["total"]]
G.update({
    "summary|test_traces": len(TEST), "summary|training_traces": len(CC.TRAIN), "summary|base_offered_keys": f0["S2"]["offered"], "summary|base_requests": f0["S2"]["requests"],
    "summary|base_share_qualifying_pct": round(100 * r0["p_opp_test"]), "summary|further_regimes": len(REG) - 1, "summary|max_due_times": max(len(C[rg]["grid"]) for rg in REG),
    "summary|configurations": sum(len(C[rg]["fixed"]) for rg in REG),
    "base_refusals|base_wc_refused_at_o": f0["WC"]["refused_at_o"], "base_refusals|base_wc_not_confirmed": f0["WC"]["offered"] - f0["WC"]["confirmed"],
    "summary|wcsb_fewer_ded": vs[0], "summary|wcsb_at_least_keys": vs[1], "summary|wcsb_both": vs[2], "summary|wcsb_both_targets": vs[3], "summary|tc_more_keys": 113 - vs[1],
    "summary|base1100_tc_confirmed": f0["S2"]["confirmed"], "summary|base1100_wcsb_confirmed": f0["WCSB"]["confirmed"], "summary|base1100_wcsb_minus_tc_ded": P[("R0", "fixed")]["wcsb_d"]["total"],
    "summary|rc_eq_wcsb_every_trace": len(eq_tr) if all(rg != "R1" for rg, g in eq_tr) and len(eq_tr) == NB else f"{len(eq_tr)} (bounded: {sum(rg != 'R1' for rg, g in eq_tr)} of {NB})",
    "summary|rc_both": versus_tc("S3s")[2],
    "summary|bounded_cfgs": NB, "summary|wc_unconfirmed": an["WC"][2], "summary|wcs_unconfirmed": an["WCS"][2], "summary|wcsb_unconfirmed": an["WCSB"][2],
    "summary|tc_unconfirmed_keys": an["S2"][2], "summary|tc_unconfirmed_cfgs": an["S2"][0],
    "summary|k2_cfgs": late["bounded_K2"]["n"], "summary|k2_wcsb_confirmed": late["bounded_K2"]["WCSB"]["confirmed"], "summary|k2_tc_confirmed": late["bounded_K2"]["S2"]["confirmed"],
    "summary|wc_within_bound_cfgs": NB - over_c["WC"], "summary|tc_over_bound": over_c["TC"], "summary|wcsb_over_bound": over_c["WC-SB"], "summary|wc_fewer_keys_than_tc": 113 - wc_vs[1],
    "summary|own_tc_due": t0["S2"]["setting"], "summary|own_wcsb_due": t0["WC-SB"]["setting"], "summary|own_tc_confirmed": t0["S2"]["confirmed"], "summary|own_wcsb_confirmed": t0["WC-SB"]["confirmed"],
    "summary|own_tc_ded": t0["S2"]["dedicated"], "summary|own_tc_delay": round(t0["S2"]["mean_delay"]), "summary|own_wcsb_ded": t0["WC-SB"]["dedicated"], "summary|own_wcsb_delay": round(t0["WC-SB"]["mean_delay"]),
    "summary|own_ded_diff": t0["WC-SB"]["dedicated"] - t0["S2"]["dedicated"], "summary|own_delay_diff": round(t0["S2"]["mean_delay"] - t0["WC-SB"]["mean_delay"]),
    "summary|base1100_wcsb_delayed": f0["WCSB"]["requests_delayed"], "summary|base1100_tc_delayed": f0["S2"]["requests_delayed"],
    "summary|k1_tc_confirmed": C["R2_K1"]["fixed"]["1100"]["S2"]["confirmed"], "summary|k1_wcsb_confirmed": C["R2_K1"]["fixed"]["1100"]["WCSB"]["confirmed"],
    "summary|r1_2300_wc": D6["WC"]["confirmed"], "summary|r1_2300_rcn": D6["RC"]["confirmed"], "summary|r1_2300_tc": D6["TC"]["confirmed"],
    "summary|emulation_confirmed": lift["timely"], "summary|emulation_released": lift["retire"],
    "summary|p10_ded": P[("P10", "fixed")]["wcsb_d"]["total"], "summary|p04_ded": P[("P04", "fixed")]["wcsb_d"]["total"],
    "summary|p10_tgt": P[("P10", "fixed")]["wcsb_t"]["total"], "summary|p04_tgt": P[("P04", "fixed")]["wcsb_t"]["total"],
    "summary|p10_wc_vs_eds_pct": pct("P10"), "summary|p04_wc_vs_eds_pct": pct("P04"),
    "setup|training": len(CC.TRAIN), "setup|test": len(TEST), "setup|dues_3100": len(C["R0"]["grid"]), "setup|dues_2100": len(C["D2100"]["grid"]), "setup|dues_1600": len(C["D1600"]["grid"]),
    "setup|configurations": sum(len(C[rg]["fixed"]) for rg in REG), "setup|load_keys": C["R3_load"]["fixed"]["1100"]["S2"]["offered"],
    "setup|load_requests": C["R3_load"]["fixed"]["1100"]["S2"]["requests"],
    "setup|wcsb_validate_pairs": sum(int(a) for a, b in validate) if all(a == b for a, b in validate) else f"not all pairs equal: {validate}",
    "same_due_counts|rc_both_bounded": rc_b, "same_due_counts|rc_both_r1": versus_tc("S3s")[2] - rc_b, "same_due_counts|r1_cfgs": len(C["R1"]["fixed"]), "same_due_counts|tc_more_keys": 113 - vs[1],
    "same_due_counts|rc_eq_wcsb_every_trace": len(eq_tr), "same_due_counts|rc_choices_eq_wc_totals": len(rc_wc_tot), "same_due_counts|rc_choices_eq_wc_traces": len(rc_wc_tr),
    "same_due_counts|rc_choices_differ_r1": sum(1 for k in ROWS if len(k) == 2 and k[0] == "R1" and k not in rc_wc_tot),
    "further_counts|late_cfgs": late["bounded"]["n"], "further_counts|late_tc_confirmed": late["bounded"]["S2"]["confirmed"], "further_counts|late_wcsb_confirmed": late["bounded"]["WCSB"]["confirmed"],
    "further_counts|late_wcsb_refused": late["bounded"]["WCSB"]["refused_at_o"], "further_counts|late_k1": late["bounded"]["n"] - late["bounded_K2"]["n"],
    "further_counts|k2_cfgs": late["bounded_K2"]["n"], "further_counts|k2_wcsb_confirmed": late["bounded_K2"]["WCSB"]["confirmed"], "further_counts|k2_wcsb_refused": late["bounded_K2"]["WCSB"]["refused_at_o"],
    "further_counts|k2_tc_confirmed": late["bounded_K2"]["S2"]["confirmed"], "further_counts|k2_tc_late": late["bounded_K2"]["S2"]["late"],
    "further_counts|own_ded_diff": t0["WC-SB"]["dedicated"] - t0["S2"]["dedicated"], "further_counts|own_delay_diff": round(t0["S2"]["mean_delay"] - t0["WC-SB"]["mean_delay"]),
    "further_counts|fewq|P10": fewq("P10"), "further_counts|fewq|P04": fewq("P04"),
    "further_counts|emu_nolift": [emu["timely"], emu["ded"], emu["tgt"]], "further_counts|emu_wc": [D6["WC"]["confirmed"], D6["WC"]["dedicated"], D6["WC"]["targets"]],
})
for k, v in over_c.items():
    G[f"further_counts|over|{k}"] = v
for rg, v in dom.items():
    G[f"same_due_counts|dom|{rg}"] = v

EXP = json.loads((HERE / "table_values.json").read_text(encoding="utf-8"))
for e in EXP:
    if e["id"] not in G:
        say(False, e["id"], e["expected"], "no value computed"); continue
    got, exp = G[e["id"]], e["expected"]
    gt = tokens(got) if isinstance(got, str) else got
    if isinstance(exp, list):
        ok = (gt if isinstance(gt, list) else [gt]) == exp
    else:
        ok = (gt == [exp]) if isinstance(gt, list) else gt == exp
    say(ok, e["id"], exp, gt)
print(f"{len(EXP)} expected values, {len(FAIL)} differences")
sys.exit(1 if FAIL else 0)
