#!/usr/bin/env python3
"""Per-run quantities of the runs of the series `variants` (HELD, NONCOMPLETE, NONCOMPLETE2_DELAY on the changed
builds and on the evaluated build), from the stored runs: UE2's reservation, key confirmed, UE2 holds UE1's former CU
UE number, UE2 receives an RRCRelease and is removed, the permit's return (EBAR_ABL / ORDINARY_RELEASED) after the
time-out, UE1's source and target DU contexts.

    python -B analysis/variants_check.py [--out results]      -> <out>/VARIANTS.md, variants.jsonl
"""
import gzip, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'stack' / 'analysis'))
import runs as RUNS                                                   # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)")
TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
KV = re.compile(r"(\w+)=([-\w.]+)")


def lns(ln):
    m = T_NS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, '0')[:9]) if m else None


def read(d, n):
    p = d / (n + '.log.gz')
    return gzip.open(p, 'rt', encoding='utf-8', errors='replace').read().splitlines() if p.exists() else []


def row(d, m):
    r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    o = (r.get('obligation') or {}).get('exposure_ns_t_h'); ids = r.get('ue_ids') or {}
    ue1, ue2 = str(ids.get('UE1_target')), str(ids.get('UE2_target'))
    rs = r.get('reservation') or {}; kc = r.get('key_confirmed') or {}
    cu = read(d, 'ebarxn-target-cucp'); u2 = read(d, 'ebarxn-ue2')
    pin = r.get('UE1_pin') or {}; to = lns(pin.get('timeout_line') or '')
    rel = lambda t: None if t is None or o is None else round((t - o) / 1e6, 1)
    abl = next((lns(x) for x in cu if 'EBAR_ABL event=ORD_TIMEOUT_PERMIT_RETURNED' in x), None)
    orl = next((x for x in cu if 'event=ORDINARY_RELEASED ' in x and f' ue={ue1} ' in x and to and lns(x) >= to), None)
    rrc2 = [lns(x) for x in u2 if 'RRCRelease' in x and o and (lns(x) or 0) >= o]
    gate = next((x for x in cu if 'V76_RELEASE_GATE' in x and ('DELAY' in x or 'HELD' in x or 'late' in x)), None)
    # UE1's source DU context (ebarxn-target-du, UE1's RNTI from its IGNORE_HO line): its removal after the time-out
    mr = re.search(r'RNTI (?:0x)?([0-9a-fA-F]{4})', pin.get('ignore_ho_line') or '')
    rnti = mr.group(1).lower() if mr else None
    src_rm = next((lns(x) for x in read(d, 'ebarxn-target-du') if rnti and 'EBAR_R5_DU event=CLEANUP_COMPLETE' in x
                   and f'du_ue={rnti} ' in x.lower() and to and (lns(x) or 0) >= to), None)
    tgt_rm = next((lns(x) for x in read(d, 'ebarxn-target-du2') if 'EBAR_R5_DU event=CLEANUP_COMPLETE' in x
                   and f' cu_ue={ue1} ' in x and to and to <= (lns(x) or 0) <= to + 3 * 10**9), None)
    obs_end = o + int((r.get('timing_ms') or {}).get('observation', 5000)) * 10**6 if o else None
    permit = abl if abl else (lns(orl) if orl else None)
    return {'tag': m['tag'], 'scenario': m['scenario'], 'image': m.get('image'), 'status': m.get('status'),
            'K': (r.get('target_cucp_env') or {}).get('OAI_EBAR_DEADLINE_CAP_K'),
            'obs_ms': (r.get('timing_ms') or {}).get('observation'),
            'ue2_has_ue1_number': ue1 == ue2, 'reservation': rs.get('event') + ('' if rs.get('event') == 'ARMED' else f" code {rs.get('code')}") if rs.get('event') else None,
            'reservation_ms': rs.get('ms_from_t_h'), 'key_confirmed_ms': kc.get('ms_from_t_h'),
            'timeout_ms': rel(to), 'abl_permit_returned_ms': rel(abl), 'ordinary_released_ms': rel(lns(orl) if orl else None),
            'released_reason': dict(KV.findall(orl)).get('reason') if orl else None,
            'ue2_rrc_release_ms': rel(rrc2[0]) if rrc2 else None, 'ue2_removed': r.get('ue2_removed'),
            'target_context_removed_ms': rel(tgt_rm), 'source_context_removed_ms': rel(src_rm),
            'permit_returned_ms': rel(permit),
            'source_present_after_permit_ms': (round((src_rm - permit) / 1e6, 1) if src_rm and permit
                                               else ('to the end of the log' if permit else None)),
            'permit_returned_in_observation': bool(permit and obs_end and permit <= obs_end),
            'release_gate_line': (gate or '').strip()[:160] or None}


def main():
    out = HERE.parent / RUNS.arg('--out', 'results'); out.mkdir(parents=True, exist_ok=True)
    rows = [row(m['run_dir'], m) for m in RUNS.records(dirs=('stack_variants',), series=('variants',),
                                                       scenarios=('HELD', 'NONCOMPLETE', 'NONCOMPLETE2_DELAY'))]
    def rng(v):
        v = [x for x in v if isinstance(x, (int, float))]
        return "–" if not v else f"{min(v)}" if min(v) == max(v) else f"{min(v)} to {max(v)}"

    def permit(r):
        parts = []
        if r.get('abl_permit_returned_ms') is not None:
            parts.append(f"{r['abl_permit_returned_ms']} at the time-out")
        if r.get('ordinary_released_ms') is not None:
            parts.append(f"{r['ordinary_released_ms']} on release evidence ({r.get('released_reason') or '–'})")
        return "; ".join(parts) or None

    order = ('HELD', 'NONCOMPLETE', 'NONCOMPLETE2_DELAY')
    builds = ('EVAL', 'NO_REQUEST_CHECK', 'PERMIT_AT_TIMEOUT', 'BOOKINGS_BY_F1_ID')
    key = lambda r: (order.index(r['scenario']) if r['scenario'] in order else 9, builds.index(r['image']) if r['image'] in builds else 9)
    md = ['# Runs on the builds with one check changed and on the evaluated build', '',
          'Times in ms from o. Permit = EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED (the build that returns the permit at the time-out) or '
          'ORDINARY_RELEASED (release evidence); source / target context = CLEANUP_COMPLETE of UE1\'s context at ebarxn-target-du / '
          'ebarxn-target-du2 after the booking\'s time-out. A permit counts as returned within the observation when it comes back '
          'in either way. "to the end of the log": the source context is still at the DU when its log ends.', '',
          '## Per scenario and build', '',
          '| Scenario | Build | Runs | UE2 holds UE1\'s former CU UE number | UE2\'s reservation | Key confirmed | … ms from o | '
          'Permit returned within the observation | UE2 receives an RRC Release | … ms from o |',
          '|---|---|---|---|---|---|---|---|---|---|']
    grp = {}
    for r in sorted(rows, key=key):
        grp.setdefault((r['scenario'], r['image']), []).append(r)
    for (sc, im), rs in grp.items():
        res = {}
        for r in rs:
            res[r.get('reservation')] = res.get(r.get('reservation'), 0) + 1
        kc = [r['key_confirmed_ms'] for r in rs if r.get('key_confirmed_ms') is not None]
        rr = [r['ue2_rrc_release_ms'] for r in rs if r.get('ue2_rrc_release_ms') is not None]
        md.append(f"| {sc} | {im} | {len(rs)} | {sum(bool(r.get('ue2_has_ue1_number')) for r in rs)} | "
                  + ", ".join(f"{k} ({n})" for k, n in res.items()) + f" | {len(kc)} | {rng(kc)} | "
                  f"{sum(bool(r.get('permit_returned_in_observation')) for r in rs)} | {len(rr)} | {rng(rr)} |")
    cols = [('run', 'Run'), ('image', 'Build'), ('K', 'K'), ('obs_ms', 'Observation'), ('ue1n', "UE2 holds UE1's former CU UE number"),
            ('res', "UE2's reservation (at)"), ('key_confirmed_ms', 'Key confirmed'), ('timeout_ms', "Booking's time-out"),
            ('permit', 'Permit returned'), ('target_context_removed_ms', 'Target context removed'),
            ('source_context_removed_ms', 'Source context removed'), ('source_present_after_permit_ms', 'Source context present after the permit'),
            ('ue2_rrc_release_ms', 'UE2 receives an RRC Release')]
    md += ['', '## Per run', '', 'UE2\'s removal at the CU and the release-gate line of each run: `variants.jsonl`.', '',
           '| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
    for sc in order:
        for r in sorted((r for r in rows if r['scenario'] == sc), key=lambda r: (key(r), r['tag'])):
            v = {**r, 'run': f"`{r['tag']}`", 'ue1n': 'yes' if r.get('ue2_has_ue1_number') else 'no', 'permit': permit(r),
                 'res': f"{r.get('reservation')} ({r.get('reservation_ms')})" if r.get('reservation') else None}
            md.append('| ' + ' | '.join('–' if v.get(c) is None else str(v.get(c)) for c, _ in cols) + ' |')
    (out / 'VARIANTS.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    with open(out / 'variants.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    print('\n'.join(md[:6]))


if __name__ == '__main__':
    main()
