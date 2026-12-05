#!/usr/bin/env python3
"""TC-ST (../traces/bench/schemes.py, SpreadTimer) beside TC and WC-SB, in the corridor and on random arrivals.

  python3 -B spread_timer.py sweep    corridor centre cell (N 24, S 5 s, q 1, D 15 s), K 4 and 2, T0 11.3 and 19.3 s,
                                      planned start 0, 0.5, 1, 2, 3, 5 and 8 s before the latest
  python3 -B spread_timer.py phaseB   corridor phase B: 13 cells, the latest start and the start chosen on training traces
  python3 -B spread_timer.py random   random arrivals: nine regimes, every start of each regime's grid (test traces) and
                                      the start chosen on training traces
  python3 -B spread_timer.py PART OUTDIR   the same, into OUTDIR
Writes OUTDIR/<part>.json; without OUTDIR, results/<part>.json, and stops if that file exists.  Linux, gcc.
Prints how many TC and WC-SB results equal the stored ones of ../corridor and ../traces.  Workers: $CNN_WORKERS
(default 2)."""
import gzip, json, multiprocessing as mp, os, statistics, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "corridor"))
os.environ.setdefault("COORD_BUILD", "/tmp/ebar_spread_build")
import common as CM          # noqa: E402
import corridor as CR        # noqa: E402
S, RS, WSB, H = CM.S, CM.RS, CM.WSB, CM.H
OUT = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE / "results"
_scheme = CR.scheme
CR.scheme = lambda pol, due, LA: S.SpreadTimer(due) if pol == "TC-ST" else _scheme(pol, due, LA)
XS = (0, 500, 1000, 2000, 3000, 5000, 8000)
F_C = ("confirmed", "dedicated", "carried", "refused_at_o", "accepted_not_confirmed", "req_delayed", "req_never",
       "req_delay_mean", "req_delay_p95", "key_delay_mean", "ms_above_K", "slots_over_C", "ue_overlap", "stop")


def corr(job):
    c, pol, due = job
    return job, CR.agg([CR.one(c, pol, due, sd) for sd in H.TEST_SEEDS])


def corr_train(job):
    c, pol, due = job
    return job, CR.score([CR.one(c, pol, due, sd) for sd in H.TRAIN_SEEDS])


def part_sweep(pool):
    cells = [dict(CR.CENTRE, T0=T0, K=K) for T0 in (11300, 19300) for K in (4, 2)]
    jobs = [(c, pol, CR.latest(c["D"]) - x) for c in cells for pol in ("TC", "TC-ST", "WC-SB") for x in XS]
    res = {f"{CR.cell_key(c)}|{pol}|{CR.latest(c['D']) - due}": {f: a.get(f) for f in F_C} for (c, pol, due), a in pool.imap(corr, jobs)}
    SW = json.loads((CM.SIM / "corridor" / "results" / "sweep.json").read_text())["res"]
    chk = []
    for k, v in res.items():
        if "|TC-ST|" in k:
            continue
        st = SW.get(k)
        chk.append((k, st is not None and all(st.get(f) == v.get(f) for f in F_C if f in st)))
    return res, chk


B_CELLS = [dict(CR.CENTRE)]
for _k, _vals in (("N", (12, 48)), ("S", (1000,)), ("T0", (19300, 30000)), ("q", (0.8, 0.5)), ("K", (2, 8, 16)), ("D", (25000, 40000))):
    B_CELLS += [dict(CR.CENTRE, **{_k: v}) for v in _vals]


def part_phaseB(pool):
    res = {}
    tj = [(c, pol, g) for c in B_CELLS for pol in ("TC", "TC-ST", "WC-SB") for g in CR.grid(c["D"])]
    best = {}
    for (c, pol, g), sc in pool.imap(corr_train, tj):
        k = (CR.cell_key(c), pol)
        if k not in best or sc > best[k][0] or (sc == best[k][0] and g < best[k][1]):
            best[k] = (sc, g)
    jobs = []
    for c in B_CELLS:
        for pol in ("TC", "TC-ST", "WC-SB"):
            jobs.append((c, pol, CR.latest(c["D"])))
            jobs.append((c, pol, best[(CR.cell_key(c), pol)][1]))
    for (c, pol, due), a in pool.imap(corr, jobs):
        res[f"{CR.cell_key(c)}|{pol}|{due}"] = dict({f: a.get(f) for f in F_C}, due=due)
        if due == best[(CR.cell_key(c), pol)][1]:
            res[f"{CR.cell_key(c)}|{pol}|trained"] = dict({f: a.get(f) for f in F_C}, due=due)
    Bst = json.load(gzip.open(CM.SIM / "corridor" / "results" / "B.json.gz", "rt"))["res"]
    chk = []
    for c in B_CELLS:
        ck = CR.cell_key(c)
        for pol in ("TC", "WC-SB"):
            for rule, key in (("a", f"{ck}|{pol}|{CR.latest(c['D'])}"), ("b", f"{ck}|{pol}|trained")):
                st = Bst.get(f"{ck}|{pol}|{rule}")
                v = res.get(key)
                ok = st is not None and v is not None and int(st["due"]) == v["due"] and all(st["agg"].get(f) == v.get(f) for f in F_C if f in st["agg"])
                chk.append((f"{ck}|{pol}|{rule}", ok))
    return res, chk


RCLS = {}; SO = {}


def rand(job):
    rg, pol, due, setname = job
    Rg = RS.REGIMES[rg]; D = Rg["D"]; K = Rg["g"]["K"]
    if D not in RCLS:
        RCLS[D] = S.make_classes(H.load(SO[D]))
    BRun = RCLS[D][2]; LA = D - S.B_SVC
    seeds = H.TRAIN_SEEDS if setname == "train" else H.TEST_SEEDS
    rows = {}
    for sd in seeds:
        tr = RS.trace(rg, sd)
        sch = {"TC": lambda: S.NoReservation("timer", due), "TC-ST": lambda: S.SpreadTimer(due),
               "WC-SB": lambda: WSB.CoreBusyPlan("WC", due, S.alternates(LA))}[pol]()
        rows[str(sd)] = S.metrics(BRun(tr, K, sch, D).execute(), D)
    return job, rows


def summ(rows):
    rows = list(rows)
    f = lambda k: sum(r[k] for r in rows)
    ex = [e for r in rows for e in r["exposure"]]
    return dict(confirmed=f("timely_keys"), accepted=f("accepted_keys"), accepted_not_confirmed=f("accepted_keys") - f("timely_keys"),
                dedicated=f("dedicated"), carried=f("rides"), procedures=f("procedures"), targets=f("satisfied_targets"),
                requests_delayed=f("requests_delayed"), mean_conf_ms=round(statistics.mean(ex), 1) if ex else None,
                ms_above_K=f("ms_above_K"), slots_over_C=f("slots_over_C"), overlap=f("per_ue_overlap"), stop=f("stop"))


def part_random(pool):
    jobs = [(rg, pol, g, st) for rg in RS.REGIMES for pol in ("TC", "TC-ST", "WC-SB") for g in RS.grid(RS.REGIMES[rg]["D"])
            for st in ("train", "test")]
    rows = {}
    for (rg, pol, g, st), r in pool.imap(rand, jobs, chunksize=2):
        rows[(rg, pol, g, st)] = r
    res = {}; chk = []
    for rg in RS.REGIMES:
        A = CM.load_archive(rg); W = CM.load_archive(rg, "wc_sb")
        for pol in ("TC", "TC-ST", "WC-SB"):
            G = RS.grid(RS.REGIMES[rg]["D"]); best = None
            for g in G:
                tr_ = list(rows[(rg, pol, g, "train")].values())
                sc = (sum(x["timely_keys"] + x["satisfied_targets"] for x in tr_), -sum(x["procedures"] for x in tr_))
                if best is None or sc > best[0]:
                    best = (sc, g)
            for g in G:
                te = rows[(rg, pol, g, "test")]
                res[f"{rg}|{pol}|{g}"] = summ(te.values())
                stored = (A["rows"].get(f"test|S2|{g}") if pol == "TC" else W["rows"].get(f"test|WCSB|{g}") if pol == "WC-SB" else None)
                if stored is not None:
                    # every field of the row against the stored row (the stored WC-SB rows add wc_sb_run's busy_* counters)
                    chk.append((f"{rg}|{pol}|{g}", all(all(stored[s].get(f) == v for f, v in CM.comparable(json.loads(json.dumps(te[s]))).items())
                                                       for s in stored)))
            res[f"{rg}|{pol}|trained"] = dict(res[f"{rg}|{pol}|{best[1]}"], start=best[1])
    return res, chk


def main():
    part = sys.argv[1]; t0 = time.time()
    fn = dict(sweep=part_sweep, phaseB=part_phaseB, random=part_random)[part]
    if len(sys.argv) <= 2 and (OUT / f"{part}.json").exists():
        sys.exit(f"{OUT / (part + '.json')} is stored; give an output directory: spread_timer.py {part} OUTDIR")
    OUT.mkdir(parents=True, exist_ok=True)
    if part in ("sweep", "phaseB"):
        CR.classes(CR.CENTRE["D"]); CR.classes(25000); CR.classes(40000)
    if part == "random":
        for rg in RS.REGIMES:
            if "opp" in RS.REGIMES[rg]:
                RS.REGIMES[rg]["q"] = CM.load_archive(rg)["q"]
        for D in sorted({RS.REGIMES[r]["D"] for r in RS.REGIMES}):
            SO[D] = str(S.build(D)[0])
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "2"))) as pool:
        res, chk = fn(pool)
    bad = [k for k, ok in chk if not ok]
    (OUT / f"{part}.json").write_text(json.dumps(dict(part=part, res=res), indent=1, sort_keys=True))
    print(f"{part}: {len(res)} cells; TC and WC-SB equal to the stored results in {len(chk) - len(bad)} of {len(chk)} "
          f"{bad[:5]} [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
