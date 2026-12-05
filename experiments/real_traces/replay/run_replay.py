#!/usr/bin/env python3
"""Run the replay grid and write ../results/data/replay_<config>_<stage>.json (or into --out DIR).

usage: python3 -B run_replay.py --config on|first|off --stage A|B [--workers 2] [--only DS,CLASS,N,VARIANT,D,K] [--out DIR]

  --config on      every scheme, the outgoing handover takes a waiting refresh over (replay.py out_mode 2)
  --config first   ED-S, WC, WC-SB with that takeover off (out_mode 1)
  --config off     TC, TC-ST with that takeover off (out_mode 0)
  --stage          A: N in {1, 7, 19} (SIGCOMM 2022: N = 1); B: N = 3
  --only           one cell; writes <out>/replay_<config>_<stage>_only.json

Records come from ../data/records/ or $REPLAY_RECORDS. The trained start maximizes keys confirmed by d plus satisfied
targets, then fewer procedures, then the earlier start, over the corridor's grid of starts.
"""
import argparse, json, multiprocessing as mp, sys, time
from pathlib import Path
import replay as R

HERE = Path(__file__).resolve().parent; OUT = HERE.parent / "results" / "data"
DSETS = [("vienna_lte", "vehicle"), ("donext", "vehicle"), ("donext", "railway"), ("ucc5g", "vehicle"),
         ("sigcomm22", "vehicle"), ("sigcomm22", "pedestrian")]
DS_ = (3100, 15000, 30000); KS = (2, 4); VARIANTS = ("logged", "noreturns")
TUNABLE = ("TC", "TC-ST", "WC", "WC-SB")
CONFIGS = {"on": (2, ("ED-S",) + TUNABLE), "first": (1, ("ED-S", "WC", "WC-SB")), "off": (0, ("TC", "TC-ST"))}
POOLS = {}; CFG = {}


def pools(key):
    if key not in POOLS:
        ds, cls, N, variant, D = key
        recs = R.read_records(ds, cls, N, variant)
        tr, ev, ut, ue = R.halves(recs or [])
        POOLS[key] = dict(train=[r for r in tr if R.usable(r, D)], eval=[r for r in ev if R.usable(r, D)],
                          n_train=len(tr), n_eval=len(ev), units_train=ut, units_eval=ue, present=recs is not None)
    return POOLS[key]


def tot(name, due, pool, seeds, D, K):
    acc = {}
    for sd in seeds:
        R.add(acc, R.run_one(name, due, R.replay_trace(sd, pool, D, K), D, K, CFG["mode"]))
    return R.fin(acc)


def cell(job):
    ds, cls, N, variant, D, K = job
    P = pools((ds, cls, N, variant, D))
    if not P["present"]:
        raise SystemExit(f"no records for {ds} {cls} N{N} {variant}: see ../README.md (data sets)")
    out = dict(ds=ds, cls=cls, N=N, variant=variant, D=D, K=K, n_train_records=P["n_train"], n_eval_records=P["n_eval"],
               drawable_train=len(P["train"]), drawable_eval=len(P["eval"]), excluded_eval=P["n_eval"] - len(P["eval"]),
               excluded_train=P["n_train"] - len(P["train"]), units_train=P["units_train"], units_eval=P["units_eval"], schemes={})
    if not P["eval"]:
        out["status"] = "no drawable record in the evaluation half: not run"; return out
    out["status"] = "run" + ("; fewer than 200 drawable records in the evaluation half" if len(P["eval"]) < 200 else "") \
        + ("; fewer than 200 drawable records in the training half" if 0 < len(P["train"]) < 200 else "")
    lat = R.CR.latest(D); G = R.CR.grid(D)
    for f in CFG["schemes"]:
        if f == "ED-S":
            out["schemes"]["ED-S"] = tot("ED-S", None, P["eval"], R.H.TEST_SEEDS, D, K); continue
        out["schemes"][f"{f}|latest"] = dict(tot(f, lat, P["eval"], R.H.TEST_SEEDS, D, K), start=lat)
        if not P["train"]:
            out["status"] += "; no drawable training record: trained start not chosen"; continue
        best = None
        for g in G:
            a = tot(f, g, P["train"], R.H.TRAIN_SEEDS, D, K)
            sc = (a["confirmed"] + a.get("targets_sat", 0), -a["procedures"])
            if best is None or sc > best[0]:
                best = (sc, g)
        g = best[1]
        out["schemes"][f"{f}|trained"] = dict(tot(f, g, P["eval"], R.H.TEST_SEEDS, D, K), start=g)
    return out


def init(config):
    CFG["mode"], CFG["schemes"] = CONFIGS[config]


def grid(stage):
    Ns = (1, 7, 19) if stage == "A" else (3,)
    return [(ds, cls, N, v, D, K) for ds, cls in DSETS for N in Ns if not (ds == "sigcomm22" and N != 1)
            for v in VARIANTS for D in DS_ for K in KS]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", choices=tuple(CONFIGS), required=True)
    ap.add_argument("--stage", choices=("A", "B"), required=True); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--only"); ap.add_argument("--out")
    a = ap.parse_args(); t0 = time.time(); init(a.config)
    for D in DS_:
        R.classes(D)                                       # build before the workers fork
    if a.only:
        ds, cls, N, v, D, K = a.only.split(",")
        jobs = [(ds, cls, int(N), v, int(D), int(K))]
    else:
        jobs = grid(a.stage)
    res = []
    with mp.Pool(a.workers, initializer=init, initargs=(a.config,)) as pool:
        for i, c in enumerate(pool.imap_unordered(cell, jobs, chunksize=1)):
            res.append(c)
            print(f"{i + 1}/{len(jobs)} {c['ds']} {c['cls']} N{c['N']} {c['variant']} D{c['D']} K{c['K']}: {c['status']} [{time.time() - t0:.0f} s]", flush=True)
    out = Path(a.out) if a.out else OUT; out.mkdir(parents=True, exist_ok=True)
    name = f"replay_{a.config}_{a.stage}{'_only' if a.only else ''}.json"
    (out / name).write_text(json.dumps(dict(config=a.config, stage=a.stage, cells=res), indent=1, sort_keys=True))
    print(f"written {out / name} [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
