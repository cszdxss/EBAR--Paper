#!/usr/bin/env python3
"""Quantities that no other script writes, from the logs of the runs of experiments/stack, stack_directed and
stack_variants and from results/runs.jsonl of the main series.

    python -B analysis/extra_quantities.py [--out results]      -> <out>/extra_quantities.json

held_65s                      HELD observed for 65 s, per build: the source DU's own UE Context Release Request after o,
                              its removal of UE1's source context, UE2's RRC Release, the permit-at-time-out line
release_commands_per_du_context   every run: the largest number of REL_CMD_RECORDED per (association, epoch, DU UE id)
late_answer_inside_timer      E1F_T2A / E1F_T2B with the answer 800 ms late and a 1200 ms timer
e1_fault_runs, e1_timer_2000  the E1 fault runs: failed records after d
main_failed_records_after_d_ms    every failed record of the main series, after d
key_confirmed_runs_by_series  runs with a confirmed key, per series
emulator_pace                 simulated per wall-clock ms (the DUs' Frame.Slot lines), main series
held2_key_ms                  key confirmation in HELD2
"""
import gzip, json, re, statistics as S, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)"); TS = re.compile(r"^\s*(\d+)\.(\d+)\s"); KV = re.compile(r"(\w+)=([-\w.]+)")


def lns(ln):
    m = T_NS.search(ln or '')
    if m:
        return int(m.group(1))
    m = TS.match(ln or '')
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def log(d, n):
    p = d / (n + '.log.gz')
    return gzip.open(p, 'rt', encoding='utf-8', errors='replace').read().splitlines() if p.exists() else []


def rng(v):
    v = [x for x in v if x is not None]
    return {'n': len(v), 'min': round(min(v), 1), 'median': round(S.median(v), 1), 'mean': round(S.mean(v), 1), 'max': round(max(v), 1)} if v else {'n': 0}


valid = RUNS.records()
out = {}

# ---- HELD observed for 65 s: the DU's own release request, the source context's removal, UE2's RRC Release -------
held = {}
for m in valid:
    if m['scenario'] != 'HELD' or '65000' not in (m.get('options') or ''):
        continue
    d = m['run_dir']; r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    o = r['obligation']['exposure_ns_t_h']; pin = r.get('UE1_pin') or {}; to = lns(pin.get('timeout_line'))
    mr = re.search(r'RNTI (?:0x)?([0-9a-fA-F]{4})', pin.get('ignore_ho_line') or ''); rnti = mr.group(1).lower() if mr else None
    du = log(d, 'ebarxn-target-du')
    req = next((lns(x) for x in du if 'caller=DU_send_UE_CONTEXT_RELEASE_REQUEST' in x and (lns(x) or 0) > o), None)
    rm = next((lns(x) for x in du if 'EBAR_R5_DU event=CLEANUP_COMPLETE' in x and rnti and f'du_ue={rnti} ' in x.lower() and (lns(x) or 0) > to), None)
    u2 = next((lns(x) for x in log(d, 'ebarxn-ue2') if 'RRCRelease' in x and (lns(x) or 0) > o), None)
    abl = next((lns(x) for x in log(d, 'ebarxn-target-cucp') if 'ORD_TIMEOUT_PERMIT_RETURNED' in x), None)
    h = held.setdefault(m['image'], {'runs': 0, 'request_ms': [], 'removal_ms': [], 'removal_after_request_ms': [], 'ue2_rrc_release_after_request_ms': [],
                                     'ue2_rrc_release': 0, 'source_after_permit_ms': [], 'ue2_has_ue1_number': 0})
    h['runs'] += 1
    h['request_ms'].append((req - o) / 1e6 if req else None); h['removal_ms'].append((rm - o) / 1e6 if rm else None)
    h['removal_after_request_ms'].append((rm - req) / 1e6 if rm and req else None)
    h['ue2_rrc_release'] += bool(u2); h['ue2_rrc_release_after_request_ms'].append((u2 - req) / 1e6 if u2 and req else None)
    h['source_after_permit_ms'].append((rm - abl) / 1e6 if rm and abl else None)
    h['ue2_has_ue1_number'] += int((r.get('ue_ids') or {}).get('UE1_target') == (r.get('ue_ids') or {}).get('UE2_target'))
out['held_65s'] = {k: {kk: (rng(vv) if isinstance(vv, list) else vv) for kk, vv in v.items()} for k, v in held.items()}

# ---- Release Commands per DU context, every run -------------------------------------------------------------------
multi = []; per_ctx_max = {}
for m in valid:
    cnt = {}
    for x in log(m['run_dir'], 'ebarxn-target-cucp'):
        if 'EBAR_R5_CU event=REL_CMD_RECORDED ' in x:
            f = dict(KV.findall(x)); k = (f.get('assoc'), f.get('assoc_epoch'), f.get('du_ue'))
            cnt[k] = cnt.get(k, 0) + 1
    mx = max(cnt.values()) if cnt else 0
    per_ctx_max[mx] = per_ctx_max.get(mx, 0) + 1
    if mx > 1:
        multi.append(m['tag'])
out['release_commands_per_du_context'] = {'runs': len(valid), 'runs_by_largest_count': per_ctx_max, 'runs_with_a_second_command': multi}

# ---- the four runs with the answer 800 ms late inside a 1200 ms timer ------------------------------------------------
runs = {json.loads(x)['tag']: json.loads(x) for x in (HERE.parent / 'results' / 'runs.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()}
late = [r for r in runs.values() if r['scenario'] in ('E1F_T2A', 'E1F_T2B') and '--e1-delay-ms 800' in r['options'] and '--e1-t-ms 1200' in r['options']]
out['late_answer_inside_timer'] = {'runs': len(late), 't_cp_ms': rng([r.get('t_cp_ms') for r in late]),
                                   'settled_after_cp_ms': rng([(r['t_settled_ms'] - r['t_cp_ms']) if r.get('t_settled_ms') and r.get('t_cp_ms') else None for r in late]),
                                   't_key_confirmed_ms': rng([r.get('t_key_confirmed_ms') for r in late])}

# ---- E1 fault runs: groups, failed records after d -------------------------------------------------------------------
e1 = [r for r in runs.values() if r['scenario'].startswith('E1F_')]
fault = [r for r in e1 if '--e1-t-ms 2000' not in r['options']]
fail = [r for r in fault if r.get('failed_after_deadline_ms') is not None]
out['e1_fault_runs'] = {'runs': len(fault), 'without_fault': sum(1 for r in fault if r['scenario'].endswith('T0')),
                        'failed_records_minus_d_ms': rng([r['failed_after_deadline_ms'] for r in fail]), 'failed': len(fail),
                        'confirmed': sum(1 for r in fault if r.get('t_key_confirmed_ms') is not None)}
b = [r for r in e1 if '--e1-t-ms 2000' in r['options']]
out['e1_timer_2000'] = {'runs': len(b), 'failed_records_minus_d_ms': rng([r.get('failed_after_deadline_ms') for r in b])}
allf = [r for r in runs.values() if r.get('failed_after_deadline_ms') is not None and r['failed_after_deadline_ms'] >= 0]
out['main_failed_records_after_d_ms'] = rng([r['failed_after_deadline_ms'] for r in allf])

# ---- confirmations by series --------------------------------------------------------------------------------------
conf = {}
for m in valid:
    r = json.loads((m['run_dir'] / 'result.json').read_text(encoding='utf-8'))
    if r.get('key_confirmed'):
        conf[m['series']] = conf.get(m['series'], 0) + 1
out['key_confirmed_runs_by_series'] = conf

# ---- emulator pace over the main series and over the 96 four-mode runs ----------------------------------------------
pace = [r.get('emulator_rate_median') for r in runs.values() if r.get('emulator_rate_median')]
pace4 = [r.get('emulator_rate_median') for r in runs.values() if r['scenario'] in ('ED_Q', 'WD_Q', 'MR_Q', 'WC_Q') and '--probe' not in r['options']
         and '--pause' not in r['options'] and r.get('emulator_rate_median')]
mins = [r.get('emulator_rate_min') for r in runs.values() if r.get('emulator_rate_min')]
maxs = [r.get('emulator_rate_max') for r in runs.values() if r.get('emulator_rate_max')]
out['emulator_pace'] = {'main_runs_median_of_medians': round(S.median(pace), 3), 'main_runs_min_of_minima': min(mins), 'main_runs_max_of_maxima': max(maxs),
                        'n_main': len(pace), 'four_mode_96_medians': rng(pace4)}
held2 = [r.get('t_key_confirmed_ms') for r in runs.values() if r['scenario'] == 'HELD2']
out['held2_key_ms'] = rng(held2)
o_dir = HERE.parent / RUNS.arg('--out', 'results'); o_dir.mkdir(exist_ok=True)
(o_dir / 'extra_quantities.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
print(json.dumps(out, indent=1))
