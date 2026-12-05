"""Smoke test: rerun a subset of the reopening / K study and compare it with the stored
study/STUDY_DATA.json.gz.

Default subset: arms ref_K2, reopen_off_K2 and reopen_on_K2,
test seeds, tail law, ED 40 and WD / MR / MRF / WC at due 900, all 40 traces (complete cells:
per-seed rows and the population block are compared), plus the first 5 bounded-law traces.

  python3 smoke_test.py [--arms a,b] [--law tail] [--due 900] [--seeds N] [--other-seeds N]

Exit 0 only if every compared row and population is identical.
"""
import argparse, sys
from common import ROOT, PLAN, LAWS, WAIT, ED_DUE, ARMS, read_json, roundtrip, build_arm
import runner
from rk import population_rk, per_seed_rk

ap = argparse.ArgumentParser()
ap.add_argument('--arms', default='ref_K2,reopen_off_K2,reopen_on_K2')
ap.add_argument('--law', default='tail')
ap.add_argument('--due', type=int, default=900)
ap.add_argument('--seeds', type=int, default=len(PLAN['seeds']['test']))
ap.add_argument('--other-seeds', type=int, default=5)
a = ap.parse_args()

cells = {(c['arm'], c['set'], c['law'], c['mode'], c['due']): c for c in read_json(ROOT / 'study/STUDY_DATA.json')}
other = [x for x in LAWS if x != a.law][0]
bad, rows, pops = [], 0, 0
for arm in a.arms.split(','):
    runner.init(str(build_arm(arm, 'smoke')), ARMS[arm]['K'], True)
    for law, seeds in [(a.law, PLAN['seeds']['test'][:a.seeds]), (other, PLAN['seeds']['test'][:a.other_seeds])]:
        for mode, due in [('ED', ED_DUE)] + [(m, a.due) for m in WAIT]:
            runs = [runner.job(('test', law, s, mode, due, False))[1] for s in seeds]
            ref = cells[(arm, 'test', law, mode, due)]
            refrows = {r['seed']: r for r in ref['per_seed']}
            for r in roundtrip(per_seed_rk(runs)):
                rows += 1
                if r != refrows[r['seed']]:
                    bad.append(f'{arm}/{law}/{mode}/{due}/seed {r["seed"]}')
            if len(seeds) == len(ref['per_seed']):
                pops += 1
                if roundtrip(population_rk(runs)) != ref['population']:
                    bad.append(f'{arm}/{law}/{mode}/{due}/population')
            print(f'{arm} test/{law}/{mode}/{due}: {len(seeds)} traces')
print(f'compared per-seed rows={rows} complete-cell populations={pops} differing={len(bad)} {bad[:10]}')
sys.exit(1 if bad else 0)
