#!/usr/bin/env python3
"""Corridor: planned start swept below the latest at the centre cell (N = 24, S = 5 s, q = 1, D = 15 s).

  python3 -B sweep.py [OUTDIR]   # -> OUTDIR/sweep.json and sweep.csv (default results/); CNN_WORKERS processes
                                 # (default 2); about a minute with two

Cells K in {2, 4} x T0 in {11.3, 19.3} s, 40 test traces each.  Planned start = latest - x with latest = D - 500 - J
= 14.48 s and x in {0, 0.5, 1, 2, 3, 5, 8} s.  Forms: ED-S (once per cell), TC, TC-U (each key's start drawn
uniformly over [latest - x, latest] in 1 ms steps, from the seed, x, the group and the member), WC-SB and WC.
x = 0 must equal the phase-A record of results/A.json.gz field by field.
"""
import csv, gzip, json, multiprocessing as mp, os, sys, time
from pathlib import Path
import common as CM
import corridor as CR

S, H = CM.S, CM.H
XS = (0, 500, 1000, 2000, 3000, 5000, 8000)
CELLS = [dict(CR.CENTRE, T0=T0, K=K) for T0 in (11300, 19300) for K in (2, 4)]
FORMS = ["ED-S", "TC", "TC-U", "WC-SB", "WC"]


class SpreadTimer(S.NoReservation):
    """TC with a per-key planned start drawn uniformly over [latest - x, latest]; everything else is TC."""

    def __init__(self, due):
        super().__init__("timer", due); self.lo = due

    def on_key(self, run, k):
        top = run.LA - S.J; x = top - self.lo
        r = CR.rng(run.trace["seed"], "spread_start", x, k["group"], k["member"])
        self.due = top - x + int(r.random() * (x + 1))
        return super().on_key(run, k)


_scheme = CR.scheme


def scheme(pol, due, LA):
    return SpreadTimer(due) if pol == "TC-U" else _scheme(pol, due, LA)


CR.scheme = scheme                       # corridor.one builds every form through this name


def job(j):
    c, pol, x, seed = j
    due = None if pol == "ED-S" else CR.latest(c["D"]) - x
    return (CR.cell_key(c), pol, x), CR.one(c, pol, due, seed)


def main():
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else CM.RESULTS; out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    CR.classes(CR.CENTRE["D"])                 # build once before the workers fork
    jobs = [(c, pol, x, sd) for c in CELLS for pol in FORMS for x in ((None,) if pol == "ED-S" else XS)
            for sd in H.TEST_SEEDS]
    rows = {}
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "2"))) as pool:
        for key, r in pool.imap(job, jobs, chunksize=8):       # ordered: per-cell rows in seed order, as corridor.run_cell
            rows.setdefault(key, []).append(r)
    res = {f"{ck}|{pol}|{x}": CR.agg(v) for (ck, pol, x), v in rows.items()}
    # x = 0 (and ED-S) must equal the stored phase-A cells
    with gzip.open(CM.RESULTS / "A.json.gz", "rt") as f:
        A = json.load(f)["res"]
    n = 0
    for c in CELLS:
        ck = CR.cell_key(c)
        for pol in FORMS:
            if pol == "TC-U":
                assert res[f"{ck}|TC-U|0"] == res[f"{ck}|TC|0"], ck
                continue
            mine = res[f"{ck}|{pol}|{None if pol == 'ED-S' else 0}"]
            stored = A[f"{ck}|{pol}|-" if pol == "ED-S" else f"{ck}|{pol}|a"]["agg"]
            assert json.loads(json.dumps(mine)) == stored, (ck, pol)
            n += 1
    print(f"x = 0 equals the stored phase-A cell for {n} (cell, form) pairs; TC-U at x = 0 equals TC", flush=True)
    meta = dict(cells=CELLS, xs=XS, forms=FORMS, latest=CR.latest(CR.CENTRE["D"]), test=H.TEST_SEEDS)
    with open(out / "sweep.json", "w") as f:
        json.dump(dict(meta=meta, res=res), f, indent=1, sort_keys=True)
    cols = ["T0", "K", "form", "x_ms", "start_ms", "confirmed", "dedicated", "carried", "refused_at_o", "accepted_not_confirmed",
            "requests", "req_delayed", "req_never", "req_delay_mean", "req_delay_p95", "req_delay_max", "key_delay_mean"]
    with open(out / "sweep.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for c in CELLS:
            ck = CR.cell_key(c)
            for pol in FORMS:
                for x in ((None,) if pol == "ED-S" else XS):
                    a = res[f"{ck}|{pol}|{x}"]
                    w.writerow([c["T0"], c["K"], pol, "" if x is None else x, "" if x is None else CR.latest(c["D"]) - x] +
                               [a[k] for k in cols[5:]])
    print(f"done: {len(jobs)} runs, {len(res)} cells [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
