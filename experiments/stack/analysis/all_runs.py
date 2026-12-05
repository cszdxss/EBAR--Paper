#!/usr/bin/env python3
"""Counts over the runs of experiments/stack, stack_directed and stack_variants.

    python -B analysis/all_runs.py [--out results]      -> <out>/all_runs.json

eval              runs on the evaluated build and on the build with the 15 s deadline: (a) confirmed refreshes by
                  executor and with the attributed E1 answer (UP_EVIDENCED, then UP_COMPLETED, at or before
                  KEY_CONFIRMED), (b) the answer delay (UP_PENDING to UP_EVIDENCED) in the confirming runs outside the
                  E1 fault scenarios, (c) runs with a key-changing E1 request whose timer ends before d, and among them
                  the runs with a downlink PDU under the old key at the CU-UP after d (before its stop)
checked_variants  (a) for the builds that keep the E1 check (NO_REQUEST_CHECK, PERMIT_AT_TIMEOUT, BOOKINGS_BY_F1_ID,
                  SOURCE_COMPLETE_ONLY)
all_keys          keys confirmed over all runs, at or before d, smallest margin to d
(PDCP re-establishments per procedure, and the counts over the runs of all seven directories: counts_all_runs.py.)
"""
import collections, gzip, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402
import e1_summary as E1S                                              # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)"); KV = re.compile(r"(\w+)=([-\w.]+)")
valid = RUNS.records()


def cu_events(d):
    out = []
    for ln in gzip.open(d / 'ebarxn-target-cucp.log.gz', 'rt', encoding='utf-8', errors='replace'):
        if 'EBAR_' in ln:
            m = T_NS.search(ln)
            f = dict(KV.findall(ln)); f['_t'] = int(m.group(1)) if m else None; f['_l'] = ln
            out.append(f)
    return out


EVAL = ('EVAL', 'DEADLINE_15S'); CHECKED = ('NO_REQUEST_CHECK', 'PERMIT_AT_TIMEOUT', 'BOOKINGS_BY_F1_ID', 'SOURCE_COMPLETE_ONLY')
acc = {'eval': {'confirmed': 0, 'dedicated': 0, 'handover': 0, 'chain_ok': 0, 'answer_delays_ms': [],
                'key_request_timer_before_d': 0, 'old_dl_after_d_runs': [], 'not_decidable': []},
       'checked_variants': {'confirmed': 0, 'dedicated': 0, 'handover': 0, 'chain_ok': 0}}
keys = []
for m in valid:
    d = m['run_dir']; r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    ob = r.get('obligation') or {}
    kc = r.get('key_confirmed')
    if kc:
        keys.append((kc['ms_before_endpoint'], m['tag']))
    grp = 'eval' if m['image'] in EVAL else 'checked_variants' if m['image'] in CHECKED else None
    if grp is None or 'operation' not in ob:
        continue
    op = str(ob['operation']); ue = str((r.get('ue_ids') or {}).get('UE2_target')); end = int(ob['endpoint_deadline_ns'])
    ev = cu_events(d)
    mine = [e for e in ev if e.get('operation') == op and e.get('ue') == ue]
    k = next((e for e in mine if 'EBAR_DL event=KEY_CONFIRMED ' in e['_l'] and e.get('code', '0') == '0'), None)
    a = acc[grp]
    if k:
        a['confirmed'] += 1
        ex = 'handover' if any('event=ORDINARY_HO_RIDE ' in e['_l'] for e in mine) else 'dedicated'
        a[ex] += 1
        evd = next((e for e in mine if 'EBAR_E1X4 event=UP_EVIDENCED ' in e['_l']), None)
        upc = next((e for e in mine if 'EBAR_E1X4 event=UP_COMPLETED ' in e['_l']), None)
        if evd and upc and evd['_t'] <= upc['_t'] <= k['_t']:
            a['chain_ok'] += 1
        pend = next((e for e in mine if 'EBAR_E1X4 event=UP_PENDING ' in e['_l']), None)
        if grp == 'eval' and not m['scenario'].startswith('E1F_') and pend and evd:
            a['answer_delays_ms'].append(round((evd['_t'] - pend['_t']) / 1e6, 2))
    if grp == 'eval':
        pend = next((e for e in mine if 'EBAR_E1X4 event=UP_PENDING ' in e['_l']), None)
        t_e1 = 2000 if '--e1-t-ms 2000' in (m.get('options') or '') else (1200 if '--e1-t-ms 1200' in (m.get('options') or '') else 500)
        if pend and pend['_t'] + t_e1 * 10**6 < end:
            a['key_request_timer_before_d'] += 1
            try:
                x = E1S.analyze(d); w = ((x.get('old_dl_at_cuup_pdcp') or {}).get('after_d_before_stop') or {})
                n = w.get('n') if isinstance(w, dict) else w
                if n is None:
                    a['not_decidable'].append(m['tag'])
                elif n:
                    a['old_dl_after_d_runs'].append(m['tag'])
            except Exception as ex:                                     # noqa: BLE001
                a['not_decidable'].append(m['tag'] + ': ' + str(ex)[:60])
d = {k: v for k, v in acc.items()}
dl = acc['eval']['answer_delays_ms']
d['eval']['answer_delay_ms'] = {'n': len(dl), 'median': sorted(dl)[len(dl) // 2] if dl else None, 'min': min(dl) if dl else None, 'max': max(dl) if dl else None}
del d['eval']['answer_delays_ms']
keys.sort()
d['all_keys'] = {'confirmed': len(keys), 'at_or_before_d': sum(1 for x, _ in keys if x >= 0), 'smallest_margin_ms': keys[0][0], 'run': keys[0][1]}
o_dir = HERE.parent / RUNS.arg('--out', 'results'); o_dir.mkdir(exist_ok=True)
(o_dir / 'all_runs.json').write_text(json.dumps(d, indent=1) + '\n', encoding='utf-8')
print(json.dumps(d, indent=1))
