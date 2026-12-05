#!/usr/bin/env python3
"""State of the refreshed UE (UE2) from the logs of one run, at its deadline d (o + 3.1 s on the test bed) and at
o + 2.5 s and o + 3.0 s.

usage: python3 endpoints.py RUN_DIR [...]   (probe from probe_raw.txt, else from result.json, else "not run");
       the driver calls endpoints.build(...)

  E1 new key confirmed   CU KEY_CONFIRMED (generation, NCC) and the UE's own key update (NCC)
  E2 stop executed       the CU-UP released the bearer context of UE2's own lifecycle and the DU removed the instance
                         serving UE2 then, named by the CU's F1 release command. A stop is traced through the same
                         CU-UP UE mapping (number not reused in between) and the RNTI in UE2's own log. Decisions,
                         commands and removals of other instances (e.g. a handover's source side) do not count.
  E3 service after d     echo pairs of the probe from the UPF to UE2; a pair counts for d if the request leaves after
                         d and the reply arrives inside the window; pairs spanning a security update are reported apart
  E4 bearer security     by events only, never key values: CU-UP PDCP re-establishments of UE2's bearer and the UE's
                         key updates; a pair has the pre-refresh context if none of these lies between o and its reply
  E5 attachment          MAC statistics lines, RRCRelease, IDLE; "attached only" needs a MAC statistics line after d
                         with no release before it, and without one the state is "unknown"
"""
import json, os, re, sys

VERSION = 2
TS = re.compile(r'^\s*(\d+)\.(\d+)\s')
WINDOW_MS = 4100.0
OBSERVATION_MS = (2500.0, 3000.0)      # observation instants; the deadline itself is given by the caller
ATTACH_EVIDENCE_TAIL_MS = 2500.0     # one MAC statistics period (~2 s) past the window
F1_CMD_TO_REMOVAL_MAX_MS = 1000.0    # the DU removes a released context after a deferred timer (~0.2 s)


def _line_ns(ln):
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def _tns(ln):
    m = re.search(r'\bt_ns=(\d+)', ln)
    return int(m.group(1)) if m else None


def _f(ln, k):
    m = re.search(r'\b%s=([-\w.]+)' % re.escape(k), ln)
    return m.group(1) if m else None


def parse_probe(text, offset_ns, exposure_ns, interval_s=0.2):
    """ping -D output -> request/reply pairs in ms from t_h. offset = monotonic - wall clock."""
    if not text:
        return {'ran': False, 'reason': 'no output'}
    replies = []
    for ln in text.splitlines():
        m = re.match(r'\[(\d+)\.(\d+)\]\s+\d+ bytes from .*?icmp_seq=(\d+).*?time=([\d.]+) ms', ln)
        if not m:
            continue
        wall = int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9])
        rtt = float(m.group(4))
        reply = (wall + offset_ns - exposure_ns) / 1e6
        replies.append({'seq': int(m.group(3)), 'send_ms': round(reply - rtt, 1), 'reply_ms': round(reply, 1), 'rtt_ms': rtt})
    tx = re.search(r'(\d+) packets transmitted, (\d+) (?:packets )?received', text)
    out = {'ran': True, 'timestamped': bool(replies), 'transmitted': int(tx.group(1)) if tx else None,
           'received': int(tx.group(2)) if tx else None, 'replies': replies}
    if replies:
        r0 = replies[0]; t0 = r0['send_ms'] - (r0['seq'] - 1) * interval_s * 1000.0
        got = {r['seq'] for r in replies}; last = out['transmitted'] or max(got)
        out['lost'] = [{'seq': s, 'est_send_ms': round(t0 + (s - 1) * interval_s * 1000.0, 1)} for s in range(1, last + 1) if s not in got]
        out['first_send_ms'] = replies[0]['send_ms']; out['last_send_ms'] = replies[-1]['send_ms']
    else:
        out['raw_head'] = text[:300]
    return out


def build(exposure_ns, cu_ue, probe_text, offset_ns, cucp, cuup, ue2, dus, operation, deadline_ms,
          reservation_event=None, reservation_code=None, probe_parsed=None):
    ms = lambda t: None if t is None else round((t - exposure_ns) / 1e6, 1)
    cu_ue = str(cu_ue); operation = str(operation)
    h = {'extraction_version': VERSION, 't_h_ns': exposure_ns, 'ue2_cu_ue': cu_ue,
         'reservation': reservation_event, 'reservation_code': reservation_code}
    cu_lines = cucp.splitlines()

    # ---- E1 and E5: CU confirmation; the UE's own log ----
    kc = next((ln for ln in cu_lines if 'EBAR_DL event=KEY_CONFIRMED' in ln and ('operation=%s ' % operation) in ln), None)
    h['E1_cu_key_confirmed'] = ({'ms': ms(_tns(kc)), 'generation': _f(kc, 'generation'), 'ncc': _f(kc, 'ncc')} if kc else None)
    key_updates = []; releases = []; idle = []; stats = []; rnti_tl = []
    for ln in ue2.splitlines():
        t = _line_ns(ln)
        if t is None:
            continue
        m = ms(t)
        r = re.search(r'\[UE \d+\] RNTI 0x([0-9a-fA-F]{4})\b', ln) or re.search(r'\bUE \d+ RNTI ([0-9a-fA-F]{4}) stats\b', ln)
        if r:
            rnti_tl.append((m, r.group(1).lower()))
        if 'Received masterKeyUpdate' in ln:
            n = re.search(r'nextHopChainingCount (\d+)', ln)
            key_updates.append({'ms': m, 'ncc': n.group(1) if n else None})
        elif 'Received RRCRelease' in ln:
            releases.append(m)
        elif 'moved into IDLE' in ln:
            idle.append(m)
        elif 'stats sfn' in ln:
            stats.append({'ms': m, 'rnti': r.group(1).lower() if r else None})

    def rnti_at(t):
        cur = None
        for m, v in rnti_tl:
            if m <= t:
                cur = v
            else:
                break
        return cur
    h['E1_ue_key_updates'] = key_updates
    ends = sorted(releases + idle)
    h['E5_ue'] = {'rrc_release_ms': releases, 'idle_ms': idle, 'last_stats_ms': stats[-1]['ms'] if stats else None,
                  'stats_after_t_h': [s for s in stats if 0 < s['ms'] <= WINDOW_MS + ATTACH_EVIDENCE_TAIL_MS],
                  'rnti_changes_after_t_h': [(m, v) for i, (m, v) in enumerate(rnti_tl) if m > -1000 and (i == 0 or rnti_tl[i - 1][1] != v)]}

    # ---- E4a: CU-UP bearer of UE2's lifecycle ----
    up = cuup.splitlines(); adds = []
    for i, ln in enumerate(up):
        m2 = re.search(r'adding UE with CU-CP UE ID (\d+) and CU-UP UE ID (\d+)', ln)
        if m2 and _line_ns(ln) is not None:
            adds.append({'i': i, 't': _line_ns(ln), 'cu_cp': m2.group(1), 'cu_up': m2.group(2)})
    mine = [a for a in adds if a['cu_cp'] == cu_ue and a['t'] <= exposure_ns + 100_000_000]
    mapping = mine[-1] if mine else None                 # the last holder of the number before t_h is UE2
    cuup_id = mapping['cu_up'] if mapping else None
    reuse_t = min([a['t'] for a in adds if mapping and a['cu_cp'] == cu_ue and a['t'] > mapping['t']], default=None)
    bearer_updates = []
    if mapping:
        i = mapping['i'] + 1
        while i < len(up):
            ln = up[i]; t = _line_ns(ln)
            if reuse_t is not None and t is not None and t >= reuse_t:
                break                                    # the number now belongs to another lifecycle
            if re.search(r'\[E1AP\].*\bUE %s: updating PDU session' % re.escape(cuup_id), ln):
                re_est = False; j = i + 1
                while j < len(up) and '[E1AP]' not in up[j]:
                    if re.search(r'\[PDCP\].*DRB \d+ re-established', up[j]):
                        re_est = True
                    j += 1
                bearer_updates.append({'ms': ms(t), 'pdcp_reestablished': re_est})
                i = j; continue
            i += 1
    h['E4_cuup'] = {'ue2_cu_up_ue': cuup_id, 'mapping_found': mapping is not None,
                    'mapping_ms': ms(mapping['t']) if mapping else None, 'number_reused_at_ms': ms(reuse_t),
                    'bearer_updates': bearer_updates,
                    'security_updates_after_t_h_ms': [b['ms'] for b in bearer_updates if b['pdcp_reestablished'] and b['ms'] is not None and b['ms'] > 0]}

    # ---- E2: stop executed, traced to UE2's own lifecycle ----
    cuup_rel = []
    for ln in up:
        if 'event=E1_BEARER_RELEASE_COMPLETE_SENT' in ln and _f(ln, 'cu_cp_ue') == cu_ue and _tns(ln) and _tns(ln) > exposure_ns:
            t = _tns(ln)
            same = bool(mapping) and _f(ln, 'cu_up_ue') == cuup_id and (reuse_t is None or t < reuse_t)
            cuup_rel.append({'ms': ms(t), 'cu_up_ue': _f(ln, 'cu_up_ue'), 'same_lifecycle': same})
    f1_cmds = []
    for ln in cu_lines:
        if 'event=F1_REL_CMD_TRANSMITTED' in ln and _f(ln, 'cu_ue') == cu_ue and _tns(ln) and _tns(ln) > exposure_ns:
            du_dec = _f(ln, 'du_ue')
            f1_cmds.append({'ms': ms(_tns(ln)), 'gnb_du_id': _f(ln, 'gnb_du_id_registry'),
                            'du_ue': ('%04x' % int(du_dec)) if du_dec and du_dec.isdigit() else None, 'assoc': _f(ln, 'assoc')})
    du_rm = []
    for name, text in dus.items():
        for ln in text.splitlines():
            if 'event=RLC_MAC_REMOVED' in ln and _f(ln, 'cu_ue') == cu_ue and _tns(ln) and _tns(ln) > exposure_ns:
                m = ms(_tns(ln)); du_ue = (_f(ln, 'du_ue') or '').lower(); gid = _f(ln, 'gnb_du_id')
                cmd = next((c for c in f1_cmds if c['du_ue'] == du_ue and c['gnb_du_id'] == gid
                            and 0 <= m - c['ms'] <= F1_CMD_TO_REMOVAL_MAX_MS), None)
                du_rm.append({'du': name, 'gnb_du_id': gid, 'du_ue': du_ue, 'cause': _f(ln, 'cause'), 'ms': m,
                              'ue2_rnti_at_that_time': rnti_at(m), 'is_serving_instance': rnti_at(m) == du_ue,
                              'cu_f1_release_cmd_ms': cmd['ms'] if cmd else None})
    du_rm.sort(key=lambda x: x['ms'])
    t_exec = None; chain = None; unverified = None
    own_rel = [c for c in cuup_rel if c['same_lifecycle']]
    if own_rel:
        t_up = own_rel[0]['ms']
        cand = [x for x in du_rm if x['is_serving_instance'] and x['cu_f1_release_cmd_ms'] is not None and x['ms'] >= t_up - 50.0]
        if cand:
            t_exec = round(max(t_up, cand[0]['ms']), 1)
            chain = {'cu_up_release_ms': t_up, 'cu_up_ue': own_rel[0]['cu_up_ue'], 'du_removal': cand[0]}
        else:
            unverified = 'CU-UP released the bearer of UE2\'s lifecycle at %.1f ms but no removal of UE2\'s serving DU instance named by a CU F1 release command was found' % t_up
    h['E2_stop'] = {'cuup_bearer_release_complete': cuup_rel, 'cu_f1_release_commands': f1_cmds,
                    'du_removals_of_this_number': du_rm, 't_exec_ms': t_exec, 'chain': chain, 'execution_not_verified': unverified}
    h['aux'] = {'rel_req_ignored': [{'ms': ms(_tns(ln)), 'du_ue': _f(ln, 'du_ue'), 'assoc': _f(ln, 'assoc')} for ln in cu_lines if 'event=REL_REQ_IGNORED' in ln],
                'stop_decisions': [{'ms': ms(_tns(ln)), 'cause': _f(ln, 'cause'), 'ue': _f(ln, 'ue')} for ln in cu_lines if 'event=STOP_DECISION' in ln],
                'ordinary_retire_requested': sum(1 for ln in cu_lines if 'event=ORDINARY_RETIRE_REQUESTED' in ln)}

    # ---- E3 ----
    if probe_parsed is not None:
        probe = dict(probe_parsed)
    elif probe_text is not None:
        probe = parse_probe(probe_text, offset_ns, exposure_ns)
    else:
        probe = {'ran': False, 'reason': 'not run'}
    h['E3_probe'] = probe

    # ---- states ----
    sec_events = sorted(h['E4_cuup']['security_updates_after_t_h_ms'] + [k['ms'] for k in key_updates if k['ms'] > 0])
    ue_new_key = [k['ms'] for k in key_updates if k['ms'] > 0]
    cu_conf = h['E1_cu_key_confirmed']['ms'] if h['E1_cu_key_confirmed'] else None
    h['E4_security_events_after_t_h_ms'] = sec_events
    states = {}
    for d in OBSERVATION_MS + (float(deadline_ms),):
        why = []; pairs = None
        ue_by_d = [x for x in ue_new_key if x <= d]
        if cu_conf is not None and cu_conf <= d and ue_by_d:
            st = 'REFRESHED'
        elif cu_conf is not None and cu_conf <= d:
            st = 'UNKNOWN'; why.append('CU confirmation without a key update in the UE log')
        elif t_exec is not None and t_exec <= d:
            st = 'STOPPED'
        elif unverified and own_rel[0]['ms'] <= d:
            st = 'UNKNOWN'; why.append('execution not verified: ' + unverified)
        elif not (probe.get('ran') and probe.get('timestamped')):
            st = 'UNKNOWN'; why.append('probe not available: ' + str(probe.get('reason') or 'no timestamped reply'))
        elif not h['E4_cuup']['mapping_found']:
            st = 'UNKNOWN'; why.append('UE2 bearer not identified at the CU-UP')
        else:
            # a pair belongs to d only if the request leaves after d and the reply arrives inside the window
            inwin = [r for r in probe['replies'] if r['send_ms'] > d and r['reply_ms'] <= WINDOW_MS]
            old = [r for r in inwin if not any(0 < e <= r['reply_ms'] for e in sec_events)]
            span = [r for r in inwin if not any(0 < e <= r['send_ms'] for e in sec_events) and any(r['send_ms'] < e <= r['reply_ms'] for e in sec_events)]
            new = [r for r in inwin if any(0 < e <= r['send_ms'] for e in sec_events)]
            pairs = {'in_window': len(inwin), 'pre_refresh_at_reply': len(old), 'spanning_a_security_update': len(span),
                     'after_a_security_update': len(new), 'seqs_pre_refresh': [r['seq'] for r in old]}
            if old:
                st = 'SERVED-OLD'
            elif inwin:
                st = 'REFRESH-IN-PROGRESS'      # served after d, every pair touched by a security update, no CU confirmation by d
            else:
                ev = [s for s in stats if d < s['ms'] <= WINDOW_MS + ATTACH_EVIDENCE_TAIL_MS and not any(e <= s['ms'] and e > 0 for e in ends)]
                if ev:
                    st = 'ATTACHED-ONLY'; why.append('MAC statistics at %.1f ms on RNTI %s, no release before it' % (ev[0]['ms'], ev[0]['rnti']))
                else:
                    st = 'UNKNOWN'; why.append('no request/reply pair in the window and no positive evidence of attachment after d')
        states[d] = {'state': st, 'why': why, 'pairs': pairs, 'confirmed_later': bool(cu_conf is not None and cu_conf > d)}
    h['deadline_ms'] = float(deadline_ms)
    h['state_at_deadline'] = states[float(deadline_ms)]
    h['state_at_ms'] = {str(int(d)): states[d] for d in OBSERVATION_MS}
    h['window_ms'] = WINDOW_MS
    return h


def from_run_dir(run_dir):
    r = json.load(open(os.path.join(run_dir, 'result.json')))
    rd = lambda n: open(os.path.join(run_dir, n), errors='replace').read() if os.path.exists(os.path.join(run_dir, n)) else ''
    ra = r.get('reservation') or {}; pr = r.get('probe') or {}
    text = None; parsed = None; off = 0
    if os.path.exists(os.path.join(run_dir, 'probe_raw.txt')):
        text = rd('probe_raw.txt')
        off = (pr['mono_minus_wall_ns_start'] + pr['mono_minus_wall_ns_end']) // 2
    elif (r.get('endpoints') or {}).get('E3_probe', {}).get('replies') is not None:
        parsed = r['endpoints']['E3_probe']                     # raw text was not kept
    return build(exposure_ns=r['obligation']['exposure_ns_t_h'], cu_ue=r['ue_ids']['UE2_target'], probe_text=text,
                 offset_ns=off, cucp=rd('ebarxn-target-cucp.log'), cuup=rd('ebarxn-target-cuup.log'), ue2=rd('ebarxn-ue2.log'),
                 dus={'du': rd('ebarxn-target-du.log'), 'du2': rd('ebarxn-target-du2.log'), 'du3': rd('ebarxn-target-du3.log')},
                 operation=r['obligation']['operation'],
                 deadline_ms=(int(r['obligation']['endpoint_deadline_ns']) - int(r['obligation']['exposure_ns_t_h'])) / 1e6,
                 reservation_event=ra.get('event'), reservation_code=ra.get('code'), probe_parsed=parsed)
