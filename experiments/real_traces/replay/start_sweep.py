#!/usr/bin/env python3
"""Start sweep: Vienna LTE, vehicle, changes as logged, N in {1, 7}, K in {2, 4}, D in {3.1, 15, 30} s, in the three
configurations of run_replay.py; planned starts: the absolute starts below, the latest, and the start chosen on
training (read from ../results/data/replay_<config>_A.json).
  python3 -B start_sweep.py [--workers 2]    -> ../results/data/start_sweep.json, ../results/START_SWEEP_TABLES.md
  python3 -B start_sweep.py --tables         the table from the stored start_sweep.json only"""
import argparse, json, multiprocessing as mp, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; RES = HERE.parent / "results"; DATA = RES / "data"
ABS = {3100: (500, 1000, 1500, 2000), 15000: (1000, 2000, 3000, 5000, 7500, 10000, 12500),
       30000: (1000, 2000, 3000, 5000, 7500, 10000, 15000, 20000, 25000)}
EARLIEST = 40
CFGS = (("off", 0), ("first", 1), ("on", 2))
SCHEMES = {0: ("TC", "TC-ST"), 1: ("ED-S", "WC", "WC-SB"), 2: ("ED-S", "TC", "TC-ST", "WC", "WC-SB")}
DS_ = (3100, 15000, 30000); KS = (2, 4)
TITLE = {2: "The evaluated configuration", 1: "The takeover by an outgoing handover switched off, EBAR schemes",
         0: "The takeover by an outgoing handover switched off, timer schemes"}


def latest(D):
    return D - 520


def starts(D):
    return list(ABS[D]) + [latest(D)]


def job(j):
    import run_replay as RR
    import replay as R
    mode, N, D, K, scheme, due = j
    RR.CFG["mode"] = mode
    P = RR.pools(("vienna_lte", "vehicle", N, "logged", D))
    return j, RR.tot(scheme, due, P["eval"], R.H.TEST_SEEDS, D, K)


def rows_of(mode, N, D, K, trained):
    out = [("ED-S", None)] if "ED-S" in SCHEMES[mode] else []
    for s in SCHEMES[mode]:
        if s == "ED-S":
            continue
        t = trained.get((mode, N, D, K, s))
        out += [(s, g) for g in dict.fromkeys(starts(D) + ([t] if t is not None else []))]
    return out


def trained_starts():
    trained = {}
    for cfg, mode in CFGS:
        for c in json.loads((DATA / f"replay_{cfg}_A.json").read_text())["cells"]:
            if c["ds"] == "vienna_lte" and c["variant"] == "logged" and c["N"] in (1, 7):
                for s in ("TC", "TC-ST", "WC", "WC-SB"):
                    if f"{s}|trained" in c["schemes"]:
                        trained[(mode, c["N"], c["D"], c["K"], s)] = c["schemes"][f"{s}|trained"]["start"]
    return trained


def tables(res, trained):
    L = ["# Start sweep: Vienna LTE, vehicle, changes as logged", "",
         "Records as in REPLAY_TABLES.md; 40 test traces, 2,400 keys per row. Starts: the absolute starts, the latest, and "
         "the start chosen on training (marked t). Columns: keys confirmed by d / dedicated / carried inside / carried out "
         "/ left by d without refresh / not confirmed: the UE's outgoing request expired / not confirmed at d (of which the "
         "UE left after d) / outgoing requests not admitted in their validity / of the confirmed keys, those whose UE's "
         "outgoing request expired unadmitted / inside requests completed of all (withdrawn when their UE left) / outgoing "
         "requests completed of all / outgoing delayed / not authorized / inside delayed / not authorized / time from o to "
         "confirmation, mean and 95th percentile (ms).", ""]
    for cfg, mode in sorted(CFGS, key=lambda x: -x[1]):
        L += [f"## {TITLE[mode]} (`{cfg}`)", ""]
        for N in (1, 7):
            for D in DS_:
                for K in KS:
                    L += [f"### N = {N}, D = {D / 1000:g} s, K = {K}", "",
                          "| scheme | start (s) | conf | ded | in | out | left | not conf: out expired | not conf | out req not adm | conf with out expired | inside completed | outgoing completed | out del | out never | in del | in never | mean / p95 |",
                          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
                    for s, g in rows_of(mode, N, D, K, trained):
                        mark = " t" if g is not None and trained.get((mode, N, D, K, s)) == g else ""
                        if g is not None and g < EARLIEST:
                            L.append(f"| {s} | {g / 1000:g}{mark} | not applicable |" + " |" * 15); continue
                        v = res["|".join(map(str, (mode, N, D, K, s, g)))]
                        o = v.get("outcome", {})
                        L.append(f"| {s} | {'-' if g is None else f'{g / 1000:g}'}{mark} | {v['confirmed']} | {v['dedicated']} | {v['carried']} | "
                                 f"{v['carried_out']} | {v['ended_by_leaving']} | {v['not_confirmed_out_expired']} | {o.get('not_confirmed_here', 0)} ({v['left_after_d']}) | {v['out_not_admitted']} | {v['conf_after_out']} | {v['in_completed']} of {v['in_all']} "
                                 f"({v['in_withdrawn']} withdrawn) | {v['out_completed']} of {v['out_all']} | {v['out_delayed']} | {v['out_never']} | "
                                 f"{v['in_delayed']} | {v['in_never']} | {v['mean_conf_ms']} / {v['p95_conf_ms']} |")
                    L.append("")
    (RES / "START_SWEEP_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--tables", action="store_true")
    a = ap.parse_args(); t0 = time.time()
    trained = trained_starts()
    if a.tables:
        tables(json.loads((DATA / "start_sweep.json").read_text())["res"], trained); print("written START_SWEEP_TABLES.md"); return
    import replay as R
    for D in DS_:
        R.classes(D)
    jobs = [(mode, N, D, K, s, g) for cfg, mode in CFGS for N in (1, 7) for D in DS_ for K in KS
            for s, g in rows_of(mode, N, D, K, trained) if g is None or g >= EARLIEST]
    res = {}
    with mp.Pool(a.workers) as pool:
        for j, v in pool.imap_unordered(job, jobs, chunksize=1):
            res["|".join(map(str, j))] = v
    (DATA / "start_sweep.json").write_text(json.dumps(dict(trained={"|".join(map(str, k)): v for k, v in trained.items()}, res=res), indent=1, sort_keys=True))
    tables(res, trained)
    print(f"done: {len(jobs)} rows [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
