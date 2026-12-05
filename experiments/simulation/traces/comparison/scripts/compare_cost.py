#!/usr/bin/env python3
"""Synchronization cost and completion: S2 (timer without reservation, per-UE serialized), default S3, EBAR (WC and WC-S).

Same external traces for every scheme (40 test traces per regime).  Two views:
  A  every scheme at its own setting, chosen on the 20 training traces by the study's rule
     (most keys confirmed by d + satisfied targets, then fewer procedures, then the smaller parameter);
  B  every scheme at the same waiting parameter (preferred due time).
Sources: ../data/archives/<regime>.json.gz (S0 = ED-S, S2 = TC, S3 = RC, S3core, S4 = WC),
../data/wc_s/<regime>.json.gz (WC-S) and ../data/wc_sb/<regime>.json.gz (WC-SB).
Intervals: paired per-trace differences, the bootstrap of the held-out studies (10 000 resamples of whole traces,
random.Random(20260924), percentile interval), totals = 40 x the interval of the per-trace mean.

python -B compare_cost.py [OUTDIR]  -> OUTDIR/COMPARISON_TABLES.md, OUTDIR/comparison.json (default ../results)
"""
import gzip, json, random, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent / "data" / "archives"
WCS = HERE.parent / "data" / "wc_s"
WCSB = HERE.parent / "data" / "wc_sb"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "results"
OUT.mkdir(parents=True, exist_ok=True)
REGIMES = ["R0", "R1", "R2_K1", "K4", "R3_load", "P10", "P04", "D2100", "D1600"]
TEST = [str(s) for s in range(8200001, 8200041)]
TRAIN = [str(s) for s in range(8100001, 8100021)]
MD = []; JS = {}


def p(*a):
    MD.append(" ".join(str(x) for x in a))


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[round((n - 1) * .025)], means[round((n - 1) * .975)]


def load(rg):
    with gzip.open(ARCH / f"{rg}.json.gz", "rt") as f:
        d = json.load(f)
    with gzip.open(WCS / f"{rg}.json.gz", "rt") as f:
        w = json.load(f)
    for k, v in w["rows"].items():
        st, nm, par = k.split("|", 2)
        d["rows"][f"{st}|WC-S|{par}"] = v
    d["tuned"]["WC-S"] = w["tuned_WCS"]
    with gzip.open(WCSB / f"{rg}.json.gz", "rt") as f:
        w = json.load(f)
    for k, v in w["rows"].items():
        st, nm, par = k.split("|", 2)
        d["rows"][f"{st}|WC-SB|{par}"] = v
    d["tuned"]["WC-SB"] = w["tuned_WCSB"]
    return d


def row(d, name, par, st="test"):
    return d["rows"].get(f"{st}|{name}|{json.dumps(par)}")


def tune(d, name):
    """The study's rule, re-implemented: score on training, ties -> the smaller parameter."""
    best = None
    for key, tr in d["rows"].items():
        st, nm, par = key.split("|", 2)
        if st != "train" or nm != name:
            continue
        pv = json.loads(par)
        if pv is None:
            continue
        sc = (sum(tr[s]["timely_keys"] + tr[s]["satisfied_targets"] for s in TRAIN), -sum(tr[s]["procedures"] for s in TRAIN))
        k = tuple(pv) if isinstance(pv, list) else (pv,)
        if best is None or sc > best[0] or (sc == best[0] and k < best[2]):
            best = (sc, pv, k)
    return best[1]


def tot(rs):
    f = lambda x: sum(rs[s][x] for s in TEST)
    ex = [e for s in TEST for e in rs[s]["exposure"]]
    ref = sum(rs[s]["misses"].get("refused_at_o", 0) for s in TEST)
    off = f("offered_keys"); tim = f("timely_keys")
    return dict(offered=off, confirmed=tim, refused_at_o=ref, accepted_not_confirmed=off - tim - ref, dedicated=f("dedicated"),
                carried=f("rides"), procedures=f("procedures"), targets=f("satisfied_targets"), requests=f("offered_requests"),
                requests_delayed=f("requests_delayed"), mean_delay=round(statistics.mean(ex), 1) if ex else None,
                max_delay=max(ex) if ex else None, ded_per_key=round(f("dedicated") / tim, 3) if tim else None,
                stops=f("stop"), timer_while_busy=sum(rs[s]["viol"].get("timer_fired_while_ue_busy", 0) for s in TEST))


def diff(a, b, f):
    d = [a[s][f] - b[s][f] for s in TEST]
    lo, hi = boot(d)
    return dict(total=sum(d), lo=round(lo * len(TEST)), hi=round(hi * len(TEST)))


def fd(x):
    return f"{x['total']:+d} ({x['lo']:+d} … {x['hi']:+d})"


LAB = {"S0": "ED-S", "S2": "TC", "S3": "RC", "S3core": "RC without busy planning",
       "S4": "WC", "WC-S": "WC-S", "WC-SB": "WC-SB"}


NM = {"S2": "TC", "S3n": "RC without candidate due times", "S3s": "RC", "WC": "WC", "WCS": "WC-S", "WCSB": "WC-SB"}


def view_a(rg, d):
    p(f"\n### A. Each scheme at its own training-selected setting, {rg}\n")
    p("| Scheme | Setting | Confirmed by d / offered | Refused at o | Accepted, not confirmed by d | Dedicated synchronizations | Carried by a handover | Targets satisfied / requests | Requests delayed | Mean confirmation delay (ms) | Dedicated per confirmed key | Stops (EBAR) or over-commit traces (RC) |")
    p("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    S = {}; sel = {}
    for nm in ("S0", "S2", "S3", "S3core", "S4", "WC-S", "WC-SB"):
        par = None if nm == "S0" else tune(d, nm)
        if nm in d["tuned"]:
            assert par == d["tuned"][nm], (rg, nm, par, d["tuned"][nm])     # the archive's own tuned value
        rs = row(d, nm, par); t = tot(rs); S[nm] = rs; sel[nm] = par
        JS.setdefault(rg, {}).setdefault("tuned", {})[nm] = dict(setting=par, **t)
        st = "–" if nm == "S2" else t["stops"]
        p(f"| {LAB[nm]} | {par if par is not None else '–'} | {t['confirmed']} / {t['offered']} | {t['refused_at_o']} | {t['accepted_not_confirmed']} | {t['dedicated']} | {t['carried']} | "
          f"{t['targets']} / {t['requests']} | {t['requests_delayed']} | {t['mean_delay']} | {t['ded_per_key']} | {st} |")
    p("\nPaired differences on the 40 test traces (a − b, total with 95% interval):\n")
    p("| a − b | Confirmed by d | Dedicated synchronizations | Targets satisfied |")
    p("|---|---|---|---|")
    for a, b in (("S4", "S2"), ("S4", "S3"), ("WC-S", "S2"), ("WC-S", "S3"), ("WC-SB", "S2"), ("WC-SB", "S3"), ("S4", "S0"), ("WC-S", "S0"), ("WC-SB", "S0"), ("S2", "S0")):
        r = {f: diff(S[a], S[b], f) for f in ("timely_keys", "dedicated", "satisfied_targets")}
        JS[rg].setdefault("tuned_paired", {})[f"{a}-{b}"] = r
        p(f"| {LAB[a]} − {LAB[b]} | {fd(r['timely_keys'])} | {fd(r['dedicated'])} | {fd(r['satisfied_targets'])} |")


def view_b(rg, d):
    G = d["grid"]
    p(f"\n### B. Every scheme at the same preferred due time, {rg}: confirmed by d / dedicated synchronizations / targets satisfied\n")
    p("| Due (ms) | TC | RC without candidate due times | RC without busy planning, no candidate due times | WC | RC | WC-S | WC-SB | WC − TC: confirmed | WC − TC: dedicated | WC-S − TC: confirmed | WC-S − TC: dedicated | WC-SB − TC: confirmed | WC-SB − TC: dedicated | WC-SB − TC: targets |")
    p("|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in G:
        cells = []; R = {}
        for key, nm, par in (("S2", "S2", g), ("S3n", "S3", [g, 0]), ("S3core", "S3core", [g, 0]), ("WC", "S4", g), ("S3s", "S3", [g, 1]), ("WCS", "WC-S", g), ("WCSB", "WC-SB", g)):
            rs = row(d, nm, par); R[key] = rs; t = tot(rs)
            cells.append(f"{t['confirmed']} / {t['dedicated']} / {t['targets']}")
            JS.setdefault(rg, {}).setdefault("fixed", {}).setdefault(str(g), {})[key] = t
        dd = {k: diff(R[a], R["S2"], f) for k, a, f in (("wc_c", "WC", "timely_keys"), ("wc_d", "WC", "dedicated"), ("wcs_c", "WCS", "timely_keys"), ("wcs_d", "WCS", "dedicated"),
                                                        ("wcsb_c", "WCSB", "timely_keys"), ("wcsb_d", "WCSB", "dedicated"), ("wcsb_t", "WCSB", "satisfied_targets"))}
        dd["wcsb_s3s_same4"] = all(sum(R["WCSB"][s][f] for s in TEST) == sum(R["S3s"][s][f] for s in TEST) for f in ("timely_keys", "satisfied_targets", "dedicated", "procedures"))
        dd["wcsb_s3s_same4_traces"] = all(R["WCSB"][s][f] == R["S3s"][s][f] for s in TEST for f in ("timely_keys", "satisfied_targets", "dedicated", "procedures"))
        JS[rg]["fixed"][str(g)]["paired"] = dd
        p(f"| {g} | " + " | ".join(cells) + f" | {fd(dd['wc_c'])} | {fd(dd['wc_d'])} | {fd(dd['wcs_c'])} | {fd(dd['wcs_d'])} | {fd(dd['wcsb_c'])} | {fd(dd['wcsb_d'])} | {fd(dd['wcsb_t'])} |")


def summary():
    p("\n## Summary over the nine regimes\n")
    p("View B (same preferred due): number of (regime, due) configurations, of 113, in which EBAR executes fewer / equal / more dedicated synchronizations than TC, "
      "and in which it confirms more / equal / fewer keys by d (totals over the 40 test traces):\n")
    p("| EBAR variant | Dedicated: fewer / equal / more than TC | Confirmed: more / equal / fewer than TC | Fewer dedicated and at least as many keys | ... and at least as many targets | Dedicated per confirmed key lower than TC (exact ratio) |")
    p("|---|---|---|---:|---:|---:|")
    for key, lab in (("WC", "WC"), ("WCS", "WC-S"), ("WCSB", "WC-SB")):
        dl = de = dm = cm = ce = cl = both = perkey = n = all3 = 0
        for rg in REGIMES:
            for g, c in JS[rg]["fixed"].items():
                a, b = c[key], c["S2"]; n += 1
                dl += a["dedicated"] < b["dedicated"]; de += a["dedicated"] == b["dedicated"]; dm += a["dedicated"] > b["dedicated"]
                cm += a["confirmed"] > b["confirmed"]; ce += a["confirmed"] == b["confirmed"]; cl += a["confirmed"] < b["confirmed"]
                both += a["dedicated"] < b["dedicated"] and a["confirmed"] >= b["confirmed"]
                all3 += a["dedicated"] < b["dedicated"] and a["confirmed"] >= b["confirmed"] and a["targets"] >= b["targets"]
                perkey += a["dedicated"] * b["confirmed"] < b["dedicated"] * a["confirmed"]      # exact, no rounding
        JS.setdefault("summary", {})[key] = dict(n=n, ded=(dl, de, dm), conf=(cm, ce, cl), both=both, perkey=perkey, all3=all3)
        p(f"| {lab} | {dl} / {de} / {dm} | {cm} / {ce} / {cl} | {both} | {all3} | {perkey} |")
    p("\nKeys taken on at o and not confirmed by d (view B, every due of the grid). Bounded regimes = all but R1 (99 configurations); R1 = long-tailed service times (14 configurations):\n")
    p("| Scheme | Bounded: configurations with at least one such key | Bounded: such keys in total | Bounded: largest count in one configuration | R1: configurations | R1: such keys in total |")
    p("|---|---:|---:|---:|---:|---:|")
    for key, lab in (("S2", "TC"), ("S3n", "RC without candidate due times"), ("S3s", "RC"), ("WC", "WC"), ("WCS", "WC-S"), ("WCSB", "WC-SB")):
        b = [(c[key]["accepted_not_confirmed"], rg, g) for rg in REGIMES if rg != "R1" for g, c in JS[rg]["fixed"].items()]
        r1 = [c[key]["accepted_not_confirmed"] for c in JS["R1"]["fixed"].values()]
        mx = max(b)
        JS["summary"].setdefault("accepted_not_confirmed", {})[key] = dict(bounded_cfg=sum(x > 0 for x, _, _ in b), bounded_n=len(b), bounded_keys=sum(x for x, _, _ in b),
                                                                         bounded_max=mx, r1_cfg=sum(x > 0 for x in r1), r1_keys=sum(r1))
        p(f"| {lab} | {sum(x > 0 for x, _, _ in b)} of {len(b)} | {sum(x for x, _, _ in b)} | {mx[0]} ({mx[1]}, due {mx[2]}) | {sum(x > 0 for x in r1)} of {len(r1)} | {sum(r1)} |")
    for tag, regs in (("bounded", [r for r in REGIMES if r != "R1"]), ("bounded_K2", [r for r in REGIMES if r not in ("R1", "R2_K1")])):
        cf = [c for rg in regs for g, c in JS[rg]["fixed"].items() if c["S2"]["accepted_not_confirmed"] > 0]
        JS["summary"].setdefault("s2_late_cfgs", {})[tag] = dict(n=len(cf), **{k: dict(confirmed=sum(c[k]["confirmed"] for c in cf), refused_at_o=sum(c[k]["refused_at_o"] for c in cf),
                                                                                  late=sum(c[k]["accepted_not_confirmed"] for c in cf)) for k in ("S2", "S3s", "WC", "WCS", "WCSB")})
        v = JS["summary"]["s2_late_cfgs"][tag]
        p(f"\nIn the {v['n']} {tag.replace('_K2', ', K ≥ 2,')} configurations where TC leaves taken-on keys unconfirmed: confirmed by d / refused at o / taken on and not confirmed: " +
          "; ".join(f"{NM[k]} {v[k]['confirmed']} / {v[k]['refused_at_o']} / {v[k]['late']}" for k in ("S2", "WC", "WCS", "WCSB", "S3s")))
    p("\nKeys refused at o (view B), totals over the grid, per regime:\n")
    p("| Regime | Configurations | Offered keys per configuration | TC | RC without candidate due times | WC | WC-S | WC-SB | RC |")
    p("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for rg in REGIMES:
        F = JS[rg]["fixed"]; n = len(F); off = next(iter(F.values()))["S2"]["offered"]
        s = lambda k: sum(c[k]["refused_at_o"] for c in F.values())
        p(f"| {rg} | {n} | {off} | {s('S2')} | {s('S3n')} | {s('WC')} | {s('WCS')} | {s('WCSB')} | {s('S3s')} |")
    p("\nView A (own training-selected settings), per regime: confirmed by d / dedicated / targets / mean confirmation delay (ms):\n")
    p("| Regime | TC | RC | WC | WC-S | WC-SB |")
    p("|---|---|---|---|---|---|")
    for rg in REGIMES:
        t = JS[rg]["tuned"]
        c = lambda n: f"@{t[n]['setting']}: {t[n]['confirmed']} / {t[n]['dedicated']} / {t[n]['targets']} / {t[n]['mean_delay']}"
        p(f"| {rg} | {c('S2')} | {c('S3')} | {c('S4')} | {c('WC-S')} | {c('WC-SB')} |")
    same = [(rg, g) for rg in REGIMES for g, c in JS[rg]["fixed"].items() if c["paired"]["wcsb_s3s_same4"]]
    samet = [(rg, g) for rg in REGIMES for g, c in JS[rg]["fixed"].items() if c["paired"]["wcsb_s3s_same4_traces"]]
    ncfg = sum(len(JS[rg]["fixed"]) for rg in REGIMES)
    JS["summary"]["wcsb_equals_s3_search"] = dict(n=len(same), of=ncfg, bounded=sum(rg != "R1" for rg, g in same), every_trace=len(samet))
    p(f"\nWC-SB (account core) and RC have the same four totals at {len(same)} of {ncfg} configurations "
      f"({sum(rg != 'R1' for rg, g in same)} of them in the bounded regimes), and the same four counts on every trace at {len(samet)}.")


def main():
    p("# Synchronization cost and completion: TC, RC and EBAR (synthetic traces)\n")
    p("40 test traces per regime; every scheme sees the same traces. TC is the timer without reservation with per-UE "
      "serialization (a timer that fires while its UE executes a procedure is deferred). RC is the "
      "reservation calendar with its own handling choices. EBAR runs on the account code: WC with "
      "one due time, WC-S with candidate due times at admission, WC-SB = WC-S with the runner's refusal of a key whose UE "
      "is executing a procedure replaced by planning that key after the procedure's envelope (the rule RC has). "
      "All settings are chosen on the 20 training traces.")
    for rg in REGIMES:
        d = load(rg)
        p(f"\n## {rg}: {d['note']} (d = o + {d['D']} ms, K = {d['K']}, C_start = {d['C']}; share of keys whose UE has a qualified request before the latest authorization: {d['p_opp_test']:.3f})")
        view_a(rg, d); view_b(rg, d)
    summary()
    (OUT / "COMPARISON_TABLES.md").write_text("\n".join(MD) + "\n", encoding="utf-8")
    (OUT / "comparison.json").write_text(json.dumps(JS, indent=1), encoding="utf-8")
    i = MD.index("\n## Summary over the nine regimes\n")
    print("\n".join(MD[i:]))


if __name__ == "__main__":
    main()
