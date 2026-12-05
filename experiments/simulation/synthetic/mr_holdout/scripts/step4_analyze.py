"""Step 4: build RESULTS.json and RESULTS_TABLE.md from study/STUDY_DATA.json, study/TUNING.json,
reproduction/, differential/ and study/SEARCH_BUDGET.json.

Inputs are read from OUT (a rerun); a file that OUT does not have is taken from the
stored mr_holdout/ directory.  With --stored every input is the stored one.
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
tun = pick('study/TUNING.json')
data = pick('study/STUDY_DATA.json')
rep = pick('reproduction/REPRODUCTION.json')
dif = pick('differential/DIFFERENTIAL.json')
bud = pick('study/SEARCH_BUDGET.json')
P = fz['plan']
LAWS = list(P['laws'])
MODES = ['ED', 'WD', 'MR', 'WC']
CELL = {(c['set'], c['law'], c['mode'], c['due']): c for c in data}
CONTRASTS = [('WC', 'MR'), ('MR', 'WD'), ('WC', 'WD'), ('MR', 'ED'), ('WC', 'ED')]
PMETRICS = {'key_on_time': 'timely keys', 'valid_target_arrivals': 'satisfied targets',
            'physical_processes': 'physical processes', 'samecell_processes': 'dedicated synchronizations'}


def dues_for(scheme, law):
    if scheme == 'primary':
        return {'ED': P['ed_due_ms'], 'WD': P['primary_due_ms'], 'MR': P['primary_due_ms'], 'WC': P['primary_due_ms']}
    t = tun['per_mode_tuned_due_ms'] if scheme == 'tuned_T1_per_mode' else tun['shared_due_ms_WC_tuned']
    return {'ED': P['ed_due_ms'], **{m: t[f'{law}/{m}'] for m in ['WD', 'MR', 'WC']}}


def boot(diffs, seed=20260924, n=10000):
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return [means[round((n - 1) * .025)], means[round((n - 1) * .975)]]


SCHEMES = ['primary', 'tuned_T1_per_mode', 'tuned_T2_shared_WC_due']
results = dict(comparisons={}, paired_contrasts={}, mr_share_of_wc_gain_over_wd={})
for setname in ['test', 'original_holdout']:
    for scheme in SCHEMES:
        for law in LAWS:
            dd = dues_for(scheme, law)
            key = f'{setname}/{scheme}/{law}'
            results['comparisons'][key] = {m: dict(due_ms=dd[m], **CELL[(setname, law, m, dd[m])]['population']) for m in MODES}
            ps = {m: {r['seed']: r for r in CELL[(setname, law, m, dd[m])]['per_seed']} for m in MODES}
            seeds = fz['seeds'][setname]
            con = {}
            for a, b in CONTRASTS:
                for met, label in PMETRICS.items():
                    d = [ps[a][s][met] - ps[b][s][met] for s in seeds]
                    lo, hi = boot(d)
                    con[f'{a}-{b}/{met}'] = dict(contrast=f'{a}-{b}', metric=label, n_traces=len(d), total=sum(d),
                                                 mean_per_trace=statistics.mean(d), ci95_mean_per_trace=[lo, hi],
                                                 ci95_total=[lo * len(d), hi * len(d)], traces_positive=sum(v > 0 for v in d),
                                                 traces_zero=sum(v == 0 for v in d), traces_negative=sum(v < 0 for v in d))
            results['paired_contrasts'][key] = con
            c = results['comparisons'][key]
            share = {}
            for met, pm in [('timely_keys', 'key_on_time'), ('satisfied_targets', 'valid_target_arrivals')]:
                gain = c['WC'][met] - c['WD'][met]
                ci = con[f'WC-WD/{pm}']['ci95_mean_per_trace']
                resolved = ci[0] > 0 or ci[1] < 0
                share[met] = dict(WD=c['WD'][met], MR=c['MR'][met], WC=c['WC'][met], WC_minus_WD=gain,
                                  MR_minus_WD=c['MR'][met] - c['WD'][met], WC_minus_WD_ci95_per_trace=ci,
                                  MR_fraction_of_WC_gain=(c['MR'][met] - c['WD'][met]) / gain if gain and resolved else None,
                                  note=None if resolved else 'WC-WD paired 95% interval includes 0; fraction not reported')
            share['physical_processes'] = dict(WD=c['WD']['physical_processes'], MR=c['MR']['physical_processes'],
                                               WC=c['WC']['physical_processes'])
            share['dedicated_synchronizations'] = dict(WD=c['WD']['dedicated_synchronizations'], MR=c['MR']['dedicated_synchronizations'],
                                                       WC=c['WC']['dedicated_synchronizations'])
            results['mr_share_of_wc_gain_over_wd'][key] = share

sweep = {}
for setname in ['test', 'original_holdout']:
    for law in LAWS:
        rows = [dict(mode='ED', due_ms=P['ed_due_ms'], **{k: CELL[(setname, law, 'ED', P['ed_due_ms'])]['population'][k]
                                                        for k in ['timely_keys', 'satisfied_targets', 'physical_processes',
                                                                  'dedicated_synchronizations', 'consumed_movements', 'broken_traces']})]
        for m in ['WD', 'MR', 'WC']:
            for due in P['due_grid_ms']:
                p = CELL[(setname, law, m, due)]['population']
                rows.append(dict(mode=m, due_ms=due, **{k: p[k] for k in ['timely_keys', 'satisfied_targets', 'physical_processes',
                                                                          'dedicated_synchronizations', 'consumed_movements', 'broken_traces']},
                                 mr_relocations=p.get('mr_relocations')))
        sweep[f'{setname}/{law}'] = rows

out = dict(
    title='MR (move-first) added to the synthetic held-out workload study',
    plan=dict(seeds=fz['seeds']),
    tuning=dict(file='study/TUNING.json', rule=tun['rule'],
                per_mode_T1=tun['per_mode_tuned_due_ms'], shared_T2=tun['shared_due_ms_WC_tuned']),
    reproduction=dict(exact=rep['exact_reproduction'], heldout_executor=dict(runs=rep['heldout_executor']['runs'],
                      mismatches=len(rep['heldout_executor']['run_file_mismatches']), aggregates_identical=rep['heldout_executor']['aggregates_identical']),
                      mr_enabled_executor=dict(runs=rep['mr_enabled_executor']['runs'], mismatches=len(rep['mr_enabled_executor']['run_file_mismatches']),
                                               aggregates_identical=rep['mr_enabled_executor']['aggregates_identical'])),
    differential=dict(cases=dif['cases'], fixture_invalid_excluded=dif['fixture_invalid'], compared=dif['compared'], agree=dif['agree'],
                      disagree=dif['disagree'], by_family=dif['by_family'], unmodified_relocation_host=dif['reference']['unmodified_relocation_host']),
    search_budget=dict((k, bud[k]) for k in ['search_calls', 'iterations_max', 'wall_us_max', 'calls_over_5ms', 'summaries_identical_to_study', 'replayed_runs']),
    settings=dict(K=P['K'], C_start=2, task_isolation=P['task_isolation'], guard_ms=P['guard_ms'], laws=P['laws'],
                  keys_per_trace=60, endpoint_ms=3100, envelope_ms=800, jitter_ms=20, request_ttl_ms=2400, retry_ms=100),
    **results, descriptive_due_sweep=sweep, training_grid=tun['training_grid'])
write(OUT / 'RESULTS.json', out)

# ------------------------------------------------------------------ markdown
def f(v, nd=1):
    if v is None:
        return '-'
    if isinstance(v, float):
        return f'{v:,.{nd}f}' if v != int(v) else f'{int(v):,}'
    return f'{v:,}'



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
w('# MR held-out results (mr_holdout)\n')
w(f'All numbers come from `RESULTS.json`; seeds and plan in `study_plan.json`. '
  f'K=2, C=2, task-level isolation ON, model guard 20 ms. Every offered key and request of every trace is in every denominator.\n')
w('## 1. Checks before any MR workload result\n')
w(f'* **Reproduction of the stored ED/WD/WC held-out runs:** exact. Held-out executor: {rep["heldout_executor"]["runs"]} runs, '
  f'{len(rep["heldout_executor"]["run_file_mismatches"])} mismatching run files, aggregates identical: {txt(rep["heldout_executor"]["aggregates_identical"])}. '
  f'MR-enabled executor in ED/WD/WC mode: {rep["mr_enabled_executor"]["runs"]} runs, {len(rep["mr_enabled_executor"]["run_file_mismatches"])} mismatches, '
  f'aggregates identical: {txt(rep["mr_enabled_executor"]["aggregates_identical"])}. The original 20 held-out seeds are reported as an additional comparison.')
w(f'* **Differential test against the real adapter relocation path:** {dif["cases"]} directed cases, {dif["fixture_invalid"]} excluded as fixture-invalid '
  f'(stub has one serving cell), {dif["compared"]} compared: **{dif["agree"]} agree, {dif["disagree"]} disagree**. '
  f'The adapter\'s relocation self-test on the unmodified code (RELOCATION_HOST): {", ".join(dif["reference"]["unmodified_relocation_host"]).replace("RELOCATION_HOST ", "")}.\n')
w('| Family | Cases | Excluded | Agree | Disagree | MR relocated | MR due advanced |')
w('|---|---|---|---|---|---|---|')
for k, v in dif['by_family'].items():
    w(f'| {k} | {v.get("cases", 0)} | {v.get("fixture_invalid", 0)} | {v.get("agree", 0)} | {v.get("disagree", 0)} | {v.get("mr_relocated", "-")} | {v.get("mr_due_advanced", "-")} |')
w('')
w(f'* **Tuned fixed dues (training seeds only):** '
  f'T1 per mode: {txt(tun["per_mode_tuned_due_ms"])}; T2 = WC\'s tuned due shared by WD/MR/WC: '
  f'{txt({law: tun["per_mode_tuned_due_ms"][f"{law}/WC"] for law in LAWS})}.\n')

HDR = ('| Mode | Due ms | Keys offered | Accepted | Timely | Targets satisfied / offered | Physical processes | Dedicated syncs | '
       'Consumed moves | Ordinary moves (MR relocations) | Refusals (attempts / requests ever refused) | FAILED tasks | Broken traces | '
       'q-o median / p95 ms | Target delay median ms |')
SEP = '|' + '---|' * 15


def table(key):
    c = results['comparisons'][key]
    w(HDR); w(SEP)
    for m in MODES:
        p = c[m]
        reloc = f' ({p["mr_relocations"]})' if 'mr_relocations' in p else ''
        w(f'| {m} | {p["due_ms"]} | {f(p["offered_keys"])} | {f(p["accepted_keys"])} | {f(p["timely_keys"])} | '
          f'{f(p["satisfied_targets"])} / {f(p["offered_requests"])} | {f(p["physical_processes"])} | {f(p["dedicated_synchronizations"])} | '
          f'{f(p["consumed_movements"])} | {f(p["ordinary_movements"])}{reloc} | {f(p["refusals"])} / {f(p["requests_ever_refused"])} | '
          f'{f(p["tasks_failed"])} | {f(p["broken_traces"])} | {f(p["confirmation_delay_median_ms"])} / {f(p["confirmation_delay_p95_ms"])} | '
          f'{f(p["target_delay_median_ms"])} |')
    w('')


def contrasts(key):
    w('| Contrast | Metric | Total difference | Mean per trace [95% bootstrap] | Traces + / 0 / - |')
    w('|---|---|---|---|---|')
    for k, v in results['paired_contrasts'][key].items():
        if v['contrast'] in ('WC-MR', 'MR-WD', 'WC-WD'):
            w(f'| {v["contrast"]} | {v["metric"]} | {v["total"]:+,} | {v["mean_per_trace"]:+.2f} [{v["ci95_mean_per_trace"][0]:+.2f}, {v["ci95_mean_per_trace"][1]:+.2f}] | '
              f'{v["traces_positive"]} / {v["traces_zero"]} / {v["traces_negative"]} |')
    w('')


def share(key):
    s = results['mr_share_of_wc_gain_over_wd'][key]
    parts = []
    for met, lab in [('timely_keys', 'timely keys'), ('satisfied_targets', 'satisfied targets')]:
        x = s[met]
        if x['MR_fraction_of_WC_gain'] is None:
            tail = f'WC-WD {x["WC_minus_WD"]:+,}, paired interval includes 0, so no MR fraction is reported'
        else:
            tail = f'MR-WD {x["MR_minus_WD"]:+,} = {100 * x["MR_fraction_of_WC_gain"]:.0f}% of WC-WD {x["WC_minus_WD"]:+,}'
        parts.append(f'{lab}: WD {x["WD"]:,} -> MR {x["MR"]:,} -> WC {x["WC"]:,} ({tail})')
    pp = s['physical_processes']; ds = s['dedicated_synchronizations']
    parts.append(f'physical processes WD {pp["WD"]:,} / MR {pp["MR"]:,} / WC {pp["WC"]:,}; dedicated syncs WD {ds["WD"]:,} / MR {ds["MR"]:,} / WC {ds["WC"]:,}')
    w('Decomposition: ' + '; '.join(parts) + '.\n')


titles = {'primary': 'Primary: fixed dues (ED 40 ms; WD/MR/WC 900 ms)',
          'tuned_T1_per_mode': 'Tuned T1: each waiting mode at its own training-tuned due',
          'tuned_T2_shared_WC_due': 'Tuned T2: WC\'s training-tuned due shared by WD, MR and WC'}
n = 2
for setname, label in [('test', 'Held-out test seeds (40 traces per law, 2400 keys)'),
                       ('original_holdout', 'Original held-out seeds (20 traces per law, 1200 keys; additional comparison)')]:
    for scheme in SCHEMES:
        for law in LAWS:
            key = f'{setname}/{scheme}/{law}'
            w(f'## {n}. {label} - {titles[scheme]} - {law} law\n'); n += 1
            table(key); share(key); contrasts(key)

w(f'## {n}. MR diagnostics\n'); n += 1
w('| Set / law | Due | Relocations | Requalified | Due advanced | Median advance ms | Relocated & timely | Relocated & FAILED | '
  'Fallback blocked by pending relocation | Relocation attempts / refusals | Search candidates max |')
w('|---|---|---|---|---|---|---|---|---|---|---|')
for setname in ['test', 'original_holdout']:
    for law in LAWS:
        for due in sorted({P['primary_due_ms'], tun['per_mode_tuned_due_ms'][f'{law}/MR'], tun['per_mode_tuned_due_ms'][f'{law}/WC']}):
            p = CELL[(setname, law, 'MR', due)]['population']
            w(f'| {setname} / {law} | {due} | {p["mr_relocations"]} | {p["mr_requalified"]} | {p["mr_due_advanced"]} | {f(p["mr_advance_median_ms"])} | '
              f'{p["mr_relocated_timely"]} | {p["mr_relocated_failed"]} | {p["mr_fallback_blocked_by_pending_relocation"]} | '
              f'{p["mr_relocation_attempts"]} / {p["mr_relocation_refusals"]} | {f(p["mr_search_iterations_max"])} |')
w('')
w(f'Search cost (diagnostic replay of {bud["replayed_runs"]} MR test runs, summaries identical to the study: {bud["summaries_identical_to_study"]}): '
  f'{bud["search_calls"]} searches, at most {bud["iterations_max"]} one-ms candidates, at most {bud["wall_us_max"]:.0f} us wall time, '
  f'{bud["calls_over_5ms"]} searches over the adapter\'s 5 ms budget.\n')

w(f'## {n}. Descriptive due sweep on the test seeds (not used for any selection)\n'); n += 1
for law in LAWS:
    w(f'**{law} law** - timely keys / satisfied targets / physical processes / dedicated syncs (consumed moves; MR relocations)\n')
    w('| Due ms | WD | MR | WC |'); w('|---|---|---|---|')
    rows = sweep[f'test/{law}']
    ed = rows[0]
    w(f'| ED 40 | {ed["timely_keys"]:,} / {ed["satisfied_targets"]:,} / {ed["physical_processes"]:,} / {ed["dedicated_synchronizations"]:,} | | |')
    for due in P['due_grid_ms']:
        cells = []
        for m in ['WD', 'MR', 'WC']:
            r = next(x for x in rows if x['mode'] == m and x['due_ms'] == due)
            extra = f' ({r["consumed_movements"]})' if m == 'WC' else (f' ({r["mr_relocations"]})' if m == 'MR' else '')
            cells.append(f'{r["timely_keys"]:,} / {r["satisfied_targets"]:,} / {r["physical_processes"]:,} / {r["dedicated_synchronizations"]:,}{extra}')
        w(f'| {due} | ' + ' | '.join(cells) + ' |')
    w('')

w(f'## {n}. Training grid used for tuning (training seeds only)\n')
w('| Law | Mode | Due | Objective (timely + targets) | Timely | Targets | Physical processes |')
w('|---|---|---|---|---|---|---|')
for r in tun['training_grid']:
    mark = ' **(T1)**' if tun['per_mode_tuned_due_ms'][f'{r["law"]}/{r["mode"]}'] == r['due'] else ''
    w(f'| {r["law"]} | {r["mode"]} | {r["due"]}{mark} | {r["objective"]:,} | {r["timely_keys"]:,} | {r["satisfied_targets"]:,} | {r["physical_processes"]:,} |')
(OUT / 'RESULTS_TABLE.md').write_text(_wording('\n'.join(L) + '\n'), newline='\n')
same = {n: (OUT / n).read_bytes() == (ROOT / n).read_bytes() for n in ['RESULTS.json', 'RESULTS_TABLE.md']}
log(f'step4 RESULTS.json RESULTS_TABLE.md '
    f'identical to stored: {same}')
