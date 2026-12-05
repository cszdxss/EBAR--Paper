#!/usr/bin/env python3
"""The series `source_complete_only`: NONCOMPLETE and GAP on the build that returns the permit on the source DU's
Release Complete alone, and GAP on the evaluated build; per run, from the stored logs.

    python -B analysis/source_complete_only.py [--out results]

Per run (ms after UE1's booking time-out): permit return (ORDINARY_RELEASED of UE1's booking), the matched Release
Complete of the source and of the target context, CLEANUP_COMPLETE at the source DU (ebarxn-target-du) and at the
target DU (ebarxn-target-du2, = t_rm), in GAP t_book (ORDINARY_BOOKED of UE2) and UE2's refused requests; the
differences permit - t_rm and t_book - t_rm; the outcome against the expected one (testbed/oai/SCENARIOS.md:
SOURCE_COMPLETE_ONLY: permit before t_rm, in GAP t_book < t_rm; EVAL: permit after both removals and both matched
Completes, in GAP t_book > t_rm).  Writes <out>/SOURCE_COMPLETE_ONLY.md and source_complete_only.jsonl.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'stack' / 'analysis'))
import runs as RUNS                                                   # noqa: E402
import release_check as RC                                            # noqa: E402

KV = re.compile(r"(\w+)=([-\w.]+)")


def row(d, m):
    r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    gp = r.get('gap')
    if gp is not None:            # GAP: UE1's pin comes after UE2's refresh; give release_check the same three lines
        r = dict(r, UE1_pin={'booked_line': gp.get('ue1_booked_line'), 'timeout_line': gp.get('ue1_timeout_line'),
                             'ignore_ho_line': gp.get('ue1_ignore_ho_line')})
    x = RC.check(d, m, r)
    on_variant = m.get('image') == 'SOURCE_COMPLETE_ONLY'
    x['arm'] = ('SOURCE_COMPLETE_ONLY ' if on_variant else 'EVAL ') + m['scenario']
    x['valid'] = m.get('status') == 'OK'
    to = RC.lns((r.get('UE1_pin') or {}).get('timeout_line') or '')
    b2 = (gp or {}).get('ue2_booked_line')
    x['t_book'] = round((RC.lns(b2) - to) / 1e6, 1) if b2 and to else None
    x['ue2_refused_before_booking'] = (len([a for a in (gp or {}).get('answers') or [] if 'REFUSED' in a or 'DEFERRED' in a])
                                       if gp is not None else None)
    t_rm = x.get('target_cleanup_complete')
    x['t_rm'] = t_rm
    x['permit_minus_t_rm'] = round(x['ordinary_released'] - t_rm, 1) if x.get('ordinary_released') is not None and t_rm is not None else None
    x['t_book_minus_t_rm'] = round(x['t_book'] - t_rm, 1) if x['t_book'] is not None and t_rm is not None else None
    if x['valid']:
        if on_variant:
            ok = x['permit_minus_t_rm'] is not None and x['permit_minus_t_rm'] < 0
            if gp is not None:
                ok = ok and x['t_book_minus_t_rm'] is not None and x['t_book_minus_t_rm'] < 0
        else:
            ok = x.get('permit_after_both_contexts') == 'yes'
            if gp is not None:
                ok = ok and x['t_book_minus_t_rm'] is not None and x['t_book_minus_t_rm'] > 0
        x['as_expected'] = bool(ok)
    return x


def main():
    out = HERE.parent / RUNS.arg('--out', 'results'); out.mkdir(parents=True, exist_ok=True)
    rows = [row(m['run_dir'], m) for m in RUNS.records(dirs=('stack_variants',), series=('source_complete_only',),
                                                       scenarios=('NONCOMPLETE', 'GAP'))]
    cols = [('arm', 'Arm'), ('run', 'Run'), ('source_cleanup_complete', 'Source context removed'), ('ordinary_released', 'Permit returned'),
            ('t_rm', 'Target context removed (t_rm)'), ('permit_minus_t_rm', 'Permit − t_rm'), ('t_book', 'UE2 booked (t_book)'),
            ('t_book_minus_t_rm', 't_book − t_rm'), ('ue2_refused_before_booking', "UE2's requests refused before the booking")]
    arms = ('SOURCE_COMPLETE_ONLY NONCOMPLETE', 'SOURCE_COMPLETE_ONLY GAP', 'EVAL GAP')
    v = [r for r in rows if r.get('valid')]
    md = ['# Permit on the source DU\'s Release Complete alone, and the evaluated build', '',
          'ms after UE1\'s booking time-out; t_rm = CLEANUP_COMPLETE of UE1\'s handover context at ebarxn-target-du2. '
          f"Outcome as expected (testbed/oai/SCENARIOS.md) in {sum(1 for r in v if r.get('as_expected'))} of {len(v)} runs. "
          'The matched Release Completes, the deferred release, the RRC container of the target DU\'s command and UE1\'s RRC '
          'Release of each run: `source_complete_only.jsonl`.', '',
          '| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
    for r in sorted(rows, key=lambda r: (arms.index(r['arm']) if r.get('arm') in arms else 9, r['tag'])):
        x = {**r, 'run': f"`{r['tag']}`"}
        md.append('| ' + ' | '.join('–' if x.get(c) is None else str(x.get(c)) for c, _ in cols) + ' |')
    (out / 'SOURCE_COMPLETE_ONLY.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    with open(out / 'source_complete_only.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    print('\n'.join(md[:6]))


if __name__ == '__main__':
    main()
