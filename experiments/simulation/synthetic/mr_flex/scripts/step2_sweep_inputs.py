"""Step 2: the opportunity-sparsity inputs.

Regenerates inputs/sweep/<arm>/p<NNN>/<profile>_<seed>.json from the 80 test traces of the MR
study with the Bernoulli mask (mask seed 20260926; one uniform per trace and request index,
independent of mode and p, so the masks are nested) and checks every regenerated trace
against the stored file.  With --write the traces are also written to OUT/inputs/sweep/.
Arms: 'assoc' thins only the eligible flag of associated requests (keep probability p/0.85);
'all' also thins background requests (keep probability p).  p in {0.10, 0.25, 0.50}.
"""
import json, random, hashlib, sys
from common import ROOT, OUT, PLAN, write, log, input_rel, input_path

P = PLAN['plan']
LAWS = P['laws']
SEEDS = PLAN['seeds']
SW = PLAN['sweep']
MASK_SEED = SW['mask_seed']
BASE_ELIGIBLE = SW['p_unthinned']
PS = SW['p_thinned']
ARMS = SW['arms']


def u_mask(profile, seed, j):
    """One uniform per (trace, request index), independent of mode and of p (so the masks are nested)."""
    h = hashlib.sha256(f'{MASK_SEED}:{profile}:{seed}:{j}'.encode()).hexdigest()[:16]
    return random.Random(int(h, 16)).random()


realized, bad, n = {}, [], 0
for arm in ARMS:
    for p in PS:
        tag = f'{arm}/p{int(round(p * 100)):03d}'
        cnt = dict(assoc=0, assoc_eligible_before=0, assoc_eligible_after=0, bg=0, bg_eligible_before=0, bg_eligible_after=0)
        for law, prof in LAWS.items():
            for s in SEEDS['test']:
                src = input_path('test', prof, s)
                tr = json.loads(src.read_text())
                for j, r in enumerate(tr['requests']):
                    u = u_mask(prof, s, j)
                    if r['origin_key'] is not None:
                        cnt['assoc'] += 1; cnt['assoc_eligible_before'] += r['eligible']
                        r['eligible'] = bool(r['eligible'] and u < p / BASE_ELIGIBLE)
                        cnt['assoc_eligible_after'] += r['eligible']
                    else:
                        cnt['bg'] += 1; cnt['bg_eligible_before'] += r['eligible']
                        if arm == 'all':
                            r['eligible'] = bool(r['eligible'] and u < p)
                        cnt['bg_eligible_after'] += r['eligible']
                tr['thinning'] = dict(arm=arm, p=p, mask_seed=MASK_SEED, keep_probability_associated=p / BASE_ELIGIBLE,
                                      keep_probability_background=p if arm == 'all' else 1.0,
                                      source_input=input_rel('test', prof, s))
                n += 1
                if tr != json.loads(input_path('sweep', prof, s, arm, p).read_text()):
                    bad.append(input_rel('sweep', prof, s, arm, p))
                if '--write' in sys.argv:
                    write(OUT / input_rel('sweep', prof, s, arm, p), tr)
        cnt['assoc_eligible_fraction_after'] = cnt['assoc_eligible_after'] / cnt['assoc']
        cnt['all_eligible_fraction_after'] = (cnt['assoc_eligible_after'] + cnt['bg_eligible_after']) / (cnt['assoc'] + cnt['bg'])
        realized[tag] = cnt
log(f'step2 sweep inputs: regenerated={n} differing_from_stored={len(bad)} {bad[:5]}; realized eligible fractions '
    f'{ {k: (round(v["assoc_eligible_fraction_after"], 3), round(v["all_eligible_fraction_after"], 3)) for k, v in realized.items()} }')
sys.exit(1 if bad else 0)
