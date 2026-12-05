"""Step 2: the input traces.  Regenerates, with the generator in common/executor/ and the seeds of
study_plan.json, the 40 original held-out traces (holdout/inputs/) and the 120 training and
test traces of this study (inputs/training, inputs/test) and checks that every regenerated
trace equals the stored file.  With --write the regenerated traces are also written to
OUT/inputs/.  Seeds: training 8100001-8100020, test 8200001-8200040, original 925001-925020;
the training and test seeds are disjoint from each other and from the seeds of the other studies.
"""
import json, random, hashlib, sys
from common import ROOT, SRC, OUT, PLAN, write, log, input_path

g = {'random': random, 'hashlib': hashlib}
exec((SRC / 'generator.py').read_text(), g)
gen = g['gen']
P = PLAN['plan']
LAWS = P['laws']
cfgs = P['law_configs']
SEEDS = PLAN['seeds']
used_before = set(PLAN['seed_notes']['excluded_seed_values'])
assert not (set(SEEDS['training']) | set(SEEDS['test'])) & used_before
assert not set(SEEDS['training']) & set(SEEDS['test'])
bad, n = [], 0
for setname in ['original_holdout', 'training', 'test']:
    for law, prof in LAWS.items():
        for s in SEEDS[setname]:
            x = gen(s, cfgs[law])
            n += 1
            if x != json.loads(input_path(setname, prof, s).read_text()) or x['config'] != cfgs[law]:
                bad.append(f'{setname}/{prof}_{s}')
            if '--write' in sys.argv:
                write(OUT / 'inputs' / setname / f'{prof}_{s}.json', x)
log(f'step2 inputs: regenerated={n} differing_from_stored={len(bad)} {bad[:5]}')
sys.exit(1 if bad else 0)
