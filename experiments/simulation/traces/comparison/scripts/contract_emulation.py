#!/usr/bin/env python3
"""Emulation of the contract on the trace bench (last row of the long-tail table; synthetic traces).
Imports schemes.py of ../../bench.  "emu" = RC with EBAR's handling choices (S3_AS_WC); "lift" = the
same with the failed UE context retired `lift` ms after a committed failure.
Usage (Linux): COORD_BUILD=/tmp/ebar_emulation_build nice -n 19 python3 -B contract_emulation.py
"""
import collections, json, sys, multiprocessing as mp
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "bench"))
import schemes as S  # noqa: E402

H, E = S.H, S.E
R1 = E.REGIMES["R1_tail"]; R0 = E.REGIMES["R0_bounded"]
SO = None; CL = None


def init():
    global CL
    so, _ = S.build(3100)
    CL = S.make_classes(H.load(str(so)))


class Lift(S.Reserving):
    """S3-as-WC whose UE fence (and kept pending key) is lifted `lift` ms after the failure is declared:
    an approximation of the prototype's retirement of the failed UE context (RRC release, T_ret ~ 2 s)."""
    def __init__(self, due, lift, **kw):
        super().__init__(due, **kw); self.lift = lift; self.retire = 0

    def task_failed(self, run, k):
        if k.get("_ret"):
            return
        k["_ret"] = True
        if k.get("confirmed") is None:
            self.retire += 1                       # a committed, unconfirmed failure -> UE context release
        super().task_failed(run, k)
        u = k["u"]

        def lift(run, u=u, k=k):
            self.fenced.discard(u)
            if run.pending[u] is k and not run.busy[u]:
                run.pending[u] = None
        S.sched(run, run.t + self.lift, lift)


def job(arg):
    name, regime, due, extra = arg
    g = R1 if regime == "R1" else R0
    Base, Coord, BRun = CL
    out = []
    for sd in H.TEST_SEEDS:
        tr = E.gen2(sd, g)
        if name == "core":
            run = BRun(tr, 2, S.CoreScheme("WC", due))
        elif name == "emu":
            run = BRun(tr, 2, S.Reserving(due, False, **S.S3_AS_WC))
        elif name == "lift":
            sch = Lift(due, extra, **S.S3_AS_WC); run = BRun(tr, 2, sch)
        elif name == "S2":
            run = BRun(tr, 2, S.NoReservation("timer", due))
        elif name == "S3":
            run = BRun(tr, 2, S.Reserving(due, bool(extra), **S.S3_FINAL))
        run.execute()
        m = S.metrics(run)
        # overrun accounting: timely keys whose own procedure was still held at start+L
        held = 0; held_conf_after_L = 0
        for p in run.proc:
            if p["key"] is None:
                continue
            k = run.keys[p["key"]]
            if k.get("confirmed", S.INF) <= k["t"] + 3100 and p["z"] - p["start"] >= S.L_ENV:
                held += 1
                if k["confirmed"] > p["start"] + S.L_ENV:
                    held_conf_after_L += 1
        kf = collections.Counter(str(x["rc"]) for x in getattr(run, "key_failures", []))
        first_fail = min([k["fail"][1] for k in run.keys.values() if k.get("fail") and k.get("accepted")] or [None]) \
            if name != "core" else None
        out.append(dict(timely=m["timely_keys"], ded=m["dedicated"], tgt=m["satisfied_targets"], proc=m["procedures"],
                        miss=m["misses"], acc=m["accepted_keys"], peak=m["physical_peak"], aboveK=m["ms_above_K"],
                        overC=m["slots_over_C"], overlap=m["per_ue_overlap"], viol=m["viol"], stop=m["stop"],
                        held_timely=held, held_conf_after_L=held_conf_after_L, key_fail_rc=dict(kf),
                        retire=getattr(run.scheme, "retire", None), first_fail=first_fail,
                        accept_rc=dict(collections.Counter(str(k.get("accept_rc")) for k in run.keys.values()))))
    return arg, out


def tot(rows):
    t = collections.Counter()
    for r in rows:
        for f in ("timely", "ded", "tgt", "proc", "acc", "aboveK", "overC", "overlap", "stop", "held_timely",
                  "held_conf_after_L"):
            t[f] += r[f]
        if r["retire"] is not None:
            t["retire"] += r["retire"]
        for k, v in r["miss"].items():
            t["miss:" + k] += v
        for k, v in r["key_fail_rc"].items():
            t["start_rc:" + k] += v
        for k, v in r["accept_rc"].items():
            t["accept_rc:" + k] += v
        for k, v in r["viol"].items():
            t["viol:" + k] += v
    return dict(t)


if __name__ == "__main__":
    jobs = [("core", "R1", 2580, None), ("emu", "R1", 2580, None),
            ("core", "R1", 2300, None), ("emu", "R1", 2300, None),
            ("lift", "R1", 2300, 0), ("lift", "R1", 2300, 2000), ("lift", "R1", 2300, 5000),
            ("lift", "R1", 2580, 2000),
            ("S2", "R1", 1500, None), ("S2", "R1", 2300, None), ("S3", "R1", 2300, 0), ("S3", "R1", 100, 1),
            ("S2", "R0", 1100, None), ("S3", "R0", 1100, 0)]
    with mp.Pool(2, initializer=init) as pool:
        res = {}
        for arg, rows in pool.imap_unordered(job, jobs):
            res["|".join(map(str, arg))] = dict(total=tot(rows), per_trace=rows)
            print("|".join(map(str, arg)), json.dumps(tot(rows)), flush=True)
    (HERE.parent / "data" / "contract_emulation.json").write_text(json.dumps(res))
