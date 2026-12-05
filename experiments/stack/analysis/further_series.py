#!/usr/bin/env python3
"""Tables of two further series: the refused refresh offered again (RESUBMIT) and the four modes with a deadline of
15 s (LW_ED, LW_WD, LW_MR, LW_WC), from the stored runs only.

    python -B analysis/further_series.py [--out results]

Reads   plan.tsv (series refresh_offered_again and deadline_15s) and runs/<run id>/
Writes  <out>/REFRESH_OFFERED_AGAIN.md, <out>/DEADLINE_15S.md   one row per run
        <out>/further_series.jsonl                               every field of every run (emulator rate, d, d - B_svc,
                                                                 due + J, synchronization start times, ...)
The expected outcome of each scenario is the one in testbed/oai/SCENARIOS.md.
"""
import gzip, json, re, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                 # noqa: E402
try:
    import interruption as IU
except Exception:                                   # noqa: BLE001
    IU = None

T_NS = re.compile(r"\bt_ns=(\d+)")
TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
EVT = re.compile(r"(EBAR_[A-Z0-9_]+) event=([A-Za-z0-9_]+)")
KV = re.compile(r"(\w+)=([-\w.]+)")
MS = 1_000_000
B_SVC, J = 500, 20
ARMS = {  # scenario -> (table, arm name)
    'RESUBMIT': ('REFRESH_OFFERED_AGAIN', 'refresh offered again'),
    'LW_ED': ('DEADLINE_15S', '15 s ED'), 'LW_WD': ('DEADLINE_15S', '15 s WD'), 'LW_MR': ('DEADLINE_15S', '15 s MR'),
    'LW_WC': ('DEADLINE_15S', '15 s WC'),
}
LW_PATTERN = {'LW_ED': ('dedicated', 'refresh_intracell>handover'), 'LW_WD': ('dedicated', 'refresh_intracell>handover'),
              'LW_MR': ('dedicated', 'handover>refresh_intracell'), 'LW_WC': ('handover', 'handover')}


def line_ns(ln):
    m = T_NS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def read_log(d, name):
    p = d / (name + '.log.gz')
    if p.exists():
        return gzip.open(p, 'rt', encoding='utf-8', errors='replace').read().splitlines()
    p = d / (name + '.log')
    return p.read_text(encoding='utf-8', errors='replace').splitlines() if p.exists() else []


def events(lines):
    out = []
    for ln in lines:
        m = EVT.search(ln)
        if m:
            f = dict(KV.findall(ln)); f['_fam'] = m.group(1); f['_ev'] = m.group(2); f['_t'] = line_ns(ln)
            out.append(f)
    return out


def rel(t, t0):
    return None if t is None else round((t - t0) / 1e6, 1)


def first(evs, name, **flt):
    return next((e for e in evs if e['_ev'] == name and all(e.get(k) == str(v) for k, v in flt.items())), None)


def allof(evs, name, **flt):
    return [e for e in evs if e['_ev'] == name and all(e.get(k) == str(v) for k, v in flt.items())]


def emulator_rate(d, t0, t1):
    rates = []
    for n in ('ebarxn-target-du', 'ebarxn-target-du2', 'ebarxn-target-du3'):
        fr = [(line_ns(ln), int(ln.split('Frame.Slot')[1].split('.')[0])) for ln in read_log(d, n) if '] I Frame.Slot ' in ln]
        for (ta, fa), (tb, fb) in zip(fr, fr[1:]):
            if tb > t0 and ta < t1 and tb > ta and (fb - fa) % 1024 == 128:
                rates.append(1280.0 / ((tb - ta) / 1e6))
    return (round(statistics.median(rates), 3), round(min(rates), 3)) if rates else (None, None)


def row_of(man):
    d = man['run_dir']
    row = {k: man.get(k) for k in ('tag', 'scenario', 'label', 'image', 'status')}
    row['valid'] = man.get('status') == 'OK'
    scen = man['scenario']
    row['table'], row['arm'] = ARMS[scen]
    r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    row['error'] = (r.get('error') or '')[:160] or None
    ob = r.get('obligation') or {}
    if 'exposure_ns_t_h' not in ob:
        row['reason'] = 'the refresh was never offered'; return row
    t0 = int(ob['exposure_ns_t_h']); op = str(ob['operation']); ids = r.get('ue_ids') or {}
    ue2 = str(ids.get('UE2_target'))
    end = int(ob['endpoint_deadline_ns']); obs = (r.get('timing_ms') or {}).get('observation', 5000)
    cu = events(read_log(d, 'ebarxn-target-cucp'))
    aft = [e for e in cu if (e['_t'] or 0) >= t0]
    dl = [e for e in aft if e['_fam'] == 'EBAR_DL' and e.get('operation') == op]
    e1 = [e for e in aft if e['_fam'] == 'EBAR_E1X4' and e.get('ue') == ue2 and e.get('operation') == op]
    kc = allof(dl, 'KEY_CONFIRMED', code=0); fl = allof(dl, 'OBLIGATION_FAILED')
    ride = first(dl, 'ORDINARY_HO_RIDE'); fb = first(dl, 'FALLBACK_AUTHORIZED')
    armed = first(dl, 'ARMED')
    due = int(armed['due_ns']) if armed and armed.get('due_ns') else None
    rate_med, rate_min = emulator_rate(d, t0, t0 + obs * MS)
    row.update(trigger_to_ack_ms=ob.get('trigger_to_ack_ms'), emulator_rate_median=rate_med, emulator_rate_min=rate_min,
               d_ms=rel(end, t0), d_minus_bsvc_ms=rel(end - B_SVC * MS, t0),
               due_ms=rel(due, t0) if due else None, due_plus_j_ms=rel(due + J * MS, t0) if due else None,
               executor='handover' if ride else ('dedicated' if fb else 'none'),
               t_authorized_ms=rel((first(dl, 'OPPORTUNITY_AUTHORIZED') or ride or fb or {}).get('_t'), t0) if (ride or fb) else None,
               key_confirmed_ms=rel(kc[0]['_t'], t0) if kc else None, n_key_confirmed=len(kc),
               key_by_d=bool(kc and kc[0]['_t'] <= end), margin_ms=round((end - kc[0]['_t']) / 1e6, 1) if kc else None,
               n_failed=len(fl), failed_after_d_ms=round((fl[0]['_t'] - end) / 1e6, 1) if fl else None,
               up_evidenced_ms=rel((first(e1, 'UP_EVIDENCED') or {}).get('_t'), t0),
               up_completed_ms=rel((first(e1, 'UP_COMPLETED') or {}).get('_t'), t0),
               up_failed=(first(e1, 'UP_FAILED') or {}).get('reason'), up_failed_ms=rel((first(e1, 'UP_FAILED') or {}).get('_t'), t0),
               up_request_ms=rel((first(e1, 'UP_PENDING') or {}).get('_t'), t0))
    chain_ok = (not kc) or (row['up_evidenced_ms'] is not None and row['up_completed_ms'] is not None
                            and row['up_evidenced_ms'] <= row['up_completed_ms'] <= row['key_confirmed_ms'])
    row['e1_chain_ok'] = chain_ok
    syn = []
    if IU is not None:
        try:
            syn = [s for s in IU.run_syncs(d, ue2, t0) if s['kind'] != 'xn_reference' and (s['start_ms'] is None or s['start_ms'] <= obs)]
        except Exception as ex:                    # noqa: BLE001
            row['sync_error'] = str(ex)[:100]
    row.update(syncs_after_o=len(syn), sync_kinds='>'.join(s['kind'] for s in syn),
               sync_start_ms=';'.join(str(s['start_ms']) for s in syn))
    exp = None; why = []

    if scen == 'RESUBMIT':
        rs = r.get('resubmit') or {}
        offs = rs.get('offers') or []
        row.update(offers=' '.join(f"{o['due_ms']:.0f}:{o['answer'] if o['answer'] == 'ARMED' else 'c' + str(o['code'])}" for o in offs),
                   n_offers=len(offs), first_offer_code=rs.get('first_offer_code'), path=rs.get('path'),
                   accepted_due_ms=next((o['due_ms'] for o in offs if o['answer'] == 'ARMED'), None),
                   ue1_booked_ms=rs.get('ue1_booked_ms'))
        bad_after = any(o['code'] in ('8', '10') for o in offs[:-1])
        exp = (rs.get('first_offer_code') == '5' and bool(rs.get('accepted')) and not bad_after and row['executor'] == 'dedicated'
               and row['key_by_d'] and chain_ok and not fl)
        why = [w for w, c in (('first offer not code 5', rs.get('first_offer_code') != '5'), ('never accepted', not rs.get('accepted')),
                              ('offer after code 8/10', bad_after), ('not dedicated', row['executor'] != 'dedicated'),
                              ('key not confirmed by d', not row['key_by_d']), ('E1 chain', not chain_ok), ('failed', bool(fl))) if c]
    elif scen.startswith('LW_'):
        mv = r.get('movement') or {}
        # with local=7 the same refusal is logged as ORDINARY_REFUSED (UE2)
        refl = allof(dl, 'ORDINARY_HO_REFUSED_SOURCE_LOCK') + [e for e in aft if e.get('_ev') == 'ORDINARY_REFUSED' and e.get('ue') == ue2]
        rq = [s for s in (r.get('schedule') or []) if s['what'] == 'ue2_movement_request']
        row.update(cu_deadline_ms=(r.get('deadline_check') or {}).get('cu_ms'), ue2_first_request_ms=rq[0]['sent_ms'] if rq else None,
                   ue2_requests_sent=len(rq), ue2_requests_refused_while_reserved=len(refl),
                   ue2_first_refused_ms=rel(refl[0]['_t'], t0) if refl else None, ue2_last_refused_ms=rel(refl[-1]['_t'], t0) if refl else None,
                   movement_taken_up_ms=mv.get('taken_up_ms'),
                   movement_taken_up_as=('carrying the refresh' if ride else 'relocation (move first)' if first(dl, 'RELOCATION_ADMITTED')
                                         else 'ordinary handover' if first([e for e in aft if e.get('ue') == ue2], 'ORDINARY_BOOKED') else 'not taken up'))
        want = LW_PATTERN[scen]
        exp = (row['executor'] == want[0] and row['sync_kinds'] == want[1] and row['key_by_d'] and chain_ok)
        why = [w for w, c in (('executor ' + row['executor'], row['executor'] != want[0]), ('syncs ' + row['sync_kinds'], row['sync_kinds'] != want[1]),
                              ('key not by d', not row['key_by_d']), ('E1 chain', not chain_ok)) if c]
    if row['valid']:
        row['as_expected'] = bool(exp); row['not_as_expected_because'] = '; '.join(why) or None
    return row


SYNC_NAME = {'refresh_intracell': 'intra-cell refresh', 'handover': 'handover'}
MODE_ORDER = {'LW_ED': 0, 'LW_WD': 1, 'LW_MR': 2, 'LW_WC': 3}
COLS = {  # table -> [(field, column header)]
    'REFRESH_OFFERED_AGAIN': [('label', 'Run'), ('ue1_booked_ms', 'UE1 booked'), ('n_offers', 'Offers'),
                              ('accepted_due_ms', 'Accepted planned start'), ('executor', 'Executor'),
                              ('t_authorized_ms', 'Authorized'), ('key_confirmed_ms', 'Key confirmed'), ('margin_ms', 'Margin to d')],
    'DEADLINE_15S': [('mode', 'Mode'), ('label', 'Round'), ('executor', 'Executor'), ('syncs', "UE2's synchronizations"),
                     ('due_ms', 'Planned start'), ('t_authorized_ms', 'Authorized'), ('key_confirmed_ms', 'Key confirmed'),
                     ('margin_ms', 'Margin to d'), ('ue2_requests_refused_while_reserved', "UE2's requests refused while reserved"),
                     ('movement_taken_up_ms', "UE2's handover taken up")],
}
TITLE = {'REFRESH_OFFERED_AGAIN': 'A refused refresh offered again (RESUBMIT, K = 1)',
         'DEADLINE_15S': 'The four modes with a deadline of 15 s (LW_ED, LW_WD, LW_MR, LW_WC; K = 2)'}


def fmt(v):
    return '–' if v is None else ('yes' if v is True else 'no' if v is False else str(v))


def one(rs, k):
    v = {r.get(k) for r in rs}
    return fmt(v.pop()) if len(v) == 1 else None


def main():
    out = HERE.parent / RUNS.arg('--out', 'results'); out.mkdir(parents=True, exist_ok=True)
    man = RUNS.records(dirs=('stack',), series=('refresh_offered_again', 'deadline_15s'))
    rows = [row_of(m) for m in man if m.get('scenario') in ARMS]
    with open(out / 'further_series.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    for tbl, cols in COLS.items():
        rs = [r for r in rows if r['table'] == tbl]
        if not rs:
            continue
        if tbl == 'DEADLINE_15S':
            rs = sorted(rs, key=lambda r: (MODE_ORDER.get(r['scenario'], 9), r['label']))
        view = [{**r, 'mode': r['scenario'].replace('LW_', ''),
                 'syncs': ', '.join(SYNC_NAME.get(k, k) for k in (r.get('sync_kinds') or '').split('>') if k) or None} for r in rs]
        v = [r for r in rs if r['valid']]
        md = [f'# {TITLE[tbl]}', '',
              f"Times in ms from o; d = o + {one(rs, 'd_ms')} ms. Outcome as expected in {sum(1 for r in v if r.get('as_expected'))} of {len(v)} runs.", '']
        offs = {r.get('offers') for r in rs}
        if tbl == 'REFRESH_OFFERED_AGAIN' and len(offs) == 1:      # the same sequence of offers in every run: stated once
            md += [f"Offers in every run (planned start: answer; c5 = refused for capacity, code 5): {fmt(offs.pop())}.", '']
        md += ['| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
        md += ['| ' + ' | '.join(fmt(r.get(c)) for c, _ in cols) + ' |' for r in view]
        ne = [r for r in rs if r['valid'] and not r.get('as_expected')]
        if ne:
            md += ['', 'Runs whose outcome differs from the expected one:', ''] + [f"- `{r['tag']}`: {r.get('not_as_expected_because')}" for r in ne]
        (out / f'{tbl}.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
        print(f'{tbl}.md: {len(rs)} runs')


if __name__ == '__main__':
    main()
