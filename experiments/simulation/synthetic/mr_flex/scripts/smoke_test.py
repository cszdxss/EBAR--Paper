"""Smoke test: rerun a subset of the MR-flex study and compare it with the stored
study/STUDY_DATA.json, as mr_holdout/scripts/smoke_test.py does for the MR study.

Default subset: test seeds, both laws, ED 40 and WD / MR / MRF / WC at due 900, all 40 traces (complete cells:
per-seed rows and the population block are compared), plus the sweep cells of one arm and share at 900.

  python3 smoke_test.py [--due 900] [--seeds N] [--arm A] [--p P]

Exit 0 only if every compared row and population is identical.
"""
import argparse, json, sys
from common import ROOT, PLAN, bridge_source, build, roundtrip
from aggregate import population, per_seed
import step3_run_study as s3

ap = argparse.ArgumentParser()
ap.add_argument('--due', type=int, default=PLAN['plan']['primary_due_ms'])
ap.add_argument('--seeds', type=int, default=len(PLAN['seeds']['test']))
ap.add_argument('--arm', default=None)
ap.add_argument('--p', type=float, default=None)
a = ap.parse_args()

P = PLAN['plan']
SW = PLAN['sweep']
s3.init(build(bridge_source(P['task_isolation']), f'bridge_smoke_{P["task_isolation"]}'))
cells = {(c['set'], c['arm'], c['p'], c['law'], c['mode'], c['due']): c for c in json.loads((ROOT / 'study/STUDY_DATA.json').read_text())}
arm = a.arm or list(SW['arms'])[0]
p = a.p if a.p is not None else SW['p_thinned'][len(SW['p_thinned']) // 2]
plan = []
for law in P['laws']:
    plan += [('test', None, None, law, PLAN['seeds']['test'][:a.seeds], m, d)
             for m, d in [('ED', P['ed_due_ms'])] + [(m, a.due) for m in P['tuned_modes']]]
    plan += [('sweep', arm, p, law, SW['seeds'], m, d) for m, d in SW['modes'].items()]
bad, rows, pops = [], 0, 0
for setname, ar, pp, law, seeds, mode, due in plan:
    runs = [s3.job((setname, ar, pp, law, s, mode, due, False))[1] for s in seeds]
    ref = cells[(setname, ar, pp, law, mode, due)]
    refrows = {r['seed']: r for r in ref['per_seed']}
    for r in roundtrip(per_seed(runs)):
        rows += 1
        if r != refrows[r['seed']]:
            bad.append(f'{setname}/{ar}/{pp}/{law}/{mode}/{due}/seed {r["seed"]}')
    if len(seeds) == len(ref['per_seed']):
        pops += 1
        if roundtrip(population(runs)) != ref['population']:
            bad.append(f'{setname}/{ar}/{pp}/{law}/{mode}/{due}/population')
    print(f'{setname}/{ar}/{pp}/{law}/{mode}/{due}: {len(seeds)} traces')
print(f'compared per-seed rows={rows} complete-cell populations={pops} differing={len(bad)} {bad[:10]}')
sys.exit(1 if bad else 0)
