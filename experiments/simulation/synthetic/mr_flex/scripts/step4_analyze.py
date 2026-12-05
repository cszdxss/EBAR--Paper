"""Step 4: RESULTS.json and RESULTS_TABLE.md from study/STUDY_DATA.json, study/TUNING_MRFLEX.json,
study/REPRODUCTION_VS_MR_STUDY.json and selfcheck/.  The bootstrap is boot() of the MR study's step4_analyze.py.

Inputs are read from OUT (a rerun); a file that OUT does not have is taken from the
stored mr_flex/ directory.  With --stored every input is the stored one.
RESULTS.json and RESULTS_TABLE.md are written to OUT and compared with the stored files.
"""
import json, random, statistics, sys
from common import ROOT, OUT, PLAN, write, log

def txt(x):
    """A value as table text: yes/no, 'key value' pairs, comma lists."""
    if isinstance(x, bool):
        return 'yes' if x else 'no'
    if isinstance(x, dict):
        return ', '.join(f'{k} ({txt(v)})' if isinstance(v, dict) else f'{k} {txt(v)}' for k, v in x.items()) or 'none'
    if isinstance(x, (list, tuple)):
        return ', '.join(txt(v) for v in x) or 'none'
    return str(x)


_src = {}


def src(rel):
    if rel not in _src:
        p = OUT / rel
        if '--stored' in sys.argv or not p.exists():
            print(f'using stored {rel}')
            p = ROOT / rel
        _src[rel] = p
    return _src[rel]


def pick(rel):
    return json.loads(src(rel).read_text())


fz = PLAN
tun = pick('study/TUNING_MRFLEX.json')
data = pick('study/STUDY_DATA.json')
repro = pick('study/REPRODUCTION_VS_MR_STUDY.json')
sc = pick('selfcheck/SELFCHECK.json')
dt = pick('selfcheck/DIRECTED_TESTS.json')
P = fz['plan']
LAWS = list(P['laws'])
MODES = ['ED', 'WD', 'MR', 'MRF', 'WC']
WAIT = ['WD', 'MR', 'MRF', 'WC']
CELL = {(c['set'], c['arm'], c['p'], c['law'], c['mode'], c['due']): c for c in data}
CONTRASTS = [('WC', 'MRF'), ('MRF', 'WD'), ('MRF', 'MR'), ('WC', 'MR'), ('WC', 'WD'), ('MRF', 'ED'), ('WC', 'ED')]
SWEEP_CONTRASTS = [('WC', 'MRF'), ('WC', 'ED'), ('MRF', 'WD'), ('WC', 'WD'), ('WC', 'MR')]
PMETRICS = {'key_on_time': 'timely keys', 'valid_target_arrivals': 'satisfied targets',
            'physical_processes': 'physical processes', 'samecell_processes': 'dedicated synchronizations'}
SW = fz['sweep']


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def dues_for(scheme, law):
    if scheme == 'primary':
        return {'ED': P['ed_due_ms'], **{m: P['primary_due_ms'] for m in WAIT}}
    t = tun['per_mode_tuned_due_ms'] if scheme == 'tuned_T1_per_mode' else tun['shared_due_ms_WC_tuned']
    return {'ED': P['ed_due_ms'], **{m: t[f'{law}/{m}'] for m in WAIT}}


def contrast_block(cells, seeds, pairs):
    ps = {m: {r['seed']: r for r in c['per_seed']} for m, c in cells.items()}
    con = {}
    for a, b in pairs:
        for met, label in PMETRICS.items():
            d = [ps[a][s][met] - ps[b][s][met] for s in seeds]
            lo, hi = boot(d)
            con[f'{a}-{b}/{met}'] = dict(contrast=f'{a}-{b}', metric=label, n_traces=len(d), total=sum(d),
                                         mean_per_trace=statistics.mean(d), ci95_mean_per_trace=[lo, hi],
                                         ci95_total=[lo * len(d), hi * len(d)], traces_positive=sum(v > 0 for v in d),
                                         traces_zero=sum(v == 0 for v in d), traces_negative=sum(v < 0 for v in d))
    return con


def share_block(pop, con):
    share = {}
    for met, pm in [('timely_keys', 'key_on_time'), ('satisfied_targets', 'valid_target_arrivals')]:
        gain = pop['WC'][met] - pop['WD'][met]
        ci = con[f'WC-WD/{pm}']['ci95_mean_per_trace']
        resolved = ci[0] > 0 or ci[1] < 0
        share[met] = dict(WD=pop['WD'][met], MR=pop['MR'][met], MRF=pop['MRF'][met], WC=pop['WC'][met], WC_minus_WD=gain,
                          MR_minus_WD=pop['MR'][met] - pop['WD'][met], MRF_minus_WD=pop['MRF'][met] - pop['WD'][met],
                          WC_minus_WD_ci95_per_trace=ci,
                          MR_fraction_of_WC_gain=(pop['MR'][met] - pop['WD'][met]) / gain if gain and resolved else None,
                          MRF_fraction_of_WC_gain=(pop['MRF'][met] - pop['WD'][met]) / gain if gain and resolved else None,
                          note=None if resolved else 'WC-WD paired 95% interval includes 0; fractions not reported')
    for met in ['physical_processes', 'dedicated_synchronizations']:
        share[met] = {m: pop[m][met] for m in WAIT}
    return share


MRF_DIAG = ['mr_relocations', 'flex_admitted', 'mr_relocation_attempts', 'mr_relocation_refusals', 'relocation_refusal_reasons',
            'flex_refusal_causes', 'flex_refused_where_mr_rule_would_admit', 'flex_beyond_old_due', 'flex_due_later',
            'flex_due_earlier', 'flex_due_same', 'flex_shift_median_ms', 'flex_due_after_accept_median_ms',
            'flex_final_due_after_accept_median_ms', 'flex_iterations_max', 'mr_requalified', 'mr_due_advanced',
            'mr_advance_median_ms', 'mr_relocated_timely', 'mr_relocated_failed', 'mr_fallback_blocked_by_pending_relocation',
            'mr_requalification_outcomes', 'mr_search_iterations_max', 'confirmation_delay_median_ms', 'tasks_failed',
            'broken_traces']
MR_DIAG = ['mr_relocations', 'mr_relocation_attempts', 'mr_relocation_refusals', 'relocation_refusal_reasons', 'mr_requalified',
           'mr_due_advanced', 'mr_advance_median_ms', 'mr_relocated_timely', 'mr_relocated_failed',
           'mr_fallback_blocked_by_pending_relocation', 'confirmation_delay_median_ms', 'tasks_failed', 'broken_traces']

SCHEMES = ['primary', 'tuned_T1_per_mode', 'tuned_T2_shared_WC_due']
results = dict(comparisons={}, paired_contrasts={}, shares_of_wc_gain_over_wd={}, relocation_diagnostics={})
for setname in ['test', 'original_holdout']:
    for scheme in SCHEMES:
        for law in LAWS:
            dd = dues_for(scheme, law)
            key = f'{setname}/{scheme}/{law}'
            cells = {m: CELL[(setname, None, None, law, m, dd[m])] for m in MODES}
            pop = {m: dict(due_ms=dd[m], **cells[m]['population']) for m in MODES}
            results['comparisons'][key] = pop
            con = contrast_block(cells, fz['seeds'][setname], CONTRASTS)
            results['paired_contrasts'][key] = con
            results['shares_of_wc_gain_over_wd'][key] = share_block(pop, con)
            results['relocation_diagnostics'][key] = dict(MRF={k: pop['MRF'].get(k) for k in MRF_DIAG} | dict(due_ms=dd['MRF']),
                                                          MR={k: pop['MR'].get(k) for k in MR_DIAG} | dict(due_ms=dd['MR']))

# ---------------------------------------------------------------- sparsity sweep
SWEEP_METRICS = ['accepted_keys', 'timely_keys', 'satisfied_targets', 'physical_processes', 'dedicated_synchronizations',
                 'consumed_movements', 'ordinary_movements', 'accepted_tasks_consumed', 'accepted_tasks_with_dedicated_sync',
                 'tasks_failed', 'broken_traces', 'confirmation_delay_median_ms', 'mr_relocations']
sweep, sweep_checks = {}, []
for arm in SW['arms']:
    for law in LAWS:
        rows = []
        for p in SW['p_thinned'] + [SW['p_unthinned']]:
            cells = {}
            for m, d in SW['modes'].items():
                cells[m] = CELL[('test', None, None, law, m, d)] if p == SW['p_unthinned'] else CELL[('sweep', arm, p, law, m, d)]
            pops = {m: c['population'] for m, c in cells.items()}
            opp = pops['WC']['opportunity']
            modes = {}
            for m in MODES:
                x = {k: pops[m].get(k) for k in SWEEP_METRICS}
                x['consumed_fraction_of_accepted'] = pops[m]['accepted_tasks_consumed'] / pops[m]['accepted_keys']
                x['without_dedicated_sync_fraction_of_accepted'] = \
                    (pops[m]['accepted_keys'] - pops[m]['accepted_tasks_with_dedicated_sync']) / pops[m]['accepted_keys']
                o = pops[m]['opportunity']
                x.update(rides_associated=o['rides_assoc'], rides_background=o['rides_bg'],
                         relocations_associated=o['relocations_assoc'], relocations_background=o['relocations_bg'])
                if m == 'MRF':
                    x.update({k: pops[m].get(k) for k in ['flex_refusal_causes', 'relocation_refusal_reasons', 'flex_beyond_old_due']})
                modes[m] = x
            con = contrast_block(cells, SW['seeds'], SWEEP_CONTRASTS)
            rows.append(dict(p=p, source='main test cells (unthinned)' if p == SW['p_unthinned'] else f'inputs/sweep/{arm}',
                             realized_associated_eligible_fraction=opp['assoc_eligible'] / opp['assoc_requests'],
                             realized_all_eligible_fraction=(opp['assoc_eligible'] + opp['bg_eligible']) / (opp['assoc_requests'] + opp['bg_requests']),
                             associated_requests=opp['assoc_requests'], background_requests=opp['bg_requests'],
                             modes=modes, contrasts=con))
            if p != SW['p_unthinned']:
                for m in ['ED', 'WD']:
                    base = CELL[('test', None, None, law, m, SW['modes'][m])]
                    a = {k: v for k, v in cells[m]['population'].items() if k != 'opportunity'}
                    b = {k: v for k, v in base['population'].items() if k != 'opportunity'}
                    sweep_checks.append(dict(arm=arm, law=law, p=p, mode=m, identical_to_unthinned=a == b and cells[m]['per_seed'] == base['per_seed']))
        sweep[f'{arm}/{law}'] = rows

# ---------------------------------------------------------------- descriptive due sweep
dsweep = {}
for setname in ['test', 'original_holdout']:
    for law in LAWS:
        ed = CELL[(setname, None, None, law, 'ED', P['ed_due_ms'])]['population']
        rows = [dict(mode='ED', due_ms=P['ed_due_ms'], **{k: ed[k] for k in ['timely_keys', 'satisfied_targets', 'physical_processes',
                                                                           'dedicated_synchronizations', 'broken_traces']})]
        for m in WAIT:
            for due in P['due_grid_ms']:
                p = CELL[(setname, None, None, law, m, due)]['population']
                rows.append(dict(mode=m, due_ms=due, **{k: p[k] for k in ['timely_keys', 'satisfied_targets', 'physical_processes',
                                                                          'dedicated_synchronizations', 'consumed_movements',
                                                                          'broken_traces', 'confirmation_delay_median_ms']},
                                 relocations=p.get('mr_relocations')))
        dsweep[f'{setname}/{law}'] = rows

out = dict(
    title='MR-flex (re-planning without the envelope-by-due rule) and opportunity sparsity in the synthetic held-out workload study',
    plan=dict(seeds=fz['seeds']),
    tuning=dict(file='study/TUNING_MRFLEX.json', rule=tun['rule'], per_mode_T1=tun['per_mode_tuned_due_ms'],
                shared_T2=tun['shared_due_ms_WC_tuned'], wd_mr_wc_equal_to_mr_study=tun['wd_mr_wc_equal_to_mr_study']),
    prior_checks=dict(directed_tests=dict(passed=dt['passed'], failed=dt['failed']),
                      self_check=dict(passed=sc['self_check_passed'], runs=sc['flex_off']['runs'],
                                      per_mode=sc['flex_off']['per_mode'], runs_with_details=sc['flex_off']['runs_with_saved_details'])),
    mr_study_reproduction={k: repro[k] for k in ['compared_runs', 'mismatching_runs', 'identical']},
    settings=dict(K=P['K'], C_start=P['C_start'], task_isolation=P['task_isolation'], guard_ms=P['guard_ms'], slot_ms=P['slot_ms'],
                  envelope_ms=P['envelope_ms'], jitter_ms=P['jitter_ms'], endpoint_ms=P['endpoint_ms'], B_svc_ms=P['B_svc_ms'],
                  laws=P['laws'], keys_per_trace=60, request_ttl_ms=2400, retry_ms=100),
    **results, sparsity_sweep=sweep, sparsity_sweep_checks=sweep_checks,
    sparsity_realized_eligibility=SW['realized_eligibility'], descriptive_due_sweep=dsweep, training_grid=tun['training_grid'])
write(OUT / 'RESULTS.json', out)


# ------------------------------------------------------------------ markdown
def f(v, nd=1):
    if v is None:
        return '-'
    if isinstance(v, float):
        return f'{v:,.{nd}f}' if v != int(v) else f'{int(v):,}'
    return f'{v:,}'


def ci_total(c):
    return f'{c["total"]:+,} [{c["ci95_total"][0]:+.0f}, {c["ci95_total"][1]:+.0f}]'



def _wording(text):
    """Names used in the written table (RESULTS.json keeps its field names)."""
    for a, b in (("Physical processes", "Physical procedures"), ("physical processes", "physical procedures"),
                 ("Broken traces", "Traces with an account stop"), ("broken traces", "traces with an account stop"),
                 ("Descriptive due sweep on the test seeds (not used for any selection)", "Descriptive sweep of planned starts on the test seeds"),
                 ("| Due ms |", "| Planned start ms |"), ("Tuned fixed dues", "Planned starts chosen"), ("Tuned dues", "Planned starts chosen"),
                 ("training-tuned dues", "training-selected planned starts"), ("training-tuned due", "training-selected planned start"),
                 ("WC's tuned due shared", "WC's training-selected planned start shared"),
                 ("preset dues", "preset planned starts"), ("fixed dues", "fixed planned starts"),
                 ("model guard 20 ms", "model guard 20 ms (the margin kept before a re-planned start: the first candidate is now + 2 x 20 ms)")):
        text = text.replace(a, b)
    return text

L = []
w = L.append
w('# MR-flex and opportunity-sparsity results (synthetic held-out workloads)\n')
w(f'All numbers come from `RESULTS.json`; seeds and plan in `study_plan.json`. '
  f'K=2, C=2, task-level isolation ON, model guard 20 ms. Every offered key and request of every trace is in every denominator. '
  f'MRF = MR-flex. Key and target delays, traces with an account stop and ordinary moves of each cell are in `RESULTS.json` (`comparisons`).\n')
w('## 1. Checks\n')
w(f'* Directed tests of the MR-flex admission (hand-built cells and traces, no seeds): {dt["passed"]} passed, {dt["failed"]} failed.')
w(f'* Self-check, flex admission disabled, original held-out seeds: {sc["flex_off"]["runs"]} runs, '
  f'{len(sc["flex_off"]["mismatches"])} mismatching; per mode {txt(dict(sorted(sc["flex_off"]["per_mode"].items())))}; MRF-with-flex-off reproduces MR run by run.')
w(f'* ED/WD/MR/WC runs of this study vs the MR study run records: {repro["compared_runs"]} compared, {repro["mismatching_runs"]} mismatching.')
w(f'* Tuned dues (training seeds only): T1 = {txt(tun["per_mode_tuned_due_ms"])}; '
  f'T2 = WC\'s tuned due shared by all waiting modes. WD/MR/WC equal to the MR study: {txt(tun["wd_mr_wc_equal_to_mr_study"])}.\n')

HDR = ('| Mode | Due ms | Accepted | Timely keys | Targets satisfied / offered | Physical processes | Dedicated syncs | Consumed moves | '
       'Relocations | FAILED tasks |')
SEP = '|' + '---|' * 10


def table(key):
    c = results['comparisons'][key]
    w(HDR); w(SEP)
    for m in MODES:
        p = c[m]
        reloc = f(p['mr_relocations']) if 'mr_relocations' in p else '-'
        w(f'| {m} | {p["due_ms"]} | {f(p["accepted_keys"])} | {f(p["timely_keys"])} | {f(p["satisfied_targets"])} / {f(p["offered_requests"])} | '
          f'{f(p["physical_processes"])} | {f(p["dedicated_synchronizations"])} | {f(p["consumed_movements"])} | {reloc} | '
          f'{f(p["tasks_failed"])} |')
    w('')


def contrasts(key, which=('WC-MRF', 'MRF-WD', 'MRF-MR', 'WC-MR', 'WC-WD')):
    w('| Contrast | Metric | Total [95% bootstrap] | Mean per trace [95%] | Traces + / 0 / - |')
    w('|---|---|---|---|---|')
    for k, v in results['paired_contrasts'][key].items():
        if v['contrast'] in which:
            w(f'| {v["contrast"]} | {v["metric"]} | {ci_total(v)} | {v["mean_per_trace"]:+.2f} [{v["ci95_mean_per_trace"][0]:+.2f}, '
              f'{v["ci95_mean_per_trace"][1]:+.2f}] | {v["traces_positive"]} / {v["traces_zero"]} / {v["traces_negative"]} |')
    w('')


def share(key):
    s = results['shares_of_wc_gain_over_wd'][key]
    parts = []
    for met, lab in [('timely_keys', 'timely keys'), ('satisfied_targets', 'satisfied targets')]:
        x = s[met]
        if x['MRF_fraction_of_WC_gain'] is None:
            tail = f'WC-WD {x["WC_minus_WD"]:+,}, paired interval includes 0 (or zero), so no fraction is reported'
        else:
            tail = (f'MRF-WD {x["MRF_minus_WD"]:+,} = {100 * x["MRF_fraction_of_WC_gain"]:.0f}% of WC-WD {x["WC_minus_WD"]:+,} '
                    f'(MR: {100 * x["MR_fraction_of_WC_gain"]:.0f}%)')
        parts.append(f'{lab}: WD {x["WD"]:,} / MR {x["MR"]:,} / MRF {x["MRF"]:,} / WC {x["WC"]:,} ({tail})')
    pp = s['physical_processes']; ds = s['dedicated_synchronizations']
    parts.append('physical processes ' + ' / '.join(f'{m} {pp[m]:,}' for m in WAIT) + '; dedicated syncs ' +
                 ' / '.join(f'{m} {ds[m]:,}' for m in WAIT))
    w('Decomposition: ' + '; '.join(parts) + '.\n')


def diag(key):
    d = results['relocation_diagnostics'][key]['MRF']; m = results['relocation_diagnostics'][key]['MR']
    w(f'Relocations: MR {m["mr_relocations"]} admitted, {m["mr_relocation_refusals"]} refused attempts ({txt(m["relocation_refusal_reasons"])}); '
      f'MRF {d["mr_relocations"]} admitted, {d["mr_relocation_refusals"]} refused attempts ({txt(d["relocation_refusal_reasons"])}) '
      f'(flex_no_plan causes: {txt(d["flex_refusal_causes"])}; MR\'s rule would have admitted {d["flex_refused_where_mr_rule_would_admit"]} of them). '
      f'MRF admissions whose envelope ends after the old due: {d["flex_beyond_old_due"]}; due\' later / earlier / equal to the old due: '
      f'{d["flex_due_later"]} / {d["flex_due_earlier"]} / {d["flex_due_same"]} (median shift {f(d["flex_shift_median_ms"])} ms); '
      f'requalified {d["mr_requalified"]}, due advanced by the search {d["mr_due_advanced"]}; relocated & timely {d["mr_relocated_timely"]}, '
      f'relocated & FAILED {d["mr_relocated_failed"]}; fallback blocked by a pending relocation {d["mr_fallback_blocked_by_pending_relocation"]}. '
      f'Median key delay: MR {f(m["confirmation_delay_median_ms"])} ms, MRF {f(d["confirmation_delay_median_ms"])} ms.\n')


titles = {'primary': 'Primary: preset dues (ED 40 ms; WD/MR/MRF/WC 900 ms)',
          'tuned_T1_per_mode': 'Tuned T1: each waiting mode at its own training-tuned due',
          'tuned_T2_shared_WC_due': 'Tuned T2: WC\'s training-tuned due shared by WD, MR, MRF and WC'}
n = 2
for setname, label in [('test', 'Held-out test seeds (40 traces per law)'),
                       ('original_holdout', 'Original held-out seeds (20 traces per law; additional comparison)')]:
    for scheme in SCHEMES:
        for law in LAWS:
            key = f'{setname}/{scheme}/{law}'
            w(f'## {n}. {label} - {titles[scheme]} - {law} law\n'); n += 1
            table(key); share(key); diag(key); contrasts(key)

w(f'## {n}. Opportunity sparsity (test seeds; ED 40 ms, WD/MR/MRF/WC 900 ms)\n'); n += 1
w('Arms: ' + '; '.join(f'**{a}** = {d}'.replace(', as specified', '') for a, d in SW['arms'].items()) + '. p = 0.85 is the unthinned main test cell.\n')
chk = all(x['identical_to_unthinned'] for x in sweep_checks)
w(f'Check: ED and WD cells are identical to the unthinned cells for every arm, law and p: {txt(chk)}.\n')
for arm in SW['arms']:
    for law in LAWS:
        w(f'**Arm {arm}, {law} law** - timely keys / satisfied targets / physical processes / dedicated syncs\n')
        w('| p (realized assoc / all eligible) | ED | WD | MR (reloc.) | MRF (reloc.) | WC | WC consumed / accepted | WC without dedicated sync / accepted | WC rides assoc / bg |')
        w('|---|---|---|---|---|---|---|---|---|')
        for r in sweep[f'{arm}/{law}']:
            md = r['modes']
            cell = lambda m: f'{md[m]["timely_keys"]:,} / {md[m]["satisfied_targets"]:,} / {md[m]["physical_processes"]:,} / {md[m]["dedicated_synchronizations"]:,}'
            wc = md['WC']
            w(f'| {r["p"]:.2f} ({r["realized_associated_eligible_fraction"]:.3f} / {r["realized_all_eligible_fraction"]:.3f}) | {cell("ED")} | {cell("WD")} | '
              f'{cell("MR")} ({md["MR"]["mr_relocations"]}) | {cell("MRF")} ({md["MRF"]["mr_relocations"]}) | {cell("WC")} | '
              f'{wc["accepted_tasks_consumed"]:,} / {wc["accepted_keys"]:,} = {100 * wc["consumed_fraction_of_accepted"]:.1f}% | '
              f'{100 * wc["without_dedicated_sync_fraction_of_accepted"]:.1f}% | {wc["rides_associated"]} / {wc["rides_background"]} |')
        w('')
        w('| p | Contrast | Timely keys | Satisfied targets | Physical processes | Dedicated syncs |')
        w('|---|---|---|---|---|---|')
        for r in sweep[f'{arm}/{law}']:
            for a, b in [('WC', 'MRF'), ('WC', 'ED'), ('MRF', 'WD'), ('WC', 'WD')]:
                cc = r['contrasts']
                w(f'| {r["p"]:.2f} | {a}-{b} | ' + ' | '.join(ci_total(cc[f'{a}-{b}/{met}']) for met in PMETRICS) + ' |')
        w('')

w(f'## {n}. Relocation diagnostics across all main cells\n'); n += 1
w('| Set / scheme / law | MRF due | MRF admitted | MRF refused (flex_no_plan) | beyond old due | due\' later / earlier / same | requalified | search advanced | relocated timely / FAILED | MR due | MR admitted | MR near_due refusals |')
w('|---|---|---|---|---|---|---|---|---|---|---|---|')
for key, v in results['relocation_diagnostics'].items():
    d, m = v['MRF'], v['MR']
    w(f'| {key} | {d["due_ms"]} | {d["mr_relocations"]} | {d["relocation_refusal_reasons"].get("flex_no_plan", 0)} | {d["flex_beyond_old_due"]} | '
      f'{d["flex_due_later"]} / {d["flex_due_earlier"]} / {d["flex_due_same"]} | {d["mr_requalified"]} | {d["mr_due_advanced"]} | '
      f'{d["mr_relocated_timely"]} / {d["mr_relocated_failed"]} | {m["due_ms"]} | {m["mr_relocations"]} | '
      f'{m["relocation_refusal_reasons"].get("relocation_near_due", 0)} |')
w('')

w(f'## {n}. Descriptive due sweep on the test seeds (not used for any selection)\n'); n += 1
for law in LAWS:
    w(f'**{law} law** - timely keys / satisfied targets / physical processes / dedicated syncs (WC consumed moves; MR/MRF relocations)\n')
    w('| Due ms | WD | MR | MRF | WC |'); w('|---|---|---|---|---|')
    rows = dsweep[f'test/{law}']
    ed = rows[0]
    w(f'| ED 40 | {ed["timely_keys"]:,} / {ed["satisfied_targets"]:,} / {ed["physical_processes"]:,} / {ed["dedicated_synchronizations"]:,} | | | |')
    for due in P['due_grid_ms']:
        cells = []
        for m in WAIT:
            r = next(x for x in rows if x['mode'] == m and x['due_ms'] == due)
            extra = f' ({r["consumed_movements"]})' if m == 'WC' else (f' ({r["relocations"]})' if m in ('MR', 'MRF') else '')
            cells.append(f'{r["timely_keys"]:,} / {r["satisfied_targets"]:,} / {r["physical_processes"]:,} / {r["dedicated_synchronizations"]:,}{extra}')
        w(f'| {due} | ' + ' | '.join(cells) + ' |')
    w('')

w(f'## {n}. Training grid used for tuning (training seeds only)\n')
w('| Law | Mode | Due | Objective (timely + targets) | Timely | Targets | Physical processes | Relocations |')
w('|---|---|---|---|---|---|---|---|')
for r in tun['training_grid']:
    mark = ' **(T1)**' if tun['per_mode_tuned_due_ms'][f'{r["law"]}/{r["mode"]}'] == r['due'] else ''
    w(f'| {r["law"]} | {r["mode"]} | {r["due"]}{mark} | {r["objective"]:,} | {r["timely_keys"]:,} | {r["satisfied_targets"]:,} | '
      f'{r["physical_processes"]:,} | {f(r["relocations"])} |')
(OUT / 'RESULTS_TABLE.md').write_text(_wording('\n'.join(L) + '\n'), newline='\n')
same = {n: (OUT / n).read_bytes() == (ROOT / n).read_bytes() for n in ['RESULTS.json', 'RESULTS_TABLE.md']}
log(f'step4 RESULTS.json RESULTS_TABLE.md '
    f'identical to stored: {same}')
