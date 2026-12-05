"""Smoke test: rerun a subset of the sensitivity study and compare it with the stored
study/STUDY_DATA.json.gz.

Default subset: settings d3100_b500 (baseline) and d5100_b500, test seeds, bounded law,
ED 40 and WD / MR / MRF / WC at due 900, all 40 traces (complete cells: per-seed rows and the
population block are compared), plus the first 5 tail-law traces (per-seed rows only).

  python3 smoke_test.py [--settings d3100_b500,d5100_b500] [--law bounded] [--due 900]
                        [--seeds N] [--tail-seeds N]

Exit 0 only if every compared row and population is identical.
"""
import argparse, sys
from common import ROOT, PLAN, LAWS, WAIT, ED_DUE, SETTINGS, read_json, roundtrip, build, bridge_source
import runner
from sens import population_sens, per_seed_sens

ap = argparse.ArgumentParser()
ap.add_argument('--settings', default='d3100_b500,d5100_b500')
ap.add_argument('--law', default='bounded')
ap.add_argument('--due', type=int, default=900)
ap.add_argument('--seeds', type=int, default=len(PLAN['seeds']['test']))
ap.add_argument('--tail-seeds', type=int, default=5)
a = ap.parse_args()

cells = {(c['setting'], c['set'], c['law'], c['mode'], c['due']): c for c in read_json(ROOT / 'study/STUDY_DATA.json')}
other = [x for x in LAWS if x != a.law][0]
bad, rows, pops = [], 0, 0
for sid in a.settings.split(','):
    st = SETTINGS[sid]
    runner.init(str(build(bridge_source(st['d'], st['b']), f'bridge_smoke_d{st["d"]}_b{st["b"]}')), st['d'], st['breq'])
    for law, seeds in [(a.law, PLAN['seeds']['test'][:a.seeds]), (other, PLAN['seeds']['test'][:a.tail_seeds])]:
        for mode, due in [('ED', ED_DUE)] + [(m, a.due) for m in WAIT]:
            runs = [runner.job(('test', law, s, mode, due, False))[1] for s in seeds]
            ref = cells[(sid, 'test', law, mode, due)]
            refrows = {r['seed']: r for r in ref['per_seed']}
            for r in roundtrip(per_seed_sens(runs)):
                rows += 1
                if r != refrows[r['seed']]:
                    bad.append(f'{sid}/{law}/{mode}/{due}/seed {r["seed"]}')
            if len(seeds) == len(ref['per_seed']):
                pops += 1
                if roundtrip(population_sens(runs)) != ref['population']:
                    bad.append(f'{sid}/{law}/{mode}/{due}/population')
            print(f'{sid} test/{law}/{mode}/{due}: {len(seeds)} traces')
print(f'compared per-seed rows={rows} complete-cell populations={pops} differing={len(bad)} {bad[:10]}')
sys.exit(1 if bad else 0)
