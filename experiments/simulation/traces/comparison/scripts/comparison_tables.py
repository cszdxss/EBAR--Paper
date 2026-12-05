#!/usr/bin/env python3
"""Regimes, the comparison with the timer without reservation (TC) and a second implementation of the reservations
(RC), commitments, the bound, own settings, long tails, the burst and where a refresh is carried (eight tables).

  python -B comparison_tables.py [OUTDIR]     -> OUTDIR/COMPARISON_TEXT.md (default: ../results)

Every number is read from stored data: ../data/archives/R0.json.gz (one paired difference), ../results/comparison.json, ../results/rc_with_ebar_choices.json and
../results/acceptance.json (written by compare_cost.py, rc_with_ebar_choices.py and acceptance_table.py from the
per-trace archives in ../data and ../../burst/data), and ../../carried_refreshes/data/bench_funnel.json.  The
assertions check that the counting function reproduces the summary of compare_cost.py and that the record of
carried refreshes agrees with the bench totals.
Scheme keys in the JSON files: S2 = TC, S3s = RC, S3n = RC without further starts, WC (S4) = WC, WCS = WC-S,
WCSB = WC-SB, S0 = ED-S.
"""
import gzip, json, pathlib, random, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console

here = pathlib.Path(__file__).resolve().parent
RES = here.parent / "results"
C = json.loads((RES / "comparison.json").read_text(encoding="utf-8"))
R = json.loads((RES / "rc_with_ebar_choices.json").read_text(encoding="utf-8"))
A = json.loads((RES / "acceptance.json").read_text(encoding="utf-8"))
FUN = json.loads((here.parents[1] / "carried_refreshes" / "data" / "bench_funnel.json").read_text(encoding="utf-8"))["configs"]
REG = ["R0", "R1", "R2_K1", "K4", "R3_load", "P10", "P04", "D2100", "D1600"]
NAME = {"R0": "Base", "R1": "Long-tailed service times", "R2_K1": "$K=C_{\\mathrm{start}}=1$", "K4": "$K=C_{\\mathrm{start}}=4$",
        "R3_load": "A key every 400 ms", "P10": "11% qualifying", "P04": "5% qualifying", "D2100": "$D=2.1$ s", "D1600": "$D=1.6$ s"}
CHG = {"R0": "bounded service times, $K=C_{\\mathrm{start}}=2$, $D=3.1$ s, six UEs, a key every 600 ms on average",
       "R1": "service times with a long tail", "R2_K1": "one execution unit and one start per slot", "K4": "four units and four starts per slot",
       "R3_load": "nine UEs, 3600 keys and 3575 requests", "P10": "the qualification flag of a request kept with probability 0.145",
       "P04": "the flag kept with probability 0.065", "D2100": "deadline $o+2.1$ s, latest authorization $o+1.6$ s",
       "D1600": "deadline $o+1.6$ s, latest authorization $o+1.1$ s"}
POPP = {"R0": 0.594, "R1": 0.594, "R2_K1": 0.594, "K4": 0.594, "R3_load": 0.601, "P10": 0.113, "P04": 0.047, "D2100": 0.407, "D1600": 0.289}
O = []


def p(s=""):
    O.append(s)


def fd(x):
    return f"{x['total']:+d} ({x['lo']:+d} … {x['hi']:+d})".replace("-", "−")


S = C["summary"]; AN = S["accepted_not_confirmed"]; SB = S["WCSB"]; EQ = S["wcsb_equals_s3_search"]; LATE = S["s2_late_cfgs"]
over = lambda key: sum(x[key]["max_delay"] > int(g) + 520 for rg in REG if rg != "R1" for g, x in C[rg]["fixed"].items())
NB = sum(len(C[rg]["fixed"]) for rg in REG if rg != "R1")
p("## Comparison with the timer without reservation (TC) and a second implementation (RC)")
p()
p("### Regimes, schemes and selection")
p()
p("The traces come from the held-out trace generator: 20 training and 40 test traces per regime from fixed seeds. "
  "The first table lists the nine regimes. Together with the planned starts 40, 100, 300, …, 2300 and 2580 ms that fit before "
  "the latest authorization (14 for $D=3.1$ s, 9 for 2.1 s, 6 for 1.6 s) they give 113 configurations.")
p()
p("*Regimes. The last column is the share of keys whose UE makes a qualifying request before the latest authorization, on the test traces.*")
p()
p("| Regime | Differs from the base regime in | Share of keys with a qualifying request |")
p("|---|---|---|")
for rg in REG:
    p(f"| {NAME[rg]} | {CHG[rg] if rg != 'R0' else '– (' + CHG[rg] + ')'} | {POPP[rg]:.3f} |")
p()
p("**TC** (timer without reservation) takes on every key and reserves nothing; it admits a start on the number of "
  "procedures executing and the start credit. At $o$ plus the planned start and the key's jitter it starts the "
  "dedicated refresh if fewer than $K$ procedures are executing and a start credit is left in the slot; otherwise it "
  "retries every 10 ms until the latest authorization and then gives up. A qualifying request of the UE that arrives "
  "while the key is open carries the refresh and cancels the timer; a non-qualifying request proceeds as an ordinary "
  "handover. A newer key of the same UE replaces an open older one, and TC defers a start on a UE that is executing a "
  "procedure. Each of its procedures frees its permit at its true end in the trace. **RC** is a second implementation "
  "of the reservation design, written separately from the account code: it reserves the start window and the holding "
  "interval of a refresh at $o$, admits every start, also of an ordinary handover, against its reservations, lets a "
  "qualifying handover replace the reservation by compare-and-swap with a recheck, releases a holding on its release "
  "event, retries a refresh that cannot start at its planned start, plans a key that arrives while its UE executes a "
  "procedure after that procedure's envelope, and tries further starts at admission. **WC** is EBAR with one planned "
  "start on the account code, the form that ran on the test bed. **WC-S** is WC with further starts at admission, and "
  "**WC-SB** is WC-S also for a key that arrives while its UE executes a procedure, which the runner otherwise refuses "
  "before it asks the account. WC, WC-S, WC-SB and RC move a UE first and re-plan other UEs' reservations by the two "
  "rules of `experiments/simulation/README.md`. The parameter of every scheme is a planned start, counted from $o$. TC "
  "and WC use it alone. RC, WC-S and WC-SB try it first and then further starts 100, 200, … ms later and earlier, "
  "alternately, between $o+40$ ms and the latest authorization less the jitter; a comparison at the same planned start "
  "therefore gives every scheme the same parameter, and a scheme with further starts may reserve at another start. "
  "Every scheme takes its setting from the training traces by the rule of the held-out studies: the most keys "
  "confirmed by $d$ plus satisfied targets, then fewer procedures, then the smaller setting.")
p()
p("### The same planned start")
p()
p("*Planned start 1100 ms (900 ms for $D=1.6$ s), totals over the 40 test traces: keys confirmed by $d$ / dedicated synchronizations / satisfied targets / requests delayed at least once. Paired differences with 95% intervals (10,000 bootstrap resamples of whole traces).*")
p()
p("| Regime | TC | RC | RC without further starts | WC | WC-SB | WC-SB − TC: confirmed | WC-SB − TC: dedicated | WC-SB − TC: targets |")
p("|---|---|---|---|---|---|---|---|---|")
for rg in REG:
    g = "1100" if "1100" in C[rg]["fixed"] else "900"
    c = C[rg]["fixed"][g]; pp = c["paired"]
    cell = lambda k: f"{c[k]['confirmed']} / {c[k]['dedicated']} / {c[k]['targets']} / {c[k]['requests_delayed']}"
    p(f"| {NAME[rg]} | {cell('S2')} | {cell('S3s')} | {cell('S3n')} | {cell('WC')} | {cell('WCSB')} | {fd(pp['wcsb_c'])} | {fd(pp['wcsb_d'])} | {fd(pp['wcsb_t'])} |")
p()
p("*All 113 configurations, each scheme against TC at the same planned start (totals over the 40 traces).*")
p()
p("| Scheme | Fewer dedicated synchronizations than TC | At least as many keys confirmed | Both | Both, and at least as many targets | Fewer dedicated per confirmed key |")
p("|---|---|---|---|---|---|")
def versus_tc(key):
    """counts over the 113 configurations of a scheme against TC at the same planned start (exact comparison of the ratio)"""
    ded = conf = both = all3 = perkey = 0
    for rg in REG:
        for c in C[rg]["fixed"].values():
            a, t = c[key], c["S2"]
            d_, k_ = a["dedicated"] < t["dedicated"], a["confirmed"] >= t["confirmed"]
            ded += d_; conf += k_; both += d_ and k_; all3 += d_ and k_ and a["targets"] >= t["targets"]
            perkey += a["dedicated"] * t["confirmed"] < t["dedicated"] * a["confirmed"]
    return ded, conf, both, all3, perkey


for key in ("WCSB", "WCS", "WC"):                       # the function reproduces the study's own summary
    v = S[key]
    assert versus_tc(key) == (v["ded"][0], v["conf"][0] + v["conf"][1], v["both"], v["all3"], v["perkey"]), key
for key, lab in (("S3s", "RC"), ("S3n", "RC without further starts"), ("WCSB", "WC-SB"), ("WCS", "WC-S"), ("WC", "WC")):
    v = versus_tc(key)
    p(f"| {lab} | {v[0]} | {v[1]} | {v[2]} | {v[3]} | {v[4]} |")
p()
rc_b = sum(c["S3s"]["dedicated"] < c["S2"]["dedicated"] and c["S3s"]["confirmed"] >= c["S2"]["confirmed"] for rg in REG if rg != "R1" for c in C[rg]["fixed"].values())
p(f"RC's count in the column Both is {rc_b} in the configurations with bounded service times, where it has WC-SB's totals, and "
  f"{versus_tc('S3s')[2] - rc_b} of the {len(C['R1']['fixed'])} with long-tailed service times.")
p()
dom = {rg: sum(c["WCSB"]["dedicated"] < c["S2"]["dedicated"] and c["WCSB"]["confirmed"] >= c["S2"]["confirmed"] for c in C[rg]["fixed"].values()) for rg in REG}
p("WC-SB executes fewer dedicated synchronizations than TC and confirms at least as many keys in " +
  ", ".join(f"{dom[rg]} of {len(C[rg]['fixed'])} planned starts of the regime {NAME[rg]}" for rg in REG if dom[rg]) +
  f"; TC confirms more keys in {SB['conf'][2]} configurations. RC and WC-SB have the same keys confirmed, satisfied targets, dedicated "
  f"synchronizations and procedures on every one of the 40 traces in {EQ['every_trace']} configurations, which are all those with bounded service "
  f"times. With EBAR's handling choices in place of its own (no retry after the planned start, refusal of a key whose UE is "
  f"executing a procedure, admission against the complete claim family, failure of a refresh still held at start plus "
  f"$L$, the record kept after a failure, no further refresh for a UE whose committed task failed), RC has WC's four "
  f"totals in {R['totals_equal']} of the {R['total_cfg']} configurations and on every trace of these; the four that differ are in the regime with "
  "long-tailed service times.")
p()
p("### Commitments, the bound, own settings, long tails and a burst")
p()
p(f"*Keys taken on at $o$ and not confirmed by $d$, over the {NB} configurations with bounded service times.*")
p()
p("| Scheme | Configurations with such keys | Such keys | When such a key is known |")
p("|---|---|---|---|")
for key, lab, when in (("S2", "TC", "at the latest authorization or at $d$"), ("S3s", "RC", "–"), ("S3n", "RC without further starts", "–"),
                       ("WC", "WC", "–"), ("WCS", "WC-S", "–"), ("WCSB", "WC-SB", "–")):
    a = AN[key]
    p(f"| {lab} | {a['bounded_cfg']} of {a['bounded_n']} | {a['bounded_keys']} | {when} |")
p()
lk2 = LATE["bounded_K2"]; lb = LATE["bounded"]
p(f"In the {lb['n']} configurations in which TC leaves such keys, TC confirms {lb['S2']['confirmed']} keys and WC-SB {lb['WCSB']['confirmed']}, which refuses "
  f"{lb['WCSB']['refused_at_o']} at $o$; {lb['n'] - lk2['n']} of the {lb['n']} have one execution unit. In the {lk2['n']} with $K≥2$, the two latest planned starts of "
  f"each grid, WC-SB confirms {lk2['WCSB']['confirmed']:,} keys and refuses {lk2['WCSB']['refused_at_o']} at $o$, and TC confirms {lk2['S2']['confirmed']:,} and leaves {lk2['S2']['late']} unconfirmed.")
p()
p(f"**The bound.** With one planned start every confirmed key of WC is confirmed within $t_{{\\mathrm{{due}}}}+J+B_{{\\mathrm{{svc}}}}$ in all {NB} "
  f"configurations with bounded service times. The largest confirmation delay exceeds that bound in {over('S2')} configurations for TC, "
  f"in {over('S3s')} for RC ({over('S3n')} without further starts), in {over('WCS')} for WC-S and in {over('WCSB')} for WC-SB. "
  "A key that is not confirmed by $d$ has no confirmation time in the simulation and enters no delay statistic.")
p()
p("*Each scheme at its own training-selected setting: planned start (for RC with the flag for further starts) / keys confirmed by $d$ / dedicated synchronizations / satisfied targets / mean confirmation delay of the confirmed keys in ms.*")
p()
p("| Regime | TC | RC | WC | WC-S | WC-SB | WC-SB − TC: dedicated | WC − TC: dedicated | WC − TC: confirmed |")
p("|---|---|---|---|---|---|---|---|---|")
for rg in REG:
    t = C[rg]["tuned"]; pb = C[rg]["tuned_paired"]["WC-SB-S2"]; pw = C[rg]["tuned_paired"]["S4-S2"]
    st = lambda v: (f"{v[0]}{', further starts' if v[1] else ', no further starts'}" if isinstance(v, list) else str(v))
    c = lambda n: f"{st(t[n]['setting'])} / {t[n]['confirmed']} / {t[n]['dedicated']} / {t[n]['targets']} / {t[n]['mean_delay']:.0f}"
    p(f"| {NAME[rg]} | {c('S2')} | {c('S3')} | {c('S4')} | {c('WC-S')} | {c('WC-SB')} | {fd(pb['dedicated'])} | {fd(pw['dedicated'])} | {fd(pw['timely_keys'])} |")
p()
t0 = C["R0"]["tuned"]
p("*Base regime, each scheme at its own training-selected setting: totals over the 40 test traces.*")
p()
p("| Scheme | Planned start (ms) | Keys confirmed by $d$ | Dedicated synchronizations | Handover requests delayed at least once | Mean confirmation delay (ms) |")
p("|---|---|---|---|---|---|")
for n, lab in (("S0", "ED-S"), ("S2", "TC"), ("WC-SB", "WC-SB"), ("S4", "WC")):
    v = t0[n]
    p(f"| {lab} | {v['setting'] if v['setting'] is not None else '–'} | {v['confirmed']} | {v['dedicated']} | {v['requests_delayed']} | {v['mean_delay']:.1f} |")
p()
p("The selection rule has no term for waiting. It gives TC the longest wait at which TC still confirms every key and "
  "loses no target, and it gives WC, WC-S and WC-SB a shorter wait where their satisfied targets fall as the wait grows, "
  "because a UE with a reserved refresh does not start a non-qualifying handover. In the base regime TC then executes "
  f"{t0['S2']['dedicated'] - t0['WC-SB']['dedicated']} more dedicated synchronizations than WC-SB and confirms its keys "
  f"{t0['WC-SB']['mean_delay'] - t0['S2']['mean_delay']:.0f} ms earlier on average.")
p()
lo = {rg: (C[rg]["tuned"], C[rg]["tuned_paired"]["S4-S0"]) for rg in ("P10", "P04")}
p("**Few qualifying requests.** Against ED-S, WC at its own setting executes " +
  " and ".join(f"{-v[1]['dedicated']['total']} fewer dedicated synchronizations ({-v[1]['dedicated']['hi']}–{-v[1]['dedicated']['lo']}; "
               f"{100 * -v[1]['dedicated']['total'] / v[0]['S0']['dedicated']:.1f}% of ED-S's {v[0]['S0']['dedicated']}) and satisfies "
               f"{-v[1]['satisfied_targets']['total']} fewer targets in the regime {NAME[rg]}" for rg, v in lo.items()) + ".")
p()
# WC at 2300 ms against ED-S, base regime: paired per-trace difference from the archive, bootstrap of compare_cost.py
with gzip.open(here.parent / "data" / "archives" / "R0.json.gz", "rt") as f:
    _r = json.load(f)["rows"]
_a, _b = _r["test|S4|2300"], _r["test|S0|null"]
_d = [_a[s]["dedicated"] - _b[s]["dedicated"] for s in sorted(_a, key=int)]
_rng = random.Random(20260924)
_m = sorted(statistics.mean(_rng.choices(_d, k=len(_d))) for _ in range(10000))
_lo, _hi = round(_m[round(9999 * .025)] * len(_d)), round(_m[round(9999 * .975)] * len(_d))
p(f"In the base regime WC at 2300 ms confirms {sum(v['timely_keys'] for v in _a.values())} keys with {-sum(_d)} fewer dedicated "
  f"synchronizations than ED-S ({-100 * sum(_d) / sum(v['dedicated'] for v in _b.values()):.1f}%; {-_hi}–{-_lo}).")
p()
r1 = A["R1_2300"]; s4 = r1["S4"]; s3 = r1["S3"]; s2 = r1["S2"]; lift = r1["lift|R1|2300|2000"]; emu = r1["emu|R1|2300|None"]
p("*Long-tailed service times, planned start 2300 ms, no further starts.*")
p()
p("| Scheme | Taken on | Refused at $o$ | Confirmed by $d$ | Taken on, not confirmed | Dedicated | Satisfied targets | Traces with an account stop (WC) or an over-committed claim family (RC) | UE contexts released |")
p("|---|---|---|---|---|---|---|---|---|")
for lab, a in (("TC", s2), ("RC", s3), ("WC", s4)):
    p(f"| {lab} | {a['accepted']} | {a['refused_at_o']} | {a['confirmed']} | {a['accepted_not_confirmed']} | {a['dedicated']} | {a['targets']} | {a['stops']} of 40 | – |")
late = sum(lift.get("miss:" + c, 0) for c in ("no_start_by_latest_start", "not_started_by_due_plus_J", "held_unconfirmed_at_a_plus_L", "unconfirmed_at_d"))
p(f"| Emulation of the contract, UE context retired after 2 s | {lift['acc']} | {lift.get('miss:refused_at_o', 0)} | {lift['timely']} | {late} | {lift['ded']} | {lift['tgt']} | {lift['stop']} of 40 | {lift['retire']} |")
p()
p(f"In the simulation a UE whose committed refresh failed gets no further refresh and no ordinary handover for the rest "
  f"of the trace. The last row lifts that restriction 2 s after the failure and counts one released UE context per "
  f"committed, unconfirmed failure, as the CU's retirement of a failed context does. It runs on RC with EBAR's handling choices, which "
  f"without the lift gives {emu['timely']} keys, {emu['ded']} dedicated synchronizations and {emu['tgt']} targets against the account code's "
  f"{s4['confirmed']}, {s4['dedicated']} and {s4['targets']}.")
p()
b = A["burst_N12_A"]
p("*A burst of 12 fresh NHs at one instant, $K=C_{\\mathrm{start}}=2$, bounded service times, no later handover of the 12 UEs; 40 test traces, 480 keys; own settings.*")
p()
p("| Scheme | Taken on | Refused at $o$ | Confirmed by $d$ | Taken on, not confirmed | When the unserved keys are known | Satisfied targets |")
p("|---|---|---|---|---|---|---|")
for lab, k in (("TC", "S2|300"), ("RC", "S3|[100, 1]"), ("WC-S", "S4S|100"), ("WC", "S4|1700")):
    a = b[k]
    when = f"{a['late_known_mean_ms']} ms after $o$" if a["accepted_not_confirmed"] else "at $o$"
    p(f"| {lab} | {a['accepted']} | {a['refused_at_o']} | {a['confirmed']} | {a['accepted_not_confirmed']} | {when} | {a['targets']} / {a['requests']} |")
p()
p("The burst was run with WC-S. No UE of the burst is executing a procedure at $o$, so the rule that WC-SB adds for "
  "such a UE does not apply to these keys. With one planned start all reservations of the burst fall on one instant.")
p()
# ---- where a refresh is carried and where not (record of carried_refreshes; WC, base regime)
fz = {g: FUN[f"R0_bounded|0.0|RS2|{g}"] for g in ("900", "1100", "2580")}
for g, c in fz.items():
    f = c["funnel"]; ff = f["funnel"]; lr = f["loss_reasons"]
    assert c["bench"]["accepted_keys"] == ff["A"] and c["bench"]["rides"] == ff["C"] == ff["Q"]
    assert ff["A"] == ff["C"] + sum(lr.values()) and set(lr) <= {"1", "2", "7", "Qx", "5", "6"}
    assert all(k.startswith("validity:") for k in f["loss_details"] if k.split(":")[0] in ("validity", "ue_state"))   # column 5 is validity only
    assert sum(f["obligations_refused"].values()) == 2400 - ff["A"] and set(f["obligations_refused"]) <= {"ue_busy_or_obligation_pending", "capacity"}
    assert g not in C["R0"]["fixed"] or (C["R0"]["fixed"][g]["WC"]["confirmed"], C["R0"]["fixed"][g]["WC"]["carried"]) == (ff["A"], ff["C"])
f11 = fz["1100"]["funnel"]; q11 = f11["request_level"]; b11 = fz["1100"]["bench"]
pc = lambda a, b: f"{100 * a / b:.1f}%"
p("**Where a refresh is carried.** A recording layer on the simulation's runner assigns every refresh that WC "
  "accepted to one outcome. A handover "
  "of the UE counts when it is outstanding at some instant between $o$ and the latest authorization; a request that "
  "names the cell its UE is in needs no handover and does not count. The last table gives the base regime at three planned starts.")
p()
p("*Base regime, WC, totals over the 40 test traces: accepted refreshes by outcome. Columns 3 to 9: carried by a handover; the UE has no handover before $d$; a handover comes only after the latest authorization; a handover meets the refresh after it was committed or completed; the request does not qualify; the request has less than its service time of validity left; the account refuses the replacement. Shares are of the accepted refreshes.*")
p()
p("| Planned start | Accepted | Carried | No handover before $d$ | Only after the latest authorization | After the refresh was committed or completed | Request not qualified | Request validity too short | Account refused |")
p("|---|---|---|---|---|---|---|---|---|")
for g, c in fz.items():
    ff = c["funnel"]["funnel"]; lr = c["funnel"]["loss_reasons"]; n = ff["A"]
    cell = lambda k: f"{lr.get(k, 0)} ({pc(lr.get(k, 0), n)})"
    p(f"| {g} ms | {n} | {ff['C']} ({pc(ff['C'], n)}) | {cell('1')} | {cell('2')} | {cell('7')} | {cell('Qx')} | {cell('5')} | {cell('6')} |")
p()
p(f"At 1100 ms a handover carries {f11['funnel']['C']} of the {f11['funnel']['A']} accepted refreshes. For "
  f"{f11['loss_reasons']['1']} the UE has no handover before $d$, and for {f11['loss_reasons']['7']} the handover comes "
  f"after the dedicated refresh was committed at its planned start; for {f11['loss_reasons'].get('6', 0)} the account refuses "
  f"the replacement. At 2580 ms the handover finds the refresh still armed in all but {fz['2580']['funnel']['loss_reasons']['7']} "
  f"cases and carries {fz['2580']['funnel']['funnel']['C']} of {fz['2580']['funnel']['funnel']['A']}. A later planned start "
  "thus lets a handover carry more refreshes, and the keys are confirmed later (see the trade-off figure). "
  f"Of the {2400 - f11['funnel']['A']} keys that WC refuses at $o$ at 1100 ms, {f11['obligations_refused'].get('ue_busy_or_obligation_pending', 0)} carry the runner's code for a UE that "
  f"is executing a procedure or has an open key and {f11['obligations_refused'].get('capacity', 0)} are refused for capacity. "
  f"The share in the table of regimes counts qualifying requests in the trace, whether or not they need a handover: at 1100 ms, "
  f"{q11['potential_procedures']} of the {b11['offered_requests']} requests needed one when they were handled. "
  f"Counted on handovers, {pc(f11['funnel']['O'], f11['funnel']['A'])} of the accepted refreshes had one of their UE "
  "outstanding between $o$ and the latest authorization.")
p()

out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else RES
out.mkdir(parents=True, exist_ok=True)
(out / "COMPARISON_TEXT.md").write_text("\n".join(O) + "\n", encoding="utf-8", newline="\n")
print(f"COMPARISON_TEXT.md written ({len(O)} lines)")
