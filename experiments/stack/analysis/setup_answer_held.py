#!/usr/bin/env python3
"""The setup answer held back until after the booking's time-out (SETUPLATE): one row per run, from the stored runs.
Times in ms after UE1's booking time-out (UE2's key: ms from o).

    python -B analysis/setup_answer_held.py [--out results]

Rows: UE1's booking, TARGET_SETUP_PENDING, the time-out, the source context's command (REL_CMD_RECEIVED at
ebarxn-target-du), removal (CLEANUP_COMPLETE) and matched Complete (REL_COMPLETE_MATCHED), ORDINARY_RELEASE_DEFERRED,
the delivery of the held answer (TEST_SETUP_RESP_DELIVERED), TARGET_SETUP_ANSWER_LATE (note), TARGET_RELEASE_COMMANDED,
the target DU's CLEANUP_COMPLETE (t_rm, ebarxn-target-du2) and matched Complete, ORDINARY_RELEASED; UE2's reservation,
key confirmation and d; the differences permit - delivery and permit - t_rm; the outcome against the expected one
(testbed/oai/SCENARIOS.md).  Writes <out>/SETUP_ANSWER_HELD.md and setup_answer_held.jsonl.
"""
import gzip, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)")
TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
EVT = re.compile(r"(EBAR_[A-Z0-9_]+) event=([A-Za-z0-9_]+)")
KV = re.compile(r"(\w+)=([-\w.]+)")


def lns(ln):
    m = T_NS.search(ln or '')
    if m:
        return int(m.group(1))
    m = TS.match(ln or '')
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def evs(d, n):
    p = d / (n + '.log.gz')
    L = gzip.open(p, 'rt', encoding='utf-8', errors='replace').read().splitlines() if p.exists() else []
    out = []
    for ln in L:
        m = EVT.search(ln)
        if m:
            f = dict(KV.findall(ln)); f['_fam'], f['_ev'], f['_t'] = m.group(1), m.group(2), lns(ln); out.append(f)
    return out


def row(d, m):
    r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    out = {'tag': m['tag'], 'valid': m.get('status') == 'OK', 'error': (r.get('error') or '')[:120] or None}
    pin = r.get('UE1_pin') or {}
    if not pin.get('booked_line') or not pin.get('timeout_line'):
        out['note'] = 'no booked/timed-out pin'; return out
    bk = dict(KV.findall(pin['booked_line'])); ue1, op = bk.get('ue'), bk.get('operation')
    tb, to = lns(pin['booked_line']), lns(pin['timeout_line'])
    o = (r.get('obligation') or {}).get('exposure_ns_t_h'); end = (r.get('obligation') or {}).get('endpoint_deadline_ns')
    rel = lambda t: None if t is None else round((t - to) / 1e6, 1)
    cu = [e for e in evs(d, 'ebarxn-target-cucp') if e['_t'] and tb - 10**6 <= e['_t'] <= to + 6 * 10**9]
    f = lambda name, pred=lambda e: True: next((e for e in cu if e['_ev'] == name and pred(e)), None)
    mine = lambda e: e.get('ue') == ue1
    tracked = f('ORDINARY_RELEASE_COMMAND_TRACKED', mine)
    src_du = tracked.get('du_ue') if tracked else None                     # decimal (CU)
    late = f('TARGET_SETUP_ANSWER_LATE', mine)
    tgt_du = late.get('du_ue') if late else None
    # the DU logs du_ue as four hex digits (zero-padded, e.g. 0e01); the CU logs it in decimal.  The same format as
    # driver/endpoints.py ('%04x').
    hx = lambda v: '%04x' % int(v) if v and v.isdigit() else None
    du1 = [e for e in evs(d, 'ebarxn-target-du') if e['_t'] and e['_t'] >= to and hx(src_du) and (e.get('du_ue') or '').lower() == hx(src_du)]
    du2 = [e for e in evs(d, 'ebarxn-target-du2') if e['_t'] and e['_t'] >= to and hx(tgt_du) and (e.get('du_ue') or '').lower() == hx(tgt_du)]
    g = lambda L, name: next((e for e in L if e['_ev'] == name), None)
    mt = lambda du: f('REL_COMPLETE_MATCHED', lambda e: e.get('cu_ue') == ue1 and du is not None and e.get('du_ue') == du)
    orl = f('ORDINARY_RELEASED', lambda e: mine(e) and e.get('operation') == op)
    dlv = f('TEST_SETUP_RESP_DELIVERED', lambda e: e.get('cu_ue') == ue1)
    t_rm = (g(du2, 'CLEANUP_COMPLETE') or {}).get('_t')
    res = r.get('reservation') or {}; kc = r.get('key_confirmed') or {}
    out.update(timeout_ms_after_o=round((to - o) / 1e6, 1) if o else None, booked=rel(tb),
               target_setup_pending=rel((f('TARGET_SETUP_PENDING', mine) or {}).get('_t')),
               source_cmd_received=rel((g(du1, 'REL_CMD_RECEIVED') or {}).get('_t')),
               source_cleanup_complete=rel((g(du1, 'CLEANUP_COMPLETE') or {}).get('_t')),
               source_complete_matched=rel((mt(src_du) or {}).get('_t')),
               release_deferred=rel((f('ORDINARY_RELEASE_DEFERRED', mine) or {}).get('_t')),
               answer_delivered=rel((dlv or {}).get('_t')),
               answer_late=rel((late or {}).get('_t')), answer_late_note=(late or {}).get('note'),
               target_release_commanded=rel((f('TARGET_RELEASE_COMMANDED', mine) or {}).get('_t')),
               target_cmd_rrc_container=(g(du2, 'REL_CMD_RECEIVED') or {}).get('rrc_container'),
               t_rm=rel(t_rm), target_complete_matched=rel((mt(tgt_du) or {}).get('_t')),
               ordinary_released=rel((orl or {}).get('_t')), released_reason=(orl or {}).get('reason'),
               ue2_reservation=(res.get('event') or '') + ('' if res.get('event') == 'ARMED' else f" code {res.get('code')}"),
               ue2_key_confirmed_ms=kc.get('ms_from_t_h'), d_ms=round((end - o) / 1e6, 1) if end and o else None,
               ue2_key_by_d=kc.get('confirmed_by_endpoint'))
    pr = out['ordinary_released']
    out['permit_minus_delivery'] = round(pr - out['answer_delivered'], 1) if pr is not None and out['answer_delivered'] is not None else None
    out['permit_minus_t_rm'] = round(pr - out['t_rm'], 1) if pr is not None and out['t_rm'] is not None else None
    if out['valid']:
        need = [out['t_rm'], out['source_complete_matched'], out['target_complete_matched'], out['source_cleanup_complete']]
        ok = (pr is not None and out['answer_delivered'] is not None and pr > out['answer_delivered'] and late is not None
              and None not in need and pr >= max(need) and res.get('event') == 'ARMED' and bool(kc.get('confirmed_by_endpoint')))
        out['as_expected'] = bool(ok)
    return out


def main():
    out = HERE.parent / RUNS.arg('--out', 'results'); out.mkdir(parents=True, exist_ok=True)
    rows = [row(m['run_dir'], m) for m in RUNS.records(dirs=('stack',), series=('setup_answer_held',), scenarios=('SETUPLATE',))]
    cols = [('run', 'Run'), ('booked', 'UE1 booked'), ('source_cmd_received', 'Source DU: command received'),
            ('source_complete_matched', 'Source Complete matched'), ('answer_delivered', 'Answer delivered'),
            ('late', 'Taken as late (note)'), ('target_release_commanded', 'Target release commanded'),
            ('t_rm', 'Target context removed (t_rm)'), ('ordinary_released', 'Permit returned'),
            ('permit_minus_delivery', 'Permit − answer'), ('permit_minus_t_rm', 'Permit − t_rm'),
            ('ue2_reservation', "UE2's reservation"), ('ue2_key_confirmed_ms', "UE2's key confirmed (ms from o)")]
    v = [r for r in rows if r.get('valid')]
    view = [{**r, 'run': f"`{r['tag']}`", 'late': '–' if r.get('answer_late') is None else f"{r['answer_late']} ({r.get('answer_late_note') or '–'})"} for r in rows]
    dd = sorted({r.get('d_ms') for r in rows if r.get('d_ms') is not None})
    md = ['# Setup answer of the handover target held back until after the time-out (SETUPLATE, K = 1)', '',
          "Times in ms after UE1's booking time-out; UE2's key in ms from o" + (f" (d = o + {dd[0]} ms)" if len(dd) == 1 else "")
          + f". Outcome as expected (testbed/oai/SCENARIOS.md) in {sum(1 for r in v if r.get('as_expected'))} of {len(v)} runs. "
          "The time-out after o, TARGET_SETUP_PENDING, the source context's removal, the deferred release, the target DU's "
          "command and matched Complete of each run: `setup_answer_held.jsonl`.",
          '', '| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
    md += ['| ' + ' | '.join('–' if r.get(c) is None else str(r.get(c)) for c, _ in cols) + ' |' for r in view]
    (out / 'SETUP_ANSWER_HELD.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    with open(out / 'setup_answer_held.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    print('\n'.join(md))


if __name__ == '__main__':
    main()
