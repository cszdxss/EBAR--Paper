#!/usr/bin/env python3
"""Waiting time of handover requests and the cause of every refusal.

  python3 -B waiting.py [OUTDIR]   # -> OUTDIR/waiting.json and waiting.csv (default results/); a few seconds

Cases, 40 test traces each: the corridor centre cell (N 24, S 5 s, T0 11.3 s, K 4, D 15 s, latest start) with q = 1
and 0.5 for ED-S, TC and WC-SB; the base regime of ../traces (K = C_start = 2, D = 3.1 s) with each form at its
setting in comparison.json (ED-S as stored, TC 2100 ms, WC-SB 2580 ms).

Waiting time = authorization - arrival over the authorized requests: 50th/90th/95th/99th percentile, maximum, mean and
the share that waited at all.  The time from a refusal to the request's next attempt or authorization is charged to
the refusal's cause:
  reservation    the account refused for capacity while fewer than K executed and a credit was free (claims of
                 other UEs' accepted refreshes)
  K_executing    K procedures were executing          start_credits   no start credit left in the slot
  own_state      the UE was executing a procedure, or its own accepted refresh held the request (move pending, or the
                 move would end after the planned start)
ED-S in random arrivals runs on the bench's own runner, which has no refusal hook: waiting times only.
"""
import collections, csv, json, multiprocessing as mp, os, sys, time
from pathlib import Path
import common as CM
import corridor as CR

S, RS, WSB, H = CM.S, CM.RS, CM.WSB, CM.H
CASES = [("corridor", "q1"), ("corridor", "q0.5"), ("random", "base")]
FORMS = ["ED-S", "TC", "WC-SB"]
R0 = {}


def recording(BRun):
    class BRunR(BRun):
        def try_request(self, r):
            before = r.get("refusals", 0); t = self.t
            kfree = self.n_running < self.cap; cfree = self.slot_starts[t // S.SLOT] < self.trace["C_start"]
            super().try_request(r)
            if r.get("refusals", 0) > before:
                r.setdefault("log", []).append((t, r["last_refusal"], kfree, cfree))
    return BRunR


def cause(reason, kfree, cfree):
    if reason in ("process_in_flight", "relocation_pending", "relocation_near_due"):
        return "own_state"
    rc = reason.rsplit("_", 1)[-1]
    if rc in ("5", "8"):
        if kfree and cfree:
            return "reservation" if rc == "5" else "own_state"
        return "K_executing" if not kfree else "start_credits"
    return "other"


def job(j):
    study, case, form, seed = j
    if study == "corridor":
        c = dict(CR.CENTRE, q=1.0 if case == "q1" else 0.5); D = c["D"]; LA = D - S.B_SVC
        Base, Coord, BRun = CR.classes(D)
        tr, _ = CR.gen(seed, c)
        run = recording(BRun)(tr, c["K"], CR.scheme(form, None if form == "ED-S" else CR.latest(D), LA), D).execute()
    else:
        D = 3100; LA = D - S.B_SVC
        Base, Coord, BRun = R0["cls"]
        tr = RS.trace("R0", seed)
        if form == "ED-S":
            run = Coord(tr, "ED", 40, 2, search=S.earliest(LA)).execute()
        else:
            sch = S.NoReservation("timer", R0["TC"]) if form == "TC" else WSB.CoreBusyPlan("WC", R0["WCSB"], S.alternates(LA))
            run = recording(BRun)(tr, 2, sch, D).execute()
    m = S.metrics(run, D)
    reqs = list(run.reqs.values())
    out = dict(confirmed=m["timely_keys"], dedicated=m["dedicated"], requests=len(reqs), delayed=m["requests_delayed"],
               wait=[r["dispatched"] - r["t"] for r in reqs if "dispatched" in r], ms=collections.Counter(), n=collections.Counter())
    for r in reqs:
        lg = r.get("log", [])
        for i, (t, reason, kf, cf) in enumerate(lg):
            nxt = lg[i + 1][0] if i + 1 < len(lg) else r.get("dispatched", t)
            c_ = cause(reason, kf, cf); out["ms"][c_] += nxt - t; out["n"][c_] += 1
    return (study, case, form), out


def pct(xs, p):
    return xs[round((len(xs) - 1) * p)]


def main():
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else CM.RESULTS; out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    CR.classes(CR.CENTRE["D"])
    R0["cls"] = S.make_classes(H.load(str(S.build(3100)[0])))
    assert RS.REGIMES["R0"]["D"] == 3100 and RS.REGIMES["R0"]["g"]["K"] == 2
    # each form at its own setting in ../traces/comparison/results/comparison.json (EBAR_WAIT_COMPARISON=FILE reads
    # another comparison.json)
    tuned = json.load(open(os.environ.get("EBAR_WAIT_COMPARISON", str(CM.COMPARISON))))["R0"]["tuned"]
    assert tuned["S0"]["setting"] is None
    R0["TC"] = tuned["S2"]["setting"]; R0["WCSB"] = tuned["WC-SB"]["setting"]
    print(f"random arrivals: TC {R0['TC']} ms, WC-SB {R0['WCSB']} ms", flush=True)
    jobs = [(st, cs, f, sd) for st, cs in CASES for f in FORMS for sd in H.TEST_SEEDS]
    acc = {}
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "2"))) as pool:
        for key, o in pool.imap(job, jobs, chunksize=8):
            a = acc.setdefault(key, dict(confirmed=0, dedicated=0, requests=0, delayed=0, wait=[], ms=collections.Counter(),
                                         n=collections.Counter()))
            for k in ("confirmed", "dedicated", "requests", "delayed"):
                a[k] += o[k]
            a["wait"] += o["wait"]; a["ms"].update(o["ms"]); a["n"].update(o["n"])
    res = {}
    for (st, cs, f), a in acc.items():
        w = sorted(a["wait"])
        res[f"{st}|{cs}|{f}"] = dict(
            confirmed=a["confirmed"], dedicated=a["dedicated"], requests=a["requests"], delayed_at_least_once=a["delayed"],
            authorized=len(w), p50=pct(w, .5), p90=pct(w, .9), p95=pct(w, .95), p99=pct(w, .99), max=w[-1],
            mean=round(sum(w) / len(w), 1), share_waited=round(sum(v > 0 for v in w) / len(w), 4),
            total_wait_ms=sum(w), refusal_ms_by_cause=dict(a["ms"]), refusals_by_cause=dict(a["n"]))
    # the corridor cells at the latest start must agree with the stored phase-A records
    import gzip
    with gzip.open(CM.RESULTS / "A.json.gz", "rt") as f:
        A = json.load(f)["res"]
    for cs, q in (("q1", 1.0), ("q0.5", 0.5)):
        ck = CR.cell_key(dict(CR.CENTRE, q=q))
        for f_ in FORMS:
            st = A[f"{ck}|{f_}|-" if f_ == "ED-S" else f"{ck}|{f_}|a"]["agg"]; mine = res[f"corridor|{cs}|{f_}"]
            assert (mine["confirmed"], mine["dedicated"], mine["delayed_at_least_once"], mine["mean"], mine["p95"], mine["max"]) == \
                (st["confirmed"], st["dedicated"], st["req_delayed"], st["req_delay_mean"], st["req_delay_p95"], st["req_delay_max"]), (cs, f_)
    print("corridor cells agree with the stored phase-A records", flush=True)
    with open(out / "waiting.json", "w") as f:
        json.dump(dict(cases=CASES, forms=FORMS, settings=dict(random=dict(TC=R0["TC"], WCSB=R0["WCSB"])), res=res), f, indent=1, sort_keys=True)
    cols = ["study", "case", "form", "confirmed", "dedicated", "requests", "delayed_at_least_once", "authorized", "p50", "p90",
            "p95", "p99", "max", "mean", "share_waited", "total_wait_ms"]
    causes = ["reservation", "K_executing", "start_credits", "own_state", "other"]
    with open(out / "waiting.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols + [f"ms_{c}" for c in causes])
        for st, cs in CASES:
            for f_ in FORMS:
                r = res[f"{st}|{cs}|{f_}"]
                w.writerow([st, cs, f_] + [r[k] for k in cols[3:]] + [r["refusal_ms_by_cause"].get(c, 0) for c in causes])
    print(f"done: {len(jobs)} runs [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
