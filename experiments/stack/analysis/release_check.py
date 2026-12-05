#!/usr/bin/env python3
"""Per-run check of the runs with a handover that the UE does not complete (UE1 ignores it: NONCOMPLETE,
NONCOMPLETE2_DELAY, HELD, HELD2, on any build), from the stored logs only.

    python -B release_check.py [--dir stack|stack_variants] [--out results]      (from experiments/stack or the
                                                                                  directory named by --dir)

Check (one per run): the booking's permit (ORDINARY_RELEASED of UE1's booking) comes after REL_COMPLETE_MATCHED for both
the source context (UE1's serving DU, ebarxn-target-du) and the target context (the handover's DU, ebarxn-target-du2)
and after EBAR_R5_DU CLEANUP_COMPLETE at both DUs.  Also listed: what each DU was commanded (REL_CMD_RECEIVED, with or
without RRC container), the CU's REL_CMD_RECORDED senders, the EBAR_PT lines, ORDINARY_RELEASE_DEFERRED / COMPLETED,
EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED, and whether UE1 received an RRCRelease.  Times in ms after the booking's time-out.
Writes <dir>/<out>/RELEASE_CHECK.md and release_check.jsonl.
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
SCEN = ('NONCOMPLETE', 'NONCOMPLETE2_DELAY', 'HELD', 'HELD2')


def lns(ln):
    m = T_NS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def read(d, n):
    p = d / (n + '.log.gz')
    if p.exists():
        return gzip.open(p, 'rt', encoding='utf-8', errors='replace').read().splitlines()
    p = d / (n + '.log')
    return p.read_text(encoding='utf-8', errors='replace').splitlines() if p.exists() else []


def evs(lines):
    out = []
    for ln in lines:
        m = EVT.search(ln)
        if m:
            f = dict(KV.findall(ln)); f['_fam'], f['_ev'], f['_t'] = m.group(1), m.group(2), lns(ln); out.append(f)
    return out


def check(d, man, r=None):
    """r: the run's result record (read from result.json when not given)."""
    if r is None:
        r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    pin = r.get('UE1_pin') or {}
    row = {'tag': man['tag'], 'scenario': man['scenario'], 'image': man.get('image'), 'status': man.get('status'),
           'release_gate': (r.get('target_cucp_env') or {}).get('OAI_EBAR_V76_RELEASE_GATE')}
    if not pin.get('booked_line') or not pin.get('timeout_line'):
        row['note'] = 'no booked/timed-out pin'; return row
    bk = dict(KV.findall(pin['booked_line'])); to = lns(pin['timeout_line'])
    ue1 = bk.get('ue'); op = bk.get('operation')
    o = (r.get('obligation') or {}).get('exposure_ns_t_h')
    rel = lambda t: None if t is None else round((t - to) / 1e6, 1)
    hi = to + 70_000 * 10**6
    cu = [e for e in evs(read(d, 'ebarxn-target-cucp')) if e['_t'] and to - 5 * 10**6 <= e['_t'] <= hi]
    mine = lambda e: e.get('ue') == ue1 and e.get('operation') == op
    first = lambda L, name, pred=lambda e: True: next((e for e in L if e['_ev'] == name and pred(e)), None)
    orl = first(cu, 'ORDINARY_RELEASED', mine)
    row.update(ue1=ue1, timeout_ms_after_o=round((to - o) / 1e6, 1) if o else None,
               ordinary_released=rel((orl or {}).get('_t')), released_reason=(orl or {}).get('reason'),
               release_deferred=rel((first(cu, 'ORDINARY_RELEASE_DEFERRED', mine) or {}).get('_t')),
               release_completed=rel((first(cu, 'ORDINARY_RELEASE_COMPLETED', mine) or {}).get('_t')),
               abl_permit_returned=rel((first(cu, 'ORD_TIMEOUT_PERMIT_RETURNED', lambda e: e.get('ue') == ue1) or {}).get('_t')),
               quarantined=rel((first(cu, 'ORDINARY_QUARANTINED', mine) or {}).get('_t')),
               pt_events=';'.join(f"{e['_ev']}@{rel(e['_t'])}" for e in cu if e['_fam'] == 'EBAR_PT')[:400],
               cu_rel_cmd_recorded=';'.join(f"{e.get('sender')}:du_ue={e.get('du_ue')}@{rel(e['_t'])}" for e in cu
                                            if e['_ev'] == 'REL_CMD_RECORDED' and e.get('cu_ue') == ue1)[:300])
    t_need = []
    # UE1's source context at ebarxn-target-du is the one with UE1's RNTI (its IGNORE_HO line); the CU later gives UE1's
    # number to UE2, so the source DU's events are matched by that RNTI.  The target context at ebarxn-target-du2: the
    # first events of UE1's number there within 3 s of the time-out (UE2 reaches that DU only with the later admission
    # probe, after o + 5 s).
    m = re.search(r'RNTI (?:0x)?([0-9a-fA-F]{4})', pin.get('ignore_ho_line') or '')
    src_rnti = m.group(1).lower() if m else None
    row['ue1_source_rnti_known'] = src_rnti is not None
    for role, du in (('source', 'ebarxn-target-du'), ('target', 'ebarxn-target-du2')):
        de = [e for e in evs(read(d, du)) if e['_t'] and to - 5 * 10**6 <= e['_t'] <= (hi if role == 'source' else to + 3000 * 10**6)
              and e.get('cu_ue') == ue1 and (role == 'target' or (e.get('du_ue') or '').lower() == src_rnti)]
        cmd = first(de, 'REL_CMD_RECEIVED'); cl = first(de, 'CLEANUP_COMPLETE')
        duue = int(cl['du_ue'], 16) if cl and cl.get('du_ue') else (int(cmd['du_ue'], 16) if cmd and cmd.get('du_ue') else None)
        mt = first(cu, 'REL_COMPLETE_MATCHED', lambda e: e.get('cu_ue') == ue1 and duue is not None and e.get('du_ue') == str(duue))
        row.update({f'{role}_cmd_received': rel((cmd or {}).get('_t')), f'{role}_cmd_rrc_container': (cmd or {}).get('rrc_container'),
                    f'{role}_cleanup_complete': rel((cl or {}).get('_t')), f'{role}_cleanup_cause': (cl or {}).get('cause'),
                    f'{role}_complete_matched': rel((mt or {}).get('_t'))})
        t_need += [(cl or {}).get('_t'), (mt or {}).get('_t')]
    ue1log = read(d, 'ebarxn-ue')
    row['ue1_rrc_release'] = any('RRCRelease' in x and (lns(x) or 0) >= to for x in ue1log)
    if orl is None:
        # no ORDINARY_RELEASED: the return on release evidence does not come; the build that returns the permit at the
        # time-out has returned it before (ORD_TIMEOUT_PERMIT_RETURNED)
        row['permit_after_both_contexts'] = ('no return on release evidence; returned at the time-out'
                                             if row.get('abl_permit_returned') is not None else 'no return on release evidence')
    elif None in t_need:
        row['permit_after_both_contexts'] = 'no (missing: ' + ','.join(n for n, t in zip(('src cleanup', 'src matched', 'tgt cleanup', 'tgt matched'), t_need) if t is None) + ')'
    else:
        row['permit_after_both_contexts'] = 'yes' if orl['_t'] >= max(t_need) else f"no (permit {rel(orl['_t'])} before {rel(max(t_need))})"
    return row


def main():
    dn = RUNS.arg('--dir', 'stack')
    out = RUNS.EXP / dn / RUNS.arg('--out', 'results'); out.mkdir(parents=True, exist_ok=True)
    rows = [check(m['run_dir'], m) for m in RUNS.records(dirs=(dn,), scenarios=SCEN)]
    cols = [('run', 'Run'), ('image', 'Build'), ('abl_permit_returned', 'Permit returned at the time-out'),
            ('source_cmd_received', 'Source DU: command received'), ('source_cleanup_complete', 'Source DU: context removed'),
            ('source_complete_matched', 'Source Complete matched'), ('target_cmd_received', 'Target DU: command received'),
            ('target_cleanup_complete', 'Target DU: context removed'), ('target_complete_matched', 'Target Complete matched'),
            ('permit', 'Permit returned on release evidence (reason)'), ('ue1_rel', 'UE1 received an RRC Release'),
            ('permit_after_both_contexts', 'Permit after both contexts removed')]
    view = [{**r, 'run': f"`{r['tag']}`", 'ue1_rel': 'yes' if r.get('ue1_rrc_release') else 'no',
             'permit': None if r.get('ordinary_released') is None else f"{r['ordinary_released']} ({r.get('released_reason') or '–'})"} for r in rows]
    md = ['# Permit of a handover that the UE does not complete, against both DU contexts', '',
          'ms after the booking\'s ORDINARY_TIMEOUT; source = ebarxn-target-du (UE1\'s serving DU), target = ebarxn-target-du2. '
          'The last column says whether the permit is returned on release evidence (ORDINARY_RELEASED) after both DUs have '
          'removed their context and both Release Completes are matched; "Permit returned at the time-out" is the return of the '
          'build that returns the permit at the time-out (EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED). The time-out after o, the release '
          'gate, the RRC container of each command, the deferred and completed release, the CU\'s release commands and the EBAR_PT '
          'lines of each run: `release_check.jsonl`.', '',
          '| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
    md += ['| ' + ' | '.join('–' if r.get(c) is None else str(r.get(c)) for c, _ in cols) + ' |' for r in view]
    (out / 'RELEASE_CHECK.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    with open(out / 'release_check.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    for r in rows:
        print(r['tag'], r.get('image'), r.get('permit_after_both_contexts'))


if __name__ == '__main__':
    main()
