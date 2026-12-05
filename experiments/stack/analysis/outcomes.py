#!/usr/bin/env python3
"""The outcome of every run of experiments/stack, stack_directed and stack_variants against the outcome expected for
its scenario (testbed/oai/SCENARIOS.md), from the result files the other scripts write.

    python -B analysis/outcomes.py [--out results]      -> <out>/OUTCOMES.md, <out>/outcomes.jsonl

Reads   stack/results/runs.jsonl (`outcome_as_designed`, main series), stack/results/further_series.jsonl,
        stack/results/setup_answer_held.jsonl, stack/results/no_takeover.jsonl, stack/results/replanning.jsonl,
        stack_directed/results/runs.jsonl,
        stack_variants/results/source_complete_only.jsonl, and the runs of the series `variants` (variants_check.py).
Run the analysis of stack_directed and stack_variants first.
"""
import collections, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402
sys.path.insert(0, str(RUNS.EXP / 'stack_variants' / 'analysis'))
import variants_check as VC                                           # noqa: E402


def jl(p):
    return {json.loads(x)['tag']: json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()} if p.exists() else {}


R = RUNS.EXP
main_rows = jl(R / 'stack' / 'results' / 'runs.jsonl')
further = jl(R / 'stack' / 'results' / 'further_series.jsonl')
setup = jl(R / 'stack' / 'results' / 'setup_answer_held.jsonl')
notake = jl(R / 'stack' / 'results' / 'no_takeover.jsonl')
replan = jl(R / 'stack' / 'results' / 'replanning.jsonl')
dirr = jl(R / 'stack_directed' / 'results' / 'runs.jsonl')
src = jl(R / 'stack_variants' / 'results' / 'source_complete_only.jsonl')
rows = []
for m in RUNS.records():
    s, sc, img = m['series'], m['scenario'], m['image']
    if s == 'main':
        r = main_rows.get(m['tag'], {})
        ok = bool(r.get('outcome_as_designed'))
        shows = (f"{r.get('reservation')}; executor {r.get('executor')}; syncs {r.get('sync_kinds')}; key {r.get('t_key_confirmed_ms')}; "
                 f"settled {r.get('settled_by')}; admission {r.get('admission_probe')}; e1 {r.get('e1_designed')}; "
                 f"failed checks {r.get('checks_failed') or '-'}")
    elif s in ('refresh_offered_again', 'deadline_15s'):
        r = further.get(m['tag'], {})
        ok = bool(r.get('as_expected')); shows = r.get('not_as_expected_because') or 'as expected'
    elif s == 'directed':
        r = dirr.get(m['tag'], {}); kc = r.get('t_key_confirmed_ms') is not None
        want = 'drb_not_modified' if 'T6' in sc else 'drb_failed'
        ok = kc if img == 'CUUP_ORIGINAL_ANSWER' else ((not kc) and want in str(r.get('e1_designed') or '')
                                                       and r.get('failed_after_deadline_ms') is not None)
        shows = f"key {r.get('t_key_confirmed_ms')}; e1 {r.get('e1_designed')}; failed after d {r.get('failed_after_deadline_ms')}"
    elif s == 'variants':
        v = VC.row(m['run_dir'], m); res = str(v.get('reservation')); kc = v.get('key_confirmed_ms') is not None
        if sc == 'NONCOMPLETE':
            ok = res == 'ARMED' and kc; why = 'reservation admitted, key confirmed'
        elif sc == 'HELD' and img == 'NO_REQUEST_CHECK':      # refused; the holder of a reused number is released late
            ok = res.startswith('INSTALL_REJECTED code 5') and (bool(v.get('ue2_rrc_release_ms')) == bool(v.get('ue2_has_ue1_number')))
            why = 'refused (capacity); RRC Release of UE2 exactly when it holds UE1\'s former number'
        elif sc == 'HELD' and img == 'PERMIT_AT_TIMEOUT':     # accepted, permit at the time-out while the source is present
            ok = res == 'ARMED' and kc and v.get('abl_permit_returned_ms') is not None
            why = 'reservation admitted, key confirmed, permit returned at the time-out'
        elif sc == 'NONCOMPLETE2_DELAY' and img == 'BOOKINGS_BY_F1_ID':
            ok = (res.startswith('INSTALL_REJECTED code 6') if v.get('ue2_has_ue1_number') else (res == 'ARMED' and kc))
            why = 'refused (code 6) when UE2 holds UE1\'s number, admitted otherwise'
        elif sc == 'NONCOMPLETE2_DELAY':
            ok = res == 'ARMED' and kc; why = 'reservation admitted and key confirmed'
        else:
            ok = False; why = 'no expected outcome'
        if sc == 'NONCOMPLETE2_DELAY':
            ok = ok and v.get('released_reason') == 'release_complete_late' and (v.get('ordinary_released_ms') or -1e9) > (v.get('timeout_ms') or 0) + 800
            why += '; the delayed Complete settles UE1\'s booking'
        shows = (f"{why} | measured: reservation {res}, key {v.get('key_confirmed_ms')}, number reused {v.get('ue2_has_ue1_number')}, "
                 f"UE2 RRC Release {v.get('ue2_rrc_release_ms')}, permit {v.get('permit_returned_ms')}")
    elif s == 'source_complete_only':
        r = src.get(m['tag'], {})
        ok = bool(r.get('as_expected')); shows = f"permit - t_rm {r.get('permit_minus_t_rm')}; t_book - t_rm {r.get('t_book_minus_t_rm')}"
    elif s == 'setup_answer_held':
        r = setup.get(m['tag'], {})
        ok = bool(r.get('as_expected'))
        shows = f"permit - delivery {r.get('permit_minus_delivery')}; permit - t_rm {r.get('permit_minus_t_rm')}; UE2 {r.get('ue2_reservation')}"
    elif s == 'no_takeover':
        r = notake.get(m['tag'], {})
        ok = bool(r.get('as_expected'))
        shows = (f"moves {r.get('n_relocations')}; executor {r.get('executor')}; key {r.get('t_key_confirmed_ms')}; "
                 f"missing {r.get('must_missing')}; not allowed {r.get('must_not_present')}")
    elif s == 'replanning':
        r = replan.get(m['tag'], {})
        ok = bool(r.get('as_expected'))
        shows = (f"UE1 first answer {r.get('ue1_first_answer')}; re-planned {r.get('replanned_old_ms')}->{r.get('replanned_new_ms')}; "
                 f"authorized {r.get('fallback_ms')}; key {r.get('key_ms')}; not allowed {r.get('must_not_present')}")
    else:
        ok = False; shows = 'unknown series'
    rows.append(dict(directory=m['directory'], series=s, scenario=sc, tag=m['tag'], image=img, expected=bool(ok), shows=shows))
out = HERE.parent / RUNS.arg('--out', 'results'); out.mkdir(exist_ok=True)
with open(out / 'outcomes.jsonl', 'w', encoding='utf-8') as fh:
    for r in rows:
        fh.write(json.dumps(r) + '\n')
grp = collections.OrderedDict()
for r in rows:
    grp.setdefault((r['directory'], r['series'], r['scenario'], r['image']), []).append(r)
md = ['# Outcome of every run against the expected outcome of its scenario', '',
      f"Runs: {len(rows)} (" + ', '.join(f"{d} {sum(1 for r in rows if r['directory'] == d)}" for d in RUNS.DIRS) + ').', '',
      '| directory | series | scenario | build | runs | outcome as expected |', '|---|---|---|---|---|---|']
md += [f"| {d} | {s} | {sc} | {im} | {len(v)} | {sum(r['expected'] for r in v)} |" for (d, s, sc, im), v in grp.items()]
bad = [r for r in rows if not r['expected']]
md += ['', f'Runs whose outcome is not the expected one: {len(bad)}', '']
md += [f"- `{r['tag']}` ({r['series']}, {r['image']}): {r['shows']}" for r in bad]
(out / 'OUTCOMES.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
print('\n'.join(md))
