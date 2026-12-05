#!/usr/bin/env python3
"""Run the base regime of ../traces (R0, due 1100 ms, 40 test traces) as ../traces runs it and as corridor.py runs it.

  python3 -B check_route.py [OUTDIR]   # Linux, gcc; a few seconds; writes OUTDIR/ROUTE_CHECK.txt
Without OUTDIR the target is results/ROUTE_CHECK.txt, and the script stops if that file exists.

Policies TC (S2), RC (S3s), WC (S4), WC-SB and ED-S (S0).  The corridor route uses BRun, common.big_account and
common.build_custom.  Each line compares the totals (keys confirmed by d / dedicated / satisfied targets) with
../traces/comparison/results/comparison.json and every per-trace record with the archives of ../traces/comparison/data.
"""
import json, sys
from pathlib import Path
import common as CM

S, RS, WSB, H = CM.S, CM.RS, CM.WSB, CM.H
OUTD = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else CM.RESULTS


def rows_of(fn):
    out = {}
    for sd in H.TEST_SEEDS:
        out[str(sd)] = json.loads(json.dumps(fn(sd)))
    return out


def main():
    if len(sys.argv) <= 1 and (OUTD / "ROUTE_CHECK.txt").exists():
        sys.exit(f"{OUTD / 'ROUTE_CHECK.txt'} is stored; give an output directory: check_route.py OUTDIR")
    comp = json.loads(CM.COMPARISON.read_text(encoding="utf-8"))["R0"]["fixed"]["1100"]
    arch = CM.load_archive("R0"); wsb = CM.load_archive("R0", "wc_sb")
    stored = {"S2": arch["rows"]["test|S2|1100"], "S3s": arch["rows"]["test|S3|[1100, 1]"],
              "WC": arch["rows"]["test|S4|1100"], "WCSB": wsb["rows"]["test|WCSB|1100"],
              "EDS": arch["rows"].get("test|S0|null")}
    out = []; ok = True

    def report(part, key, rows, pubkey):
        nonlocal ok
        same = sum(CM.comparable(rows[s]) == CM.comparable(stored[key][s]) for s in CM.TEST) if stored[key] else None
        c = sum(rows[s]["timely_keys"] for s in CM.TEST); dd = sum(rows[s]["dedicated"] for s in CM.TEST)
        tg = sum(rows[s]["satisfied_targets"] for s in CM.TEST)
        pub = comp.get(pubkey) if pubkey else None
        eq = (same == 40) and (pub is None or (c, dd, tg) == (pub["confirmed"], pub["dedicated"], pub["targets"]))
        ok &= eq
        ps = f"comparison.json {pub['confirmed']} / {pub['dedicated']} / {pub['targets']}" if pub else "no total in comparison.json (archive rows only)"
        out.append(f"[{part}] R0 due 1100 {key:5s}: rerun {c} / {dd} / {tg}; {ps}; per-trace records equal on {same} of 40 -> {'MATCH' if eq else 'DIFFERENT'}")
        print(out[-1], flush=True)

    # part 1: the route of ../traces
    so = str(S.build(3100)[0])
    cls = S.make_classes(H.load(so)); RS.CLS[3100] = cls; WSB.CLS[3100] = cls
    report("route of ../traces", "S2", rows_of(lambda sd: RS.one(("R0", sd, "test", "S2", 1100))[2]), "S2")
    report("route of ../traces", "S3s", rows_of(lambda sd: RS.one(("R0", sd, "test", "S3", [1100, 1]))[2]), "S3s")
    report("route of ../traces", "WC", rows_of(lambda sd: RS.one(("R0", sd, "test", "S4", 1100))[2]), "WC")
    report("route of ../traces", "WCSB", rows_of(lambda sd: WSB.one(("R0", sd, "test", "WCSB", 1100))[2]), "WCSB")
    if stored["EDS"]:
        report("route of ../traces", "EDS", rows_of(lambda sd: RS.one(("R0", sd, "test", "S0", None))[2]), None)

    # part 2: the route of corridor.py (larger record tables, BRun for every policy)
    so2 = CM.build_custom("route_big", account_dir=CM.big_account(), D=3100)
    Base, Coord, BRun = S.make_classes(H.load(so2)); LA = 2600
    tr = lambda sd: RS.trace("R0", sd)
    run = lambda sd, sch: S.metrics(BRun(tr(sd), 2, sch, 3100).execute(), 3100)
    report("route of corridor.py", "S2", rows_of(lambda sd: run(sd, S.NoReservation("timer", 1100))), "S2")
    report("route of corridor.py", "S3s", rows_of(lambda sd: run(sd, S.Reserving(1100, True, **S.S3_FINAL))), "S3s")
    report("route of corridor.py", "WC", rows_of(lambda sd: run(sd, S.CoreScheme("WC", 1100))), "WC")

    def wcsb(sd):
        sch = WSB.CoreBusyPlan("WC", 1100, S.alternates(LA)); m = run(sd, sch)
        m.update(busy_planned=sch.busy_planned, busy_refused=sch.busy_refused, busy_not_started=sch.busy_not_started)
        return m
    report("route of corridor.py", "WCSB", rows_of(wcsb), "WCSB")
    if stored["EDS"]:
        report("route of corridor.py", "EDS", rows_of(lambda sd: run(sd, S.CoreScheme("ED", 40, search=S.earliest(LA)))), None)
    out.append("all equal" if ok else "some lines differ")
    print(out[-1])
    OUTD.mkdir(parents=True, exist_ok=True)
    (OUTD / "ROUTE_CHECK.txt").write_text("\n".join(out) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
