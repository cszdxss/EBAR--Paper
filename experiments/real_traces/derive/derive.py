#!/usr/bin/env python3
"""Build the CU maps, the arrival records and the statistics of what happens first after an arrival.

usage: python3 -I derive.py DATA [OUT]

DATA is the directory download.sh fills; OUT defaults to experiments/real_traces. Writes data/records/ (partition 0),
data/units.csv, data/openireland_events.csv and results/q1/{q1_shares.csv, q1_times.json, q1_totals.json,
cu_maps.json}. About 2 minutes; report.py then writes the tables. Definitions: ../README.md.
"""
import collections, csv, datetime, gzip, io, json, math, os, random, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources as SRC

NS = (1, 3, 7, 19)
DS_ = (3.1, 10.0, 15.0, 30.0)
WS = tuple(round(d - 0.5, 3) for d in DS_)
RETURN_S = 5.0
SEEDS = (1, 2, 3, 4, 5)
BOOT = 1000
BOOT_SEED = 20261124
QS = (10, 25, 50, 75, 90)
OUTC = ('inside', 'leave', 'none', 'notlong', 'res')
FIELD = 24


def segments_from_rows(rows, gap):
    """Segments of a trace; a segment is a list of (t, cell, site, step) of kept rows, step = time since the previous
    kept row of the segment (None for the first row)."""
    segs = []; cur = None; last_t = None; rat_break = False
    for (t, ok, cell, site) in rows:
        if not ok:
            if cur is not None:
                rat_break = True
            continue
        if cell is None:
            continue
        if cur is None or (t - last_t) > gap or rat_break:
            cur = []; segs.append(cur); rat_break = False
            cur.append((t, cell, site, None))
        else:
            cur.append((t, cell, site, t - last_t))
        last_t = t
    return segs


def load(data):
    """Traces of Vienna LTE, DoNext (vehicle, railway) and UCC 5G: dict(ds, cls, op, tid, segs)."""
    specs = [('vienna_lte', SRC.vienna_lte, lambda tr: 'vehicle'),
             ('donext', SRC.donext_mobile, lambda tr: 'vehicle'),
             ('donext', SRC.donext_hbahn, lambda tr: 'railway'),
             ('ucc5g', SRC.ucc5g, lambda tr: {'Driving': 'vehicle', 'Static': 'static'}[tr['mob']])]
    traces = []
    for ds, reader, clsf in specs:
        for tr in reader(data):
            rows, _ = SRC.clean_rows(tr['rows'])
            segs = segments_from_rows(rows, tr['gap'])
            ops = collections.Counter(r[2][0] for sg in segs for r in sg)
            op = ops.most_common(1)[0][0] if ops else '?'
            traces.append(dict(ds=ds, cls=clsf(tr), op=op, tid=f"{ds}|{tr['subset']}|{tr['tid']}", segs=segs))
    return traces


def changes_of(seg):
    """(t, from_cell, to_cell, from_site, to_site, step) for every cell change in a segment."""
    return [(b[0], a[1], b[1], a[2], b[2], b[3]) for a, b in zip(seg, seg[1:]) if b[1] != a[1]]


def remove_returns(ch):
    """Variant noreturns: drop every return A -> B -> A within RETURN_S, one left-to-right pass."""
    out = []; i = 0
    while i < len(ch):
        if i + 1 < len(ch):
            a, b = ch[i], ch[i + 1]
            if a[1] == b[2] and a[2] == b[1] and (b[0] - a[0]) <= RETURN_S:
                i += 2; continue
        out.append(ch[i]); i += 1
    return out


def site_graph(traces, ds):
    """Per operator: the sites seen in kept rows and the edge weights (changes as logged between two sites of one
    operator, all classes of the data set; a change between sites of two operator labels joins no graph)."""
    nodes = collections.defaultdict(set)
    w = collections.defaultdict(collections.Counter)
    for tr in traces:
        if tr['ds'] != ds:
            continue
        for sg in tr['segs']:
            for r in sg:
                nodes[r[2][0]].add(r[2])
            for c in changes_of(sg):
                if c[3] != c[4]:
                    a, b = sorted((c[3], c[4]))
                    if a[0] != b[0]:
                        continue
                    w[a[0]][(a, b)] += 1
    return nodes, w


def region_grow(nodes, wts, N, order_seed=None):
    """CUs of up to N sites. Seeds in order of total weight (ties: the smaller identifier), or shuffled by order_seed
    for partitions 1 to 5; a CU grows by the unassigned neighbour with the largest weight toward it."""
    adj =collections.defaultdict(collections.Counter)
    tot = collections.Counter()
    for (a, b), x in wts.items():
        adj[a][b] += x; adj[b][a] += x; tot[a] += x; tot[b] += x
    order = sorted(nodes, key=lambda s: (-tot[s], s))
    if order_seed is not None:
        order = sorted(nodes)
        random.Random(order_seed).shuffle(order)
    cl = {}; k = 0
    for s in order:
        if s in cl:
            continue
        members = [s]; cl[s] = k
        tow = collections.Counter(adj[s])
        while len(members) < N:
            cand = [(x, v) for v, x in tow.items() if v not in cl]
            if not cand:
                break
            best = sorted(cand, key=lambda p: (-p[0], p[1]))[0][1]
            members.append(best); cl[best] = k
            for v, x in adj[best].items():
                tow[v] += x
        k += 1
    return cl


def kmeans(pts, k, seed=1, iters=300):
    rng = random.Random(seed)
    cen = [pts[i] for i in rng.sample(range(len(pts)), k)]
    lab = [0] * len(pts)
    for _ in range(iters):
        new = [min(range(k), key=lambda j: (p[0] - cen[j][0]) ** 2 + (p[1] - cen[j][1]) ** 2) for p in pts]
        if new == lab and _ > 0:
            break
        lab = new
        for j in range(k):
            mem = [p for p, l in zip(pts, lab) if l == j]
            if mem:
                cen[j] = (sum(p[0] for p in mem) / len(mem), sum(p[1] for p in mem) / len(mem))
    return lab


def ari(a, b):
    n = len(a)
    if n < 2:
        return None
    c2 = lambda x: x * (x - 1) / 2
    cont = collections.Counter(zip(a, b))
    sa = collections.Counter(a); sb = collections.Counter(b)
    idx = sum(c2(v) for v in cont.values())
    ea = sum(c2(v) for v in sa.values()); eb = sum(c2(v) for v in sb.values())
    exp = ea * eb / c2(n); mx = (ea + eb) / 2
    return None if mx == exp else (idx - exp) / (mx - exp)


def build_records(traces, cu_of, variant):
    recs = []
    for tr in traces:
        for si, sg in enumerate(tr['segs']):
            ch = changes_of(sg)
            if variant == 'noreturns':
                ch = remove_returns(ch)
            seg_end = sg[-1][0]
            for i, c in enumerate(ch):
                ca, cb = cu_of(c[3]), cu_of(c[4])
                if ca == cb:
                    continue
                o = c[0]
                inside = []; leave = None
                for d in ch[i + 1:]:
                    if cu_of(d[3]) == cb and cu_of(d[4]) == cb:
                        inside.append((round(d[0] - o, 3), d[5]))
                    else:
                        leave = (round(d[0] - o, 3), d[5]); break
                recs.append(dict(ds=tr['ds'], op=tr['op'], cls=tr['cls'], trace=tr['tid'], seg=si,
                                 o_abs=o, from_site=str(c[3]), to_site=str(c[4]), step_arrival=c[5],
                                 inside=inside, leave=leave, end=round(seg_end - o, 3)))
    return recs


def outcome(r, W):
    """'inside' / 'leave' / 'none' / 'notlong' (observed shorter than W, left out of the shares) / 'res' (dropped by
    the time-resolution rule)."""
    first = None
    if r['inside'] and r['inside'][0][0] <= W:
        first = ('inside', r['inside'][0])
    if r['leave'] is not None and r['leave'][0] <= W and (first is None or r['leave'][0] < first[1][0]):
        first = ('leave', r['leave'])
    lim = W / 3.0
    sa = r['step_arrival']
    if sa is not None and sa > lim:
        return 'res'
    if first is not None:
        se = first[1][1]
        if se is not None and se > lim:
            return 'res'
        return first[0]
    if r['end'] >= W:
        return 'none'
    return 'notlong'


def s22_records(trs):
    """N = 1. Arrival = inter-eNB handover; inside = intra-eNB handover; leave = the next inter-eNB handover; an
    'unknown' handover ends the observation at its instant. Signalling instants have no sampling step."""
    recs = []
    for T in trs:
        ev = T['ev']
        for i, (t, e) in enumerate(ev):
            if e != 'inter':
                continue
            inside = []; leave = None; end = T['t1']
            for (t2, e2) in ev[i + 1:]:
                if e2 == 'intra':
                    inside.append((round(t2 - t, 3), None))
                elif e2 == 'inter':
                    leave = (round(t2 - t, 3), None); break
                else:
                    end = t2; break
            recs.append(dict(ds='sigcomm22', op=T['op'], cls=T['cls'], trace=T['tid'], seg=0, o_abs=t,
                             from_site='?', to_site='?', step_arrival=None, inside=inside, leave=leave,
                             end=round(end - t, 3)))
    return recs


def quant(xs):
    if not xs:
        return [None] * len(QS)
    s = sorted(xs); out = []
    for q in QS:
        pos = (len(s) - 1) * q / 100.0; lo = math.floor(pos); hi = math.ceil(pos)
        out.append(round(s[lo] + (s[hi] - s[lo]) * (pos - lo), 2))
    return out


def counts_by_trace(recs):
    d = collections.defaultdict(collections.Counter)
    for r in recs:
        for W in WS:
            d[r['trace']][(W, outcome(r, W))] += 1
    return d


def pack(cnt):
    v = 0; j = 0
    for W in WS:
        for o in OUTC[:3]:
            v |= cnt[(W, o)] << (FIELD * j); j += 1
    return v


def unpack(v):
    out = {}; j = 0
    for W in WS:
        for o in OUTC[:3]:
            out[(W, o)] = (v >> (FIELD * j)) & ((1 << FIELD) - 1); j += 1
    return out


def bootstrap(units, cbu, rng):
    """BOOT resamples of the units (SIGCOMM 2022: its runs); per W, the shares of each resample."""
    packed = [pack(cbu.get(t, collections.Counter())) for t in units]
    n = len(packed)
    res = {W: {o: [] for o in OUTC[:3]} for W in WS}
    if n == 0:
        return res
    rr = range(n)
    for _ in range(BOOT):
        s = unpack(sum(map(packed.__getitem__, rng.choices(rr, k=n))))
        for W in WS:
            tot = sum(s[(W, o)] for o in OUTC[:3])
            for o in OUTC[:3]:
                res[W][o].append(s[(W, o)] / tot if tot else float('nan'))
    return res


def ci(xs):
    xs = sorted(x for x in xs if x == x)
    if not xs:
        return (None, None)
    lo = xs[int(math.floor(0.025 * (len(xs) - 1)))]; hi = xs[int(math.ceil(0.975 * (len(xs) - 1)))]
    return (round(lo, 3), round(hi, 3))


def shares(recs, W):
    c = collections.Counter(outcome(r, W) for r in recs)
    tot = c['inside'] + c['leave'] + c['none']
    return c, {o: (c[o] / tot if tot else None) for o in OUTC[:3]}


def utcday(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date().isoformat()


REFERENCED = ('ucc5g', 'sigcomm22')


def units_of(traces, s22, recmap):
    """(bootstrap unit, unit name) of every trace: Vienna operator x UTC day of the run's first kept row; DoNext vehicle
    recording; DoNext railway device x MNO x UTC day; UCC 5G file; SIGCOMM 2022 run (bootstrap) and labelled file
    (name: the file's label in the trace identifier)."""
    boot = {}; name = {}
    for tr in traces:
        first = tr['segs'][0][0][0] if tr['segs'] else None
        if tr['ds'] == 'vienna_lte':
            boot[tr['tid']] = ('opday', tr['op'], utcday(first) if first else tr['tid'])
            name[tr['tid']] = f"vienna_lte|{tr['op']}|{utcday(first) if first else 'no-rows'}"
        elif tr['ds'] == 'donext' and tr['cls'] == 'vehicle':
            boot[tr['tid']] = ('rec', recmap[tr['tid']])
            name[tr['tid']] = f"donext_vehicle|recording{recmap[tr['tid']]}"
        elif tr['ds'] == 'donext':
            dev, mno = tr['tid'].split('|')[2:4]
            boot[tr['tid']] = ('devday', dev, mno, utcday(first) if first else tr['tid'])
            name[tr['tid']] = f"donext_railway|{dev}|{mno}|{utcday(first) if first else 'no-rows'}"
        else:
            boot[tr['tid']] = ('file', tr['tid'])
            name[tr['tid']] = f"ucc5g|{tr['tid'].split('|', 2)[2]}"
    for T in s22:
        boot[T['tid']] = ('run', T['tid'])
        name[T['tid']] = 'sigcomm22|' + T['tid'].split('|')[0]
    return boot, name


def write_gz(path, text):
    with open(path, 'wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as gz:
        gz.write(text.encode('utf-8'))


def main():
    data = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rec_dir = os.path.join(out, 'data', 'records'); q1_dir = os.path.join(out, 'results', 'q1')
    os.makedirs(rec_dir, exist_ok=True); os.makedirs(q1_dir, exist_ok=True)
    traces = load(data)
    s22 = SRC.sigcomm22(data)
    boot, uname = units_of(traces, s22, SRC.donext_recordings(data))

    maps = {}; cu_rows = []; vienna_geo = []
    pos = SRC.vienna_positions(data)
    for ds in ('vienna_lte', 'donext', 'ucc5g'):
        nodes, w = site_graph(traces, ds)
        for op in sorted(nodes):
            for N in NS:
                for part in range(6):
                    cl = ({s: i for i, s in enumerate(sorted(nodes[op]))} if N == 1 else
                          region_grow(nodes[op], w[op], N, None if part == 0 else SEEDS[part - 1]))
                    m = maps.setdefault((ds, N, part), {})
                    for s, c in cl.items():
                        m[s] = (op, c)
                    if N == 1 and part > 0:
                        continue
                    sizes = collections.Counter(collections.Counter(cl.values()).values())
                    totw = sum(w[op].values()); inw = sum(x for (a, b), x in w[op].items() if cl[a] == cl[b])
                    cu_rows.append(dict(ds=ds, op=op, N=N, part=part, sites=len(nodes[op]),
                                        clusters=len(set(cl.values())), sizes=dict(sorted(sizes.items())),
                                        intersite_changes=totw, share_internal=round(inw / totw, 3) if totw else None))
            # Vienna sites with an estimated position: k-means (k = sites / N rounded up) against the graph partition
            if ds == 'vienna_lte':
                sites = sorted(s for s in nodes[op] if pos.get(s))
                if not sites:
                    continue
                lat0 = sum(p[1] for s in sites for p in pos[s]) / sum(len(pos[s]) for s in sites)
                kx = 111320.0 * math.cos(math.radians(lat0)); ky = 110540.0
                pts = [(sum(p[0] for p in pos[s]) / len(pos[s]) * kx, sum(p[1] for p in pos[s]) / len(pos[s]) * ky)
                       for s in sites]
                for N in NS[1:]:
                    k = math.ceil(len(sites) / N)
                    lab = kmeans(pts, k, seed=1)
                    g = [maps[(ds, N, 0)][s][1] for s in sites]
                    ws = {(a, b): x for (a, b), x in w[op].items() if a in pos and b in pos}
                    tw = sum(ws.values())
                    li = dict(zip(sites, lab)); gi = dict(zip(sites, g))
                    vienna_geo.append(dict(op=op, N=N, sites_with_pos=len(sites), k=k,
                                           geo_sizes=dict(sorted(collections.Counter(collections.Counter(lab).values()).items())),
                                           graph_sizes_on_these=dict(sorted(collections.Counter(collections.Counter(g).values()).items())),
                                           ari=round(ari(lab, g), 3) if ari(lab, g) is not None else None,
                                           changes_between_pos_sites=tw,
                                           internal_share_geo=round(sum(x for (a, b), x in ws.items() if li[a] == li[b]) / tw, 3) if tw else None,
                                           internal_share_graph=round(sum(x for (a, b), x in ws.items() if gi[a] == gi[b]) / tw, 3) if tw else None))
    with open(os.path.join(q1_dir, 'cu_maps.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'maps': cu_rows, 'vienna_geo': vienna_geo}, fh, indent=1)

    rows = []; times = []; totals = []; arrivals = collections.Counter()
    jobs = [(ds, cls, N) for (ds, cls) in sorted({(t['ds'], t['cls']) for t in traces}) for N in NS]
    jobs += [('sigcomm22', cls, 1) for cls in sorted({T['cls'] for T in s22})]
    jobs += [('sigcomm22', 'vehicle|volumetric', 1), ('sigcomm22', 'vehicle|cloudgaming', 1)]
    for (ds, cls, N) in jobs:
        for variant in ('logged', 'noreturns'):
            per_part = {}
            if ds == 'sigcomm22':
                if '|' in cls:
                    c0, f = cls.split('|')
                    trs = [T for T in s22 if T['cls'] == c0 and T['tid'].startswith(f + '|')]
                else:
                    trs = [T for T in s22 if T['cls'] == cls]
                per_part[0] = s22_records(trs)
                tr_ids = {'Verizon': [T['tid'] for T in trs]}
            else:
                trs = [t for t in traces if t['ds'] == ds and t['cls'] == cls]
                for part in range(6 if N > 1 else 1):
                    mm = maps[(ds, N, part)]
                    per_part[part] = build_records(trs, lambda s, mm=mm: mm[s], variant)
                tr_ids = collections.defaultdict(list)
                for t in trs:
                    tr_ids[t['op']].append(t['tid'])
            recs0 = per_part[0]
            if '|' not in cls:
                fn = f'records_{ds}_{cls}_N{N}' + ('' if variant == 'logged' else '_noreturns') + '.jsonl.gz'
                buf = io.StringIO()
                for r in recs0:
                    rr = dict(r); rr['N'] = N; rr['partition'] = 0; rr['unit'] = uname.get(r['trace'])
                    buf.write(json.dumps(rr) + '\n')
                    if variant == 'logged':
                        arrivals[(r['ds'], r['cls'], rr['unit'], N)] += 1
                write_gz(os.path.join(rec_dir, fn), buf.getvalue())
            ops = sorted(tr_ids) + (['ALL'] if len(tr_ids) > 1 else [])
            for op in ops:
                ids = sum(tr_ids.values(), []) if op == 'ALL' else tr_ids[op]
                idset = set(ids)
                sel = {p: [r for r in rs if r['trace'] in idset] for p, rs in per_part.items()}
                cbt = counts_by_trace(sel[0])
                cbu = collections.defaultdict(collections.Counter)
                for t, c in cbt.items():
                    cbu[boot[t]].update(c)
                ulist = sorted({boot[t] for t in ids}, key=str)
                bs = bootstrap(ulist, cbu, random.Random(BOOT_SEED))
                for W, D in zip(WS, DS_):
                    c, sh = shares(sel[0], W)
                    rngp = {o: [] for o in OUTC[:3]}
                    for p, rs in sel.items():
                        _, s2 = shares(rs, W)
                        for o in OUTC[:3]:
                            if s2[o] is not None:
                                rngp[o].append(s2[o])
                    row = dict(dataset=ds, operator=op, cls=cls, N=N, D=D, W=W, variant=variant,
                               traces=len(ids), bootstrap_units=len(ulist), arrivals=len(sel[0]),
                               n_inside=c['inside'], n_leave=c['leave'], n_none=c['none'],
                               n_not_observed_long_enough=c['notlong'], n_dropped_resolution=c['res'])
                    for o in OUTC[:3]:
                        row[f'share_{o}'] = round(sh[o], 3) if sh[o] is not None else None
                        lo, hi = ci(bs[W][o])
                        row[f'{o}_ci_lo'] = lo; row[f'{o}_ci_hi'] = hi
                        row[f'{o}_range6_min'] = round(min(rngp[o]), 3) if rngp[o] else None
                        row[f'{o}_range6_max'] = round(max(rngp[o]), 3) if rngp[o] else None
                    rows.append(row)
            if '|' not in cls:
                ti = [r['inside'][0][0] for r in recs0 if r['inside']]
                tl = [r['leave'][0] for r in recs0 if r['leave'] is not None]
                times.append(dict(ds=ds, cls=cls, N=N, variant=variant, arrivals=len(recs0),
                                  n_with_inside=len(ti), q_first_inside=quant(ti),
                                  n_with_leave=len(tl), q_leave=quant(tl)))
                totals.append(dict(ds=ds, cls=cls, N=N, variant=variant, arrivals=len(recs0),
                                   traces=len(trs), bootstrap_units=len({boot[t['tid']] for t in trs})))
            print(ds, cls, N, variant, len(recs0), flush=True)
    with open(os.path.join(q1_dir, 'q1_shares.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    with open(os.path.join(q1_dir, 'q1_times.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(times, fh, indent=1)
    with open(os.path.join(q1_dir, 'q1_totals.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'totals': totals}, fh, indent=1)

    info = {}
    for tr in traces:
        info[tr['tid']] = (tr['ds'], tr['cls'])
    for T in s22:
        info[T['tid']] = ('sigcomm22', T['cls'])
    runs = collections.Counter((info[t][0], info[t][1], u) for t, u in uname.items())
    # data/units.csv: the units of the data sets that are not redistributed are numbered per data set and class in
    # name order; their names go to data/records/units_referenced.csv next to their records (replay.side_map).
    index = collections.Counter(); head = ['dataset', 'class', 'unit', 'runs', 'arrivals_N1', 'arrivals_N7']
    with open(os.path.join(out, 'data', 'units.csv'), 'w', newline='', encoding='utf-8') as fh, \
            open(os.path.join(rec_dir, 'units_referenced.csv'), 'w', newline='', encoding='utf-8') as fr:
        w = csv.writer(fh); wr = csv.writer(fr)
        w.writerow(head); wr.writerow(head)
        for (ds, cls, u), n in sorted(runs.items()):
            row = [n, arrivals[(ds, cls, u, 1)], arrivals[(ds, cls, u, 7)] if ds != 'sigcomm22' else '']
            if ds in REFERENCED:
                index[(ds, cls)] += 1
                wr.writerow([ds, cls, u] + row)
                u = f'{ds}|{cls}|unit {index[(ds, cls)]}'
            w.writerow([ds, cls, u] + row)

    with open(os.path.join(out, 'data', 'openireland_events.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['file', 't_ms', 'ue', 'target_cell'])
        for i, ev in sorted(SRC.openireland_events(data).items()):
            for t, ue, tgt in ev:
                w.writerow([i, t, ue, tgt])
    print('written', rec_dir, q1_dir)


if __name__ == '__main__':
    main()
