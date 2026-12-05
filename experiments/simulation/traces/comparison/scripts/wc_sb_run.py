#!/usr/bin/env python3
"""Bench run of WC-SB: WC-S with the handling of a key whose UE is executing a procedure taken from S3.

The held-out runner (Run_mrflex.py) refuses such a key before the account is asked; S2 defers it and S3 plans it
after the procedure's declared envelope.  WC-SB submits it to the account with candidate due times not earlier than
start of the executing procedure + L + guard, and the account decides as for any other key.  A key that arrives
while an earlier key of the UE is pending is still refused, as in S3.  If the UE is still executing at the planned
start, nothing starts and the core fails the task at due + J (no second procedure on a UE).

Runs on BRun + CoreScheme of ../../bench (schemes.py).  Printed first: BRun + CoreScheme with candidate dues and the
held-out rule against the WC-S records of wc_s_run.py on every test trace (all metric fields).

Linux:  bash ../../bench/run.sh wc_sb_run.py [regime ...]   -> ../data/wc_sb/<regime>.json.gz, ../data/wc_sb/VALIDATE.txt
        (WC_SB_OUT=DIR writes to DIR instead; EBAR_MF=0 runs EBAR without the move of a UE before its refresh)
"""
import ctypes as C, gzip, json, multiprocessing as mp, os, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "bench"
sys.path.insert(0, str(BASE)); sys.path.insert(0, str(HERE))
import schemes as S          # noqa: E402
import run_study as RS       # noqa: E402

H, E = S.H, S.E
OUT = Path(os.environ.get("WC_SB_OUT", HERE.parent / "data" / "wc_sb"))   # another directory: WC_SB_OUT=DIR
WCS = HERE.parent / "data" / "wc_s"
CLS = {}


class CoreBusyPlan(S.CoreScheme):
    def bind(self, run):
        super().bind(run); self.cur = {}; self.busy_planned = 0; self.busy_refused = 0; self.busy_not_started = 0

    def started(self, run, p, k, r):
        self.cur[p["u"]] = p

    def on_key(self, run, x):
        u = x["u"]
        if run.pending[u] or not run.busy[u]:
            return super().on_key(run, x)                      # unchanged: pending -> refused; free -> candidate dues
        t = run.t; lo = max(t + 40, self.cur[u]["start"] + S.L_ENV + S.GUARD)
        pref = max(t + self.due, lo); x["due"] = pref
        cands = [int(c) for c in self.search(run, x, pref) if c >= lo and c + S.J <= t + run.LA]
        rc = 5
        if cands:
            arr = (C.c_uint64 * len(cands))(*cands)
            got = run.L_.model_install_search(run.m, u, x["id"], t, arr, len(cands))
            if got:
                x["due"] = got; rc = 0
            else:
                rc = run.L_.model_coord_first_rc(run.m); rc = rc if rc > 0 else 5
        x["accept_rc"] = rc; x["accepted"] = rc == 0; x["busy_at_o"] = True
        if rc:
            self.busy_refused += 1; return
        self.busy_planned += 1
        run.pending[u] = x; run.push(x["due"] + x["jitter"], 1, "timer", x)

    def on_timer(self, run, x, gen=0):
        if S.MK_ON and x.get("mk_gen", 0) != gen:
            return                                             # timer of a re-planned start
        if run.busy[x["u"]]:                                   # never a second procedure on one UE
            if run.c("phase", x["u"], x["id"]) == 1:
                self.busy_not_started += 1
            return
        return super().on_timer(run, x, gen)


def init(sos, qs):
    for D, so in sos.items():
        CLS[D] = S.make_classes(H.load(so))
    for rg, q in qs.items():
        RS.REGIMES[rg]["q"] = q


def one(job):
    rg, seed, setname, name, due = job
    R = RS.REGIMES[rg]; D = R["D"]; K = R["g"]["K"]
    Base, Coord, BRun = CLS[D]
    tr = RS.trace(rg, seed); search = S.alternates(D - S.B_SVC)
    sch = CoreBusyPlan("WC", due, search) if name == "WCSB" else S.CoreScheme("WC", due, search)
    run = BRun(tr, K, sch, D).execute()
    m = S.metrics(run, D)
    if name == "WCSB":
        m["busy_planned"] = sch.busy_planned; m["busy_refused"] = sch.busy_refused; m["busy_not_started"] = sch.busy_not_started
    return (rg, setname, name, due), seed, m


def score(rows):
    return (sum(r["timely_keys"] + r["satisfied_targets"] for r in rows), -sum(r["procedures"] for r in rows))


def main():
    which = sys.argv[1:] or list(RS.REGIMES)
    qs = {rg: RS.thin_q(RS.REGIMES[rg]["opp"], H.TRAIN_SEEDS) for rg in which if "opp" in RS.REGIMES[rg]}
    sos = {D: str(S.build(D)[0]) for D in sorted({RS.REGIMES[r]["D"] for r in which})}
    OUT.mkdir(parents=True, exist_ok=True); val = []
    with mp.Pool(int(os.environ.get("CNN_WORKERS", "4")), initializer=init, initargs=(sos, qs)) as pool:
        for rg in which:
            t0 = time.time(); R = RS.REGIMES[rg]; G = RS.grid(R["D"])
            with gzip.open(WCS / f"{rg}.json.gz", "rt") as f:
                wcs = json.load(f)
            jobs = [(rg, sd, st, "WCSB", g) for g in G for st, seeds in (("train", H.TRAIN_SEEDS), ("test", H.TEST_SEEDS)) for sd in seeds]
            jobs += [(rg, sd, "test", "WCS_BRUN", g) for g in G for sd in H.TEST_SEEDS]
            res = {}
            for key, seed, m in pool.imap_unordered(one, jobs, chunksize=16):
                res.setdefault(key, {})[str(seed)] = m
            best = None
            for g in G:
                sc = score([res[(rg, "train", "WCSB", g)][str(s)] for s in H.TRAIN_SEEDS])
                if best is None or sc > best[0]:
                    best = (sc, g)
            out = dict(regime=rg, note=R["note"], D=R["D"], K=R["g"]["K"], C=R["g"]["C"], q=qs.get(rg), grid=G, tuned_WCSB=best[1],
                       rows={f"{st}|WCSB|{g}": v for (r_, st, nm, g), v in res.items() if nm == "WCSB"})
            with gzip.open(OUT / f"{rg}.json.gz", "wt") as f:
                json.dump(out, f)
            nbad = 0; ntr = 0
            for g in G:
                a = wcs["rows"][f"test|WCS|{g}"]; b = json.loads(json.dumps(res[(rg, "test", "WCS_BRUN", g)]))
                for s in a:
                    ntr += 1
                    da = {k: v for k, v in a[s].items() if k != "viol"}; db = {k: v for k, v in b[s].items() if k != "viol"}
                    nbad += da != db
            val.append(f"{rg}: with the busy-UE rule unchanged, the WC-SB runner equals the WC-S records on {ntr - nbad} of {ntr} (planned start, trace) pairs")
            tt = lambda f_, g: sum(res[(rg, "test", "WCSB", g)][str(s)][f_] for s in H.TEST_SEEDS)
            g = best[1]
            val.append(f"{rg}: WC-SB at its training-selected start {g} ms: keys {tt('timely_keys', g)}, dedicated {tt('dedicated', g)}, targets {tt('satisfied_targets', g)}; "
                       f"busy keys planned {tt('busy_planned', g)}, refused by the core {tt('busy_refused', g)}, not started (UE still busy) {tt('busy_not_started', g)}; "
                       f"UE overlaps {tt('per_ue_overlap', g)}, ms above K {tt('ms_above_K', g)}, slots over C {tt('slots_over_C', g)}")
            print("\n".join(val[-2:]) + f"  [{time.time() - t0:.0f} s]", flush=True)
    head = ["WC-SB runner (BRun with CoreScheme of ../../bench/schemes.py: the bench's event runner driving the account code)",
            "against the WC-S records of wc_s_run.py, and WC-SB at its training-selected start; totals over the 40 test traces.", ""]
    (OUT / "VALIDATE.txt").write_text("\n".join(head + val) + "\n", encoding="utf-8")
    ok = all(" equals the WC-S records on " not in v or v.split(" on ")[1].split(" of ")[0] == v.split(" of ")[1].split(" ")[0] for v in val)
    print("VALIDATION " + ("PASSED" if ok else "FAILED"))


if __name__ == "__main__":
    main()
