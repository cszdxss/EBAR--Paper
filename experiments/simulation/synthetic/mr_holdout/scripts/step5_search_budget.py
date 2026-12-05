"""Step 5 (diagnostic, after the held-out study): wall-clock cost of the MR 1 ms search.

The adapter stops its search after guard/2 of wall time (5 ms with its 10 ms guard) and
then keeps the old due.  The emulation's virtual clock never reaches that budget.  This
replays the held-out MR runs on the test seeds (same code, same inputs; outcomes are
checked to be identical to study/ALL_RUNS) and times every model_mr_search call on this
host.  It is indicative only: the adapter is compiled inside OAI with other flags and runs
on the RRC thread next to other work.
"""
import json, gzip, time, statistics
from common import ROOT, SRC, OUT, PLAN, write, log, bridge_text, build, load, load_run_class, roundtrip, input_path
from aggregate import PER_SEED

# Reference outcomes: OUT/study/ALL_RUNS.jsonl.gz of a rerun of step 3 (full summaries) if it
# exists, otherwise the per-seed rows of the stored study/STUDY_DATA.json.
fz = PLAN
STUDY = OUT / 'study' if (OUT / 'study/ALL_RUNS.jsonl.gz').exists() else ROOT / 'study'
tuning = json.loads((STUDY / 'TUNING.json').read_text())
P = fz['plan']
base = (SRC / 'bridge.c').read_text() + (ROOT / 'scripts/bridge_mr_additions.c').read_text()
so = build(bridge_text(base, P['task_isolation']), 'bridge_budget_1')
L = load(so)
raw = L.model_mr_search
calls = []


def timed(m, u, op, now):
    t0 = time.perf_counter_ns()
    r = raw(m, u, op, now)
    calls.append(dict(ns=time.perf_counter_ns() - t0, iterations=L.model_mr_last_iterations(m), advanced=bool(r)))
    return r


L.model_mr_search = timed
Run = load_run_class(ROOT / 'scripts/Run_mr.py', L)['Run']
saved = {}
if STUDY == OUT / 'study':
    with gzip.open(STUDY / 'ALL_RUNS.jsonl.gz', 'rt') as f:
        for line in f:
            rec = json.loads(line)
            saved[tuple(rec['key'])] = rec['summary']
else:
    for c in json.loads((STUDY / 'STUDY_DATA.json').read_text()):
        if c['set'] == 'test' and c['mode'] == 'MR':
            for row in c['per_seed']:
                saved[('test', c['law'], 'MR', c['due'], row['seed'])] = row
identical = 0
dues = sorted({P['primary_due_ms'], 1700, 2580} | {tuning['per_mode_tuned_due_ms'][f'{law}/MR'] for law in P['laws']})
for law, prof in P['laws'].items():
    for due in dues:
        for s in fz['seeds']['test']:
            ip = input_path('test', prof, s)
            x = Run(json.loads(ip.read_text()), 'MR', due, P['K']).execute()
            x.summary.update(set='test', law=law, seed=s)
            ref = saved[('test', law, 'MR', due, s)]
            if STUDY == OUT / 'study':
                identical += roundtrip(x.summary) == ref
            else:
                identical += {m: int(x.summary[m]) for m in PER_SEED} | dict(seed=s, tasks_failed=x.extra['tasks_failed']) == ref
runs = len(P['laws']) * len(dues) * len(fz['seeds']['test'])
ns = [c['ns'] for c in calls]
per_it = [c['ns'] / c['iterations'] for c in calls if c['iterations'] >= 50]
out = dict(purpose=__doc__.strip(), replayed_runs=runs, summaries_identical_to_study=identical, dues_ms=dues,
           search_calls=len(calls), iterations_max=max(c['iterations'] for c in calls),
           iterations_median=statistics.median(c['iterations'] for c in calls),
           wall_us_median=statistics.median(ns) / 1e3, wall_us_max=max(ns) / 1e3,
           wall_ns_per_candidate_median_for_calls_with_50plus_candidates=statistics.median(per_it) if per_it else None,
           calls_over_5ms=sum(v > 5e6 for v in ns), calls_over_2_5ms=sum(v > 2.5e6 for v in ns), calls_over_10ms=sum(v > 1e7 for v in ns),
           adapter_budget='guard/2 = 5 ms wall time (adapter guard 10 ms); the synthetic model uses guard 20 ms, i.e. a 10 ms budget and a first candidate 40 ms after requalification')
write(OUT / 'study/SEARCH_BUDGET.json', out)
log(f'step5 search budget: calls={len(calls)} max_iterations={out["iterations_max"]} wall_us_max={out["wall_us_max"]:.1f} '
    f'over5ms={out["calls_over_5ms"]} identical={identical}/{runs}')
