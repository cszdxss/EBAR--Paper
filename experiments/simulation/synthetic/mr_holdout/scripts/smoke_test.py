"""Smoke test: rerun a subset of the MR held-out study and compare it with the stored
study/STUDY_DATA.json.

Default subset: test seeds, bounded law, ED 40 and WD / MR / WC at the primary due 900, all
40 traces (complete cells, so the population block is compared as well as the per-seed
rows), plus the first 5 tail-law traces (per-seed rows only).

  python3 smoke_test.py [--law bounded] [--due 900] [--seeds N] [--tail-seeds N]

Exit 0 only if every compared row and population is identical.
"""
import argparse, json, sys
from common import ROOT, SRC, PLAN, bridge_text, build, roundtrip
from aggregate import population, per_seed
import step3_run_study as s3

ap = argparse.ArgumentParser()
ap.add_argument('--law', default='bounded')
ap.add_argument('--due', type=int, default=PLAN['plan']['primary_due_ms'])
ap.add_argument('--seeds', type=int, default=len(PLAN['seeds']['test']))
ap.add_argument('--tail-seeds', type=int, default=5)
a = ap.parse_args()

P = PLAN['plan']
base = (SRC / 'bridge.c').read_text() + (ROOT / 'scripts/bridge_mr_additions.c').read_text()
s3.init(build(bridge_text(base, P['task_isolation']), f'bridge_smoke_{P["task_isolation"]}'))
cells = {(c['set'], c['law'], c['mode'], c['due']): c for c in json.loads((ROOT / 'study/STUDY_DATA.json').read_text())}
other = [x for x in P['laws'] if x != a.law][0]
plan = [(a.law, PLAN['seeds']['test'][:a.seeds]), (other, PLAN['seeds']['test'][:a.tail_seeds])]
bad, rows, pops = [], 0, 0
for law, seeds in plan:
    for mode, due in [('ED', P['ed_due_ms'])] + [(m, a.due) for m in P['tuned_modes']]:
        runs = [s3.job(('test', law, s, mode, due, False))[1] for s in seeds]
        ref = cells[('test', law, mode, due)]
        mine = roundtrip(per_seed(runs))
        refrows = {r['seed']: r for r in ref['per_seed']}
        for r in mine:
            rows += 1
            if r != refrows[r['seed']]:
                bad.append(f'{law}/{mode}/{due}/seed {r["seed"]}')
        if len(seeds) == len(ref['per_seed']):
            pops += 1
            if roundtrip(population(runs)) != ref['population']:
                bad.append(f'{law}/{mode}/{due}/population')
        print(f'test/{law}/{mode}/{due}: {len(seeds)} traces')
print(f'compared per-seed rows={rows} complete-cell populations={pops} differing={len(bad)} {bad[:10]}')
sys.exit(1 if bad else 0)
