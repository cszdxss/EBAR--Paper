"""Part 1: deadline-miss breakdown on the runs of the MR-flex study, without new runs.  Reads the
per-run detail records of the MR-flex study (study/details/ of a rerun of mr_flex
step 3 under the same EBAR_HELDOUT_OUT; test and original held-out seeds), classifies every
offered key with outcomes.classify() (reconstructed sub-categories; d = 3100 ms, the setting of the held-out
studies) and checks every total against the run summaries and the stored cell populations
(mr_flex/study/STUDY_DATA.json).  Output: OUT/part1/DEADLINE_MISS_BREAKDOWN.json.

Cells: laws bounded / tail; schemes
  due900 : ED 40, WD/MR/MRF/WC 900 (the main primary due)
  T1     : each waiting mode at its training-tuned due (bounded WD 900, MR 1500, MRF 900,
           WC 1100; tail all 100), ED 40
  T2     : WC's tuned due shared by all waiting modes (bounded 1100; tail 100), ED 40
Test seeds: 40 traces x 60 keys = 2400 offered keys per cell, so counts are per 2400 offered.
Original seeds: 20 traces = 1200 offered; reported raw and scaled to 2400.
"""
import gzip, json
import sys
from common import OUT, MRFS, MRF_STORED, write, log, MODES, WAIT, LAWS

if not (MRFS / 'details').is_dir():
    sys.exit(f'{MRFS}/details not found: run mr_flex/scripts/step3_run_study.py first (same EBAR_HELDOUT_OUT)')
from outcomes import classify, add, CATS, reconstruct_install_source, reconstruct_rc8_failed_on_ue

D = 3100
tun = json.loads((MRF_STORED / 'TUNING_MRFLEX.json').read_text())
data = json.loads((MRF_STORED / 'STUDY_DATA.json').read_text())
POP = {(c['set'], c['law'], c['mode'], c['due']): c['population'] for c in data if c['set'] in ('test', 'original_holdout')}


def dues(scheme, law):
    if scheme == 'due900':
        return {'ED': 40, **{m: 900 for m in WAIT}}
    t = tun['per_mode_tuned_due_ms'] if scheme == 'T1' else tun['shared_due_ms_WC_tuned']
    return {'ED': 40, **{m: t[f'{law}/{m}'] for m in WAIT}}


out = dict(what='Part 1: per-key outcome breakdown of the existing MR-flex study runs (no new runs)', d_ms=D,
           categories=CATS, sub_categories_are='reconstructed from saved key/process records (see outcomes.py)',
           tuned_dues=dict(T1=tun['per_mode_tuned_due_ms'], T2=tun['shared_due_ms_WC_tuned']),
           inputs={}, cells={}, checks=[])
used = set()
for setname in ['test', 'original_holdout']:
    for law in LAWS:
        for scheme in ['due900', 'T1', 'T2']:
            dd = dues(scheme, law)
            for m in MODES:
                f = MRFS / 'details' / f'{setname}_{law}_{m}_{dd[m]}.json.gz'
                used.add(f)
                runs = json.load(gzip.open(f, 'rt'))
                tot = None
                rc8 = dict(core_rc8_total=0, core_rc8_with_earlier_failed_task_on_ue_reconstructed=0)
                for r in runs:
                    c = classify(r['keys'], D, r['summary']['first_broken_ms'], r['processes'])
                    src = reconstruct_install_source(r['keys'], r['processes'])
                    r8 = reconstruct_rc8_failed_on_ue(r['keys'], r['processes'], D, src)
                    rc8['core_rc8_total'] += len(r8)
                    rc8['core_rc8_with_earlier_failed_task_on_ue_reconstructed'] += sum(r8.values())
                    s = r['summary']
                    assert c['timely'] == s['key_on_time'] and c['refused_at_installation'] == s['offered_keys'] - s['accepted_keys'] \
                        and c['deadline_misses_after_acceptance'] == s['accepted_without_timely'], (f, r['seed'])
                    tot = add(tot, c)
                pop = POP[(setname, law, m, dd[m])]
                ok = (tot['offered'] == pop['offered_keys'] and tot['timely'] == pop['timely_keys']
                      and tot['refused_at_installation'] == pop['key_install_refusals']
                      and tot['deadline_misses_after_acceptance'] == pop['accepted_without_timely'])
                out['checks'].append(dict(cell=f'{setname}/{law}/{scheme}/{m}', due=dd[m], equals_stored_population=ok))
                assert ok, (setname, law, scheme, m)
                scale = 2400 / tot['offered']
                acc = tot['offered'] - tot['refused_at_installation']
                out['cells'][f'{setname}/{law}/{scheme}/{m}'] = dict(
                    set=setname, law=law, scheme=scheme, mode=m, due_ms=dd[m], n_traces=len(runs),
                    counts=tot, per_2400_offered={k: tot[k] * scale for k in CATS + ['deadline_misses_after_acceptance']},
                    accepted=acc,
                    deadline_miss_rate_of_accepted=tot['deadline_misses_after_acceptance'] / acc if acc else None,
                    deadline_miss_rate_of_offered=tot['deadline_misses_after_acceptance'] / tot['offered'],
                    broken_traces=pop['broken_traces'], tasks_failed=pop['tasks_failed'], core_rc8_diagnostic=rc8)
out['inputs'] = [f'mr_flex/study/details/{p.name}' for p in sorted(used)] + [f'mr_flex/study/{n}' for n in ['TUNING_MRFLEX.json', 'STUDY_DATA.json']]
write(OUT / 'part1/DEADLINE_MISS_BREAKDOWN.json', out)
n_ok = sum(c['equals_stored_population'] for c in out['checks'])
log(f'part1 (existing runs, no new run): {len(out["cells"])} cells classified from {len(used)} saved detail files; '
    f'{n_ok}/{len(out["checks"])} cell totals equal the held-out populations; '
    f'part1/DEADLINE_MISS_BREAKDOWN.json')
