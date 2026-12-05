#!/usr/bin/env python3
"""Runs S0-S4 on the nine regimes of the comparison.  Linux: bash ../../bench/run.sh run_study.py [regime ...]

The regimes P10/P04 change only the share of qualifying requests; K, C_start, D and the service laws are
parameters of the generator.  Every tunable scheme gets the parameter that maximizes timely keys + satisfied targets
on the 20 training traces (ties: fewer procedures, then the smaller parameter; experiments.score) and is evaluated
on the 40 test traces.  Every scheme sees the same traces.

Outputs: results/<regime>.json.gz  (per-trace rows for every scheme and parameter, train and test; tuned values).
"""
import collections, gzip, json, multiprocessing as mp, os, random, hashlib, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bench"))
import schemes as S  # noqa: E402

H, E = S.H, S.E
HERE = Path(__file__).resolve().parent
RES = HERE.parent / "data" / "archives"
BASE = E.BASE
XS = [600, 1100, 1700, 2600]                    # exposure caps of the equal-exposure frontier (ms after o)


def thin_q(target, seeds):
    """Share q of requests that keep their qualification flag so that the share of keys whose UE has a qualified
    request in (o, o+2600] equals `target` (bisection on the training traces; deterministic)."""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        q = (lo + hi) / 2
        if p_opp(dict(BASE), seeds, q) < target:
            lo = q
        else:
            hi = q
    return round((lo + hi) / 2, 5)


def thin(tr, q):
    for r in tr["requests"]:
        if r["eligible"]:
            x = random.Random(int(hashlib.sha256(f"{tr['seed']}:{r['id']}:thin".encode()).hexdigest()[:16], 16)).random()
            r["eligible"] = x < q
    return tr


def p_opp(g, seeds, q=None, D=3100):
    n = hit = 0
    for sd in seeds:
        tr = E.gen2(sd, g)
        if q is not None:
            thin(tr, q)
        for k in tr["keys"]:
            n += 1
            hit += any(r["u"] == k["u"] and r["eligible"] and k["t"] < r["t"] <= k["t"] + D - 500 for r in tr["requests"])
    return hit / n


REGIMES = collections.OrderedDict([
    ("R0", dict(g=E.REGIMES["R0_bounded"], D=3100, note="stored bounded traces, K = C_start = 2")),
    ("R1", dict(g=E.REGIMES["R1_tail"], D=3100, note="stored long-tailed traces, K = C_start = 2")),
    ("R2_K1", dict(g=E.REGIMES["R2_tight_capacity"], D=3100, note="bounded traces, K = C_start = 1")),
    ("K4", dict(g=dict(BASE, K=4, C=4), D=3100, note="bounded traces, K = C_start = 4")),
    ("R3_load", dict(g=E.REGIMES["R3_heavy_load"], D=3100, note="a key every 400 ms, 9 UEs")),
    ("P10", dict(g=BASE, D=3100, opp=0.10, note="bounded traces, qualification thinned: P(qualified request of the UE within LA) = 0.10")),
    ("P04", dict(g=BASE, D=3100, opp=0.04, note="bounded traces, qualification thinned: P = 0.04")),
    ("D2100", dict(g=BASE, D=2100, note="bounded traces, d = o + 2100 (LA = o + 1600)")),
    ("D1600", dict(g=BASE, D=1600, note="bounded traces, d = o + 1600 (LA = o + 1100)")),
])

CLS = {}; QS = {}


def init(sos):
    for D, so in sos.items():
        L = H.load(so); CLS[D] = S.make_classes(L)


def trace(regime, seed):
    R = REGIMES[regime]; tr = E.gen2(seed, R["g"])
    if "opp" in R:
        thin(tr, R["q"])
    return tr


def grid(D):
    return [d for d in E.GRID if d + S.J <= D - S.B_SVC]


def make(regime, seed, name, par):
    R = REGIMES[regime]; D = R["D"]; LA = D - S.B_SVC; K = R["g"]["K"]
    Base, Coord, BRun = CLS[D]; tr = trace(regime, seed)
    if name == "S0":
        return Coord(tr, "ED", 40, K, search=S.earliest(LA, cap=par))
    if name == "S4":
        return Coord(tr, "WC", par, K)
    if name == "S1a":
        return BRun(tr, K, S.NoReservation("a"), D)
    if name == "S1b":
        return BRun(tr, K, S.NoReservation("b", latest=par), D)
    if name == "S2":
        return BRun(tr, K, S.NoReservation("timer", par), D)
    if name == "S3":
        return BRun(tr, K, S.Reserving(par[0], bool(par[1]), **S.S3_FINAL), D)
    if name == "S3core":
        return BRun(tr, K, S.Reserving(par[0], bool(par[1]), **dict(S.S3_FINAL, busy_plan=False)), D)
    if name == "S3wc":
        return BRun(tr, K, S.Reserving(par, False, **S.S3_AS_WC), D)
    if name.startswith("L"):
        sw = S.LADDER[int(name[1:])][1]
        if sw is None:
            return BRun(tr, K, S.NoReservation("timer", par[0]), D)
        return BRun(tr, K, S.Reserving(par[0], bool(par[1]), **sw), D)
    if name.startswith("DEC:"):
        sw = dict(S.S3_AS_WC)
        for flip in name[4:].split("+"):
            if flip:
                sw[flip] = S.S3_FINAL.get(flip, False)
        return BRun(tr, K, S.Reserving(par, False, **sw), D)
    raise ValueError(name)


def one(job):
    regime, seed, setname, name, par = job
    run = make(regime, seed, name, par).execute()
    m = S.metrics(run, REGIMES[regime]["D"])
    return (regime, setname, name, json.dumps(par)), seed, m


def score(rows, X=None):
    t = sum(r["timely_keys"] if X is None else sum(e <= X for e in r["exposure"]) for r in rows)
    return (t + sum(r["satisfied_targets"] for r in rows), -sum(r["procedures"] for r in rows))


def parkey(p):
    p = json.loads(p)
    return tuple(p) if isinstance(p, list) else (p,)


def tune(res, regime, name, X=None, maxdue=None):
    best = None
    for (rg, st, nm, p), rows in res.items():
        if rg != regime or st != "train" or nm != name:
            continue
        if maxdue is not None and parkey(p)[0] > maxdue:
            continue
        sc = score([rows[s] for s in H.TRAIN_SEEDS], X)
        if best is None or sc > best[0] or (sc == best[0] and parkey(p) < parkey(best[1])):
            best = (sc, p)
    return json.loads(best[1]) if best else None


def run_regime(pool, regime):
    R = REGIMES[regime]; D = R["D"]; G = grid(D)
    tunables = {"S2": G, "S4": G, "S3": [[d, s] for d in G for s in (0, 1)], "S3core": [[d, s] for d in G for s in (0, 1)]}
    jobs = []
    for name, pars in tunables.items():
        for p in pars:
            jobs += [(regime, sd, "train", name, p) for sd in H.TRAIN_SEEDS]
            jobs += [(regime, sd, "test", name, p) for sd in H.TEST_SEEDS]
    for name, p in [("S0", None), ("S1a", None), ("S1b", None)] + [("S0", x - 520) for x in XS if x <= D] + \
                   [("S1b", x - 500) for x in XS if x <= D]:
        jobs += [(regime, sd, st, name, p) for st, seeds in (("train", H.TRAIN_SEEDS), ("test", H.TEST_SEEDS)) for sd in seeds]
    res = collections.defaultdict(dict)
    for key, seed, m in pool.imap_unordered(one, jobs, chunksize=16):
        res[key][seed] = m
    tuned = {name: tune(res, regime, name) for name in tunables}
    # second phase: construction ladder and decomposition at the tuned due times (R0, R1), S3-as-WC at S4's due
    jobs = [(regime, sd, "test", "S3wc", d) for d in G for sd in H.TEST_SEEDS]
    if regime in ("R0", "R1"):
        for i in range(len(S.LADDER)):          # at WC's due (no search) and at S3's tuned setting
            for lp in ([tuned["S4"], 0], tuned["S3"]):
                jobs += [(regime, sd, "test", f"L{i}", lp) for sd in H.TEST_SEEDS]
        flips = ["fence", "fail_overrun", "glob", "keep_pending", "retry", "busy_plan"]
        names = ["DEC:"] + [f"DEC:{f}" for f in flips] + ["DEC:" + "+".join(flips[:i]) for i in range(2, len(flips) + 1)]
        for nm in dict.fromkeys(names):
            jobs += [(regime, sd, "test", nm, tuned["S4"]) for sd in H.TEST_SEEDS]
    for key, seed, m in pool.imap_unordered(one, jobs, chunksize=16):
        res[key][seed] = m
    out = dict(regime=regime, note=R["note"], D=D, K=R["g"]["K"], C=R["g"]["C"], q=R.get("q"), opp=R.get("opp"),
               p_opp_test=p_opp(R["g"], H.TEST_SEEDS, R.get("q"), D), tuned=tuned, grid=G, XS=[x for x in XS if x <= D],
               rows={"|".join(k[1:]): {str(s): v[s] for s in sorted(v)} for k, v in res.items()})
    RES.mkdir(exist_ok=True)
    with gzip.open(RES / f"{regime}.json.gz", "wt") as f:
        json.dump(out, f)
    return out


if __name__ == "__main__":
    which = sys.argv[1:] or list(REGIMES)
    for rg in which:
        R = REGIMES[rg]
        if "opp" in R:
            R["q"] = thin_q(R["opp"], H.TRAIN_SEEDS)
            print(f"{rg}: qualification kept with q = {R['q']} -> P(train) = {p_opp(R['g'], H.TRAIN_SEEDS, R['q']):.4f}", flush=True)
    sos = {D: str(S.build(D)[0]) for D in sorted({REGIMES[r]["D"] for r in which})}
    print("p_opp of the generator (R0 test traces, qualified request of the UE within LA):", round(p_opp(BASE, H.TEST_SEEDS), 4), flush=True)
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "2")), initializer=init, initargs=(sos,)) as pool:
        for rg in which:
            t0 = time.time()
            out = run_regime(pool, rg)
            print(f"{rg}: tuned {out['tuned']}  [{time.time() - t0:.0f} s]", flush=True)
