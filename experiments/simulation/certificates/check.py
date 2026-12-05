#!/usr/bin/env python3
"""Check the tables of the simulation of release certificates against the stored data.

  python3 check.py          (standard library only, a few seconds)

1. Re-aggregates the stored per-trace records raw/main/results_N16_K2.jsonl.gz with src/analyze.py and compares
   every row (N = 16, K = 2) with the stored aggregate results/AGG.json.gz.
2. Reads every number of table_values.json from the aggregate (all 168 cells of the grid) at the precision of the
   tables.
Prints one line per item, OK <item> or DIFF <item> expected ... got ...; exit code 0 only if all items match.
"""
import gzip, json, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE / 'src' / 'shim'), str(HERE / 'src')]
import analyze  # noqa: E402  (the study's aggregation; importing it runs nothing)

EXP = {x['id']: x for x in json.loads((HERE / 'table_values.json').read_text(encoding='utf-8'))['items']}
AGG = json.loads(gzip.open(HERE / 'results' / 'AGG.json.gz', 'rt').read())
META = json.loads((HERE / 'raw' / 'main' / 'META.json').read_text(encoding='utf-8'))
IDX = {(r['N'], r['K'], r['p'], r['mix'], r['policy']): r for r in AGG}
CELLS = sorted({(r['N'], r['K'], r['p'], r['mix']) for r in AGG})
bad = 0


def report(item, exp, got):
    global bad
    if exp == got:
        print(f'OK {item}')
    else:
        bad += 1
        print(f'DIFF {item} expected {exp} got {got}')


def row(cell):
    return IDX[tuple(cell)]


def pct(x, d):
    return round(100 * x, d) if d else int(round(100 * x))


def interval(cell, metric, scale, digits):
    c = row(cell)[metric]
    return [round(c['mean'] * scale, digits), round(c['lo'] * scale, digits), round(c['hi'] * scale, digits)]


# 1. per-trace records -> aggregate (N = 16, K = 2)
runs = analyze.read_runs(HERE / 'raw' / 'main')
agg, _ = analyze.aggregate(runs)
agg = json.loads(json.dumps(agg))
stored = [r for r in AGG if (r['N'], r['K']) == (16, 2)]
differ = sum(a != b for a, b in zip(agg, stored)) + abs(len(agg) - len(stored))
cells16 = {(r['p'], r['mix']) for r in agg}
report('per_trace_reaggregation', EXP['per_trace_reaggregation']['expected'],
       dict(cells=len(cells16), policies=len({r['policy'] for r in agg}), rows=len(agg), runs=len(runs), rows_differing=differ))

# 2. table values
e = EXP['setting']['expected']
c = row([e['N'], e['K'], e['p'], e['mix'], 'P0'])
report('setting', e, dict(N=c['N'], K=c['K'], p=c['p'], mix=c['mix'], traces=c['traces'], t_end_ms=META['t_end']))
for item in ('baseline_admission', 'certificates_admission', 'reference_admission'):
    x = EXP[item]
    report(item, x['expected'], interval(x['cell'], x['metric'], x['scale'], x['digits']))
c = row(EXP['baseline_holdings_not_returned']['cell'])
report('baseline_holdings_not_returned', EXP['baseline_holdings_not_returned']['expected'], [c['never_total'], c['failures_total']])
p3 = [r for r in AGG if r['policy'] == 'P3']
report('certificates_no_live_release', EXP['certificates_no_live_release']['expected'],
       dict(cells=len(p3), unsafe_releases=sum(r['unsafe_total'] for r in p3), traces_above_K=sum(r['excess_traces'] for r in p3)))
for item in ('timer_0.5s', 'timer_5s', 'release_at_association_drop'):
    c = row(EXP[item]['cell'])
    report(item, EXP[item]['expected'], dict(admission_pct_1dp=pct(c['adm_all']['mean'], 1), unsafe_share_pct_0dp=pct(c['unsafe_share'], 0)))
ratios = [row([N, K, p, mx, 'P3'])['adm_all']['mean'] / row([N, K, p, mx, 'ORACLE'])['adm_all']['mean'] for N, K, p, mx in CELLS if p > 0]
report('ratio_to_reference', EXP['ratio_to_reference']['expected'],
       dict(cells=len(ratios), median_2dp=round(statistics.median(ratios), 2), min_2dp=round(min(ratios), 2), max_2dp=round(max(ratios), 2)))
x = EXP['median_return_time']
report('median_return_time', x['expected'], [row(x['cell_certificates'])['ret_median_ms'], row(x['cell_reference'])['ret_median_ms']])
x = EXP['du_never_answers']
report('du_never_answers', x['expected'], dict(certificates_pct_1dp=pct(row(x['cell_certificates'])['adm_all']['mean'], 1),
                                                baseline_pct_1dp=pct(row(x['cell_baseline'])['adm_all']['mean'], 1)))
x = EXP['du_never_answers_reference']
v = row(x['cell'])['adm_all']['mean']
report('du_never_answers_reference', x['expected'], dict(reference_pct_1dp=pct(v, 1)))
if pct(v, 1) != x['expected']['reference_pct_1dp']:
    print(f'   (reference admission {100 * v:.2f}%; certificates {100 * row(EXP["du_never_answers"]["cell_certificates"])["adm_all"]["mean"]:.2f}%)')
sys.exit(1 if bad else 0)
