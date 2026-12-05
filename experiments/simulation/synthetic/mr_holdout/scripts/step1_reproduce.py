"""Step 1: reproduce the stored ED/WD/WC results of holdout/.

(a) held-out executor: common/executor/Run_heldout.py + bridge.c||bridge_wc_additions.c + account code
(b) MR-enabled copy   : scripts/Run_mr.py + bridge.c||bridge_mr_additions.c + account code,
                        run in ED/WD/WC mode only
Both are compared run by run (summary without the counters of the moves and of the re-planning in mode WC, keys, requests, processes,
watchdog JSON) with the 240 saved runs in holdout/runs.tar.gz, and aggregate by aggregate with holdout/AGGREGATES.json.
Output: OUT/reproduction/REPRODUCTION.json.
"""
import json, sys, tarfile
from common import ROOT, SRC, ORIG, OUT, write, log, roundtrip, bridge_text, build, load, load_run_class
from aggregate import stored_aggregate

plan = json.loads((ORIG / 'plan.json').read_text())['plan']
stored = json.loads((ORIG / 'AGGREGATES.json').read_text())
saved = {}
with tarfile.open(ORIG / 'runs.tar.gz') as t:
    for m in t.getmembers():
        if m.isfile():
            saved[m.name] = json.loads(t.extractfile(m).read())
base = (SRC / 'bridge.c').read_text()
additions = (ROOT / 'scripts/bridge_mr_additions.c').read_text()
wc_additions = (SRC / 'bridge_wc_additions.c').read_text()

variants = {
    'heldout_executor': dict(run=SRC / 'Run_heldout.py', bridge=lambda f: bridge_text(base + wc_additions, f), tag='orig'),
    'mr_enabled_executor': dict(run=ROOT / 'scripts/Run_mr.py', bridge=lambda f: bridge_text(base + additions, f), tag='mr'),
}
report = dict(question='Exact reproduction of the stored ED/WD/WC held-out runs (both task-isolation flags)',
              stored_dir='holdout', inputs=len(list((ORIG / 'inputs').glob('*.json'))))
for vname, v in variants.items():
    libs = {f: load(build(v['bridge'](f), f'bridge_{v["tag"]}_{f}')) for f in [0, 1]}
    classes = {f: load_run_class(v['run'], libs[f]) for f in [0, 1]}
    runs = {}
    mismatches = []
    for profile in plan['profiles']:
        for seed in plan['seeds']:
            ip = ORIG / 'inputs' / f'{profile}_{seed}.json'
            trace_text = ip.read_text()
            for pol in plan['policies']:
                for flag in plan['task_isolation']:
                    x = classes[flag]['Run'](json.loads(trace_text), pol['mode'], pol['due'], 2).execute()
                    x.summary.update(profile=profile, seed=seed, task_isolation=flag)
                    name = f'{profile}_{seed}_{pol["mode"]}_{flag}'
                    mine = roundtrip(dict(summary=x.summary, keys=list(x.keys.values()), requests=list(x.reqs.values()),
                                          processes=x.proc, watchdog=x.watchdog_results))
                    for part, obj in mine.items():
                        want = saved[f'{name}/{part}.json']
                        if part == 'summary':   # 'mf', 'mk': counters of the moves and of the re-planning in mode WC, which Run_mr.py reports per run
                            want = {k: v for k, v in want.items() if k not in ('mf', 'mk')}; obj = {k: v for k, v in obj.items() if k not in ('mf', 'mk')}
                        if want != obj:
                            mismatches.append(f'{name}/{part}')
                    runs[name] = mine
    aggs = []
    for profile in plan['profiles']:
        for pol in plan['policies']:
            for flag in plan['task_isolation']:
                rr = [runs[f'{profile}_{s}_{pol["mode"]}_{flag}'] for s in plan['seeds']]
                aggs.append(stored_aggregate(rr, profile, pol['mode'], pol['due'], flag))
    agg_equal = roundtrip(aggs) == stored
    agg_diff = [dict(mine=a, stored=b) for a, b in zip(roundtrip(aggs), stored) if a != b]
    report[vname] = dict(runs=len(runs), run_file_mismatches=mismatches, aggregates_identical=agg_equal,
                         aggregate_differences=agg_diff)
    log(f'step1 {vname}: runs={len(runs)} run_file_mismatches={len(mismatches)} aggregates_identical={agg_equal}')
report['exact_reproduction'] = all(not report[v]['run_file_mismatches'] and report[v]['aggregates_identical'] for v in variants)
report['rows_with_task_isolation'] = [a for a in stored if a['task_isolation'] == 1]
write(OUT / 'reproduction/REPRODUCTION.json', report)
log(f'step1 exact_reproduction={report["exact_reproduction"]}')
sys.exit(0 if report['exact_reproduction'] else 1)
