#!/usr/bin/env python3
"""Check of the tables of ED, ED-S and the waiting modes and of the counts stated with them.

  python -B check.py            (standard library only; about 15 s)

Recomputes from the stored per-trace data (data/per_trace.json: one record per policy and test trace, written by
scripts/run_eds_study.py) the totals of the two tables of totals, the paired differences with the bootstrap of
the trace study (10,000 resamples of whole traces, random.Random(20260924), percentile interval of the per-trace
mean; totals = 40 x that interval), the account stops and claim counts, and the key-by-key statements of
data/key_level_R0.json.  It compares the recomputed paired statistics with data/paired_stats.json and every
number with table_values.json.  Prints `OK <item>` / `DIFF <item> expected ... got ...`; exit code 0 only if all match.
"""
import collections, json, random, re, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PT = json.loads((DATA / "per_trace.json").read_text(encoding="utf-8"))
PS = json.loads((DATA / "paired_stats.json").read_text(encoding="utf-8"))
KL = json.loads((DATA / "key_level_R0.json").read_text(encoding="utf-8"))
T1 = json.loads((DATA / "totals_R1_tail.json").read_text(encoding="utf-8"))
W0 = json.loads((DATA / "totals_R0_bounded.json").read_text(encoding="utf-8"))["tuned"]["WC"]   # WC at its training-selected start
SEEDS = [str(s) for s in range(8200001, 8200041)]
R0, R1 = "R0_bounded", "R1_tail"
FAIL = []


def say(ok, item, exp=None, got=None):
    if ok:
        print(f"OK {item}")
    else:
        FAIL.append(item)
        print(f"DIFF {item} expected {exp} got {got}")


def tokens(s):
    return [float(t) if "." in t else int(t) for t in (m.replace("−", "-").replace(",", "") for m in re.findall(r"[−+-]?\d[\d,]*(?:\.\d+)?", str(s)))]


def boot(diffs, seed=20260924, n=10000):          # the function of run_eds_study.py
    rng = random.Random(seed)
    if all(isinstance(x, int) for x in diffs):     # sum/len equals statistics.mean for integers
        k = len(diffs); means = sorted(sum(rng.choices(diffs, k=k)) / k for _ in range(n))
    else:
        means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def boot_ratio(a, b, seed=20260924, n=10000):
    rng = random.Random(seed); idx = range(len(a)); out = []
    for _ in range(n):
        s = rng.choices(idx, k=len(a))
        out.append(100 * (1 - sum(a[i] for i in s) / sum(b[i] for i in s)))
    out.sort()
    return [out[round((n - 1) * .025)], out[round((n - 1) * .975)]]


rows = lambda reg, name: [PT[f"{reg}|{name}"][s] for s in SEEDS]
tot = lambda reg, name, f: sum(r[f] for r in rows(reg, name))

# ---------------------------------------------------------------- paired differences
METRICS = ("timely_keys", "satisfied_targets", "procedures", "dedicated", "mean_key_delay")
NEED = {(R0, "ED-S", "ED"), (R0, "WC@1100", "ED-S"), (R0, f"WC@{W0}", "ED-S"), (R0, "WC@900", "ED-S"), (R0, "MRF@900", "ED-S"),
        (R1, "ED-S", "ED"), (R1, "WC@900", "ED-S"), (R1, "WC@2300", "ED-S")}
PAIR = {}
for reg, a, b in sorted(NEED):
    A, B = rows(reg, a), rows(reg, b); out = {}
    for m in METRICS:
        d = [x[m] - y[m] for x, y in zip(A, B)]
        lo, hi = boot(d)
        out[m] = dict(total=sum(d), mean=statistics.mean(d), ci95_mean=[lo, hi], ci95_total=[lo * 40, hi * 40],
                      positive=sum(v > 0 for v in d), zero=sum(v == 0 for v in d), negative=sum(v < 0 for v in d))
    for m in ("procedures", "dedicated"):
        xa = [x[m] for x in A]; xb = [y[m] for y in B]
        out[m]["percent_fewer"] = 100 * (1 - sum(xa) / sum(xb)); out[m]["percent_fewer_ci95"] = boot_ratio(xa, xb)
    out["mean_key_delay"]["pooled_difference"] = sum(x["key_delay_sum"] for x in A) / sum(x["key_delay_n"] for x in A) - \
        sum(y["key_delay_sum"] for y in B) / sum(y["key_delay_n"] for y in B)
    PAIR[(reg, a, b)] = out
    st = PS["contrasts"][f"{reg}|{a}|{b}"]
    ok = all(out[m][f] == st[m][f] for m in METRICS for f in ("total", "positive", "zero", "negative")) and \
        all(abs(out[m][f][i] - st[m][f][i]) < 1e-9 for m in METRICS for f in ("ci95_mean", "ci95_total") for i in (0, 1)) and \
        all(abs(out[m]["percent_fewer_ci95"][i] - st[m]["percent_fewer_ci95"][i]) < 1e-9 for m in ("procedures", "dedicated") for i in (0, 1))
    say(ok, f"store|paired_stats.json {reg}|{a}|{b} = recomputation from per_trace.json")


def cell(reg, a, b, m):
    o = PAIR[(reg, a, b)][m]
    if m == "mean_key_delay":
        return f"{o['mean']:+.1f} ({o['ci95_mean'][0]:.1f} to {o['ci95_mean'][1]:.1f})"
    lo, hi = round(o["ci95_total"][0]), round(o["ci95_total"][1])
    if o["total"] == 0 and lo == 0 and hi == 0:
        return "0"
    return f"{o['total']:+d} ({lo} to {hi})"


# ---------------------------------------------------------------- occupancy and stops (account stops per trace, claims above K, procedures executing above K)
def occ(reg, name):
    K = 2; R = rows(reg, name)
    return dict(ledger_gt_K=sum(r["ledger_peak"] > K for r in R), phys_gt_K=sum(r["physical_peak"] > K for r in R),
                stop_runs=sum(r["first_broken_ms"] is not None for r in R), stopped_at_end=sum(bool(r["broken_at_end"]) for r in R),
                failed_tasks=sum(r["tasks_failed"] for r in R))


OCC = {k: occ(*k.split("|")) for k in PS["occupancy"]}
say(all(all(OCC[k][f] == PS["occupancy"][k][f] for f in OCC[k]) for k in OCC), "store|paired_stats.json occupancy = recomputation from per_trace.json")

G = {}
C1 = {"ED": "ED", "ED-S": "ED-S", "WD": "WD@900", "MR": "MR@900", "MR-flex": "MRF@900", "WC, 900 ms": "WC@900", f"WC, {W0} ms": f"WC@{W0}"}
for lab, n in C1.items():
    for h, f in (("Timely keys", "timely_keys"), ("Satisfied targets", "satisfied_targets"), ("Physical procedures", "procedures"),
                 ("Dedicated synchronizations", "dedicated"), ("Refreshes carried by a handover", "rides")):
        G[f"eds_bounded|{lab}|{h}"] = tot(R0, n, f)
    G[f"eds_bounded|{lab}|Mean key delay $q-o$ (ms)"] = f"{tot(R0, n, 'key_delay_sum') / tot(R0, n, 'key_delay_n'):.1f}"
C2 = {"ED-S − ED": ("ED-S", "ED"), f"WC, {W0} ms − ED-S": (f"WC@{W0}", "ED-S"), "WC, 900 ms − ED-S": ("WC@900", "ED-S"), "MR-flex − ED-S": ("MRF@900", "ED-S")}
for lab, (a, b) in C2.items():
    for h, m in (("Timely keys", "timely_keys"), ("Satisfied targets", "satisfied_targets"), ("Physical procedures", "procedures"),
                 ("Dedicated synchronizations", "dedicated"), ("Mean key delay (ms)", "mean_key_delay")):
        G[f"eds_bounded_diff|{lab}|{h}"] = cell(R0, a, b, m)
TAIL_ROWS = {"ED": "ED", "ED-S": "ED-S", "WD": "WD@900", "MR": "MR@900", "MR-flex": "MRF@900", "WC": "WC@900", "WC, 2300 ms": "WC@2300"}
for lab, n in TAIL_ROWS.items():
    for h, f in (("Timely keys", "timely_keys"), ("Satisfied targets", "satisfied_targets"), ("Physical procedures", "procedures"), ("Dedicated synchronizations", "dedicated")):
        G[f"eds_long_tail|{lab}|{h}"] = tot(R1, n, f)
    o = OCC[f"{R1}|{n}"]
    G[f"eds_long_tail|{lab}|Traces with an account stop"] = o["stop_runs"]; G[f"eds_long_tail|{lab}|Traces stopped at the end"] = o["stopped_at_end"]; G[f"eds_long_tail|{lab}|FAILED tasks"] = o["failed_tasks"]

# ---------------------------------------------------------------- key by key (data/key_level_R0.json)
c = collections.Counter(); moved = []
for s in SEEDS:
    a, b = KL[f"ED|{s}"], KL[f"ED-S|{s}"]
    for kid in a:
        x, y = a[kid], b[kid]
        c[(x["rc"], y["rc"], y["timely"])] += 1
        if y["rc"] == 0 and y["due"] != 40:
            moved.append((x, y))
CAP, BUSY = 5, 8          # account refusal for capacity (rc 5) and the runner's refusal for a busy UE (rc 8)
ed_rc = collections.Counter(k[0] for k in c.elements())
mv_ed0 = [(x, y) for x, y in moved if x["rc"] == 0]
p = PAIR[(R0, f"WC@{W0}", "ED-S")]
G.update({
    "eds_bounded_counts|ed_capacity_refused": ed_rc[CAP], "eds_bounded_counts|ed_busy_refused": ed_rc[BUSY],
    "eds_bounded_counts|eds_admits_capacity_refused_timely": sum(v for (a, b, t), v in c.items() if a == CAP and b == 0 and t),
    "eds_bounded_counts|eds_minus_ed_timely": tot(R0, "ED-S", "timely_keys") - tot(R0, "ED", "timely_keys"),
    "eds_bounded_counts|ed_admitted_eds_busy": sum(v for (a, b, t), v in c.items() if a == 0 and b == BUSY),
    "eds_bounded_counts|ed_busy_eds_admitted": sum(v for (a, b, t), v in c.items() if a == BUSY and b == 0),
    "eds_bounded_counts|eds_moved": len(moved), "eds_bounded_counts|eds_moved_median_offset": round(statistics.median(y["due"] for x, y in moved)),
    "eds_bounded_counts|eds_moved_max_offset": max(y["due"] for x, y in moved),
    "eds_bounded_counts|moved_ed_refused": sum(x["rc"] != 0 for x, y in moved), "eds_bounded_counts|moved_ed_refused_capacity": sum(x["rc"] == CAP for x, y in moved),
    "eds_bounded_counts|moved_ed_refused_busy": sum(x["rc"] == BUSY for x, y in moved), "eds_bounded_counts|moved_ed_started": len(mv_ed0),
    "eds_bounded_counts|moved_ed_started_delay_eds": round(statistics.mean(y["delay"] for x, y in mv_ed0)), "eds_bounded_counts|moved_ed_started_delay_ed": round(statistics.mean(x["delay"] for x, y in mv_ed0)),
    "eds_bounded_counts|ed_capacity_eds_at_40": sum(1 for s in SEEDS for kid, x in KL[f"ED|{s}"].items() if x["rc"] == CAP and KL[f"ED-S|{s}"][kid]["rc"] == 0 and KL[f"ED-S|{s}"][kid]["due"] == 40),
    "eds_bounded_counts|eds_r0_failed": tot(R0, "ED-S", "tasks_failed"), "eds_bounded_counts|eds_r0_stops": OCC[f"{R0}|ED-S"]["stop_runs"],
    "eds_bounded_counts|pct_proc": [round(p["procedures"]["percent_fewer"], 1)] + [round(v, 1) for v in p["procedures"]["percent_fewer_ci95"]],
    "eds_bounded_counts|pct_ded": [round(p["dedicated"]["percent_fewer"], 1)] + [round(v, 1) for v in p["dedicated"]["percent_fewer_ci95"]],
    "eds_bounded_counts|fewer_proc_traces": p["procedures"]["negative"], "eds_bounded_counts|fewer_ded_traces": p["dedicated"]["negative"],
    "eds_bounded_counts|fewer_tgt_traces": p["satisfied_targets"]["negative"], "eds_bounded_counts|same_tgt_traces": p["satisfied_targets"]["zero"],
    "eds_bounded_counts|longer_delay_traces": p["mean_key_delay"]["positive"],
})
# ---------------------------------------------------------------- long-tailed service times
r1modes = [k for k in OCC if k.startswith(R1)]
withstop = [OCC[k]["ledger_gt_K"] for k in r1modes if OCC[k]["stop_runs"] > 0]
ci = lambda reg, a, b, m: [PAIR[(reg, a, b)][m]["total"], round(PAIR[(reg, a, b)][m]["ci95_total"][0]), round(PAIR[(reg, a, b)][m]["ci95_total"][1])]
q, e1 = PAIR[(R1, "WC@2300", "ED-S")], PAIR[(R1, "ED-S", "ED")]
pol = T1["policies"]
G.update({
    "eds_long_tail_counts|stopped_at_end": sum(OCC[k]["stopped_at_end"] for k in OCC), "eds_long_tail_counts|r0_stop_traces": sum(OCC[k]["stop_runs"] for k in OCC if k.startswith(R0)),
    "eds_long_tail_counts|r1_ed_stops": OCC[f"{R1}|ED"]["stop_runs"], "eds_long_tail_counts|r1_wd100_stops": OCC[f"{R1}|WD@100"]["stop_runs"],
    "eds_long_tail_counts|ledger_gt_K_range": [min(withstop), max(withstop)], "eds_long_tail_counts|physical_gt_K": sum(OCC[k]["phys_gt_K"] for k in OCC),
    "eds_long_tail_counts|eds_ed_timely": ci(R1, "ED-S", "ED", "timely_keys"), "eds_long_tail_counts|eds_ed_targets": ci(R1, "ED-S", "ED", "satisfied_targets"),
    "eds_long_tail_counts|eds_ed_ded": e1["dedicated"]["total"], "eds_long_tail_counts|eds_stops": OCC[f"{R1}|ED-S"]["stop_runs"], "eds_long_tail_counts|ed_stops": OCC[f"{R1}|ED"]["stop_runs"],
    "eds_long_tail_counts|wc900_eds_proc": ci(R1, "WC@900", "ED-S", "procedures"), "eds_long_tail_counts|wc900_eds_ded": ci(R1, "WC@900", "ED-S", "dedicated"),
    "eds_long_tail_counts|wc900_eds_timely": ci(R1, "WC@900", "ED-S", "timely_keys"), "eds_long_tail_counts|wc900_eds_targets": ci(R1, "WC@900", "ED-S", "satisfied_targets"),
    "eds_long_tail_counts|wc2300_eds_timely": q["timely_keys"]["total"], "eds_long_tail_counts|wc2300_eds_targets": q["satisfied_targets"]["total"],
    "eds_long_tail_counts|wc2300_eds_timely_ci_has_0": q["timely_keys"]["ci95_total"][0] <= 0 <= q["timely_keys"]["ci95_total"][1],
    "eds_long_tail_counts|wc2300_eds_targets_ci_has_0": q["satisfied_targets"]["ci95_total"][0] <= 0 <= q["satisfied_targets"]["ci95_total"][1],
    "eds_long_tail_counts|wc2300_eds_proc": ci(R1, "WC@2300", "ED-S", "procedures"), "eds_long_tail_counts|wc2300_eds_delay_s": round(q["mean_key_delay"]["mean"] / 1000, 1),
    "eds_long_tail_counts|wc2300_stops": OCC[f"{R1}|WC@2300"]["stop_runs"],
    "eds_long_tail_counts|tuned_wd_mr_mrf": [T1["tuned"]["WD"], T1["tuned"]["MR"], T1["tuned"]["MRF"]],
    "eds_long_tail_counts|within_keys": max(pol["ED"]["timely_keys"] - pol[f"{m}@100"]["timely_keys"] for m in ("WD", "MR", "MRF")),
    "eds_long_tail_counts|within_targets": max(pol["ED"]["satisfied_targets"] - pol[f"{m}@100"]["satisfied_targets"] for m in ("WD", "MR", "MRF")),
    "eds_long_tail_counts|stops_at_100": sum(pol[f"{m}@100"]["runs_with_failstop"] for m in ("WD", "MR", "MRF")),
    # WC at its training-selected start against ED-S (base regime)
    "summary|eds_keys": ci(R0, f"WC@{W0}", "ED-S", "timely_keys"), "summary|eds_ded": ci(R0, f"WC@{W0}", "ED-S", "dedicated"),
    "summary|eds_ded_pct": round(p["dedicated"]["percent_fewer"], 1), "summary|eds_proc": p["procedures"]["total"], "summary|eds_fewer_traces": p["dedicated"]["negative"],
    "summary|eds_targets": p["satisfied_targets"]["total"], "summary|eds_delay_ms": round(p["mean_key_delay"]["mean"]),
})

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
