#!/usr/bin/env python3
"""Re-runs the policies of the ED-S tables (ED, ED-S, WD, MR, MR-flex, WC) and writes their per-trace data.

Linux, python3, gcc.  Reads the bench (../../bench), the held-out trace study (../../../synthetic) and the
account code (../../../account_code); writes into OUTDIR (default ../data).

  1. reruns ED, ED-S, WD, MR, MR-flex, WC on the 40 test traces of R0 (bounded) and R1 (long-tailed) and checks the
     totals against the recorded totals ../data/totals_*.json;
  2. key by key, what candidate due times change for ED on R0 (the 122 capacity refusals, the busy-UE refusals,
     the delays of the keys admitted at another due time);
  3. the two occupancy measures: `peak` (the core's count of claims covering an event instant,
     ebar_dl_inflight) against the number of procedures physically executing ([start, release));
  4. fail-stop episodes with long-tailed service times, per policy;
  5. paired per-trace differences with the bootstrap of the held-out studies (10 000 resamples of whole traces,
     random.Random(20260924), percentile interval of the per-trace mean; totals = interval x 40).

    python3 run_eds_study.py [OUTDIR]  -> stdout, OUTDIR/{per_trace.json, paired_stats.json, key_level_R0.json}
    python3 run_eds_study.py --paired [DATADIR]   step 5 only: rewrites DATADIR/paired_stats.json (default ../data)
                                                  from DATADIR/per_trace.json, keeping its occupancy (any OS, no build)
"""
import collections, json, random, statistics, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1] / "bench"
PAIRED_ONLY = len(sys.argv) > 1 and sys.argv[1] == "--paired"
ARGS = sys.argv[2:] if PAIRED_ONLY else sys.argv[1:]
OUTD = Path(ARGS[0]) if ARGS else HERE.parent / "data"
sys.path.insert(0, str(STUDY))
import harness as H          # noqa: E402
import experiments as E      # noqa: E402

POLICIES = {
    "R0_bounded": ["ED", "ED-S", "WD@900", "MR@900", "MRF@900", "WC@900", "WC@1100", "WC-S@1100"],
    "R1_tail": ["ED", "ED-S", "WD@900", "MR@900", "MRF@900", "WC@900", "WC-S@900", "WD@100", "WC@2300", "WC-S@2300", "WC-S@1100"],
}
import os                                                   # WC is also reported at its training-selected due time
if os.environ.get("EBAR_MF", "1") == "1":
    for _rg in POLICIES:
        _t = json.loads((HERE.parent / "data" / f"totals_{_rg}.json").read_text())["tuned"]["WC"]
        if f"WC@{_t}" not in POLICIES[_rg]:
            POLICIES[_rg].append(f"WC@{_t}")
FIELDS = ("timely_keys", "satisfied_targets", "procedures", "dedicated", "rides", "accepted_keys", "key_delay_sum")


def make(Coord, name, tr, K):
    if name == "ED":
        return Coord(tr, "ED", 40, K)
    if name == "ED-S":
        return Coord(tr, "ED", 40, K, search=E.earliest())
    if name.startswith("WC-S@"):
        return Coord(tr, "WC", int(name[5:]), K, search=E.alternates())
    mode, due = name.split("@")
    return Coord(tr, mode, int(due), K)


def physical(run):
    """Procedures physically executing: a procedure occupies [start, z), z being its release instant."""
    ev = sorted([(p["start"], 1) for p in run.proc] + [(p["z"], -1) for p in run.proc])   # release before start at one instant
    cur = peak = above = 0; last = None
    for t, d in ev:
        if last is not None and cur > run.cap:
            above += t - last
        cur += d; peak = max(peak, cur); last = t
    return peak, above


def rc8_causes(run):
    """Why a key met rc 8 (DL_BUSY).  The executor answers 8 for a key whose UE is executing a procedure or still
    has a pending key; the core's registration answers 8 while the UE context holds a record that is not DONE
    ("one unresolved material per UE context"), which a FAILED task is for the rest of the run."""
    failed = {kid for kid, ph in run.extra["phase_by_key"].items() if ph == 4}
    by_u = collections.defaultdict(list); key_proc = {}
    for p in run.proc:
        by_u[p["u"]].append(p)
        if p["key"]:
            key_proc[p["key"]] = p
    out = collections.Counter()
    for k in run.keys.values():
        if k["accept_rc"] != 8:
            continue
        t, u = k["t"], k["u"]
        busy = [p for p in by_u[u] if p["start"] <= t < p["z"]]
        earlier = [x for x in run.keys.values() if x["u"] == u and x["accepted"] and x["t"] < t and
                   (x["id"] not in key_proc or key_proc[x["id"]]["z"] > t)]
        if busy:
            out["UE busy: " + busy[0]["kind"] + (" (earlier key of the UE)" if busy[0]["key"] else "")] += 1
        elif any(x["id"] not in key_proc for x in earlier):
            out["earlier key of the UE never started and stays pending"] += 1
        elif any(x["id"] in failed for x in run.keys.values() if x["u"] == u and x["accepted"] and x["t"] < t):
            out["earlier task of the UE is FAILED"] += 1
        elif earlier:
            out["earlier key of the UE still waiting for its due time"] += 1
        else:
            out["not classified"] += 1
    return dict(out)


def boot(diffs, seed=20260924, n=10000):          # the stored function (mr_flex/scripts/step4_analyze.py)
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def boot_ratio(a, b, seed=20260924, n=10000):     # 1 - sum(a)/sum(b) over resampled traces, same resampling scheme
    rng = random.Random(seed); idx = range(len(a)); out = []
    for _ in range(n):
        s = rng.choices(idx, k=len(a))
        out.append(100 * (1 - sum(a[i] for i in s) / sum(b[i] for i in s)))
    out.sort()
    return [out[round((n - 1) * .025)], out[round((n - 1) * .975)]]


CONTRASTS = {
    "R0_bounded": [("ED-S", "ED"), ("WC@1100", "ED-S"), ("WC@1100", "ED"), ("WC@900", "ED-S"), ("MRF@900", "ED-S"), ("WC@900", "MRF@900"), ("WC@1100", "MRF@900")],
    "R1_tail": [("ED-S", "ED"), ("WC@900", "ED-S"), ("WC@900", "ED"), ("WC-S@900", "WC@900"), ("WC@2300", "ED-S"), ("WC@2300", "ED")],
}
for _rg in CONTRASTS:                                       # WC at its training-selected planned start against ED-S
    _t = json.loads((HERE.parent / "data" / f"totals_{_rg}.json").read_text())["tuned"]["WC"]
    if (f"WC@{_t}", "ED-S") not in CONTRASTS[_rg]:
        CONTRASTS[_rg].append((f"WC@{_t}", "ED-S"))
METRICS = ("timely_keys", "satisfied_targets", "procedures", "dedicated", "mean_key_delay")


def paired_differences(rows, seeds, show=print):
    paired = {}
    for regime, cs in CONTRASTS.items():
        show(f"-- {regime}")
        for a, b in cs:
            A = [rows[(regime, a)][s] for s in seeds]; B = [rows[(regime, b)][s] for s in seeds]
            out = {}
            for m in METRICS:
                d = [x[m] - y[m] for x, y in zip(A, B)]
                lo, hi = boot(d)
                out[m] = dict(total=sum(d), mean=statistics.mean(d), ci95_mean=[lo, hi], ci95_total=[lo * 40, hi * 40],
                              positive=sum(v > 0 for v in d), zero=sum(v == 0 for v in d), negative=sum(v < 0 for v in d))
            for m in ("procedures", "dedicated"):
                xa = [x[m] for x in A]; xb = [y[m] for y in B]
                out[m]["percent_fewer"] = 100 * (1 - sum(xa) / sum(xb)); out[m]["percent_fewer_ci95"] = boot_ratio(xa, xb)
            pooled = sum(x["key_delay_sum"] for x in A) / sum(x["key_delay_n"] for x in A) - sum(y["key_delay_sum"] for y in B) / sum(y["key_delay_n"] for y in B)
            out["mean_key_delay"]["pooled_difference"] = pooled
            paired[f"{regime}|{a}|{b}"] = out
            show(f"   {a} - {b}")
            for m in METRICS:
                o = out[m]
                extra = f"  {o['percent_fewer']:.1f}% fewer [{o['percent_fewer_ci95'][0]:.1f}, {o['percent_fewer_ci95'][1]:.1f}]" if "percent_fewer" in o else ""
                extra += f"  pooled difference {o['pooled_difference']:+.1f} ms" if "pooled_difference" in o else ""
                tt = f"{o['total']:+8.0f}" if m != "mean_key_delay" else "       ."
                show(f"      {m:18s} total {tt}  mean per trace {o['mean']:+8.2f} [{o['ci95_mean'][0]:+.2f}, {o['ci95_mean'][1]:+.2f}]"
                     f"  total interval [{o['ci95_total'][0]:+.0f}, {o['ci95_total'][1]:+.0f}]  traces +/0/- {o['positive']}/{o['zero']}/{o['negative']}{extra}")
    return paired


def write_paired(paired, occ):
    (OUTD / "paired_stats.json").write_text(json.dumps(dict(method="paired per-trace differences a - b over the 40 test traces; bootstrap of whole traces, "
                                                            "10000 resamples, random.Random(20260924), percentile 95% interval of the per-trace mean; "
                                                            "total interval = 40 x that interval; percent_fewer = 1 - sum(a)/sum(b) with the same resampling",
                                                            contrasts=paired, occupancy=occ), indent=1))


if PAIRED_ONLY:
    _pt = json.loads((OUTD / "per_trace.json").read_text())
    _rows = {tuple(k.split("|")): v for k, v in _pt.items()}
    _occ = json.loads((OUTD / "paired_stats.json").read_text())["occupancy"]
    write_paired(paired_differences(_rows, [str(s) for s in H.TEST_SEEDS], show=lambda *a: None), _occ)
    print("written: paired_stats.json")
    sys.exit(0)

so, _ = H.build(reopen=True)
Base, Coord = H.make_classes(H.load(so))
print("account code built, reopening on")
rows = collections.defaultdict(dict); keys0 = {}
for regime, names in POLICIES.items():
    g = E.REGIMES[regime]
    for name in names:
        for seed in H.TEST_SEEDS:
            run = make(Coord, name, E.gen2(seed, g), g["K"]).execute()
            m = H.metrics(run); s = run.summary
            pk, above = physical(run)
            m.update(physical_peak=pk, physical_ms_above_K=above, ledger_peak=s["peak"], first_broken_ms=s["first_broken_ms"],
                     broken_at_end=s["broken"], tasks_failed=run.extra["tasks_failed"], authorization_failures=run.extra["authorization_failures"],
                     watchdog_reports=len(run.watchdog_results), service_over_500=s["service_over_500"],
                     holding_at_or_over_800=s["holding_at_or_over_800"], accepted_without_timely=s["accepted_without_timely"],
                     observed_late_key=s["observed_late_key"], keys_after_first_stop=s["offered_keys_after_broken"],
                     rc8_causes=rc8_causes(run), mean_key_delay=m["key_delay_sum"] / m["key_delay_n"] if m["key_delay_n"] else None)
            rows[(regime, name)][seed] = m
            if regime.startswith("R0") and name in ("ED", "ED-S"):
                keys0[(name, seed)] = {k["id"]: dict(u=k["u"], t=k["t"], rc=k["accept_rc"], due=k.get("due", 0) - k["t"],
                                                     delay=(k["confirmed"] - k["t"]) if "confirmed" in k else None,
                                                     timely=k.get("confirmed", 10 ** 20) <= k["t"] + 3100) for k in run.keys.values()}


def tot(regime, name, f):
    return sum(rows[(regime, name)][s][f] for s in H.TEST_SEEDS)


# ---------------------------------------------------------------- 1. totals against the recorded results
print("\n== 1. Totals over the 40 test traces, and agreement with the study's recorded results/*.json")
ok = True
for regime, names in POLICIES.items():
    F = json.loads((HERE.parent / "data" / f"totals_{regime}.json").read_text())
    recorded = {"ED": F["policies"]["ED"], "ED-S": F["policies"]["ED-S"]}
    for d, t in F["wc_frontier"].items():
        recorded[f"WC@{d}"] = t
    for d, t in F["wcs_frontier"].items():
        recorded[f"WC-S@{d}"] = t
    for k, t in F["policies"].items():
        if k.split(" ")[0] not in recorded:
            recorded[k.split(" ")[0]] = t
    print(f"-- {regime}")
    print(f"   {'policy':11s} {'timely':>6s} {'targets':>7s} {'proc':>5s} {'dedic':>5s} {'rides':>5s} {'delay':>7s} {'acc':>5s}  recorded")
    for name in names:
        v = {f: tot(regime, name, f) for f in FIELDS}
        delay = v["key_delay_sum"] / tot(regime, name, "key_delay_n")
        if name in recorded:
            same = all(recorded[name][f] == v[f] for f in FIELDS); ok &= same; tag = "equal" if same else "DIFFERENT"
        else:
            tag = "not in the recorded files (stored row, see selfcheck)"
        print(f"   {name:11s} {v['timely_keys']:6d} {v['satisfied_targets']:7d} {v['procedures']:5d} {v['dedicated']:5d} {v['rides']:5d} {delay:7.1f} {v['accepted_keys']:5d}  {tag}")
print("   all compared rows equal to the recorded results:", ok)

# ---------------------------------------------------------------- 2. what candidate due times change for ED (R0)
print("\n== 2. R0, ED against ED-S, key by key (2400 keys)")
c = collections.Counter(); moved_delay = []; kept_delay = []; ed_delay_same = []; moved_off = []
for seed in H.TEST_SEEDS:
    a, b = keys0[("ED", seed)], keys0[("ED-S", seed)]
    for kid in a:
        x, y = a[kid], b[kid]
        c[(f"ED rc {x['rc']}", f"ED-S rc {y['rc']}" + (", timely" if y["timely"] else ", not timely" if y["rc"] == 0 else ""))] += 1
        if y["rc"] == 0:
            (moved_delay if y["due"] != 40 else kept_delay).append(y["delay"])
            if y["due"] != 40:
                moved_off.append(y["due"])
for k, v in sorted(c.items()):
    print(f"   {k[0]:10s} -> {k[1]:26s} {v:5d}")
print(f"   ED-S keys admitted at 40 ms: {len(kept_delay)}, mean key delay {statistics.mean(kept_delay):.1f} ms, max {max(kept_delay)}")
print(f"   ED-S keys admitted at a later due time: {len(moved_delay)}, due offset median {statistics.median(moved_off):.0f} ms, max {max(moved_off)} ms; "
      f"mean key delay {statistics.mean(moved_delay):.1f} ms, median {statistics.median(moved_delay):.0f}, max {max(moved_delay)} ms; all timely: {all(d <= 3100 for d in moved_delay)}")
for name in ("ED", "ED-S", "WC@1100"):
    cc = collections.Counter()
    for s in H.TEST_SEEDS:
        cc.update(rows[("R0_bounded", name)][s]["rc8_causes"])
    print(f"   {name:8s} keys refused with rc 8, by cause: {dict(cc)}")

# ---------------------------------------------------------------- 3 and 4. occupancy measures and fail-stops
print("\n== 3/4. Occupancy and fail-stop, per policy (runs of 40)")
print("   ledger_peak = largest value of ebar_dl_inflight at an event instant: claims of the account that cover that instant")
print("   (reservations and occupancies of refreshes, bookings of ordinary handovers, holdings kept after an overrun).")
print("   physical_peak = largest number of procedures executing at one instant, from the executor's own start and release times.")
occ = {}
for regime, names in POLICIES.items():
    K = E.REGIMES[regime]["K"]
    print(f"-- {regime} (K = {K})")
    print(f"   {'policy':11s} {'ledger>K':>8s} {'phys>K':>6s} {'max phys':>8s} {'ms phys>K':>9s} {'stop runs':>9s} {'stopped at end':>14s} {'failed tasks':>12s} "
          f"{'acc not timely':>14s} {'hold>=800':>9s} {'keys after 1st stop':>19s}")
    for name in names:
        R = [rows[(regime, name)][s] for s in H.TEST_SEEDS]
        o = dict(ledger_gt_K=sum(r["ledger_peak"] > K for r in R), phys_gt_K=sum(r["physical_peak"] > K for r in R),
                 max_phys=max(r["physical_peak"] for r in R), ms_phys_gt_K=sum(r["physical_ms_above_K"] for r in R),
                 stop_runs=sum(r["first_broken_ms"] is not None for r in R), stopped_at_end=sum(bool(r["broken_at_end"]) for r in R),
                 failed_tasks=sum(r["tasks_failed"] for r in R), accepted_not_timely=sum(r["accepted_without_timely"] for r in R),
                 holding_ge_800=sum(r["holding_at_or_over_800"] for r in R), keys_after_first_stop=sum(r["keys_after_first_stop"] for r in R),
                 both=sum(r["ledger_peak"] > K and r["physical_peak"] > K for r in R),
                 ledger_only=sum(r["ledger_peak"] > K and r["physical_peak"] <= K for r in R),
                 physical_only=sum(r["ledger_peak"] <= K and r["physical_peak"] > K for r in R))
        occ[f"{regime}|{name}"] = o
        print(f"   {name:11s} {o['ledger_gt_K']:8d} {o['phys_gt_K']:6d} {o['max_phys']:8d} {o['ms_phys_gt_K']:9d} {o['stop_runs']:9d} {o['stopped_at_end']:14d} {o['failed_tasks']:12d} "
              f"{o['accepted_not_timely']:14d} {o['holding_ge_800']:9d} {o['keys_after_first_stop']:19d}   (ledger and physical {o['both']}, ledger only {o['ledger_only']}, physical only {o['physical_only']})")
    for name in names:
        cc = collections.Counter()
        for s in H.TEST_SEEDS:
            cc.update(rows[(regime, name)][s]["rc8_causes"])
        if regime.startswith("R1"):
            print(f"   {name:11s} rc 8 by cause: {dict(cc)}")

# ---------------------------------------------------------------- 5. paired differences
print("\n== 5. Paired per-trace differences (a - b), 40 traces; stored bootstrap")
paired = paired_differences(rows, H.TEST_SEEDS)

(OUTD / "per_trace.json").write_text(json.dumps({f"{r}|{n}": {str(s): v for s, v in d.items()} for (r, n), d in rows.items()}, indent=1))
write_paired(paired, occ)
(OUTD / "key_level_R0.json").write_text(json.dumps({f"{n}|{s}": v for (n, s), v in keys0.items()}))
print("\nwritten: per_trace.json, paired_stats.json, key_level_R0.json")
sys.exit(0 if ok else 1)
