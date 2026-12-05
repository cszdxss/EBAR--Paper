"""Aggregate raw per-trace results into per-configuration means with 95% intervals.

  python3 analyze.py [--tag main] [--raw DIR]
Reads results_N*_K*.jsonl or .jsonl.gz.
Writes out/agg/<tag>/AGG.json.gz, AGG.csv (one row per N, K, p, mix, policy) and PAIRED.json.gz
(paired per-seed differences against P3 for the main metrics).  Pure python (no numpy).
Interval: mean +- t(0.975, n-1) * sd / sqrt(n) over the traces of the cell (n = 40 unless a
metric is undefined for a trace, e.g. no failure -> no return time).
"""
import sys, json, math, csv, argparse, collections, statistics, gzip
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent / 'shim'), str(Path(__file__).resolve().parent)]
from common_av import OUT
import policies

PER_DU = {k for k, v in policies.POLICIES.items() if v['per_du']}


def tq(df):
    z = 1.959963984540054
    if df <= 0: return float('nan')
    return z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2) \
        + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3)


def ci(xs):
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0: return dict(mean=None, lo=None, hi=None, n=0)
    m = sum(xs) / n
    if n == 1: return dict(mean=m, lo=None, hi=None, n=1)
    h = tq(n - 1) * statistics.stdev(xs) / math.sqrt(n)
    return dict(mean=m, lo=m - h, hi=m + h, n=n)


def frac(a, b):
    return a / b if b else None


def derive(r):
    kc, rc, ka, ra = r['keys_clean'], r['reqs_clean'], r['keys_all'], r['reqs_all']
    K = r['K']; per_du = r['policy'] in PER_DU
    lp = r['live_peak_du'] if per_du else r['live_peak']
    return dict(
        adm_clean=frac(kc['admitted'] + rc['admitted'], kc['offered'] + rc['offered']),
        refused_clean=(kc['offered'] - kc['admitted']) + (rc['offered'] - rc['admitted']),
        offered_clean=kc['offered'] + rc['offered'],
        adm_all=frac(ka['admitted'] + ra['admitted'], ka['offered'] + ra['offered']),
        key_adm_all=frac(ka['admitted'], ka['offered']), req_adm_all=frac(ra['admitted'], ra['offered']),
        ontime_all=frac(ka['on_time'], ka['offered']), ontime_clean=frac(kc['on_time'], kc['offered']),
        ues_clean=r['ues'] - r['ues_involved'],
        blocked=r['blocked_frac'], stopped=r['stopped_frac'],
        unsafe=r['unsafe'], givebacks=r['givebacks_failed'],
        ret_cens=r['ret_mean_censored_ms'], failures=r['failures_held'], never=r['never_returned'],
        excess=max(0, lp - K), excess_global=max(0, r['live_peak'] - K),
        above_k_ms=r['above_k_du_ms'] if per_du else r['above_k_ms'],
        records_end=r['records_end'], records_peak=r['records_peak'], ords_end=r['ords_end'],
        failed_records_end=r['failed_records_end'],
        cost=r['cost_ue_ctx'], lease_cut=r['cost_lease_cut_healthy'],
        drops=r['drops'], du_down_end=r['du_down_at_end'], wall_ms=r['wall_ms'])


METRICS = ['adm_clean', 'refused_clean', 'offered_clean', 'adm_all', 'key_adm_all', 'req_adm_all', 'ontime_all',
           'ontime_clean', 'ues_clean', 'blocked', 'stopped', 'unsafe', 'givebacks', 'ret_cens', 'failures', 'never',
           'excess', 'excess_global', 'above_k_ms', 'records_end', 'records_peak', 'ords_end', 'failed_records_end',
           'cost', 'lease_cut', 'drops', 'du_down_end', 'wall_ms']
PAIRED = ['adm_clean', 'adm_all', 'blocked', 'unsafe', 'ontime_all', 'cost', 'excess']


def read_runs(d):
    runs = []
    for f in sorted(Path(d).glob('results_N*_K*.jsonl')) + sorted(Path(d).glob('results_N*_K*.jsonl.gz')):
        text = gzip.open(f, 'rt').read() if f.suffix == '.gz' else f.read_text()
        runs += [json.loads(x) for x in text.splitlines()]
    return runs


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--tag', default='main')
    ap.add_argument('--raw', default=None, help='directory of results_N*_K*.jsonl[.gz] (default out/raw/<tag>)')
    a = ap.parse_args()
    runs = read_runs(Path(a.raw) if a.raw else OUT / 'raw' / a.tag)
    agg, paired = aggregate(runs)
    write(a.tag, runs, agg, paired)


def aggregate(runs):
    cells = collections.defaultdict(list)
    for r in runs:
        cells[(r['N'], r['K'], r['p'], r['mix'], r['policy'])].append(r)
    agg = []
    for key in sorted(cells, key=lambda k: (k[0], k[1], k[2], k[3], policies.POLICY_ORDER.index(k[4]))):
        rs = sorted(cells[key], key=lambda r: r['seed'])
        dv = [derive(r) for r in rs]
        row = dict(N=key[0], K=key[1], p=key[2], mix=key[3], policy=key[4], traces=len(rs))
        for m in METRICS:
            row[m] = ci([x[m] for x in dv])
        # pooled quantities
        su = sum(r['unsafe'] for r in rs); sg = sum(r['givebacks_failed'] for r in rs)
        allret = sorted(x for r in rs for x in r['ret_ms'])
        sf = sum(r['failures_held'] for r in rs); sn = sum(r['never_returned'] for r in rs)
        ub = collections.Counter(); ut = collections.Counter(); gt = collections.Counter(); fb = collections.Counter(); nb = collections.Counter()
        for r in rs:
            ub.update(r['unsafe_by_fault']); ut.update(r['unsafe_by_trigger']); gt.update(r['givebacks_by_trigger'])
            fb.update(r['failures_by_fault']); nb.update(r['never_returned_by_fault'])
        row.update(unsafe_total=su, givebacks_total=sg, unsafe_share=frac(su, sg),
                   ret_median_ms=allret[len(allret) // 2] if allret else None,
                   ret_p90_ms=allret[int(0.9 * (len(allret) - 1))] if allret else None,
                   failures_total=sf, never_total=sn, never_share=frac(sn, sf),
                   unsafe_by_fault=dict(ub), unsafe_by_trigger=dict(ut), givebacks_by_trigger=dict(gt),
                   failures_by_fault=dict(fb), never_by_fault=dict(nb),
                   excess_traces=sum(x['excess'] > 0 for x in dv), excess_max=max(x['excess'] for x in dv),
                   anomalies=sum(sum(r['anomalies'].values()) for r in rs))
        agg.append(row)
    # paired differences against P3 (same seed, same cell)
    paired = []
    for key, rs in cells.items():
        if key[4] == 'P3': continue
        ref = {r['seed']: derive(r) for r in cells.get(key[:4] + ('P3',), [])}
        if not ref: continue
        mine = {r['seed']: derive(r) for r in rs}
        row = dict(N=key[0], K=key[1], p=key[2], mix=key[3], policy=key[4])
        for m in PAIRED:
            row[m] = ci([(mine[s][m] - ref[s][m]) if (mine[s][m] is not None and ref[s][m] is not None) else None
                         for s in mine if s in ref])
        paired.append(row)
    return agg, paired


def write(tag, runs, agg, paired):
    o = OUT / 'agg' / tag; o.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(o / 'AGG.json.gz', 'wb', 9, mtime=0) as f:
        f.write((json.dumps(agg, indent=0) + '\n').encode())
    with gzip.GzipFile(o / 'PAIRED.json.gz', 'wb', 9, mtime=0) as f:
        f.write((json.dumps(paired, indent=0) + '\n').encode())
    with open(o / 'AGG.csv', 'w', newline='') as f:
        w = csv.writer(f)
        hdr = ['N', 'K', 'p', 'mix', 'policy', 'traces']
        for m in METRICS: hdr += [m, m + '_lo', m + '_hi']
        hdr += ['unsafe_total', 'givebacks_total', 'unsafe_share', 'ret_median_ms', 'ret_p90_ms', 'failures_total',
                'never_total', 'never_share', 'excess_traces', 'excess_max', 'anomalies']
        w.writerow(hdr)
        for r in agg:
            line = [r['N'], r['K'], r['p'], r['mix'], r['policy'], r['traces']]
            for m in METRICS: line += [r[m]['mean'], r[m]['lo'], r[m]['hi']]
            line += [r[k] for k in hdr[len(line):]]
            w.writerow(line)
    print(f'{len(runs)} runs, {len(agg)} cells -> {o}')


if __name__ == '__main__':
    main()
