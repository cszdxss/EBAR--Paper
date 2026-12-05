#!/usr/bin/env python3
"""Experiments of the trace bench.  Linux: python3 experiments.py [regime ...]

Every policy sees the same traces.  Parameters of a policy (a due, a threshold) are chosen on the 20 training
seeds (maximize timely keys + satisfied targets; ties: fewer procedures, then the smaller parameter) and evaluated
on the 40 test seeds.  All runs use the account code with reopening on (as the arms reopen_on_K*), which enforces
K and C_start.  Policies named ORACLE read the future of the trace; they are reference points.

Outputs: results/<regime>.json (per-policy totals over the 40 test traces, tuned parameters, bounds).
"""
import collections, hashlib, json, multiprocessing as mp, os, random, sys, time
from pathlib import Path
import harness as H

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
GRID = [40, 100, 300, 500, 700, 900, 1100, 1300, 1500, 1700, 1900, 2100, 2300, 2580]   # the stored due grid
ORACLE_WAITS = [150, 300, 600, 900, 1200, 2580]      # ORACLE rides only a request that arrives within this wait
THETAS = (0.3, 0.5, 0.7)                             # WC-A thresholds
WAITS_A = GRID[1:]                                   # WC-A waits: every due of the grid above 40 ms
# Families of schemes that are compared.  Fixed: WC and WC-S at the 14 dues.  WC-A: 3 thresholds x 13 waits; a
# threshold of 0 (always wait) or above 1 (never wait) is WC-S at that wait or at 40 ms, so WC-A with these two
# added contains WC-S.  ORACLE: 6 waits x 14 fallback dues; "never ride on purpose" is WC-S at the fallback due,
# so the ORACLE family with WC-S added contains WC-S as well.

# ------------------------------------------------------------------ regimes
BASE = dict(n_keys=60, spacing=600, n_ue=6, prob=0.7, lo=0, hi=3000, tail=False, bg=0.3, K=2, C=2, per_ue=None)
REGIMES = collections.OrderedDict([
    ("R0_bounded", dict(BASE, note="stored traces, bounded service times")),
    ("R1_tail", dict(BASE, tail=True, note="stored traces, long-tailed service times")),
    ("R2_tight_capacity", dict(BASE, K=1, C=1, note="stored traces, K = C_start = 1")),
    ("R3_heavy_load", dict(BASE, spacing=400, n_ue=9, n_keys=90, note="NEW: a key every 400 ms, 9 UEs (same per-UE rate)")),
    ("R4_sparse_opportunities", dict(BASE, prob=0.2, note="NEW: an associated request for 20% of the keys")),
    ("R5_dense_opportunities", dict(BASE, prob=0.95, hi=1500, note="NEW: an associated request for 95% of the keys, within 1.5 s")),
    ("R6_heterogeneous_mobility", dict(BASE, per_ue={1: (0.95, 1500), 2: (0.95, 1500), 3: (0.95, 1500), 4: (0.05, 3000), 5: (0.05, 3000), 6: (0.05, 3000)},
                                       note="NEW: UEs 1-3 as R5, UEs 4-6 with an associated request for 5% of the keys")),
])


def rng(seed, i, purpose):
    return random.Random(int(hashlib.sha256(f"{seed}:{i}:{purpose}".encode()).hexdigest()[:16], 16))


def service(seed, i, purpose, sc, tail):
    r = rng(seed, i, purpose); p = r.random(); ordinary = r.randrange(100, 301) if sc else r.randrange(180, 401)
    if tail and p < .03:
        return r.randrange(900, 1101)
    if tail and p < .13:
        return r.randrange(600, 701)
    return ordinary


def gen2(seed, g):
    """The held-out trace generator with its constants made parameters; with BASE it returns the stored trace."""
    keys = []; reqs = []
    for i in range(g["n_keys"]):
        r = rng(seed, i, "key"); t = 100 + i * g["spacing"] + r.randrange(30); u = i % g["n_ue"] + 1
        keys.append(dict(id=i + 1, t=t, u=u, sc_service=service(seed, i, "sc_service", True, g["tail"]), tail=r.randrange(20, 81), jitter=r.randrange(11)))
        prob, hi = (g["per_ue"][u] if g["per_ue"] else (g["prob"], g["hi"]))
        r = rng(seed, i, "associated_request")
        if r.random() < prob:
            at = t + r.randrange(g["lo"], hi + 1)
            reqs.append(dict(id=i * 2 + 1, t=at, u=u, target=r.choice(["B", "C"]), expires=at + 2400, eligible=r.random() < .85,
                             f1_service=service(seed, i, "associated_service", False, g["tail"]), tail=r.randrange(20, 81), origin_key=i + 1))
        r = rng(seed, i, "background_request")
        if r.random() < g["bg"]:
            at = t + r.randrange(600)
            reqs.append(dict(id=i * 2 + 2, t=at, u=r.randrange(1, g["n_ue"] + 1), target=r.choice(["A", "B", "C"]), expires=at + 2400, eligible=True,
                             f1_service=service(seed, i, "background_service", False, g["tail"]), tail=r.randrange(20, 81), origin_key=None))
    cfg = dict(name="near_boundary_tail" if g["tail"] else "uniform", prob=g["prob"], lo=g["lo"], hi=g["hi"], K=g["K"], C=g["C"],
               due=2580 if g["tail"] else 1700, tail=g["tail"])
    return dict(seed=seed, config=cfg, C_start=g["C"], keys=keys, requests=reqs)


# ------------------------------------------------------------------ policies
def alternates(step=100):
    def f(run, k, pref):
        t = k["t"]; out = [pref]; d = step
        while pref + d <= t + 2580 or pref - d >= t + 40:
            if pref + d <= t + 2580:
                out.append(pref + d)
            if pref - d >= t + 40:
                out.append(pref - d)
            d += step
        return out
    return f


def earliest(step=100):
    def f(run, k, pref):
        t = k["t"]
        return [pref] + list(range(pref + step, t + 2581, step))
    return f


def oracle_due(run, k, wmax=2580, fallback=40):
    """ORACLE: reads the future requests of the trace.  The due is set just after the first eligible request of
    this UE that can still carry the refresh and arrives within `wmax` ms; without one the due is `fallback`
    (40: the refresh starts at once)."""
    t, u = k["t"], k["u"]; best = None
    for r in run.trace["requests"]:
        if r["u"] != u or not r["eligible"] or r["target"] == run.pos[u]:
            continue
        if r["t"] <= t:
            st = run.reqs.get(r["id"])
            if st is None or st.get("satisfied") is not None:
                continue
            a = r["t"] + 100 * (-(-(t - r["t"]) // 100))
        else:
            a = r["t"]
        if a + 500 > r["expires"]:
            continue
        off = a - t + 120
        if off <= min(2580, wmax + 120) and (best is None or off < best):
            best = off
    return max(40, best) if best is not None else fallback


def adaptive(theta, dwait, window=2600):
    """Online: per UE, the share of its earlier keys that saw an eligible request within `window` ms (requests
    are observed whatever the due was).  Waits `dwait` if the estimate reaches `theta`, else starts at once."""
    def f(run, k):
        u, t = k["u"], k["t"]; n = hits = 0
        seen = [r["t"] for r in run.reqs.values() if r["u"] == u and r["eligible"]]   # delivered so far
        for kk in run.keys.values():
            if kk["u"] != u or kk["id"] == k["id"] or kk["t"] + window > t:
                continue
            n += 1
            if any(kk["t"] <= rt <= kk["t"] + window for rt in seen):
                hits += 1
        est = (hits + 1) / (n + 2)
        return dwait if est >= theta else 40
    return f


POL = None


SO = None


def init(so):
    global POL
    Base, Coord = H.make_classes(H.load(so))
    POL = dict(Base=Base, Coord=Coord)


def one(a):
    regime, seed, name, mode, par = a
    g = REGIMES[regime]
    tr = gen2(seed, g)
    C = POL["Coord"]
    if name in ("ED", "WD", "MR", "MRF", "WC"):
        run = C(tr, mode, par, g["K"])
    elif name == "ED-S":
        run = C(tr, "ED", 40, g["K"], search=earliest())
    elif name == "WC-S":
        run = C(tr, "WC", par, g["K"], search=alternates())
    elif name == "ORACLE":
        w, fb = par
        run = C(tr, "WC", 40, g["K"], policy=lambda r, k, w=w, fb=fb: oracle_due(r, k, w, fb), search=alternates())
    elif name == "WC-A":
        theta, dwait = par
        run = C(tr, "WC", 40, g["K"], policy=adaptive(theta, dwait), search=alternates())
    else:
        raise ValueError(name)
    t0 = time.perf_counter()
    run.execute()
    m = H.metrics(run); m["wall_ms"] = (time.perf_counter() - t0) * 1000
    return (regime, seed, name, json.dumps(par)), m


def bounds(regime, seeds):
    """Counting bounds that hold for every policy: a key can ride only an eligible request of its UE that is valid
    at some instant of the key's authorization window; one request carries one key."""
    g = REGIMES[regime]; rideable = offered = 0
    for s in seeds:
        tr = gen2(s, g); used = set()
        for k in tr["keys"]:
            offered += 1
            for r in sorted(tr["requests"], key=lambda r: r["t"]):
                if r["id"] in used or r["u"] != k["u"] or not r["eligible"]:
                    continue
                if r["t"] <= k["t"] + 2600 and r["expires"] - 500 >= k["t"]:
                    used.add(r["id"]); rideable += 1; break
    return dict(offered_keys=offered, keys_with_a_usable_eligible_request=rideable, min_dedicated_if_all_keys_served=offered - rideable)


def score(t):
    return (t["timely_keys"] + t["satisfied_targets"], -t["procedures"])


def run_regime(pool, regime):
    jobs = []
    for s in H.TRAIN_SEEDS:
        for mode in ("WD", "MR", "MRF", "WC"):
            for d in GRID:
                jobs.append((regime, s, mode, mode, d))
        for d in GRID:
            jobs.append((regime, s, "WC-S", "WC", d))
            for w in ORACLE_WAITS:
                jobs.append((regime, s, "ORACLE", "WC", (w, d)))
        for theta in THETAS:
            for dw in WAITS_A:
                jobs.append((regime, s, "WC-A", "WC", (theta, dw)))
    res = dict(pool.imap_unordered(one, jobs, chunksize=8))

    def ttot(name, par):
        return H.total([res[(regime, s, name, json.dumps(par))] for s in H.TRAIN_SEEDS])
    train = dict(wc_frontier={str(d): ttot("WC", d) for d in GRID}, wcs_frontier={str(d): ttot("WC-S", d) for d in GRID},
                 wca_grid={f"{th},{dw}": ttot("WC-A", (th, dw)) for th in THETAS for dw in WAITS_A},
                 oracle_family={f"{w},{d}": ttot("ORACLE", (w, d)) for w in ORACLE_WAITS for d in GRID})
    tuned = {}
    for name in ("WD", "MR", "MRF", "WC", "WC-S", "WC-A"):
        pars = sorted({k[3] for k in res if k[0] == regime and k[2] == name}, key=lambda p: json.loads(p) if not isinstance(json.loads(p), list) else tuple(json.loads(p)))
        best = None
        for p in pars:
            t = H.total([res[(regime, s, name, p)] for s in H.TRAIN_SEEDS])
            sc = score(t)
            if best is None or sc > best[0]:
                best = (sc, p)
        tuned[name] = json.loads(best[1])
    jobs = [(regime, s, "ED", "ED", 40) for s in H.TEST_SEEDS] + [(regime, s, "ED-S", "ED", 40) for s in H.TEST_SEEDS]
    for name in ("WD", "MR", "MRF", "WC", "WC-S"):
        jobs += [(regime, s, name, name if name != "WC-S" else "WC", tuned[name]) for s in H.TEST_SEEDS]
    jobs += [(regime, s, "WC-S", "WC", tuned["WC"]) for s in H.TEST_SEEDS]      # search added to WC at WC's own due
    jobs += [(regime, s, "WC-A", "WC", tuple(tuned["WC-A"])) for s in H.TEST_SEEDS]
    for d in GRID:                                                   # the whole WC frontier on the test seeds
        jobs += [(regime, s, "WC", "WC", d) for s in H.TEST_SEEDS]
        jobs += [(regime, s, "WC-S", "WC", d) for s in H.TEST_SEEDS]   # and the same with admission search
    for w in ORACLE_WAITS:                                           # the ORACLE family on the test seeds
        for d in GRID:
            jobs += [(regime, s, "ORACLE", "WC", (w, d)) for s in H.TEST_SEEDS]
    for theta in THETAS:                                             # and every WC-A setting, for the cost view
        for dw in WAITS_A:
            jobs += [(regime, s, "WC-A", "WC", (theta, dw)) for s in H.TEST_SEEDS]
    jobs = list(dict.fromkeys(jobs))
    tres = dict(pool.imap_unordered(one, jobs, chunksize=8))

    def tot(name, par):
        return H.total([tres[(regime, s, name, json.dumps(par))] for s in H.TEST_SEEDS])
    out = dict(regime=regime, settings=REGIMES[regime], tuned=tuned, bounds=bounds(regime, H.TEST_SEEDS), policies={}, wc_frontier={}, wca_grid={},
               train=train)
    out["policies"]["ED"] = tot("ED", 40); out["policies"]["ED-S"] = tot("ED-S", 40)
    out["policies"]["ORACLE-INFO"] = tot("ORACLE", (2580, 40))      # rides whenever a usable request comes, else starts at once
    for name in ("WD", "MR", "MRF", "WC", "WC-S"):
        out["policies"][f"{name}@{tuned[name]}"] = tot(name, tuned[name])
    out["policies"][f"WC-S@{tuned['WC']} (WC's due)"] = tot("WC-S", tuned["WC"])
    out["policies"][f"WC-A@{tuned['WC-A']}"] = tot("WC-A", tuple(tuned["WC-A"]))
    out["wcs_frontier"] = {}; out["oracle_family"] = {}
    for d in GRID:
        out["wc_frontier"][str(d)] = tot("WC", d)
        out["wcs_frontier"][str(d)] = tot("WC-S", d)
        for w in ORACLE_WAITS:
            out["oracle_family"][f"{w},{d}"] = tot("ORACLE", (w, d))
    for theta in THETAS:
        for dw in WAITS_A:
            out["wca_grid"][f"{theta},{dw}"] = tot("WC-A", (theta, dw))
    RES.mkdir(exist_ok=True)
    (RES / f"{regime}.json").write_text(json.dumps(out, indent=1))
    return out


def show(out):
    b = out["bounds"]
    print(f"== {out['regime']}: {out['settings']['note']}; K={out['settings']['K']} C_start={out['settings']['C']}")
    print(f"   bound: {b['offered_keys']} keys offered, {b['keys_with_a_usable_eligible_request']} could ride, so at least {b['min_dedicated_if_all_keys_served']} dedicated if all are served")
    print(f"   {'policy':22s} {'acc':>5s} {'timely':>6s} {'targets':>8s} {'proc':>5s} {'dedic':>5s} {'rides':>5s} {'delay':>7s} {'rideRef':>7s} {'moved':>5s} {'>K':>3s} {'stop':>4s} key_accept_rc / unsatisfied")
    for name, t in out["policies"].items():
        print(f"   {name:22s} {t['accepted_keys']:5d} {t['timely_keys']:6d} {t['satisfied_targets']:5d}/{t['offered_requests']:<4d}{t['procedures']:5d} {t['dedicated']:5d} {t['rides']:5d} "
              f"{t['mean_key_delay']:7.1f} {t['ride_refusals']:7d} {t['search_moved']:5d} {t['runs_peak_above_K']:3d} {t['runs_with_failstop']:4d} {t['key_accept_rc']} / {t['unsatisfied_reasons']}")
    print("   moved: keys admitted at another due than the preferred one; >K: runs (of 40) in which the ledger held more than K"
          " records at some instant; stop: runs with a fail-stop episode")


if __name__ == "__main__":
    # the generalised generator must return the stored trace for the stored settings
    n = 0
    for law, regime in (("bounded", "R0_bounded"), ("tail", "R1_tail")):
        for setname, seeds in (("test", H.TEST_SEEDS), ("training", H.TRAIN_SEEDS)):
            for sd in seeds:
                assert json.dumps(gen2(sd, REGIMES[regime]), sort_keys=True) == json.dumps(H.trace(law, sd, setname), sort_keys=True), (law, sd)
                n += 1
    print(f"generator check: gen2 reproduces all {n} stored traces (bounded and tail, test and training)")
    which = sys.argv[1:] or list(REGIMES)
    so, _ = H.build(reopen=True)          # built once, before the workers start
    print("account code built, reopening on")
    with mp.Pool(int(os.environ.get("CNN_WORKERS", min(10, os.cpu_count() or 2))), initializer=init, initargs=(so,)) as pool:
        for regime in which:
            t0 = time.time()
            show(run_regime(pool, regime))
            print(f"   [{time.time() - t0:.0f} s]", flush=True)
