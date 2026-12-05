"""Step 5: RESULTS.json and RESULTS_TABLE.md from study/STUDY_DATA.json, study/TUNING.json,
study/CHECKS.json, part1/DEADLINE_MISS_BREAKDOWN.json and selfcheck/.  The bootstrap is
boot() of the MR-flex analysis (fresh random.Random(20260924) per contrast).

Inputs are read from OUT (a rerun) where present, otherwise from the stored sensitivity/
directory (study/STUDY_DATA.json.gz); --stored reads only the stored files.  Output:
OUT/RESULTS.json and OUT/RESULTS_TABLE.md, compared with the stored files.
"""
import json, os, random, statistics, sys
from pathlib import Path
from common import ROOT, OUT, PLAN, write, log, read_json, LAWS, MODES, WAIT

def txt(x):
    """A value as table text: yes/no, 'key value' pairs, comma lists."""
    if isinstance(x, bool):
        return 'yes' if x else 'no'
    if isinstance(x, dict):
        return ', '.join(f'{k} ({txt(v)})' if isinstance(v, dict) else f'{k} {txt(v)}' for k, v in x.items()) or 'none'
    if isinstance(x, (list, tuple)):
        return ', '.join(txt(v) for v in x) or 'none'
    return str(x)


PUB = '--stored' in sys.argv


def src(rel):
    p = OUT / rel
    return ROOT / rel if PUB or not (p.exists() or Path(str(p) + '.gz').exists()) else p


if os.environ.get('SENS_PLAN'):
    fz = json.loads(Path(os.environ['SENS_PLAN']).read_text())
else:
    fz = PLAN
STUDY = Path(os.environ.get('SENS_STUDY', src('study/STUDY_DATA.json').parent))
OUTD = Path(os.environ.get('SENS_OUT', OUT))
print(f'study data: {STUDY}')
tun = json.loads((STUDY / 'TUNING.json').read_text())
data = read_json(STUDY / 'STUDY_DATA.json')
checks = json.loads((STUDY / 'CHECKS.json').read_text())
part1 = json.loads(src('part1/DEADLINE_MISS_BREAKDOWN.json').read_text())
sc = json.loads(src('selfcheck/SELFCHECK.json').read_text())
dt = json.loads(src('selfcheck/DIRECTED_TESTS.json').read_text())
P = fz['plan']
SETTINGS = P['settings']
TEST = fz['seeds']['test']
CELL = {(c['setting'], c['set'], c['law'], c['mode'], c['due']): c for c in data}
CONTRASTS = [('WC', 'MRF'), ('WC', 'MR'), ('WC', 'WD'), ('WC', 'ED'), ('MRF', 'WD'), ('MR', 'WD')]
PM = {'key_on_time': 'timely keys', 'valid_target_arrivals': 'satisfied targets', 'physical_processes': 'physical procedures',
      'samecell_processes': 'dedicated synchronizations', 'deadline_misses_after_acceptance': 'deadline misses after acceptance',
      'install_refusals': 'install refusals'}
SCHEMES = ['T1', 'due900', 'T2']


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def dues_for(sid, scheme, law):
    if scheme == 'due900':
        return {'ED': 40, **{m: 900 for m in WAIT}}
    t = tun['settings'][sid]['per_mode_tuned_due_ms' if scheme == 'T1' else 'shared_due_ms_WC_tuned']
    return {'ED': 40, **{m: t[f'{law}/{m}'] for m in WAIT}}


def mode_row(c, due):
    p = c['population']; s = p['sens']
    row = dict(due_ms=due, offered_keys=p['offered_keys'], accepted_keys=p['accepted_keys'], timely_keys=p['timely_keys'],
               deadline_misses_after_acceptance=s['deadline_misses_after_acceptance'],
               refused_at_authorization_or_other=s['outcomes']['refused_at_authorization_or_other'],
               accepted_then_failed=s['outcomes']['accepted_then_failed'],
               install_refusals=s['install_refusals'], install_refusals_executor=s['install_refusals_executor'],
               install_refusals_core=s['install_refusals_core'], install_source=s['install_source'],
               core_rc8_with_failed_task_on_ue=s['core_rc8_with_failed_task_on_ue'],
               outcome_sub=s['outcomes']['sub'],
               offered_requests=p['offered_requests'], requests_ever_refused=p['requests_ever_refused'],
               satisfied_targets=p['satisfied_targets'], physical_processes=p['physical_processes'],
               dedicated_synchronizations=p['dedicated_synchronizations'], consumed_movements=p['consumed_movements'],
               ordinary_movements=p['ordinary_movements'], accepted_tasks_consumed=p['accepted_tasks_consumed'],
               consumed_fraction_of_accepted=s['consumed_fraction_of_accepted'],
               without_dedicated_fraction_of_accepted=s['without_dedicated_fraction_of_accepted'],
               confirmed_keys=s['confirmed_keys'], key_delay_mean_ms=s['key_delay_mean_ms'],
               key_delay_median_ms=s['key_delay_median_ms'], key_delay_p95_ms=s['key_delay_p95_ms'],
               exposure_lb_mean_ms=s['exposure_lb_mean_ms'], procedures_per_offered_key=s['procedures_per_offered_key'],
               dedicated_per_offered_key=s['dedicated_per_offered_key'], broken_traces=p['broken_traces'],
               tasks_failed=p['tasks_failed'], target_delay_median_ms=p['target_delay_median_ms'])
    for k in ['mr_relocations', 'flex_admitted', 'mr_relocation_refusals']:
        if k in p:
            row[k] = p[k]
    return row


def sign(ci):
    return '+' if ci[0] > 0 else '-' if ci[1] < 0 else '0'


def contrast_block(cells):
    ps = {m: {r['seed']: r for r in cells[m]['per_seed']} for m in cells}
    con = {}
    for a, b in CONTRASTS:
        for met, label in PM.items():
            d = [ps[a][s][met] - ps[b][s][met] for s in TEST]
            lo, hi = boot(d)
            con[f'{a}-{b}/{met}'] = dict(contrast=f'{a}-{b}', metric=label, n_traces=len(d), total=sum(d),
                                         mean_per_trace=statistics.mean(d), ci95_mean_per_trace=[lo, hi],
                                         ci95_total=[lo * len(d), hi * len(d)], sign=sign([lo, hi]),
                                         traces_positive=sum(v > 0 for v in d), traces_zero=sum(v == 0 for v in d),
                                         traces_negative=sum(v < 0 for v in d))
        d = [ps[a][s]['key_delay_mean_ms'] - ps[b][s]['key_delay_mean_ms'] for s in TEST
             if ps[a][s]['key_delay_mean_ms'] is not None and ps[b][s]['key_delay_mean_ms'] is not None]
        if len(d) >= 2:
            lo, hi = boot(d)
            con[f'{a}-{b}/key_delay_mean_ms'] = dict(contrast=f'{a}-{b}', metric='per-trace mean key delay (ms)', n_traces=len(d),
                                                    mean_per_trace=statistics.mean(d), ci95_mean_per_trace=[lo, hi], sign=sign([lo, hi]))
    return con


def share_block(pop, con):
    share = {}
    for met, pm in [('timely_keys', 'key_on_time'), ('satisfied_targets', 'valid_target_arrivals')]:
        gain = pop['WC'][met] - pop['WD'][met]
        ci = con[f'WC-WD/{pm}']['ci95_mean_per_trace']
        resolved = ci[0] > 0 or ci[1] < 0
        share[met] = dict(WC_minus_WD=gain, WC_minus_WD_ci95_per_trace=ci, MR_minus_WD=pop['MR'][met] - pop['WD'][met],
                          MRF_minus_WD=pop['MRF'][met] - pop['WD'][met],
                          MR_fraction_of_WC_gain=(pop['MR'][met] - pop['WD'][met]) / gain if gain and resolved else None,
                          MRF_fraction_of_WC_gain=(pop['MRF'][met] - pop['WD'][met]) / gain if gain and resolved else None,
                          note=None if resolved else 'WC-WD paired 95% interval includes 0; fractions not reported')
    return share


def frontier(points, xk, yk):
    pts = [p for p in points if p[yk] is not None]
    nd = [p for p in pts if not any(q[xk] <= p[xk] and q[yk] <= p[yk] and (q[xk] < p[xk] or q[yk] < p[yk]) for q in pts)]
    return sorted(({'mode': p['mode'], 'due_ms': p['due_ms'], 'x': p[xk], 'y': p[yk]} for p in nd), key=lambda r: (r['x'], r['y']))


FRONTIERS = {'procedures_vs_mean_delay': ('procedures_per_offered_key', 'key_delay_mean_ms'),
             'procedures_vs_p95_delay': ('procedures_per_offered_key', 'key_delay_p95_ms'),
             'dedicated_vs_mean_delay': ('dedicated_per_offered_key', 'key_delay_mean_ms'),
             'dedicated_vs_p95_delay': ('dedicated_per_offered_key', 'key_delay_p95_ms'),
             'procedures_vs_exposure_lb (secondary)': ('procedures_per_offered_key', 'exposure_lb_mean_ms'),
             'dedicated_vs_exposure_lb (secondary)': ('dedicated_per_offered_key', 'exposure_lb_mean_ms')}

R = dict(meta=dict(settings=SETTINGS, grids=P['grids']),
         part1={}, tuning={}, populations={}, paired_contrasts={}, shares_of_wc_gain_over_wd={}, robustness={}, cost_view={},
         checks=dict(study=checks, selfcheck=dict(passed=sc['self_check_passed'], runs=sc['runs'],
                                                 reconstruction=sc['reconstruction_validation']),
                     directed=dict(passed=dt['passed'], failed=dt['failed'], not_applicable=dt['not_applicable'])))
for name, c in part1['cells'].items():
    R['part1'][name] = {k: c[k] for k in ['set', 'law', 'scheme', 'mode', 'due_ms', 'n_traces', 'counts', 'per_2400_offered', 'accepted',
                                          'deadline_miss_rate_of_accepted', 'deadline_miss_rate_of_offered', 'broken_traces',
                                          'tasks_failed', 'core_rc8_diagnostic']}
for sid in SETTINGS:
    R['tuning'][sid] = {k: tun['settings'][sid][k] for k in ['per_mode_tuned_due_ms', 'shared_due_ms_WC_tuned']}
    for law in LAWS:
        for scheme in SCHEMES:
            dd = dues_for(sid, scheme, law)
            cells = {m: CELL[(sid, 'test', law, m, dd[m])] for m in MODES}
            pop = {m: mode_row(cells[m], dd[m]) for m in MODES}
            key = f'{sid}/{law}/{scheme}'
            R['populations'][key] = pop
            if scheme == 'T2':
                continue
            con = contrast_block(cells)
            R['paired_contrasts'][key] = con
            R['shares_of_wc_gain_over_wd'][key] = share_block(pop, con)
            g = lambda c, m: dict(total=con[f'{c}/{m}'].get('total'), ci95_total=con[f'{c}/{m}'].get('ci95_total'),
                                  mean_per_trace=con[f'{c}/{m}']['mean_per_trace'], ci95_mean=con[f'{c}/{m}']['ci95_mean_per_trace'],
                                  sign=con[f'{c}/{m}']['sign']) if f'{c}/{m}' in con else None
            R['robustness'][key] = {
                'tuned_or_fixed_dues': dd,
                'WC-MRF procedures': g('WC-MRF', 'physical_processes'), 'WC-MRF dedicated': g('WC-MRF', 'samecell_processes'),
                'WC-MRF targets': g('WC-MRF', 'valid_target_arrivals'), 'WC-MRF timely': g('WC-MRF', 'key_on_time'),
                'WC-MRF misses': g('WC-MRF', 'deadline_misses_after_acceptance'),
                'WC-MR procedures': g('WC-MR', 'physical_processes'), 'WC-MR targets': g('WC-MR', 'valid_target_arrivals'),
                'WC-MR timely': g('WC-MR', 'key_on_time'),
                'WC-ED timely': g('WC-ED', 'key_on_time'), 'WC-ED targets': g('WC-ED', 'valid_target_arrivals'),
                'WC-ED procedures': g('WC-ED', 'physical_processes'), 'WC-ED dedicated': g('WC-ED', 'samecell_processes'),
                'WC-ED misses': g('WC-ED', 'deadline_misses_after_acceptance'),
                'WC-ED key delay': g('WC-ED', 'key_delay_mean_ms'), 'WC-MRF key delay': g('WC-MRF', 'key_delay_mean_ms'),
                'WC-MR key delay': g('WC-MR', 'key_delay_mean_ms'),
                'MRF share of WC target gain': R['shares_of_wc_gain_over_wd'][key]['satisfied_targets']['MRF_fraction_of_WC_gain'],
                'MR share of WC target gain': R['shares_of_wc_gain_over_wd'][key]['satisfied_targets']['MR_fraction_of_WC_gain']}
    for law in LAWS:
        t1 = tun['settings'][sid]['per_mode_tuned_due_ms']
        pts = [dict(mode='ED', **mode_row(CELL[(sid, 'test', law, 'ED', 40)], 40), is_T1=True)]
        for m in WAIT:
            for due in P['grids'][sid]:
                pts.append(dict(mode=m, **mode_row(CELL[(sid, 'test', law, m, due)], due), is_T1=due == t1[f'{law}/{m}']))
        keep = ['mode', 'due_ms', 'is_T1', 'procedures_per_offered_key', 'dedicated_per_offered_key', 'key_delay_mean_ms',
                'key_delay_median_ms', 'key_delay_p95_ms', 'exposure_lb_mean_ms', 'confirmed_keys', 'timely_keys',
                'satisfied_targets', 'deadline_misses_after_acceptance', 'install_refusals', 'physical_processes',
                'dedicated_synchronizations', 'broken_traces']
        ed_timely = pts[0]['timely_keys']
        ok_pts = [p for p in pts if p['timely_keys'] >= ed_timely]
        R['cost_view'][f'{sid}/{law}'] = dict(points=[{k: p[k] for k in keep} for p in pts],
                                              frontiers={n: frontier(pts, xk, yk) for n, (xk, yk) in FRONTIERS.items()},
                                              ed_timely_keys=ed_timely, points_with_timely_at_least_ED=len(ok_pts),
                                              frontiers_timely_at_least_ED={n: frontier(ok_pts, xk, yk) for n, (xk, yk) in FRONTIERS.items()})
write(OUTD / 'RESULTS.json', R)

# ------------------------------------------------------------------ RESULTS_TABLE.md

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


def f0(x):
    return '—' if x is None else f'{x:.0f}'


def pctf(x):
    return '—' if x is None else f'{100 * x:.1f}%'


def cif(c, delay=False):
    if c is None:
        return '—'
    if delay:
        return f'{c["mean_per_trace"]:+.0f} [{c["ci95_mean"][0]:+.0f}, {c["ci95_mean"][1]:+.0f}]'
    return f'{c["total"]:+d} [{c["ci95_total"][0]:+.0f}, {c["ci95_total"][1]:+.0f}]'


w('# Sensitivity study: results tables')
w('')
w(f'Written by `scripts/step5_analyze.py` from `study/` and `part1/`. '
  'Test seeds 8200001–8200040 (40 traces × 60 keys = 2400 offered keys per law and cell). Totals over traces; '
  'paired 95% bootstrap intervals of the per-trace mean, scaled to totals (key delay: per-trace mean, in ms).')
w('')
w('## 1 Part 1: deadline-miss breakdown of the MR-flex runs (d = 3100 ms)')
w('')
w('Every offered key is in exactly one column. "Deadline misses after acceptance" = refused at authorization/other + '
  'accepted-then-failed. Install refusals are split into the executor\'s per-UE rule (the UE was busy with a procedure or '
  'still had a pending task) and core refusals (5 = capacity, 8 = an unresolved record of the same UE, 10 = account '
  'stopped). Test seeds: counts are per 2400 offered keys.')
w('')
for law in LAWS:
    w(f'### {law} law, test seeds')
    w('')
    w('| Scheme | Mode | Due | Timely | Refused at installation (executor / core 5 / core 8 / core 10) | Refused at authorization or other | Accepted then failed | Deadline misses after acceptance (% of accepted) |')
    w('|---|---|---|---|---|---|---|---|')
    for scheme in ['due900', 'T1', 'T2']:
        for m in MODES:
            c = part1['cells'][f'test/{law}/{scheme}/{m}']
            t = c['counts']; sub = t['sub']
            ex = sum(v for k, v in sub.items() if k.startswith('refused_at_installation/executor'))
            cr = lambda r: sub.get(f'refused_at_installation/core_rc{r}', 0)
            other = t['refused_at_installation'] - ex - cr(5) - cr(8) - cr(10)
            ins = f'{t["refused_at_installation"]} ({ex} / {cr(5)} / {cr(8)} / {cr(10)}' + (f' / other {other})' if other else ')')
            w(f'| {scheme} | {m} | {c["due_ms"]} | {t["timely"]} | {ins} | {t["refused_at_authorization_or_other"]} | '
              f'{t["accepted_then_failed"]} | {t["deadline_misses_after_acceptance"]} ({pctf(c["deadline_miss_rate_of_accepted"])}) |')
    w('')
    w(f'Sub-categories of the non-timely keys ({law}, test seeds):')
    w('')
    for scheme in ['due900', 'T1']:
        for m in MODES:
            c = part1['cells'][f'test/{law}/{scheme}/{m}']
            subs = {k: v for k, v in c['counts']['sub'].items() if not k.startswith('timely')}
            w(f'* {scheme} {m} ({c["due_ms"]}): ' + ', '.join(f'`{k}` {v}' for k, v in subs.items()))
    w('')
w('### Original held-out seeds (20 traces, 1200 offered keys; scaled ×2 to per-2400 in brackets)')
w('')
w('| Law | Scheme | Mode | Due | Timely | Refused at installation | Refused at authorization or other | Accepted then failed |')
w('|---|---|---|---|---|---|---|---|')
for law in LAWS:
    for scheme in ['due900', 'T1']:
        for m in MODES:
            c = part1['cells'][f'original_holdout/{law}/{scheme}/{m}']
            t = c['counts']
            w(f'| {law} | {scheme} | {m} | {c["due_ms"]} | {t["timely"]} [{2 * t["timely"]}] | {t["refused_at_installation"]} '
              f'[{2 * t["refused_at_installation"]}] | {t["refused_at_authorization_or_other"]} [{2 * t["refused_at_authorization_or_other"]}] | '
              f'{t["accepted_then_failed"]} [{2 * t["accepted_then_failed"]}] |')
w('')
w('## 2 Tuned dues (T1, training seeds, selection objective)')
w('')
w('| Setting | d | B_svc | B_req | Grid (n, top) | bounded WD / MR / MRF / WC | tail WD / MR / MRF / WC |')
w('|---|---|---|---|---|---|---|')
for sid, st in SETTINGS.items():
    t1 = tun['settings'][sid]['per_mode_tuned_due_ms']
    gr = P['grids'][sid]
    w(f'| {sid} | {st["d"]} | {st["b"]} | {st["breq"]} | {len(gr)}, {gr[-1]} | ' +
      ' / '.join(str(t1[f'bounded/{m}']) for m in WAIT) + ' | ' + ' / '.join(str(t1[f'tail/{m}']) for m in WAIT) + ' |')
w('')
w(f'Baseline (d3100_b500) T1 equals the tuned dues of the held-out studies: {txt(all(checks["baseline_tuning_equals_stored"].values()))}.')
w('')
for scheme in ['T1', 'due900']:
    w(f'## {3 if scheme == "T1" else 4} Populations per setting, {"training-tuned dues (T1)" if scheme == "T1" else "all waiting modes at due 900"} (test seeds)')
    w('')
    for law in LAWS:
        w(f'### {law} law')
        w('')
        w('| Setting | Mode | Due | Timely | Misses after acceptance (auth/other + failed) | Install refusals (executor / core) | Requests ever refused | Targets | Procedures | Dedicated | Consumed / accepted | Key delay mean / median / p95 (ms) | Exposure LB mean (ms) | Broken traces |')
        w('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for sid in SETTINGS:
            for m in MODES:
                r = R['populations'][f'{sid}/{law}/{scheme}'][m]
                w(f'| {sid} | {m} | {r["due_ms"]} | {r["timely_keys"]} | {r["deadline_misses_after_acceptance"]} '
                  f'({r["refused_at_authorization_or_other"]} + {r["accepted_then_failed"]}) | {r["install_refusals"]} '
                  f'({r["install_refusals_executor"]} / {r["install_refusals_core"]}) | {r["requests_ever_refused"]} | '
                  f'{r["satisfied_targets"]} | {r["physical_processes"]} | {r["dedicated_synchronizations"]} | '
                  f'{pctf(r["consumed_fraction_of_accepted"])} | {f0(r["key_delay_mean_ms"])} / {f0(r["key_delay_median_ms"])} / '
                  f'{f0(r["key_delay_p95_ms"])} | {f0(r["exposure_lb_mean_ms"])} | {r["broken_traces"]} |')
        w('')
w('## 5 Robustness of the main contrasts across settings (test seeds; totals with 95% intervals)')
w('')
w('Sign column convention: an interval that excludes 0 is resolved. MR-flex share = (MRF−WD)/(WC−WD) on satisfied targets, '
  'reported only when the WC−WD interval excludes 0.')
w('')
for law in LAWS:
    for scheme in ['T1', 'due900']:
        w(f'### {law} law, {scheme}')
        w('')
        w('| Setting | WC−MRF procedures | WC−MRF dedicated | WC−MRF targets | WC−MRF timely | WC−MR procedures | WC−MR targets | WC−ED timely | WC−ED targets | WC−ED procedures | WC−ED dedicated | MRF share | MR share |')
        w('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for sid in SETTINGS:
            rb = R['robustness'][f'{sid}/{law}/{scheme}']
            w(f'| {sid} | ' + ' | '.join(cif(rb[k]) for k in ['WC-MRF procedures', 'WC-MRF dedicated', 'WC-MRF targets', 'WC-MRF timely',
                                                              'WC-MR procedures', 'WC-MR targets', 'WC-ED timely', 'WC-ED targets',
                                                              'WC-ED procedures', 'WC-ED dedicated'])
              + f' | {pctf(rb["MRF share of WC target gain"])} | {pctf(rb["MR share of WC target gain"])} |')
        w('')
        w('| Setting | WC−ED misses after acceptance | WC−MRF misses after acceptance | WC−ED key delay (ms) | WC−MRF key delay (ms) | WC−MR key delay (ms) |')
        w('|---|---|---|---|---|---|')
        for sid in SETTINGS:
            rb = R['robustness'][f'{sid}/{law}/{scheme}']
            w(f'| {sid} | {cif(rb["WC-ED misses"])} | {cif(rb["WC-MRF misses"])} | {cif(rb["WC-ED key delay"], True)} | '
              f'{cif(rb["WC-MRF key delay"], True)} | {cif(rb["WC-MR key delay"], True)} |')
        w('')
w('## 6 Cost view: Pareto frontiers (test seeds; all modes × all grid dues + ED 40)')
w('')
w('A point is on the frontier when no other point has both fewer procedures (or dedicated synchronizations) per offered key and '
  'a lower key delay, with at least one strictly lower. No weights. Primary settings: d3100_b500 and d5100_b500; the others are '
  'listed for completeness. Each entry is mode, due (x, y). Caution: a mode that refuses keys or stops its account also executes '
  'fewer procedures, so the all-points frontier can contain loss-making points; the secondary frontier keeps only points that '
  'deliver at least as many timely keys as ED, and the exposure lower bound (unconfirmed keys counted at d) penalizes lost '
  'keys on y.')
w('')
for sid in SETTINGS:
    for law in LAWS:
        cv = R['cost_view'][f'{sid}/{law}']
        w(f'### {sid}, {law} law')
        w('')
        for n in FRONTIERS:
            fr = cv['frontiers'][n]
            w(f'* {n}: ' + '; '.join(f'{p["mode"]} {p["due_ms"]} ({p["x"]:.3f}, {p["y"]:.0f})' for p in fr))
        w('')
        w(f'Secondary, only the {cv["points_with_timely_at_least_ED"]} points with at least as many timely keys as ED '
          f'({cv["ed_timely_keys"]}):')
        w('')
        for n in list(FRONTIERS)[:4]:
            fr = cv['frontiers_timely_at_least_ED'][n]
            w(f'* {n}: ' + '; '.join(f'{p["mode"]} {p["due_ms"]} ({p["x"]:.3f}, {p["y"]:.0f})' for p in fr))
        w('')
w('## 7 Checks')
w('')
b = checks['baseline_vs_mrflex_study']
w(f'* Baseline setting vs the MR-flex study\'s saved run records: {b["compared_runs"]} compared, {b["mismatching_runs"]} mismatching.')
w(f'* Baseline T1 dues equal the tuned dues of the held-out studies: {txt(checks["baseline_tuning_equals_stored"])}.')
pr = checks['part1_reconciliation']
w(f'* Part 1 reconciliation (exact outcomes of the baseline test runs vs the Part 1 reconstruction): {pr["cells"]} cells, '
  f'{pr["mismatching"]} mismatching.')
for sid, v in checks['reconstruction_accuracy'].items():
    w(f'* Reconstruction accuracy {sid}: install source equal in {v["install_source_equal_runs"]}/{v["runs"]} runs; '
      f'core rc 8 refusals {v["core_rc8"].get("total", 0)}, with an earlier FAILED task of the same UE: exact '
      f'{v["core_rc8"].get("exact", 0)}, reconstructed {v["core_rc8"].get("reconstructed", 0)}.')
w(f'* Self-check (original seeds, baseline setting): {sc["runs"]} runs, identical: '
  f'{txt(sc["reproduction_vs_mrflex_all_runs"]["identical"])}; details {sc["detail_runs_compared"]} compared, '
  f'{len(sc["detail_mismatches"])} mismatching.')
w(f'* Directed tests (no seeds): {dt["passed"]} passed, {dt["failed"]} failed, {dt["not_applicable"]} not applicable.')
(OUTD / 'RESULTS_TABLE.md').write_text(_wording('\n'.join(L) + '\n'), newline='\n')
same = {n: (OUTD / n).read_bytes() == (ROOT / n).read_bytes() for n in ['RESULTS.json', 'RESULTS_TABLE.md']}
log(f'step5 {OUTD}/RESULTS.json RESULTS_TABLE.md '
    f'identical to stored: {same}')
