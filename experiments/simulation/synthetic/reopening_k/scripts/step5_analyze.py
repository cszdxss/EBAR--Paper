"""Step 5: RESULTS.json and RESULTS_TABLE.md from study/STUDY_DATA.json, study/TUNING.json,
study/CHECKS.json and selfcheck/.  The bootstrap is the sensitivity study's boot() (fresh
random.Random(20260924) per contrast, 10 000 resamples of whole traces, percentile 95% interval
of the per-trace mean; totals = interval x 40).
"""
import json, os, random, statistics, sys
from pathlib import Path
from common import ROOT, OUT, PLAN, write, log, read_json, LAWS, MODES, WAIT, REFERENCE_ARM

def txt(x):
    """A value as table text: yes/no, 'key value' pairs, comma lists."""
    if isinstance(x, bool):
        return 'yes' if x else 'no'
    if isinstance(x, dict):
        return ', '.join(f'{k} ({txt(v)})' if isinstance(v, dict) else f'{k} {txt(v)}' for k, v in x.items()) or 'none'
    if isinstance(x, (list, tuple)):
        return ', '.join(txt(v) for v in x) or 'none'
    return str(x)


# Inputs are read from OUT (a rerun) where present, otherwise from the stored reopening_k/
# directory (study/STUDY_DATA.json.gz); --stored reads only the stored files.  Output:
# OUT/RESULTS.json and OUT/RESULTS_TABLE.md, compared with the stored files.  RK_PLAN, RK_STUDY
# and RK_OUT override the plan, study and output directories.
PUB = '--stored' in sys.argv


def src(rel):
    p = OUT / rel
    return ROOT / rel if PUB or not (p.exists() or Path(str(p) + '.gz').exists()) else p


if os.environ.get('RK_PLAN'):
    fz = json.loads(Path(os.environ['RK_PLAN']).read_text())
else:
    fz = PLAN
STUDY = Path(os.environ.get('RK_STUDY', src('study/STUDY_DATA.json').parent)).resolve()
OUTD = Path(os.environ.get('RK_OUT', OUT)).resolve()
print(f'study data: {STUDY}')
tun = json.loads((STUDY / 'TUNING.json').read_text())
data = read_json(STUDY / 'STUDY_DATA.json')
checks = json.loads((STUDY / 'CHECKS.json').read_text())
sc = json.loads(src('selfcheck/SELFCHECK.json').read_text())
dt = json.loads(src('selfcheck/DIRECTED_TESTS.json').read_text())
P = fz['plan']
ARMS = P['arms']
GRID = P['grid']
TEST = fz['seeds']['test']
CELL = {(c['arm'], c['set'], c['law'], c['mode'], c['due']): c for c in data}
CONTRASTS = [('WC', 'ED'), ('WC', 'WD'), ('WC', 'MR'), ('WC', 'MRF'), ('WD', 'ED'), ('MR', 'ED'), ('MRF', 'ED')]
PM = {'key_on_time': 'timely keys', 'valid_target_arrivals': 'satisfied targets', 'physical_processes': 'physical procedures',
      'samecell_processes': 'dedicated synchronizations'}
SCHEMES = ['T1', 'due900']


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


def sign(ci):
    return '+' if ci[0] > 0 else '-' if ci[1] < 0 else '0'


def dues_for(arm, scheme, law):
    if scheme == 'due900':
        return {'ED': 40, **{m: 900 for m in WAIT}}
    t = tun['arms'][arm]['per_mode_tuned_due_ms']
    return {'ED': 40, **{m: t[f'{law}/{m}'] for m in WAIT}}


def mode_row(c, due):
    p = c['population']; s = p['sens']; k = p['rk']
    return dict(due_ms=due, offered_keys=p['offered_keys'], accepted_keys=p['accepted_keys'], timely_keys=p['timely_keys'],
                satisfied_targets=p['satisfied_targets'], offered_requests=p['offered_requests'],
                physical_processes=p['physical_processes'], dedicated_synchronizations=p['dedicated_synchronizations'],
                key_delay_mean_ms=s['key_delay_mean_ms'], key_delay_p95_ms=s['key_delay_p95_ms'],
                four_way={c2: k['outcomes'][c2] for c2 in ['timely', 'refused_at_installation', 'refused_at_authorization',
                                                           'accepted_then_not_timely']},
                causes=k['causes'], outcome_sub=k['outcomes']['sub'],
                traces_with_account_stop=k['traces_with_account_stop'], traces_with_stop_observed=k['traces_with_stop_observed'],
                reopenings=k['reopenings'], traces_with_reopening=k['traces_with_reopening'], stops=k['stops'],
                stops_remaining_at_end=k['stops_remaining_at_end'], stopped_ms_observed=k['stopped_ms_observed'],
                capacity_refusals=k['capacity_refusals'], r1_relevant_refusals=k['r1_relevant_refusals'],
                capacity_refusal_requests=k['capacity_refusal_requests'], r1_relevant_requests=k['r1_relevant_requests'],
                core_refusals=k['core_refusals'], core_refusal_requests=k['core_refusal_requests'], install_source=s['install_source'],
                releases_to_failed_task=k['releases_to_failed_task'], releases_ordinary_timeout=k['releases_ordinary_timeout'],
                reopening_releases=k['reopening_releases'], reopening_release_kinds=k['reopening_release_kinds'],
                failed_tasks_authorized=k['failed_tasks_authorized'], failed_tasks_never_authorized=k['failed_tasks_never_authorized'],
                ues_with_failed_task_at_end=k['ues_with_failed_task_at_end'], quarantined_at_end=k['quarantined_at_end'],
                mr_relocations=p.get('mr_relocations'), flex_admitted=p.get('flex_admitted'),
                consumed_movements=p['consumed_movements'])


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


R = dict(meta=dict(arms=ARMS,
                   grid=GRID, reference_arm=REFERENCE_ARM, scope='emulated executor with drawn service times running the production '
                   'resource core; not radio'),
         tuning={}, populations={}, paired_contrasts={}, sign_agreement={}, q1_tail={}, q2_bounded={}, q3_k={}, grid_summary={},
         checks=dict(study=checks, selfcheck=dict(passed=sc['self_check_passed'], libraries={n: dict(identical=v['identical'],
                     runs=v['reproduction_vs_mrflex_all_runs']['compared_runs'], details=v['detail_runs_compared'])
                     for n, v in sc['libraries'].items()}), directed=dict(passed=dt['passed'], failed=dt['failed'])))

for arm in ARMS:
    R['tuning'][arm] = {k: tun['arms'][arm][k] for k in ['per_mode_tuned_due_ms', 'shared_due_ms_WC_tuned']}
    for law in LAWS:
        for scheme in SCHEMES:
            dd = dues_for(arm, scheme, law)
            cells = {m: CELL[(arm, 'test', law, m, dd[m])] for m in MODES}
            key = f'{arm}/{law}/{scheme}'
            R['populations'][key] = {m: mode_row(cells[m], dd[m]) for m in MODES}
            R['paired_contrasts'][key] = contrast_block(cells)

# Decision rule: a conclusion holds in an arm only if its resolved sign matches that of the reference arm.
for arm in ARMS:
    if arm == REFERENCE_ARM:
        continue
    for law in LAWS:
        for scheme in SCHEMES:
            ref = R['paired_contrasts'][f'{REFERENCE_ARM}/{law}/{scheme}']
            mine = R['paired_contrasts'][f'{arm}/{law}/{scheme}']
            out = {}
            for k, v in ref.items():
                if k.endswith('key_delay_mean_ms'):
                    continue
                s0, s1 = v['sign'], mine[k]['sign']
                status = ('reference_unresolved' if s0 == '0' else 'holds' if s1 == s0 else 'does_not_hold')
                out[k] = dict(reference_sign=s0, arm_sign=s1, status=status, reference_total=v['total'], arm_total=mine[k]['total'],
                              arm_ci95_total=mine[k]['ci95_total'])
            R['sign_agreement'][f'{arm}/{law}/{scheme}'] = out

# Grid-wide summaries (test seeds, every mode at every grid due + ED 40)
for arm in ARMS:
    for law in LAWS:
        ed = CELL[(arm, 'test', law, 'ED', 40)]['population']
        pts, stops, cap, r1, reop, remain, cells_with_stop, capq, r1q, capk = [], 0, 0, 0, 0, 0, 0, 0, 0, 0
        for m in ['ED'] + WAIT:
            for due in ([40] if m == 'ED' else GRID):
                p = CELL[(arm, 'test', law, m, due)]['population']
                k = p['rk']
                stops += k['traces_with_account_stop']; cap += k['capacity_refusals']; r1 += k['r1_relevant_refusals']
                capq += k['capacity_refusal_requests']; r1q += k['r1_relevant_requests']; capk += k['causes']['core_capacity']
                reop += k['reopenings']; remain += k['stops_remaining_at_end']; cells_with_stop += k['traces_with_account_stop'] > 0
                if m != 'ED':
                    pts.append(dict(mode=m, due=due, timely=p['timely_keys'], targets=p['satisfied_targets'],
                                    procedures=p['physical_processes'], dedicated=p['dedicated_synchronizations'],
                                    traces_with_account_stop=k['traces_with_account_stop']))
        keep = [q for q in pts if q['due'] > 40 and q['timely'] >= ed['timely_keys']]
        R['grid_summary'][f'{arm}/{law}'] = dict(
            ed_timely=ed['timely_keys'], waiting_points=len(pts), waiting_points_due_gt40_with_timely_at_least_ED=len(keep),
            best_waiting_point_due_gt40=max((q for q in pts if q['due'] > 40), key=lambda q: (q['timely'], -q['procedures'])),
            runs_with_account_stop=stops, cells_with_any_stop=cells_with_stop, reopenings=reop, stops_remaining_at_end=remain,
            capacity_refusals=cap, r1_relevant_refusals=r1, capacity_refusal_requests=capq, r1_relevant_requests=r1q,
            keys_lost_to_core_capacity=capk, points=pts)

# Q1 (tail law) and Q2 (bounded law): reopening on vs off at each K; Q3: dependence on K.
STOP_DIAG = ('reopenings', 'any_stop', 'stopped_at_end')
for law, q in [('tail', 'q1_tail'), ('bounded', 'q2_bounded')]:
    for kk in P['K_values']:
        off, on = f'reopen_off_K{kk}', f'reopen_on_K{kk}'
        if off not in ARMS or on not in ARMS:
            continue
        diff_cells = 0
        for m in ['ED'] + WAIT:
            for due in ([40] if m == 'ED' else GRID):
                a, b = CELL[(off, 'test', law, m, due)], CELL[(on, 'test', law, m, due)]
                fa = [{x: r[x] for x in r if x not in STOP_DIAG} for r in a['per_seed']]
                fb = [{x: r[x] for x in r if x not in STOP_DIAG} for r in b['per_seed']]
                keysets = ['timely_keys', 'satisfied_targets', 'physical_processes', 'dedicated_synchronizations']
                same = fa == fb and all(a['population'][x] == b['population'][x] for x in keysets) \
                    and a['population']['rk']['outcomes'] == b['population']['rk']['outcomes']
                diff_cells += not same
        R[q][f'K{kk}'] = dict(
            tuned_dues_off={m: tun['arms'][off]['per_mode_tuned_due_ms'][f'{law}/{m}'] for m in WAIT},
            tuned_dues_on={m: tun['arms'][on]['per_mode_tuned_due_ms'][f'{law}/{m}'] for m in WAIT},
            test_cells_differing_on_vs_off=diff_cells, test_cells=1 + 4 * len(GRID),
            due900={arm: {m: dict(timely=R['populations'][f'{arm}/{law}/due900'][m]['timely_keys'],
                                  traces_with_account_stop=R['populations'][f'{arm}/{law}/due900'][m]['traces_with_account_stop'],
                                  reopenings=R['populations'][f'{arm}/{law}/due900'][m]['reopenings'],
                                  stops_remaining_at_end=R['populations'][f'{arm}/{law}/due900'][m]['stops_remaining_at_end'],
                                  causes=R['populations'][f'{arm}/{law}/due900'][m]['causes'])
                          for m in MODES} for arm in (off, on)},
            waiting_points_due_gt40_with_timely_at_least_ED={arm: R['grid_summary'][f'{arm}/{law}'][
                'waiting_points_due_gt40_with_timely_at_least_ED'] for arm in (off, on)})
for law in LAWS:
    for reopen in ('off', 'on'):
        rows = {}
        for kk in P['K_values']:
            if f'reopen_{reopen}_K{kk}' not in ARMS:
                continue
            g = R['grid_summary'][f'reopen_{reopen}_K{kk}/{law}']
            rows[f'K{kk}'] = {x: g[x] for x in ['runs_with_account_stop', 'cells_with_any_stop', 'reopenings', 'stops_remaining_at_end',
                                                 'capacity_refusals', 'capacity_refusal_requests', 'keys_lost_to_core_capacity',
                                                 'r1_relevant_refusals', 'r1_relevant_requests',
                                                 'waiting_points_due_gt40_with_timely_at_least_ED']}
        if not rows:
            continue
        ks = [kk for kk in P['K_values'] if f'K{kk}' in rows]
        never = [kk for kk in ks if rows[f'K{kk}']['runs_with_account_stop'] == 0 and rows[f'K{kk}']['capacity_refusals'] == 0]
        nostop = [kk for kk in ks if rows[f'K{kk}']['runs_with_account_stop'] == 0]
        R['q3_k'][f'{law}/reopening_{reopen}'] = dict(per_K=rows, K_values_where_account_never_binds=never,
                                                      K_values_without_any_account_stop=nostop)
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


def cif(c):
    if c is None:
        return '—'
    return f'{c["total"]:+d} [{c["ci95_total"][0]:+.0f}, {c["ci95_total"][1]:+.0f}]'


def f0(x):
    return '—' if x is None else f'{x:.0f}'


w('# Reopening and K study: results tables')
w('')
w(f'Written by `scripts/step5_analyze.py` from `study/`. Test seeds '
  f'{TEST[0]}–{TEST[-1]} ({len(TEST)} traces × 60 keys = {60 * len(TEST)} offered keys per law and cell). Totals over traces; '
  'paired 95% bootstrap intervals of the per-trace mean scaled to totals. Emulated executor with drawn service times running '
  'the production resource core.')
w('')
w('Arms: `reopen_{off,on}_K{k}` = reopening off or on, K = C_start = k. `ref_K2` = reopening off, K = C_start = 2, '
  'with the reopening queries of the bridge reporting 0; it is the arm compared with the records of the sensitivity study. '
  'Every arm compiles the same account code. All arms: d = 3100, '
  'B_svc = 500, B_req = 500, J = 20, L = 800, guard 20, both isolation flags on. Releases are delivered at their drawn '
  'physical time in every arm.')
w('')
w('## 1 Checks')
w('')
for n, v in sc['libraries'].items():
    w(f'* Self-check {n}: {v["reproduction_vs_mrflex_all_runs"]["compared_runs"]} runs, identical to the MR-flex '
      f'study: {txt(v["identical"])}; details {v["detail_runs_compared"]} compared, {len(v["detail_mismatches"])} mismatching.')
w(f'* Directed tests: {dt["passed"]} passed, {dt["failed"]} failed.')
for k, v in checks.items():
    if isinstance(v, dict) and 'mismatching_runs' in v:
        w(f'* {k}: {v["compared_runs"]} compared, {v["mismatching_runs"]} mismatching.')
    elif k == 'reopen_off_K2_vs_reference':
        w(f'* reopen_off_K2 vs reference (every block except capacity_stop_only): {v["compared"]} compared, {v["mismatching"]} mismatching.')
    elif k == 'reference_tuning_equals_stored':
        w(f'* Reference T1 equals the tuned dues of the held-out studies: {txt(all(v.values()))}.')
    elif k == 'arm_configuration':
        w(f'* Arm configuration read back from the cells (cap_k, cap_c, isolation, reopening) as planned: '
          f'{txt(all(x["ok"] for x in v.values()))}.')
w('')
w('## 2 Tuned dues (T1, training seeds, selection objective)')
w('')
w('| Arm | bounded WD / MR / MRF / WC | tail WD / MR / MRF / WC |')
w('|---|---|---|')
for arm in ARMS:
    t1 = tun['arms'][arm]['per_mode_tuned_due_ms']
    w(f'| {arm} | ' + ' / '.join(str(t1[f'bounded/{m}']) for m in WAIT) + ' | ' + ' / '.join(str(t1[f'tail/{m}']) for m in WAIT) + ' |')
w('')
w('## 3 Timely keys / targets / procedures / dedicated, and account stops')
w('')
for law in ['tail', 'bounded']:
    for scheme in ['due900', 'T1']:
        w(f'### {law} law, {"all waiting modes at due 900" if scheme == "due900" else "training-tuned dues (T1)"}: '
          'timely / targets / procedures / dedicated, and account stops')
        w('')
        w('| Arm | ED | WD | MR | MR-flex | WC | traces with a stop (ED/WD/MR/MRF/WC) | reopenings | stopped at end |')
        w('|---|---|---|---|---|---|---|---|---|')
        for arm in ARMS:
            pop = R['populations'][f'{arm}/{law}/{scheme}']
            cellf = lambda r: (f'{r["timely_keys"]} / {r["satisfied_targets"]} / {r["physical_processes"]} / '
                               f'{r["dedicated_synchronizations"]}' + (f' ({r["due_ms"]})' if scheme == 'T1' and r['due_ms'] != 40 else ''))
            w(f'| {arm} | ' + ' | '.join(cellf(pop[m]) for m in MODES) + ' | ' +
              '/'.join(str(pop[m]['traces_with_account_stop']) for m in MODES) + ' | ' +
              '/'.join(str(pop[m]['reopenings']) for m in MODES) + ' | ' +
              '/'.join(str(pop[m]['stops_remaining_at_end']) for m in MODES) + ' |')
        w('')
w('## 4 Key-loss causes (every offered key; test seeds)')
w('')
w('Columns: timely | refused at installation | refused at authorization | accepted then not timely ‖ causes: core capacity, '
  'per-UE rule, account stop, UE blocked by an earlier FAILED record, pending relocation, holding-bound failure, procedure '
  'completed after d (the account code fails the key), other.')
w('')
for law in ['tail', 'bounded']:
    for scheme in ['due900', 'T1']:
        w(f'### {law} law, {scheme}')
        w('')
        w('| Arm | Mode (due) | Timely | Inst. | Auth. | Acc. not timely | Capacity | Per-UE | Account stop | FAILED-blocked UE | Pending reloc. | Holding bound | Conf. after d | Other |')
        w('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
        for arm in ARMS:
            for m in MODES:
                r = R['populations'][f'{arm}/{law}/{scheme}'][m]
                f4, c = r['four_way'], r['causes']
                w(f'| {arm} | {m} ({r["due_ms"]}) | {f4["timely"]} | {f4["refused_at_installation"]} | {f4["refused_at_authorization"]} | '
                  f'{f4["accepted_then_not_timely"]} | {c["core_capacity"]} | {c["per_ue_rule"]} | {c["account_stop"]} | '
                  f'{c["ue_blocked_by_failed_record"]} | {c["pending_relocation"]} | {c["holding_bound_failure"]} | '
                  f'{c["confirmation_after_d"]} | {c["other"]} |')
        w('')
w('## 5 Paired contrasts (totals, 95% intervals)')
w('')
for law in ['tail', 'bounded']:
    for scheme in ['due900', 'T1']:
        for met, label in PM.items():
            w(f'### {law} law, {scheme}, {label}')
            w('')
            w('| Arm | ' + ' | '.join(f'{a}−{b}' for a, b in CONTRASTS) + ' |')
            w('|---|' + '---|' * len(CONTRASTS))
            for arm in ARMS:
                con = R['paired_contrasts'][f'{arm}/{law}/{scheme}']
                w(f'| {arm} | ' + ' | '.join(cif(con[f'{a}-{b}/{met}']) for a, b in CONTRASTS) + ' |')
            w('')
w('## 6 Decision rule: does the resolved sign of the reference arm hold in each arm?')
w('')
w('A conclusion holds in an arm only if its resolved sign (interval excluding 0) equals that of the reference arm. Counts over the '
  f'{len(CONTRASTS)} contrasts × {len(PM)} metrics; "does not hold" entries are listed.')
w('')
w('| Arm | law | scheme | reference resolved | holds | does not hold | reference unresolved |')
w('|---|---|---|---|---|---|---|')
for key, v in R['sign_agreement'].items():
    arm, law, scheme = key.split('/')
    res = [x for x in v.values() if x['status'] != 'reference_unresolved']
    w(f'| {arm} | {law} | {scheme} | {len(res)} | {sum(x["status"] == "holds" for x in res)} | '
      f'{sum(x["status"] == "does_not_hold" for x in res)} | {sum(x["status"] == "reference_unresolved" for x in v.values())} |')
w('')
for key, v in R['sign_agreement'].items():
    bad = {k: x for k, x in v.items() if x['status'] == 'does_not_hold'}
    if bad:
        w(f'* {key}: ' + '; '.join(f'{k} reference {x["reference_sign"]} ({x["reference_total"]:+d}), arm {x["arm_sign"]} '
                                   f'({x["arm_total"]:+d} [{x["arm_ci95_total"][0]:+.0f}, {x["arm_ci95_total"][1]:+.0f}])'
                                   for k, x in bad.items()))
w('')
w('## 7 Whole grid (test seeds, ED 40 and every waiting mode at every grid due)')
w('')
w('Capacity refusals: every core answer that is a K / C_start refusal (install DL_CAPACITY; fallback, ride or booking '
  'DL_CAPACITY or DL_BUSY with holders ≥ K; MR-flex no-plan with a capacity code), counted per attempt (requests retry every '
  '100 ms), per distinct request, and as keys lost (install or fallback refused). R1-relevant: a waiting mode\'s handover '
  'attempt (WC ride, MR relocation booking, MR-flex admission) refused by the complete-account check.')
w('')
w('| Arm | law | runs with an account stop | cells with a stop | reopenings | stops remaining at end | capacity refusals: attempts / requests / keys lost | R1-relevant: attempts / requests | waiting points (due > 40) with ≥ ED timely keys | ED timely |')
w('|---|---|---|---|---|---|---|---|---|---|')
for arm in ARMS:
    for law in ['tail', 'bounded']:
        g = R['grid_summary'][f'{arm}/{law}']
        w(f'| {arm} | {law} | {g["runs_with_account_stop"]} | {g["cells_with_any_stop"]} | {g["reopenings"]} | {g["stops_remaining_at_end"]} | '
          f'{g["capacity_refusals"]} / {g["capacity_refusal_requests"]} / {g["keys_lost_to_core_capacity"]} | '
          f'{g["r1_relevant_refusals"]} / {g["r1_relevant_requests"]} | {g["waiting_points_due_gt40_with_timely_at_least_ED"]} of '
          f'{g["waiting_points"] - 4} | {g["ed_timely"]} |')
w('')
w('## 8 Capacity and R1-relevant refusals at the reported dues (distinct requests / keys lost to capacity; ED/WD/MR/MRF/WC)')
w('')
w('| Arm | law | scheme | capacity-refused requests | R1-relevant refused requests | keys lost to core capacity | reopening releases (to a FAILED task or timed-out booking) |')
w('|---|---|---|---|---|---|---|')
for arm in ARMS:
    for law in ['tail', 'bounded']:
        for scheme in SCHEMES:
            pop = R['populations'][f'{arm}/{law}/{scheme}']
            w(f'| {arm} | {law} | {scheme} | ' + '/'.join(str(pop[m]['capacity_refusal_requests']) for m in MODES) + ' | ' +
              '/'.join(str(pop[m]['r1_relevant_requests']) for m in MODES) + ' | ' +
              '/'.join(str(pop[m]['causes']['core_capacity']) for m in MODES) + ' | ' +
              '/'.join(f'{pop[m]["reopening_releases"]} ({pop[m]["reopening_release_kinds"].get("task_failed_or_timeout", 0)}+'
                       f'{pop[m]["reopening_release_kinds"].get("ordinary_failed_or_timeout", 0)})' for m in MODES) + ' |')
w('')
for kq in ['q1_tail', 'q2_bounded']:
    w(f'* {kq}: test cells that differ between reopening on and off (of {1 + 4 * len(GRID)}): ' +
      ', '.join(f'{k} {v["test_cells_differing_on_vs_off"]}' for k, v in R[kq].items()))
for k, v in R['q3_k'].items():
    w(f'* {k}: K without any account stop: {txt(v["K_values_without_any_account_stop"])}; K where the account never binds (no stop and no '
      f'capacity refusal): {txt(v["K_values_where_account_never_binds"])}.')
(OUTD / 'RESULTS_TABLE.md').write_text(_wording('\n'.join(L) + '\n'), newline='\n')
same = {n: (OUTD / n).read_bytes() == (ROOT / n).read_bytes() for n in ['RESULTS.json', 'RESULTS_TABLE.md']}
log(f'step5 {OUTD}/RESULTS.json '
    f'RESULTS_TABLE.md identical to stored: {same}')
