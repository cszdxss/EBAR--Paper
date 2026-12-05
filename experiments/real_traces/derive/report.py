#!/usr/bin/env python3
"""results/q1/Q1_SHARES.md, Q1_TIMES.md and CU_MAPS.md from q1_shares.csv, q1_times.json and cu_maps.json (written by
derive.py).  Standard library only.
  python3 -I report.py [Q1_DIR]      (default ../results/q1)"""
import csv, json, os, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results', 'q1')
rows = list(csv.DictReader(open(os.path.join(OUT, 'q1_shares.csv'), encoding='utf-8')))
times = json.load(open(os.path.join(OUT, 'q1_times.json'), encoding='utf-8'))
maps = json.load(open(os.path.join(OUT, 'cu_maps.json'), encoding='utf-8'))

DSNAME = {'vienna_lte': 'Vienna LTE', 'donext': 'DoNext', 'ucc5g': 'UCC 5G (LTE anchor)',
          'sigcomm22': 'SIGCOMM 2022 labelled files (N = 1 only)'}
ORDER = ['vienna_lte', 'donext', 'ucc5g', 'sigcomm22']


def f(r, o):
    s = r[f'share_{o}']
    if s == '':
        return '–'
    lo, hi = r[f'{o}_ci_lo'], r[f'{o}_ci_hi']
    rg = ''
    if r['N'] != '1' and r[f'{o}_range6_min'] != '':
        rg = f" ⟨{float(r[f'{o}_range6_min']):.2f}–{float(r[f'{o}_range6_max']):.2f}⟩"
    ci = f" [{float(lo):.2f}, {float(hi):.2f}]" if lo != '' else ''
    return f"{float(s):.2f}{ci}{rg}"


L = ['# What happens first after an arrival at a CU', '',
     'Source table: `q1_shares.csv`. W = D − 0.5 s; N = sites per CU.', '',
     'A cell reads: share [95% bootstrap interval, 1,000 samples of the largest unit the data identify; SIGCOMM 2022: '
     'its runs] ⟨range over the six CU partitions (the deterministic one and seeds 1–5), N > 1 only⟩. n = arrivals in the '
     'shares; not obs. = arrivals left out because the segment ended before W without an event; res. = arrivals left out '
     'by the time-resolution rule (sampling step before the arrival or before the first event > W/3).', '']
for variant, title in (('logged', 'Changes as logged'), ('noreturns', 'Returns A→B→A within 5 s removed')):
    L += [f'## {title}', '']
    for ds in ORDER:
        sel = [r for r in rows if r['dataset'] == ds and r['variant'] == variant]
        if not sel:
            continue
        L += [f'### {DSNAME[ds]}', '',
              '| Operator | Class | N | D (s) | n | inside CU | leaves CU | none | not obs. | res. |',
              '|---|---|---|---|---|---|---|---|---|---|']
        for r in sel:
            n = int(r['n_inside']) + int(r['n_leave']) + int(r['n_none'])
            L.append(f"| {r['operator']} | {r['cls']} | {r['N']} | {r['D']} | {n} | {f(r, 'inside')} | {f(r, 'leave')} | "
                     f"{f(r, 'none')} | {r['n_not_observed_long_enough']} | {r['n_dropped_resolution']} |")
        L.append('')
open(os.path.join(OUT, 'Q1_SHARES.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')

T = ['# Time from the arrival o to the first handover inside the CU and to leaving', '',
     'Partition 0, operators pooled. Quantiles 10/25/50/75/90% in seconds, over the arrivals in which the event is '
     'observed in the same segment; no wait W and no time-resolution rule. The first handover inside the CU counts only '
     'if it comes before leaving.', '',
     '| Data set | Class | N | Variant | Arrivals | n inside | first inside: q10/25/50/75/90 | n leave | leave: q10/25/50/75/90 |',
     '|---|---|---|---|---|---|---|---|---|']
for t in sorted(times, key=lambda x: (ORDER.index(x['ds']), x['cls'], x['N'], x['variant'])):
    qa = ' / '.join('–' if v is None else f'{v:g}' for v in t['q_first_inside'])
    ql = ' / '.join('–' if v is None else f'{v:g}' for v in t['q_leave'])
    T.append(f"| {DSNAME[t['ds']]} | {t['cls']} | {t['N']} | {t['variant']} | {t['arrivals']} | {t['n_with_inside']} | {qa} | {t['n_with_leave']} | {ql} |")
open(os.path.join(OUT, 'Q1_TIMES.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(T) + '\n')

C = ['# CU maps', '',
     'Per data set and operator, a graph of the sites with an edge for every change as logged between two sites (all '
     'classes of the data set). Partition 0 is the deterministic region growing; partitions 1–5 start from a random '
     'order (seeds 1–5). Sizes: number of CUs of each size. Internal share: share of the observed inter-site changes '
     'whose two sites fall in one CU.', '',
     '| Data set | Operator | N | Partition | Sites | Clusters | Cluster sizes (size: count) | Inter-site changes | Internal share |',
     '|---|---|---|---|---|---|---|---|---|']
for m in maps['maps']:
    sz = ', '.join(f'{k}: {v}' for k, v in m['sizes'].items())
    C.append(f"| {DSNAME[m['ds']]} | {m['op']} | {m['N']} | {m['part']} | {m['sites']} | {m['clusters']} | {sz} | {m['intersite_changes']} | {m['share_internal']} |")
C += ['', '## Vienna: graph partition and geographic partition (sites with an estimated position)', '',
      'k-means on the site positions (the mean of the estimated positions of a site\'s cells), k = sites / N rounded '
      'up, seed 1. ARI: adjusted Rand index between the two partitions on these sites. Internal share: share of the '
      'observed changes between two positioned sites that stay inside one cluster.', '',
      '| Operator | N | Sites with position | k | Geo cluster sizes | Graph cluster sizes on these sites | ARI | Changes between positioned sites | Internal share geo | Internal share graph |',
      '|---|---|---|---|---|---|---|---|---|---|']
for g in maps['vienna_geo']:
    gs = ', '.join(f'{k}: {v}' for k, v in g['geo_sizes'].items())
    hs = ', '.join(f'{k}: {v}' for k, v in g['graph_sizes_on_these'].items())
    C.append(f"| {g['op']} | {g['N']} | {g['sites_with_pos']} | {g['k']} | {gs} | {hs} | {g['ari']} | {g['changes_between_pos_sites']} | {g['internal_share_geo']} | {g['internal_share_graph']} |")
open(os.path.join(OUT, 'CU_MAPS.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(C) + '\n')
print('written Q1_SHARES.md, Q1_TIMES.md, CU_MAPS.md in', OUT)
