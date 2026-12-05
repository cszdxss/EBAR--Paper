#!/usr/bin/env python3
"""Bench run of WC-S (WC on the account code, reopening on, with candidate due times at admission: harness Coord
with search = alternates) on the nine regimes, every due of the grid, 20 training and 40 test traces.

The archives of run_study.py hold WC-S only as bench totals of four regimes; this run gives it per-trace records
and the same training-set selection as the other schemes.  Imports schemes.py (../../bench) and run_study.py;
builds in COORD_BUILD.  At the end it prints (a) WC at two dues per regime, re-run here, against the archive on
every trace and (b) WC-S totals against the recorded totals of ../../candidate_due/data where those exist.

Linux:  bash ../../bench/run.sh wc_s_run.py   -> ../data/wc_s/<regime>.json.gz, ../data/wc_s/RECONCILE.txt
"""
import gzip, json, multiprocessing as mp, os, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "bench"
sys.path.insert(0, str(BASE)); sys.path.insert(0, str(HERE))
import schemes as S          # noqa: E402
import run_study as RS       # noqa: E402  (only its regime table, thinning and grid are used)

H, E = S.H, S.E
OUT = HERE.parent / "data" / "wc_s"
ARCH = HERE.parent / "data" / "archives"
RECORDED = HERE.parents[1] / "candidate_due" / "data"
RECORDED_NAME = {"R0": "totals_R0_bounded", "R1": "totals_R1_tail", "R2_K1": "totals_R2_tight_capacity", "R3_load": "totals_R3_heavy_load"}
CLS = {}


def init(sos, qs):
    for D, so in sos.items():
        CLS[D] = S.make_classes(H.load(so))
    for rg, q in qs.items():
        RS.REGIMES[rg]["q"] = q


def one(job):
    rg, seed, setname, name, due = job
    R = RS.REGIMES[rg]; D = R["D"]; K = R["g"]["K"]
    Base, Coord, BRun = CLS[D]
    tr = RS.trace(rg, seed)
    if name == "WCS":
        run = Coord(tr, "WC", due, K, search=S.alternates(D - S.B_SVC))
    else:                                   # "S4": plain WC, for the reconciliation with the archive
        run = Coord(tr, "WC", due, K)
    m = S.metrics(run.execute(), D)
    return (rg, setname, name, due), seed, m


def score(rows):
    return (sum(r["timely_keys"] + r["satisfied_targets"] for r in rows), -sum(r["procedures"] for r in rows))


def main():
    which = sys.argv[1:] or list(RS.REGIMES)
    qs = {}
    for rg in which:
        R = RS.REGIMES[rg]
        if "opp" in R:
            qs[rg] = RS.thin_q(R["opp"], H.TRAIN_SEEDS)
            print(f"{rg}: q = {qs[rg]}", flush=True)
    sos = {D: str(S.build(D)[0]) for D in sorted({RS.REGIMES[r]["D"] for r in which})}
    OUT.mkdir(parents=True, exist_ok=True)
    rec = []
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "4")), initializer=init, initargs=(sos, qs)) as pool:
        for rg in which:
            t0 = time.time(); R = RS.REGIMES[rg]; D = R["D"]; G = RS.grid(D)
            with gzip.open(ARCH / f"{rg}.json.gz", "rt") as f:
                arch = json.load(f)
            jobs = [(rg, sd, st, "WCS", g) for g in G for st, seeds in (("train", H.TRAIN_SEEDS), ("test", H.TEST_SEEDS)) for sd in seeds]
            chk = sorted({arch["tuned"]["S4"], G[0]})
            jobs += [(rg, sd, "test", "S4", g) for g in chk for sd in H.TEST_SEEDS]
            res = {}
            for key, seed, m in pool.imap_unordered(one, jobs, chunksize=16):
                res.setdefault(key, {})[str(seed)] = m
            # training-set selection by the study's rule (run_study.tune): score, then the smaller due
            best = None
            for g in G:
                sc = score([res[(rg, "train", "WCS", g)][str(s)] for s in H.TRAIN_SEEDS])
                if best is None or sc > best[0]:
                    best = (sc, g)
            tuned = best[1]
            out = dict(regime=rg, note=R["note"], D=D, K=R["g"]["K"], C=R["g"]["C"], q=qs.get(rg), grid=G, tuned_WCS=tuned,
                       rows={f"{st}|WCS|{g}": v for (r_, st, nm, g), v in res.items() if nm == "WCS"})
            with gzip.open(OUT / f"{rg}.json.gz", "wt") as f:
                json.dump(out, f)
            # reconciliation (a): WC re-run here against the archive, per trace, all fields the archive holds
            for g in chk:
                a = arch["rows"][f"test|S4|{json.dumps(g)}"]; b = json.loads(json.dumps(res[(rg, "test", "S4", g)]))
                bad = [s for s in a if a[s] != b[s]]
                rec.append(f"{rg} WC@{g}: re-run equals the archive on {len(a) - len(bad)} of {len(a)} test traces (all fields)")
            # reconciliation (b): WC-S totals against the recorded totals
            if rg in RECORDED_NAME:
                fz = json.loads((RECORDED / f"{RECORDED_NAME[rg]}.json").read_text())
                for g in G:
                    ft = fz["wcs_frontier"].get(str(g))
                    if ft is None:
                        continue
                    mine = res[(rg, "test", "WCS", g)]
                    tot = {f: sum(mine[str(s)][f] for s in H.TEST_SEEDS) for f in ("timely_keys", "dedicated", "satisfied_targets", "procedures", "accepted_keys")}
                    ok = all(tot[f] == ft[f] for f in tot)
                    rec.append(f"{rg} WC-S@{g}: {tot['timely_keys']} keys / {tot['dedicated']} dedicated / {tot['satisfied_targets']} targets / {tot['procedures']} procedures; recorded {ft['timely_keys']} / {ft['dedicated']} / {ft['satisfied_targets']} / {ft['procedures']} -> {'EQUAL' if ok else 'DIFFERENT'}")
                rec.append(f"{rg} WC-S tuned on training: {tuned}; recorded: {fz['tuned']['WC-S']} -> {'EQUAL' if tuned == fz['tuned']['WC-S'] else 'DIFFERENT'}")
            print(f"{rg}: WC-S tuned {tuned}  [{time.time() - t0:.0f} s]", flush=True)
    (OUT / "RECONCILE.txt").write_text("\n".join(rec) + "\n", encoding="utf-8")
    print("\n".join(rec))
    n_bad = sum(("DIFFERENT" in r) or (" of 40" in r and "40 of 40" not in r) for r in rec)
    print("RECONCILIATION " + ("PASSED" if n_bad == 0 else f"FAILED ({n_bad} lines)"))


if __name__ == "__main__":
    main()
