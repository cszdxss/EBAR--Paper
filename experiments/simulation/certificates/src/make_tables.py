"""RESULTS_TABLE.md from out/agg/<tag>/AGG.json.gz and PAIRED.json.gz.   python3 make_tables.py [tag]"""
import sys, json, gzip
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent / 'shim'), str(Path(__file__).resolve().parent)]
from common_av import OUT
import policies

tag = sys.argv[1] if len(sys.argv) > 1 else 'main'
agg = json.loads(gzip.open(OUT / 'agg' / tag / 'AGG.json.gz', 'rt').read())
paired = json.loads(gzip.open(OUT / 'agg' / tag / 'PAIRED.json.gz', 'rt').read())
idx = {(r['N'], r['K'], r['p'], r['mix'], r['policy']): r for r in agg}
pidx = {(r['N'], r['K'], r['p'], r['mix'], r['policy']): r for r in paired}
P = policies.POLICY_ORDER


def get(N, K, p, mix, pol, d=idx):
    return d.get((N, K, p, 'none' if p == 0 else mix, pol))


def f(c, scale=1.0, nd=1):
    if c is None or c['mean'] is None: return 'n/a'
    m = c['mean'] * scale
    if c['lo'] is None: return f'{m:.{nd}f}'
    return f'{m:.{nd}f} [{c["lo"]*scale:.{nd}f}, {c["hi"]*scale:.{nd}f}]'


def g(x, nd=0, scale=1.0):
    return 'n/a' if x is None else f'{x*scale:.{nd}f}'


L = []
w = L.append
w(f'# Release certificates: result tables ({tag})\n')
w('Means over 40 traces per cell with 95% t-intervals in brackets. Workload: ED (immediate dedicated refresh, due 40 ms), '
  'uniform service law, 3 DUs. "Clean" = UEs never involved in a fault (no faulted procedure, not located at a DU when '
  'it dropped). Unsafe = claim given back while the emulated DU state shows the DU context live. '
  'Excess = peak live DU contexts minus K (per DU for P0d/P3d). Return = time from the failure (watchdog decision, or '
  'association loss if earlier) to the claim being given back; never = still held at t_end = 42 s. '
  'Records = task-table records at the end (sum over accounts). The clean admitted share, the share refused for capacity, '
  'keys on time, records and the UE contexts released by cleanup of each cell are in AGG.json.gz.\n')


def headline(N, K, p, mix):
    w(f'\n## N = {N}, K = {K}, mix of faults, p = {p}\n')
    w('| policy | all admitted % | unsafe / trace | unsafe share | excess>0 traces (max) | return median ms | never returned |')
    w('|---|---|---|---|---|---|---|')
    for pol in P:
        r = get(N, K, p, mix, pol)
        if r is None: continue
        w(f'| {pol} | {f(r["adm_all"],100)} | {f(r["unsafe"],1,2)} | '
          f'{g(r["unsafe_share"],3)} | {r["excess_traces"]} ({r["excess_max"]}) | {g(r["ret_median_ms"])} | '
          f'{r["never_total"]}/{r["failures_total"]} |')


for N, K in ((16, 2), (8, 2), (32, 4)):
    for p in (0.05, 0.2):
        headline(N, K, p, 'mix')

w('\n## Each fault type alone, N = 16, K = 2, p = 0.05\n')
w('| policy | fault | clean admitted % | refused for capacity, time % | unsafe / trace | unsafe share | return median ms | never returned | records end |')
w('|---|---|---|---|---|---|---|---|---|')
for pol in P:
    for mx in ('a', 'b', 'c', 'd'):
        r = get(16, 2, 0.05, mx, pol)
        if r is None: continue
        w(f'| {pol} | F-{mx} | {f(r["adm_clean"],100)} | {f(r["blocked"],100)} | {f(r["unsafe"],1,2)} | {g(r["unsafe_share"],3)} | '
          f'{g(r["ret_median_ms"])} | {r["never_total"]}/{r["failures_total"]} | {f(r["records_end"],1,1)} |')

for p in (0.0, 0.01, 0.05, 0.2):
    w(f'\n## Clean-UE admitted % across N and K, mix, p = {p}\n')
    cols = [(N, K) for K in policies.KS for N in policies.NS]
    w('| policy | ' + ' | '.join(f'N{N} K{K}' for N, K in cols) + ' |')
    w('|---|' + '---|' * len(cols))
    for pol in P:
        w(f'| {pol} | ' + ' | '.join(g(get(N, K, p, 'mix', pol)['adm_clean']['mean'] if get(N, K, p, 'mix', pol) else None, 1, 100)
                                      for N, K in cols) + ' |')

for p in (0.05, 0.2):
    w(f'\n## Unsafe releases per trace across N and K, mix, p = {p}\n')
    cols = [(N, K) for K in policies.KS for N in policies.NS]
    w('| policy | ' + ' | '.join(f'N{N} K{K}' for N, K in cols) + ' |')
    w('|---|' + '---|' * len(cols))
    for pol in P:
        w(f'| {pol} | ' + ' | '.join(g(get(N, K, p, 'mix', pol)['unsafe']['mean'] if get(N, K, p, 'mix', pol) else None, 2)
                                      for N, K in cols) + ' |')

w('\n## Paired difference to P3 in clean-UE admitted share (percentage points), mix\n')
cols = [(N, K, p) for K in policies.KS for N in policies.NS for p in (0.05, 0.2)]
w('| policy | ' + ' | '.join(f'N{N} K{K} p{p}' for N, K, p in cols) + ' |')
w('|---|' + '---|' * len(cols))
for pol in P:
    if pol == 'P3': continue
    w(f'| {pol} | ' + ' | '.join(f(get(N, K, p, 'mix', pol, pidx)['adm_clean'], 100) if get(N, K, p, 'mix', pol, pidx) else 'n/a'
                                  for N, K, p in cols) + ' |')

w('\n## Peak live DU contexts above K: traces with excess > 0 (max excess), mix\n')
cols = [(N, K, p) for K in policies.KS for N in policies.NS for p in (0.05, 0.2)]
w('| policy | ' + ' | '.join(f'N{N} K{K} p{p}' for N, K, p in cols) + ' |')
w('|---|' + '---|' * len(cols))
for pol in P:
    w(f'| {pol} | ' + ' | '.join((lambda r: f'{r["excess_traces"]} ({r["excess_max"]})' if r else 'n/a')(get(N, K, p, 'mix', pol)) for N, K, p in cols) + ' |')

def share_table(N, K):
    w(f'\n## Cost of waiting for evidence: P3 (and hybrids) as a share of ORACLE, N = {N}, K = {K}\n')
    w('ORACLE gives a failed claim back at the instant the emulated DU state records the DU release. '
      'Admission share = admitted(all UEs, policy) / admitted(ORACLE); return share = mean time-to-return censored at t_end '
      '(policy / ORACLE); never = claims still held at t_end.\n')
    w('| fault | p | ORACLE admitted % | P3 admitted % | P3 / ORACLE admission | ORACLE mean return ms | P3 mean return ms | P3 / ORACLE return | never P3 / ORACLE | P3_P4 / ORACLE admission | P3d_P4 / ORACLE admission |')
    w('|---|---|---|---|---|---|---|---|---|---|---|')
    for mx in ('a', 'b', 'c', 'd', 'mix'):
        for p in (0.01, 0.05, 0.2):
            o = get(N, K, p, mx, 'ORACLE'); q = get(N, K, p, mx, 'P3'); h = get(N, K, p, mx, 'P3_P4'); hd = get(N, K, p, mx, 'P3d_P4')
            if not o or not q: continue
            ra = q['adm_all']['mean'] / o['adm_all']['mean']
            oc, qc = o['ret_cens']['mean'], q['ret_cens']['mean']
            rr = (qc / oc) if (oc and qc is not None) else None
            w(f'| {"F-"+mx if mx!="mix" else "mix"} | {p} | {g(o["adm_all"]["mean"],1,100)} | {g(q["adm_all"]["mean"],1,100)} | {ra:.2f} | '
              f'{g(oc)} | {g(qc)} | {g(rr,2)} | {q["never_total"]}/{q["failures_total"]} vs {o["never_total"]}/{o["failures_total"]} | '
              f'{g(h["adm_all"]["mean"]/o["adm_all"]["mean"],2) if h else "n/a"} | {g(hd["adm_all"]["mean"]/o["adm_all"]["mean"],2) if hd else "n/a"} |')


for N, K in ((16, 2), (8, 2), (32, 4)):
    share_table(N, K)

anom = sum(r['anomalies'] for r in agg)
w(f'\nExecutor anomalies (a policy give-back that the core did not settle), all cells: {anom}.\n')
w('Full per-cell data: AGG.json.gz (every metric with its interval).\n')
(OUT / 'agg' / tag / 'RESULTS_TABLE.md').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('written', OUT / 'agg' / tag / 'RESULTS_TABLE.md')
