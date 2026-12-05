"""Second-stack runs (scenarios S2_*): one flat row per run and the Markdown section of the campaign summary.

    summarize(run_dir, manifest_entry) -> dict      run_dir: runs/<tag>/ with result.json (testbed/ocudu/collect.py)
    table(rows) -> list[str]                        Markdown lines, one table, a column per scenario
    section(rows) -> list[str]                      Markdown lines, one table per scenario

A run is counted when its procedure completed (status OK). Designed outcomes are reported as "n of N" over the
counted runs.
"""
import json
from pathlib import Path
from statistics import median

DESIGN = {
    'S2_A': dict(text='switch off: handover to the other cell (PCI 2), the stack\'s own key rule',
                 derivation='horizontal', target_pci=2, branch=None),
    'S2_B': dict(text='switch on: key change in the serving cell (intra-cell handover, PCI 1)',
                 derivation='vertical', target_pci=1, branch=None),
    'S2_C': dict(text='switch on: the handover to the other cell (PCI 2) carries the key change',
                 derivation='vertical', target_pci=2, branch=None),
    'S2_EC': dict(text='external controller, due time 30 s: handover to PCI 2 before the due time',
                  derivation='vertical', target_pci=2, branch='carried'),
    'S2_EB': dict(text='external controller, due time 8 s: no handover, the due time is reached first',
                  derivation='vertical', target_pci=1, branch='dedicated'),
}
PLAN_FIELDS = ('plan', 'plan_line', 'attempt', 'start_utc', 'end_utc', 'options', 'driver_rc')
TIMES = (('target_routine_ms', 'target routine, from the handover trigger at the CU (ms)'),
         ('modification_response_ms', 'UE Context Modification Response of the target, from the trigger (ms)'),
         ('source_release_complete_ms', 'UE Context Release Complete of the source, from the trigger (ms)'),
         ('echo_gap_ho_ms', 'largest gap between echo replies around the handover (ms)'))


def summarize(run_dir: Path, manifest_entry: dict) -> dict:
    run_dir = Path(run_dir)
    try:
        res = json.loads((run_dir / 'result.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        res = {}
    scen = manifest_entry.get('scenario') or res.get('scenario')
    row = {'tag': manifest_entry.get('tag') or res.get('tag') or run_dir.name, 'scenario': scen,
           'label': manifest_entry.get('label')}
    row.update({k: manifest_entry.get(k) for k in PLAN_FIELDS})
    row['status'] = res.get('status', manifest_entry.get('status') or 'NO_RESULT')
    row['error'] = res.get('error')
    row['counted'] = row['status'] == 'OK'
    row['not_counted_reason'] = '' if row['counted'] else 'status %s: %s' % (row['status'], str(row['error'])[:140])
    row['switch'] = res.get('switch')
    o = res.get('outcome', {})
    row.update(o)
    d = DESIGN.get(scen, {})
    psa = o.get('path_switch_ack_ncc')
    row['derivation_as_designed'] = (bool(d) and o.get('cu_derivation') == d['derivation'] == o.get('ue_derivation')
                                     and o.get('target_pci') == d['target_pci'])
    if d.get('derivation') == 'horizontal':
        want = lambda b, a: b is not None and a == b
    else:
        want = lambda b, a: psa is not None and b is not None and a == psa and a != b
    row['ncc_as_designed'] = (bool(d) and want(o.get('cu_ncc_before'), o.get('cu_ncc_after'))
                              and want(o.get('ue_ncc_before'), o.get('ue_ncc_after')))
    row['one_random_access'] = o.get('ho_random_accesses') == 1
    row['target_routine_succeeded'] = o.get('target_routine') == 'succeeded'
    row['branch_as_designed'] = (o.get('controller_branch') == d['branch']) if d.get('branch') else None
    return row


def _med(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return 'n/a'
    f = lambda v: ('%g' % round(v, 3))
    return '%s (%s to %s)' % (f(median(xs)), f(min(xs)), f(max(xs))) if len(xs) > 1 else f(xs[0])


def _ncc(r):
    return '%s to %s' % (r.get('cu_ncc_before'), r.get('cu_ncc_after'))


def table(rows: list) -> list:
    """One Markdown table: a column per scenario, a row per quantity (counted runs only)."""
    scens = [s for s in DESIGN if any(r.get('scenario') == s and r.get('counted') for r in rows)]
    ok = {s: [r for r in rows if r.get('scenario') == s and r.get('counted')] for s in scens}
    cnt = lambda key: ['%d of %d' % (sum(1 for r in ok[s] if r.get(key)), len(ok[s])) for s in scens]
    sec = lambda v: '%.3f' % v
    def med3(xs):
        xs = [x for x in xs if x is not None]
        return '%s (%s to %s)' % (sec(median(xs)), sec(min(xs)), sec(max(xs))) if xs else ''
    def ctl(f):
        return [f(s) if DESIGN[s].get('branch') else '' for s in scens]
    def branches(s):
        br = {}
        for r in ok[s]:
            br[r.get('controller_branch')] = br.get(r.get('controller_branch'), 0) + 1
        return ', '.join('%s %d of %d' % (b, c, len(ok[s])) for b, c in sorted(br.items(), key=str))
    body = [('runs', [str(len(ok[s])) for s in scens]),
            ('designed key derivation, target PCI', ['%s, %s' % (DESIGN[s]['derivation'], DESIGN[s]['target_pci']) for s in scens]),
            ("UE arrived over Xn before the scenario's handover", cnt('xn_arrival')),
            ('derivation as designed (CU and UE, target cell)', cnt('derivation_as_designed')),
            ('NCC change as designed (CU and UE)', cnt('ncc_as_designed')),
            ('NCC at the CU, before to after', [', '.join(sorted({_ncc(r) for r in ok[s]})) for s in scens]),
            ('key identifiers equal at CU and UE (before and after)', cnt('key_ids_equal')),
            ('one random access for the handover', cnt('one_random_access')),
            ('target routine succeeded', cnt('target_routine_succeeded'))]
    for k, label in TIMES:
        body.append((label.replace(', from the trigger (ms)', '').replace(', from the handover trigger at the CU (ms)', '').replace(' (ms)', ''),
                     [_med([r.get(k) for r in ok[s]]) for s in scens]))
    body += [('controller branch taken', ctl(branches)),
             ('designed branch', ctl(lambda s: '%s (%s)' % (DESIGN[s]['branch'], cnt('branch_as_designed')[scens.index(s)]))),
             ('controller decision after arming (s), median (range)', ctl(lambda s: med3([r.get('controller_decision_after_armed_s') for r in ok[s]]))),
             ('due time after arming (s)', ctl(lambda s: ', '.join(sorted({str(r.get('controller_due_in_s')) for r in ok[s]}))))]
    out = ['| | ' + ' | '.join('`%s`' % s for s in scens) + ' |', '|---|' + '---|' * len(scens)]
    out += ['| %s | %s |' % (name, ' | '.join(v)) for name, v in body]
    return out


def section(rows: list) -> list:
    out = ['## Second RAN implementation (OCUDU CU/DU, OpenAirInterface UE, Open5GS)', '']
    scens = [s for s in DESIGN if any(r.get('scenario') == s for r in rows)]
    scens += sorted({r.get('scenario') for r in rows if r.get('scenario') not in DESIGN and r.get('scenario')})
    if not scens:
        return out + ['No run.', '']
    for s in scens:
        rs = [r for r in rows if r.get('scenario') == s]
        ok = [r for r in rs if r.get('counted')]
        n = len(ok)
        cnt = lambda key: '%d of %d' % (sum(1 for r in ok if r.get(key)), n)
        d = DESIGN.get(s, {})
        out += ['### %s: %s' % (s, d.get('text', 'scenario without a design entry')), '',
                '| | |', '|---|---|',
                '| runs started / completed | %d / %d |' % (len(rs), n)]
        failed = [r for r in rs if not r.get('counted')]
        if failed:
            out.append('| not completed | %s |' % '; '.join('%s: %s' % (r['tag'], r.get('error') or r.get('status')) for r in failed))
        if d:
            out.append('| designed key derivation | %s, target PCI %s |' % (d['derivation'], d['target_pci']))
        out += ['| UE arrived at this gNB over Xn before the handover of the scenario | %s |' % cnt('xn_arrival'),
                '| derivation as designed (CU and UE, target cell) | %s |' % cnt('derivation_as_designed'),
                '| NCC change as designed (CU and UE) | %s |' % cnt('ncc_as_designed'),
                '| NCC at the CU, before to after | %s |' % ', '.join(sorted({_ncc(r) for r in ok})) if ok else '| NCC at the CU | n/a |',
                '| key identifiers equal at CU and UE (before and after) | %s |' % cnt('key_ids_equal'),
                '| one random access for the handover | %s |' % cnt('one_random_access'),
                '| target routine succeeded | %s |' % cnt('target_routine_succeeded')]
        for k, label in TIMES:
            out.append('| %s, median (range) | %s |' % (label, _med([r.get(k) for r in ok])))
        if d.get('branch'):
            br = {}
            for r in ok:
                br[r.get('controller_branch')] = br.get(r.get('controller_branch'), 0) + 1
            out += ['| controller branch taken | %s |' % (', '.join('%s %d of %d' % (b, c, n) for b, c in sorted(br.items(), key=str)) or 'n/a'),
                    '| designed branch | %s (%s) |' % (d['branch'], cnt('branch_as_designed')),
                    '| controller decision after arming (s), median (range) | %s |' % _med([r.get('controller_decision_after_armed_s') for r in ok]),
                    '| due time after arming (s) | %s |' % ', '.join(sorted({str(r.get('controller_due_in_s')) for r in ok}))]
        out.append('')
    return out
