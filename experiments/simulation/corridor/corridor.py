#!/usr/bin/env python3
"""Corridor scenario: generator, policies, runner and aggregation (the scenario is described in README.md).

  python3 -B corridor.py smoke [OUTDIR]   # centre cell, start rule (a), with timing
  python3 -B corridor.py A [OUTDIR]       # all (T0, q, K, D) at N = 24, S = 5 s, start rule (a); about 8 min
  python3 -B corridor.py B [OUTDIR]       # one parameter at a time around the centre cell, rules (a) and (b); about 9 min
Writes OUTDIR/<phase>.json.gz (default results/, which holds the stored A.json.gz and B.json.gz).

Generator (gen): group j starts at g_j = 1000 + j*G ms with G = max(D, 2.4*T0 + S) + 10 s, so groups do not overlap.
UE i of group j arrives at o = g_j + floor(U*S), U uniform on [0,1).  T = T0*(1 + 0.1*Z), Z truncated by rejection.
The qualification flag is V < q, drawn per request, so traces for different q are nested.  The first request targets
cell B, the second cell C (UEs start in A).  Service times: the bounded law of ../traces (experiments.service).
Z, U, V and the service draws depend only on (seed, group, member).

Policies (BRun of schemes.py, account code from common.big_account, d = o + D, LA = o + D - 500):
  ED-S  CoreScheme('ED', 40, search=earliest(LA))      WD  CoreScheme('WD', due) (the runner's WD mode: no take-over)
  WC    CoreScheme('WC', due)                           WC-SB  CoreBusyPlan('WC', due, alternates(LA)) (wc_sb_run.py)
  TC    NoReservation('timer', due)                     RC  Reserving(due, search=True, **S3_FINAL)
Start rule (b) searches grid(D): the due grid of ../traces where due + J <= D - 500, 0.25/0.5/0.75/1.0 of
D - 500 - J, and the starts of NEAR_LATEST.
"""
import collections, gzip, hashlib, json, math, random, statistics, sys, time
import common as CM

S, RS, WSB, H, E = CM.S, CM.RS, CM.WSB, CM.H, CM.E
OUTD = CM.RESULTS; OUTD.mkdir(parents=True, exist_ok=True)
J, B_SVC = S.J, S.B_SVC
NGROUPS = {12: 5, 24: 3, 48: 1}
CENTRE = dict(N=24, S=5000, T0=11300, q=1.0, K=4, D=15000)
POLICIES = ["ED-S", "WD", "TC", "RC", "WC", "WC-SB"]
TUNABLE = ["WD", "TC", "RC", "WC", "WC-SB"]


def rng(seed, *parts):
    return random.Random(int(hashlib.sha256(":".join(map(str, (seed, "corridor") + parts)).encode()).hexdigest()[:16], 16))


def tnorm(r):
    while True:
        z = r.gauss(0.0, 1.0)
        if -2.0 <= z <= 2.0:
            return z


def gen(seed, c):
    N, Sw, T0, q, D, K = c["N"], c["S"], c["T0"], c["q"], c["D"], c["K"]
    G = max(D, round(2.4 * T0) + Sw) + 10000
    keys = []; reqs = []; kid = 0
    for j in range(NGROUPS[N]):
        g0 = 1000 + j * G; mem = []
        for i in range(N):
            r = rng(seed, j, i); x = j * 1000 + i          # every draw belongs to the member (j, i)
            o = g0 + int(r.random() * Sw)
            z1, z2 = tnorm(r), tnorm(r); v1, v2 = r.random(), r.random()
            mem.append((o, i, dict(sc=E.service(seed, x, "corr_sc_service", True, False), tail=r.randrange(20, 81), jitter=r.randrange(11),
                                   z=(z1, z2), v=(v1, v2), ht=(r.randrange(20, 81), r.randrange(20, 81)),
                                   hs=(E.service(seed, x, "corr_ho1_service", False, False), E.service(seed, x, "corr_ho2_service", False, False)))))
        # the account requires operation ids that increase with arrival (ebar_dl_register: operation > collected_operation),
        # so keys (and UEs) are numbered in arrival order
        for o, i, d in sorted(mem, key=lambda m: (m[0], m[1])):
            kid += 1
            keys.append(dict(id=kid, t=o, u=kid, group=j, member=i, sc_service=d["sc"], tail=d["tail"], jitter=d["jitter"]))
            a1 = o + round(T0 * (1 + 0.1 * d["z"][0])); a2 = a1 + round(T0 * (1 + 0.1 * d["z"][1]))
            for n, (at, tgt) in enumerate(((a1, "B"), (a2, "C"))):
                reqs.append(dict(id=2 * kid - 1 + n, t=at, u=kid, target=tgt, expires=at + 2400, eligible=d["v"][n] < q, nth=n + 1,
                                 f1_service=d["hs"][n], tail=d["ht"][n], origin_key=kid))
    return dict(seed=seed, config=dict(c, G=G), C_start=K, keys=keys, requests=reqs), G


NEAR_LATEST = (500, 1000, 2000, 3000, 5000, 8000)       # starts this many ms before the latest, offered to every form


def grid(D):
    top = D - B_SVC - J
    return sorted({g for g in E.GRID if g + J <= D - B_SVC} | {round(f * top) for f in (0.25, 0.5, 0.75, 1.0)} |
                  {top - x for x in NEAR_LATEST if top - x >= 40})


def latest(D):
    return D - B_SVC - J


CLS = {}


def classes(D):
    if D not in CLS:
        so = CM.build_custom(f"corr_D{D}", account_dir=CM.big_account(), D=D)
        CLS[D] = S.make_classes(H.load(so))
    return CLS[D]


def scheme(pol, due, LA):
    if pol == "ED-S":
        return S.CoreScheme("ED", 40, search=S.earliest(LA))
    if pol == "WD":
        return S.CoreScheme("WD", due)
    if pol == "WC":
        return S.CoreScheme("WC", due)
    if pol == "WC-SB":
        return WSB.CoreBusyPlan("WC", due, S.alternates(LA))
    if pol == "TC":
        return S.NoReservation("timer", due)
    if pol == "RC":
        return S.Reserving(due, True, **S.S3_FINAL)
    raise ValueError(pol)


def one(c, pol, due, seed):
    D, K = c["D"], c["K"]; LA = D - B_SVC
    tr, G = gen(seed, c)
    Base, Coord, BRun = classes(D)
    run = BRun(tr, K, scheme(pol, due, LA), D).execute()
    m = S.metrics(run, D)
    reqs = list(run.reqs.values()); keys = list(run.keys.values())
    x = dict(offered=m["offered_keys"], accepted=m["accepted_keys"], confirmed=m["timely_keys"],
             refused_at_o=sum(k.get("accept_rc") not in (0, None) for k in keys),
             accepted_not_confirmed=sum(bool(k.get("accepted")) and not (k.get("confirmed", S.INF) <= k["t"] + D) for k in keys),
             dedicated=m["dedicated"], carried=m["rides"], ordinary=m["ordinary"], procedures=m["procedures"],
             requests=m["offered_requests"], targets=m["satisfied_targets"], req_delayed=m["requests_delayed"],
             ms_above_K=m["ms_above_K"], peak=m["physical_peak"], stop=m["stop"], slots_over_C=m["slots_over_C"],
             ue_overlap=m["per_ue_overlap"])
    x["misses"] = m["misses"]
    x["accept_rc"] = dict(collections.Counter(str(k.get("accept_rc")) for k in keys))
    x["key_delay"] = m["exposure"]
    x["req_delay"] = [r["dispatched"] - r["t"] for r in reqs if "dispatched" in r]
    x["req_never"] = sum("dispatched" not in r for r in reqs)
    for tag, sel in (("q", lambda r: r["eligible"]), ("nq", lambda r: not r["eligible"])):
        rs = [r for r in reqs if sel(r)]
        x[f"req_{tag}_n"] = len(rs); x[f"req_{tag}_delayed"] = sum(r.get("refusals", 0) > 0 for r in rs)
        x[f"req_{tag}_never"] = sum("dispatched" not in r for r in rs)
    # per group: span from the group's first arrival to the release of its last dedicated refresh, and the time in that
    # span during which all K permits are held (any procedure)
    ev = sorted([(p["start"], 1) for p in run.proc] + [(p["z"], -1) for p in run.proc])
    sat = []
    cur = 0; last = None
    for t, d_ in ev:
        if last is not None and cur >= K and t > last:
            sat.append((last, t))
        cur += d_; last = t
    spans = []; satms = []
    for j in range(NGROUPS[c["N"]]):
        ks = [k for k in keys if k["group"] == j]
        g0 = min(k["t"] for k in ks); ids = {k["id"] for k in ks}
        ded = [p for p in run.proc if p["kind"] == "samecell" and p["key"] in ids]
        if not ded:
            continue
        end = max(p["z"] for p in ded)
        spans.append(end - g0)
        satms.append(sum(max(0, min(b, end) - max(a, g0)) for a, b in sat))
    x["grp_span"] = spans; x["grp_sat"] = satms
    # moves of a UE before its refresh, and the last refusal of each request that was never authorized
    for f in ("mf_moves", "mf_keys_moved", "mf_keys_moved_twice", "mf_carried_after_move", "mf_dedicated_after_move"):
        x[f] = m.get(f, 0)
    x["mf_refused"] = dict(m.get("mf_refused", {}))
    x["never_reason"] = dict(collections.Counter(r.get("last_real_refusal", "never_refused") for r in reqs if "dispatched" not in r))
    x["never_reason_nq"] = dict(collections.Counter(r.get("last_real_refusal", "never_refused") for r in reqs
                                                    if "dispatched" not in r and not r["eligible"]))
    if S.MK_ON:                                     # counters of the re-planning of reservations
        for f in ("mk_moves", "mk_keys_moved", "mk_keys_moved_twice", "mk_moved_confirmed", "mk_moved_carried",
                  "mk_moved_dedicated", "mk_moves_earlier", "mk_admitted_ride", "mk_admitted_ord", "mk_refused_ride", "mk_refused_ord"):
            x[f] = m.get(f, 0)
    return x


def pct(xs, p):
    xs = sorted(xs)
    return xs[round((len(xs) - 1) * p)] if xs else None


def agg(rows):
    out = collections.Counter(); sub = collections.defaultdict(collections.Counter); lists = collections.defaultdict(list)
    for r in rows:
        for k, v in r.items():
            if isinstance(v, dict):
                sub[k].update(v)
            elif isinstance(v, list):
                lists[k] += v
            elif k == "peak":
                out[k] = max(out[k], v)
            else:
                out[k] += v
    d = dict(out); d.update({k: dict(v) for k, v in sub.items()})
    d["not_refreshed_at_d"] = d["offered"] - d["confirmed"]
    d["known_at_o"] = d.get("refused_at_o", 0)
    for k in ("key_delay", "req_delay", "grp_span", "grp_sat"):
        xs = lists.get(k, [])
        d[k + "_mean"] = round(statistics.mean(xs), 1) if xs else None
        d[k + "_p95"] = pct(xs, .95)
        d[k + "_max"] = max(xs) if xs else None
    return d


def score(rows):
    return (sum(r["confirmed"] + r["targets"] for r in rows), -sum(r["procedures"] for r in rows))


def cell_key(c):
    return f"N{c['N']}|S{c['S']}|T{c['T0']}|q{c['q']}|K{c['K']}|D{c['D']}"


def run_cell(c, pols, rules, res, trained):
    """rules: subset of ('a', 'b').  res[(cellkey, pol, rule)] = dict(due=..., agg=...)."""
    ck = cell_key(c); D = c["D"]
    for pol in pols:
        if pol == "ED-S":
            if (ck, pol, "-") not in res:
                res[(ck, pol, "-")] = dict(due=None, agg=agg([one(c, pol, None, sd) for sd in H.TEST_SEEDS]))
            continue
        if "a" in rules and (ck, pol, "a") not in res:
            g = latest(D)
            res[(ck, pol, "a")] = dict(due=g, agg=agg([one(c, pol, g, sd) for sd in H.TEST_SEEDS]))
        if "b" in rules and (ck, pol, "b") not in res:
            best = None; tr_scores = {}
            for g in grid(D):
                sc = score([one(c, pol, g, sd) for sd in H.TRAIN_SEEDS]); tr_scores[g] = sc
                if best is None or sc > best[0]:          # ties: fewer procedures (in sc), then the smaller due (grid ascending)
                    best = (sc, g)
            g = best[1]; trained[(ck, pol)] = dict(due=g, train_scores={str(k): v for k, v in tr_scores.items()})
            res[(ck, pol, "b")] = dict(due=g, agg=agg([one(c, pol, g, sd) for sd in H.TEST_SEEDS]))


def save(name, res, trained, meta):
    with gzip.open(OUTD / f"{name}.json.gz", "wt") as f:
        json.dump(dict(meta=meta, res={"|".join(map(str, k)): v for k, v in res.items()},
                       trained={"|".join(map(str, k)): v for k, v in trained.items()}), f)


def main():
    global OUTD
    phase = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if len(sys.argv) > 2:
        OUTD = CM.Path(sys.argv[2]).resolve(); OUTD.mkdir(parents=True, exist_ok=True)
    meta = dict(phase=phase, centre=CENTRE, ngroups=NGROUPS, test=H.TEST_SEEDS, train=H.TRAIN_SEEDS, J=J, B_svc=B_SVC,
                L=S.L_ENV, slot=S.SLOT, guard=S.GUARD, request_validity=2400)
    res = {}; trained = {}; t0 = time.time()
    if phase == "smoke":
        c = dict(CENTRE)
        for pol in POLICIES:
            t1 = time.time(); run_cell(c, [pol], ("a",), res, trained)
            k = next(k for k in res if k[1] == pol); a = res[k]["agg"]
            print(f"{pol:6s} due {res[k]['due']}: offered {a['offered']} acc {a['accepted']} conf {a['confirmed']} ded {a['dedicated']} "
                  f"carried {a['carried']} targets {a['targets']}/{a['requests']} delayed {a['req_delayed']} never {a['req_never']} "
                  f"req delay {a['req_delay_mean']}/{a['req_delay_p95']} key delay {a['key_delay_mean']}/{a['key_delay_p95']} "
                  f"aboveK {a['ms_above_K']} peak {a['peak']} span {a['grp_span_mean']} sat {a['grp_sat_mean']} misses {a['misses']} rc {a['accept_rc']} [{time.time() - t1:.1f} s]", flush=True)
        # WC-SB equals WC-S in this scenario (no UE executes a procedure at its key's arrival): check on the centre cell
        LA = c["D"] - B_SVC; g = latest(c["D"]); same = 0
        for sd in H.TEST_SEEDS:
            Base, Coord, BRun = classes(c["D"])
            a = S.metrics(BRun(gen(sd, c)[0], c["K"], WSB.CoreBusyPlan("WC", g, S.alternates(LA)), c["D"]).execute(), c["D"])
            b = S.metrics(BRun(gen(sd, c)[0], c["K"], S.CoreScheme("WC", g, S.alternates(LA)), c["D"]).execute(), c["D"])
            same += CM.comparable(a) == CM.comparable(b)
        print(f"WC-SB == WC-S on {same} of 40 centre test traces", flush=True)
        save("smoke", res, trained, meta)
    elif phase == "A":
        n = 0
        for T0 in (11300, 19300, 30000):
            for q in (1.0, 0.8, 0.5):
                for K in (2, 4, 8, 16):
                    for D in (15000, 25000, 40000):
                        c = dict(CENTRE, T0=T0, q=q, K=K, D=D)
                        run_cell(c, POLICIES, ("a",), res, trained); n += 1
                        print(f"A {n}/108 {cell_key(c)} [{time.time() - t0:.0f} s]", flush=True)
                save("A", res, trained, meta)
        save("A", res, trained, meta)
    elif phase == "B":
        cells = [dict(CENTRE)]
        for k, vals in (("N", (12, 48)), ("S", (1000,)), ("T0", (19300, 30000)), ("q", (0.8, 0.5)), ("K", (2, 8, 16)), ("D", (25000, 40000))):
            cells += [dict(CENTRE, **{k: v}) for v in vals]
        for i, c in enumerate(cells):
            run_cell(c, POLICIES, ("a", "b"), res, trained)
            print(f"B {i + 1}/{len(cells)} {cell_key(c)} tuned " + ", ".join(f"{p} {trained[(cell_key(c), p)]['due']}" for p in TUNABLE) +
                  f" [{time.time() - t0:.0f} s]", flush=True)
            save("B", res, trained, meta)
    print(f"done [{time.time() - t0:.0f} s]")


if __name__ == "__main__":
    main()
