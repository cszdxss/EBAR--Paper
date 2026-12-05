#!/usr/bin/env python3
"""The corridor scenario driven by the OpenIreland handovers (../data/openireland_events.csv, one CU, four DUs).

usage: python3 -B openireland.py [--workers 2]   -> ../results/data/openireland.json, ../results/OPENIRELAND_TABLES.md
       python3 -B openireland.py --tables        the table from the stored openireland.json only

Files 1, 3, 5 train, 2, 4, 6 evaluate. The second replay keeps the groups and arrivals and draws each UE's sequence
with replacement from the UE-origin records of the same half, seeded by (file, t0, UE).
"""
import argparse, collections, csv, hashlib, json, multiprocessing as mp, random, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; RES = HERE.parent / "results"; DATA = RES / "data"
EVENTS = HERE.parent / "data" / "openireland_events.csv"
DS_ = (3100, 15000, 30000); KS = (2, 4)
FORMS = ("TC", "TC-ST", "WC", "WC-SB")
TRAIN_FILES, EVAL_FILES = (1, 3, 5), (2, 4, 6)


def rng(*parts):
    return random.Random(int(hashlib.sha256(":".join(map(str, ("openireland",) + parts)).encode()).hexdigest()[:16], 16))


def events():
    ev = collections.defaultdict(list)
    with open(EVENTS, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ev[int(r["file"])].append((int(r["t_ms"]), r["ue"], int(r["target_cell"])))
    return {i: sorted(v) for i, v in ev.items()}


def groups(ev):
    """Origins t0 every 40 s from 5 s after a file's first event to 35 s before its last. The group at t0 is every UE
    with an event before t0 and one after; it arrives at o = t0 + U[0, 5 s), seeded by (file, t0, UE).
    Returns {file: [(t0, [(ue, o, [offsets of the UE's handovers after o, ms])])]}."""
    out = {}
    for i, v in ev.items():
        first, last = v[0][0], v[-1][0]; gs = []
        by = collections.defaultdict(list)
        for t, ue, _ in v:
            by[ue].append(t)
        t0 = first + 5000
        while t0 <= last - 35000:
            mem = []
            for ue, ts in sorted(by.items()):
                if any(t < t0 for t in ts) and any(t > t0 for t in ts):
                    o = t0 + int(rng(i, t0, ue).random() * 5000)
                    mem.append((ue, o, [t - o for t in ts if t > o]))
            gs.append((t0, mem)); t0 += 40000
        out[i] = gs
    return out


def trace(i, t0, mem, D, K, shuffled=None):
    """The group as one trace for the corridor's runner and account (enlarged tables, d = o + D): the UE's handovers
    after o are requests that may carry the refresh, no UE leaves, service times are drawn as the corridor draws them,
    seeded by (file, t0, UE). shuffled: {ue: offsets} replacing the recorded sequences."""
    import replay as R
    E = R.E
    keys = []; reqs = []
    for kid, (ue, o, offs) in enumerate(sorted(mem, key=lambda m: (m[1], m[0])), start=1):   # operation ids rise with arrival
        if shuffled is not None:
            offs = shuffled[ue]
        r = rng(i, t0, ue, "draws")
        keys.append(dict(id=kid, t=o - t0 + 1000, u=kid, sc_service=E.service(f"oi{i}-{t0}-{ue}", kid, "corr_sc_service", True, False),
                         tail=r.randrange(20, 81), jitter=r.randrange(11)))
        for n, x in enumerate(offs):
            if x > D:
                break
            at = keys[-1]["t"] + x
            reqs.append(dict(id=100000 + 100 * kid + n, t=at, u=kid, target="BC"[n % 2], expires=at + 2400, eligible=True,
                             f1_service=E.service(f"oi{i}-{t0}-{ue}", kid, f"oi_ho_{n}", False, False),
                             tail=r.randrange(20, 81), origin_key=kid))
    return dict(seed=i * 10 ** 9 + t0, config={}, C_start=K, keys=keys, requests=sorted(reqs, key=lambda r: (r["t"], r["id"])))


def summ(run, D):
    import replay as R
    S = R.S
    m = S.metrics(run, D); keys = list(run.keys.values()); reqs = list(run.reqs.values())
    conf = [k["confirmed"] - k["t"] for k in keys if k.get("confirmed", R.INF) <= k["t"] + D]
    return dict(keys=len(keys), confirmed=m["timely_keys"], dedicated=m["dedicated"], carried=m["rides"],
                accepted_not_confirmed=m["accepted_keys"] - m["timely_keys"], refused_at_o=m["offered_keys"] - m["accepted_keys"],
                requests=len(reqs), delayed=m["requests_delayed"], never=sum("dispatched" not in r and r.get("satisfied") is None for r in reqs),
                targets_sat=m["satisfied_targets"], procedures=m["procedures"], exp_sum=sum(conf), exp_n=len(conf), exp_list=conf,
                ms_above_K=m["ms_above_K"], slots_over_C=m["slots_over_C"], overlap=m["per_ue_overlap"], stop=m["stop"])


G = {}


def run_set(job):
    import replay as R
    files, D, K, name, due, shuffle = job
    Base, Coord, BRun, RRun = R.classes(D)
    acc = {}
    for i in files:
        half = [offs for j in (TRAIN_FILES if i in TRAIN_FILES else EVAL_FILES) for _, mem in G["groups"][j] for _, _, offs in mem]
        for t0, mem in G["groups"][i]:
            if not mem:
                continue
            sh = None
            if shuffle:
                sh = {ue: half[rng(i, t0, ue, "shuffle").randrange(len(half))] for ue, _, _ in mem}
            run = RRun(trace(i, t0, mem, D, K, sh), K, R.scheme(name, due, D - R.B_SVC), D, 0).execute()
            R.add(acc, summ(run, D))
    return job, R.fin(acc)


def latest(D):
    return D - 520


def starts(D):
    lat = latest(D)
    return [round(40 + f * (lat - 40)) for f in (0.25, 0.5, 0.75)] + [lat]


def tables(d):
    gstat, res = d["groups"], d["res"]
    cand = collections.defaultdict(set)
    for k in res:
        mode, D, K, f, g = k.split("|")
        if f != "ED-S":
            cand[(int(D), int(K), f)].add(int(g))
    L = ["# OpenIreland: the corridor scenario driven by recorded handovers", "",
         "The data come from a four-cell testbed with one CU in which the experimenters set the UEs' movements. With one "
         "CU the arrival is an assumption: at each origin the group is taken to have just arrived with fresh keys. No UE "
         "leaves the CU in these traces, so the outgoing handover plays no part. Account code, re-planning module and "
         "schemes of `../../simulation`, the corridor's runner and record tables.", "",
         "Start marks: tr = chosen on training with the recorded order, ts = chosen on training with the shuffled "
         "sequences; both modes are evaluated on the union of the fixed starts and both trained starts.", "",
         "Groups per file (origins every 40 s), their sizes and the UE-origin records:", ""]
    for i, g in sorted(gstat.items(), key=lambda x: int(x[0])):
        sz = ", ".join(f"{k}: {v}" for k, v in sorted(g["sizes"].items(), key=lambda x: int(x[0])))
        L.append(f"- file {i} ({'training' if int(i) in TRAIN_FILES else 'evaluation'}): {g['groups']} groups ({g['empty']} without a UE), "
                 f"group sizes (UEs: groups) {sz}, {g['records']} UE-origin records")
    for mode in ("recorded", "shuffled"):
        L += ["", f"## {'Recorded order' if mode == 'recorded' else 'Sequences drawn with replacement from the half (what comes together broken)'}", ""]
        for D in DS_:
            for K in KS:
                L += [f"### D = {D / 1000:g} s, K = {K} (evaluation files)", "",
                      "| scheme | start (s) | conf | ded | carried | accepted not conf | refused at o | requests | delayed | not authorized | mean / p95 o to conf (ms) | shuffled - recorded: conf / ded |",
                      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
                rows = [("ED-S", None)] + [(f, g) for f in FORMS for g in sorted(cand[(D, K, f)])]
                for f, g in rows:
                    v = res[f"{mode}|{D}|{K}|{f}|{g}"]; o = res[f"recorded|{D}|{K}|{f}|{g}"] if mode == "shuffled" else None
                    dd = f"{v['confirmed'] - o['confirmed']:+d} / {v['dedicated'] - o['dedicated']:+d}" if o else "-"
                    mk = (" tr" if v.get("trained_recorded") else "") + (" ts" if v.get("trained_shuffled") else "")
                    L.append(f"| {f} | {'-' if g is None else f'{g / 1000:g}'}{mk} | {v['confirmed']} | {v['dedicated']} | "
                             f"{v['carried']} | {v['accepted_not_confirmed']} | {v['refused_at_o']} | {v['requests']} | {v['delayed']} | {v['never']} | "
                             f"{v['mean_conf_ms']} / {v['p95_conf_ms']} | {dd} |")
                L.append("")
    (RES / "OPENIRELAND_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--tables", action="store_true")
    ap.add_argument("--out"); a = ap.parse_args(); t0 = time.time()
    if a.tables:
        tables(json.loads((DATA / "openireland.json").read_text())); print("written OPENIRELAND_TABLES.md"); return
    import replay as R
    G["groups"] = groups(events())
    for D in DS_:
        R.classes(D)
    gstat = {i: dict(groups=len(gs), empty=sum(not m for _, m in gs), sizes=dict(collections.Counter(len(m) for _, m in gs)),
                     records=sum(len(m) for _, m in gs)) for i, gs in G["groups"].items()}
    res = {}; best = {}
    with mp.Pool(a.workers) as pool:
        # training: each mode its own start; both modes are then evaluated on the union of the candidate starts
        tj = [(TRAIN_FILES, D, K, f, g, sh) for sh in (False, True) for D in DS_ for K in KS for f in FORMS for g in R.CR.grid(D)]
        for (files, D, K, f, g, sh), v in pool.imap(run_set, tj, chunksize=1):
            sc = (v["confirmed"] + v["targets_sat"], -v["procedures"])
            if (sh, D, K, f) not in best or sc > best[(sh, D, K, f)][0]:
                best[(sh, D, K, f)] = (sc, g)
        cand = {(D, K, f): list(dict.fromkeys(starts(D) + [best[(False, D, K, f)][1], best[(True, D, K, f)][1]]))
                for D in DS_ for K in KS for f in FORMS}
        ej = [(EVAL_FILES, D, K, "ED-S", None, sh) for sh in (False, True) for D in DS_ for K in KS]
        ej += [(EVAL_FILES, D, K, f, g, sh) for sh in (False, True) for D in DS_ for K in KS for f in FORMS for g in cand[(D, K, f)]]
        for (files, D, K, f, g, sh), v in pool.imap(run_set, ej, chunksize=1):
            res[f"{'shuffled' if sh else 'recorded'}|{D}|{K}|{f}|{g}"] = dict(
                v, trained_recorded=(f != "ED-S" and g == best[(False, D, K, f)][1]), trained_shuffled=(f != "ED-S" and g == best[(True, D, K, f)][1]))
    out = Path(a.out) if a.out else DATA; out.mkdir(parents=True, exist_ok=True)
    d = json.loads(json.dumps(dict(groups=gstat, res=res)))
    (out / "openireland.json").write_text(json.dumps(d, indent=1, sort_keys=True))
    if not a.out:
        tables(d)
    print(f"done [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
