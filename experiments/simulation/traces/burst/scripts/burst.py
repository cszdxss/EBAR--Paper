#!/usr/bin/env python3
"""Burst of simultaneous Xn arrivals (group mobility) on the trace bench.

Linux:      bash ../../bench/run.sh burst.py validate     -> reconciles the unchanged policies with stored totals
            bash ../../bench/run.sh burst.py run          -> ../data/burst.json.gz
            bash ../../bench/run.sh burst.py analyze      -> ../data/BURST_TABLES.md, ../data/BURST_STATS.json

N UEs arrive by Xn handover into one CU at the same instant o (a train or bus crossing a CU boundary), so N fresh
NHs arrive together; K = C_start = 2, bounded service times.  Schemes: S4 and S4S (WC, WC-S), S3 (RC), S2 (TC),
S0 (ED-S) and natural mobility alone (S1a/S1b).  schemes.py is that of ../../bench: S0 and S4 run on the held-out
runner and the account code (reopening on), S1-S3 on BRun.  Writes only inside burst/.

Keys: N UEs (u = 1..N), all with o = 1000 ms (spread 0) or o drawn in [1000, 1300] (spread 300, variant); service,
tail and jitter drawn as by the held-out trace generator.  Background: three other UEs (u = N+1..N+3) make 5 ordinary
handover requests uniformly in [o-500, o+3000].  Scenarios:
  A  no further handover of the group within d;
  B  the group's next handover inside the same CU at o + 1500 +- 150 ms (each UE with probability 0.85, eligible
     to carry the key: the train reaches the next cell of the same CU);
  C  as B at o + 600 +- 150 ms.
N in {2, 4, 6, 8, 12, 16}; 20 training seeds (9100001..) and 40 test seeds (9200001..) per (scenario, N).
Tunable schemes (S2, S3 with and without admission search, S4, S4S) take the due chosen on the training seeds by the
setting rule; every scheme is also reported at the common dues 100 and 1100 ms.
"""
import collections, gzip, hashlib, json, multiprocessing as mp, os, random, statistics, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "bench"))
import schemes as S        # noqa: E402  (the comparison's bench)

H, E = S.H, S.E
RES = HERE.parent / "data"
D = 3100; LA = D - S.B_SVC; K = 2; CST = 2
T0 = 1000
NS = [2, 4, 6, 8, 12, 16]
SCEN = collections.OrderedDict([("A", None), ("B", 1500), ("C", 600)])
SPREADS = [0, 300]
TRAIN = list(range(9100001, 9100021)); TEST = list(range(9200001, 9200041))
GRID = [d for d in E.GRID if d + S.J <= D - S.B_SVC]
SO = os.environ.get("BURST_SO", os.path.join(os.environ.get("COORD_BUILD", "/tmp/ebar_traces_build"), "bridge_on.so"))


def rng(seed, i, purpose):
    return random.Random(int(hashlib.sha256(f"burst:{seed}:{i}:{purpose}".encode()).hexdigest()[:16], 16))


def burst_trace(seed, N, scen, spread=0):
    keys = []; reqs = []
    for i in range(N):
        r = rng(seed, i, "key"); t = T0 + (r.randrange(spread + 1) if spread else 0)
        keys.append(dict(id=i + 1, t=t, u=i + 1, sc_service=E.service(seed, i, "sc_service", True, False),
                         tail=r.randrange(20, 81), jitter=r.randrange(11)))
        h = SCEN[scen]
        if h is not None:
            r = rng(seed, i, "group_request")
            if r.random() < 0.85:
                at = T0 + h + r.randrange(-150, 151)
                reqs.append(dict(id=1000 + i, t=at, u=i + 1, target="B", expires=at + 2400, eligible=True,
                                 f1_service=E.service(seed, i, "associated_service", False, False),
                                 tail=r.randrange(20, 81), origin_key=i + 1))
    for j in range(5):
        r = rng(seed, j, "background")
        at = T0 - 500 + r.randrange(3501)
        reqs.append(dict(id=2000 + j, t=at, u=N + 1 + r.randrange(3), target=r.choice(["B", "C"]), expires=at + 2400,
                         eligible=True, f1_service=E.service(seed, 100 + j, "background_service", False, False),
                         tail=r.randrange(20, 81), origin_key=None))
    reqs.sort(key=lambda x: (x["t"], x["id"]))
    cfg = dict(name="burst", prob=0.85, lo=0, hi=0, K=K, C=CST, due=1700, tail=False)
    return dict(seed=seed, config=cfg, C_start=CST, keys=keys, requests=reqs)


CLS = None


def init(so):
    global CLS
    CLS = S.make_classes(H.load(so))


def make(tr, name, par):
    Base, Coord, BRun = CLS
    if name == "S0":
        return Coord(tr, "ED", 40, K, search=S.earliest(LA))
    if name == "S4":
        return Coord(tr, "WC", par, K)
    if name == "S4S":
        return Coord(tr, "WC", par, K, search=S.alternates(LA))
    if name == "S1a":
        return BRun(tr, K, S.NoReservation("a"), D)
    if name == "S1b":
        return BRun(tr, K, S.NoReservation("b"), D)
    if name == "S2":
        return BRun(tr, K, S.NoReservation("timer", par), D)
    if name == "S3":
        return BRun(tr, K, S.Reserving(par[0], bool(par[1]), **S.S3_FINAL), D)
    raise ValueError(name)


def one(job):
    scen, N, spread, setname, seed, name, par = job
    tr = burst_trace(seed, N, scen, spread)
    run = make(tr, name, par).execute()
    m = S.metrics(run, D)
    # per key: (o, outcome, time known after o) -- for the 'when is a miss known' read
    m["keys_detail"] = [(k["t"], k.get("confirmed"), k.get("accept_rc")) for k in run.keys.values()]
    return (scen, N, spread, setname, name, json.dumps(par)), seed, m


def jobs_for(scen, N, spread):
    J = []
    tun = {"S2": GRID, "S4": GRID, "S4S": GRID, "S3": [[d, s] for d in GRID for s in (0, 1)]}
    for name, pars in tun.items():
        for p in pars:
            J += [(scen, N, spread, st, sd, name, p) for st, seeds in (("train", TRAIN), ("test", TEST)) for sd in seeds]
    for name in ("S0", "S1a", "S1b"):
        J += [(scen, N, spread, st, sd, name, None) for st, seeds in (("train", TRAIN), ("test", TEST)) for sd in seeds]
    return J


# ------------------------------------------------------------------ validation against stored totals
def validate():
    """The unchanged policies on the stored R0/R1 traces through this copy and this .so must give the stored
    totals (timely keys / targets / procedures / dedicated), and S2/S3 the totals of ../../comparison."""
    init(SO)
    Base, Coord, BRun = CLS
    exp = [("R0_bounded", "ED-S", None, (2333, 2364, 3853, 2333)),
           ("R0_bounded", "WC", 1100, (2297, 2364, 3330, 1811)),
           ("R0_bounded", "WC", 900, (2245, 2364, 3377, 1857)),
           ("R1_tail", "WC", 2300, (1964, 2194, 2593, 1253)),
           ("R1_tail", "ED-S", None, (1938, 2170, 3319, 1989)),
           ("R0_bounded", "S2", 2100, (2400, 2364, 3102, 1581)),
           ("R0_bounded", "S3", [500, 1], (2400, 2364, 3644, 2125)),
           # WC-S as recorded by ../../comparison (data/wc_s; procedures not compared)
           ("R0_bounded", "WC-S", 100, (2338, 2364, None, 2260)),
           ("R2_tight_capacity", "WC-S", 2580, (1542, 2080, None, 931))]
    ok = True
    for rg, nm, par, want in exp:
        g = E.REGIMES[rg]; tot = [0, 0, 0, 0]
        for sd in H.TEST_SEEDS:
            tr = E.gen2(sd, g)
            if nm == "ED-S":
                run = Coord(tr, "ED", 40, g["K"], search=S.earliest(LA))
            elif nm == "WC":
                run = Coord(tr, "WC", par, g["K"])
            elif nm == "WC-S":
                run = Coord(tr, "WC", par, g["K"], search=S.alternates(LA))
            elif nm == "S2":
                run = BRun(tr, g["K"], S.NoReservation("timer", par), D)
            else:
                run = BRun(tr, g["K"], S.Reserving(par[0], bool(par[1]), **S.S3_FINAL), D)
            m = S.metrics(run.execute(), D)
            for i, f in enumerate(("timely_keys", "satisfied_targets", "procedures", "dedicated")):
                tot[i] += m[f]
        good = all(w is None or w == x for w, x in zip(want, tot)); ok &= good
        print(f"{rg:22s} {nm:5s} {str(par):10s} stored {want} this copy {tuple(tot)} {'OK' if good else 'DIFFERS'}", flush=True)
        print("VALIDATION PASSED" if ok else "VALIDATION FAILED")
    return ok


def run_all():
    J = []
    for spread in SPREADS:
        for scen in SCEN:
            for N in NS:
                if spread and scen == "C":
                    continue
                J += jobs_for(scen, N, spread)
    print(f"{len(J)} runs", flush=True)
    res = collections.defaultdict(dict); t0 = time.time()
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "2")), initializer=init, initargs=(SO,)) as pool:
        for key, seed, m in pool.imap_unordered(one, J, chunksize=64):
            res["|".join(str(x) for x in key)][seed] = m
    RES.mkdir(exist_ok=True)
    with gzip.open(RES / "burst.json.gz", "wt") as f:
        json.dump(res, f)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


# ------------------------------------------------------------------ analysis
def boot(diffs, seed=20260924, n=10000):          # the stored function
    r = random.Random(seed)
    means = sorted(statistics.mean(r.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def analyze():
    with gzip.open(RES / "burst.json.gz", "rt") as f:
        res = json.load(f)
    OUT = []; STATS = {}
    p = OUT.append

    def rows(scen, N, spread, st, name, par):
        return res.get(f"{scen}|{N}|{spread}|{st}|{name}|{json.dumps(par)}")

    def tune(scen, N, spread, name, pars):
        best = None
        for par in pars:
            rs = rows(scen, N, spread, "train", name, par)
            sc = (sum(rs[str(s)]["timely_keys"] + rs[str(s)]["satisfied_targets"] for s in TRAIN),
                  -sum(rs[str(s)]["procedures"] for s in TRAIN))
            k = tuple(par) if isinstance(par, list) else (par,)
            if best is None or sc > best[0] or (sc == best[0] and k < best[2]):
                best = (sc, par, k)
        return best[1]

    def tot(rs):
        t = collections.Counter(); miss = collections.Counter(); det = collections.Counter(); detn = collections.Counter()
        ex = []
        for s in TEST:
            r = rs[str(s)]
            for f in ("offered_keys", "accepted_keys", "timely_keys", "procedures", "dedicated", "rides", "ordinary",
                      "offered_requests", "satisfied_targets", "requests_delayed", "ms_above_K", "slots_over_C", "per_ue_overlap", "stop"):
                t[f] += r[f]
            miss.update(r["misses"]); det.update(r["detect"]); detn.update(r["detect_n"]); ex += r["exposure"]
            t["timer_busy"] += r["viol"].get("timer_fired_while_ue_busy", 0)
        t = dict(t)
        unserved = t["offered_keys"] - t["timely_keys"]
        known_sum = sum(det.values()); known_n = sum(detn.values())
        t.update(misses=dict(miss), det_mean={c: round(det[c] / detn[c]) for c in detn if detn[c]},
                 unserved=unserved, known_mean=round(known_sum / known_n) if known_n else None,
                 refused_at_o=miss.get("refused_at_o", 0),
                 accepted_missed=sum(v for c, v in miss.items() if c not in ("refused_at_o", "no_obligation_never_reported")),
                 never_reported=miss.get("no_obligation_never_reported", 0) + miss.get("replaced_by_newer_nh", 0),
                 exp_mean=round(statistics.mean(ex), 1) if ex else None, exp_max=max(ex) if ex else None,
                 exp_p90=sorted(ex)[round((len(ex) - 1) * .9)] if ex else None)
        return t

    def pdiff(a, b, f):
        d = [a[str(s)][f] - b[str(s)][f] for s in TEST]; lo, hi = boot(d); n = len(TEST)
        return dict(total=sum(d), ci=[round(lo * n), round(hi * n)])

    def fmt(x):
        return f"{x['total']:+d} ({x['ci'][0]:+d} … {x['ci'][1]:+d})"

    p("# Burst of simultaneous Xn arrivals: tables\n")
    p("Bench: the bench of ../../bench (`schemes.py`), account code with reopening on for S0 and "
      "S4/S4S; K = C_start = 2, d = o + 3100, LA = o + 2600, L = 800, J = 20; bounded service times (dedicated "
      "100–300 ms, handover 180–400 ms) drawn as the held-out trace generator draws them.  40 test seeds per cell; "
      "parameters tuned on 20 training seeds by the selection rule.  S4 = WC (EBAR, one due); S4S = WC-S (EBAR with "
      "further starts); S3 = RC (written separately from the account code); S2 = TC, timer "
      "with cancel (nothing reserved at o); S0 = ED-S; S1a natural mobility only; S1b natural + one attempt at LA.\n")
    p("Columns: offered keys; keys confirmed by d; unserved keys split into refused at o / accepted then missed / "
      "never reported; mean time after o at which an unserved key is known to be unserved (ms); dedicated "
      "synchronizations; carried by a handover; satisfied targets / offered; exposure (confirmation − o) mean / p90 / "
      "max; ms with more than K executing; slots with more than C_start starts.\n")
    for spread in SPREADS:
        for scen in SCEN:
            if spread and scen == "C":
                continue
            for N in NS:
                tuned = {"S2": tune(scen, N, spread, "S2", GRID), "S4": tune(scen, N, spread, "S4", GRID),
                         "S4S": tune(scen, N, spread, "S4S", GRID),
                         "S3": tune(scen, N, spread, "S3", [[d, s] for d in GRID for s in (0, 1)])}
                lab = {"A": "no further handover", "B": "group handover at o+1500", "C": "group handover at o+600"}[scen]
                p(f"\n## Scenario {scen} ({lab}), N = {N}, spread of o = {spread} ms\n")
                p(f"Tuned on training: {tuned}\n")
                p("| Scheme | Keys by d / offered | Refused at o / accepted-missed / never reported | Known unserved at (ms after o) | Dedicated | Carried | Targets | Exposure mean / p90 / max | > K ms | > C slots |")
                p("|---|---|---|---|---:|---:|---|---|---:|---:|")
                cell = {}
                entries = [("S0 ED-S", "S0", None), ("S1a", "S1a", None), ("S1b", "S1b", None)]
                for due in (100, 1100):
                    entries += [(f"S2 @{due}", "S2", due), (f"S3 @{due}", "S3", [due, 0]), (f"S4 WC @{due}", "S4", due),
                                (f"S4S WC-S @{due}", "S4S", due)]
                entries += [(f"S2 tuned @{tuned['S2']}", "S2", tuned["S2"]), (f"S3 tuned @{tuned['S3']}", "S3", tuned["S3"]),
                            (f"S4 WC tuned @{tuned['S4']}", "S4", tuned["S4"]), (f"S4S WC-S tuned @{tuned['S4S']}", "S4S", tuned["S4S"])]
                for lab2, nm, par in entries:
                    rs = rows(scen, N, spread, "test", nm, par); t = tot(rs)
                    cell[lab2] = dict(name=nm, par=par, **{k: t[k] for k in ("offered_keys", "timely_keys", "refused_at_o", "accepted_missed",
                                      "never_reported", "known_mean", "det_mean", "dedicated", "rides", "satisfied_targets",
                                      "offered_requests", "exp_mean", "exp_p90", "exp_max", "ms_above_K", "slots_over_C",
                                      "per_ue_overlap", "timer_busy", "requests_delayed", "procedures")})
                    p(f"| {lab2} | {t['timely_keys']} / {t['offered_keys']} | {t['refused_at_o']} / {t['accepted_missed']} / {t['never_reported']} | "
                      f"{t['known_mean'] if t['known_mean'] is not None else '–'} {t['det_mean'] if t['det_mean'] else ''} | {t['dedicated']} | {t['rides']} | "
                      f"{t['satisfied_targets']}/{t['offered_requests']} | {t['exp_mean']} / {t['exp_p90']} / {t['exp_max']} | {t['ms_above_K']} | {t['slots_over_C']} |")
                pairs = {}
                tw = rows(scen, N, spread, "test", "S4S", tuned["S4S"])
                for b, par in (("S2", tuned["S2"]), ("S3", tuned["S3"]), ("S0", None), ("S4", tuned["S4"])):
                    rb = rows(scen, N, spread, "test", b, par)
                    pairs[f"S4S-{b}"] = {f: pdiff(tw, rb, f) for f in ("timely_keys", "dedicated", "satisfied_targets")}
                for due in (100, 1100):
                    a = rows(scen, N, spread, "test", "S4S", due); b = rows(scen, N, spread, "test", "S2", due)
                    pairs[f"S4S-S2@{due}"] = {f: pdiff(a, b, f) for f in ("timely_keys", "dedicated", "satisfied_targets")}
                    b = rows(scen, N, spread, "test", "S3", [due, 0])
                    pairs[f"S4S-S3@{due}"] = {f: pdiff(a, b, f) for f in ("timely_keys", "dedicated", "satisfied_targets")}
                p("\nPaired differences over the 40 test seeds (totals, 95% bootstrap interval):\n")
                p("| a − b | Keys by d | Dedicated | Targets |")
                p("|---|---|---|---|")
                for k, v in pairs.items():
                    p(f"| {k.replace('-', ' − ')} | {fmt(v['timely_keys'])} | {fmt(v['dedicated'])} | {fmt(v['satisfied_targets'])} |")
                STATS[f"{scen}|{N}|{spread}"] = dict(tuned=tuned, cells=cell, paired=pairs)
    (RES / "BURST_TABLES.md").write_text("\n".join(OUT), encoding="utf-8")
    (RES / "BURST_STATS.json").write_text(json.dumps(STATS, indent=1), encoding="utf-8")
    print("wrote results/BURST_TABLES.md, results/BURST_STATS.json")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "validate":
        sys.exit(0 if validate() else 1)
    elif cmd == "run":
        run_all()
    elif cmd == "analyze":
        analyze()
    elif cmd == "trace":
        print(json.dumps(burst_trace(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]), indent=1))
