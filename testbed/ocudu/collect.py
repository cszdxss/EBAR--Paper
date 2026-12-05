#!/usr/bin/env python3
"""What a second-stack run stores, and its outcome.

    collect.py <work_dir> <logs_dir> <scenario> <tag> <switch> <status> [error]
        writes into logs_dir: the log extracts, the echo replies, events.txt, run_info.txt, controller.log (controller
        scenarios) and result.json
    collect.py --outcome <run_dir>
        prints the outcome computed from the stored files of a run (an archived run directory works too)

An extract keeps the key-identifier, handover, F1 and random-access lines of a log, each as
'<line number in the raw log>\t<line>'. Lines that name the subscriber or carry key material are dropped, and so is
every line that contains one of the subscriber's values. The UE's standard output itself (it prints the subscriber
configuration), packet captures and the configuration files are never stored.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CORE_IMAGE = os.environ.get('EBAR_S2_CORE_IMAGE', 'second-stack-core:latest')
import runfiles  # noqa: E402

GNB_KEEP = re.compile(r'EBAR-MC|Trigger intra-CU|Target Routine" (started|finished|failed)|'
                      r'UEContext(Setup|Modification|Release)(Request|Response|Command|Complete)|'
                      r'rrcReestablishmentRequest|PathSwitch|Path Switch|HandoverRequest|Xn|Discarding received')
UE_KEEP = re.compile(r'EBAR-MC|Initial sync successful|RA procedure succeeded|RAR reception failed|T304|re-establishment|'
                     r'Received reconfigurationWithSync|RRCSetup in response|Received masterKeyUpdate')
DROP = re.compile(r'(?i)\bimsi\b|\bsupi\b|\bsuci\b|imeisv|\bki=|\bopc\b|\buicc\b|K_gNB|K_enc|K_int|\bkey\s*=\s*["0-9a-fA-F]')
PING_KEEP = re.compile(r'^\[\d+\.\d+\] \d+ bytes from .*icmp_seq=\d+|packets transmitted')
SOURCES = (('cu.log', 'cu_extract.txt', GNB_KEEP), ('gnbx.log', 'gnbx_extract.txt', GNB_KEEP),
           ('ue_stdout.log', 'ue_extract.txt', UE_KEEP))


def subscriber_values():
    p = os.path.join(os.environ.get('EBAR_S2_ROOT', ''), 'subscriber.env')
    vals = []
    if os.path.exists(p):
        for x in open(p, encoding='utf-8').read().splitlines():
            if '=' in x and not x.lstrip().startswith('#'):
                v = x.split('=', 1)[1].strip().strip('"\'')
                if len(v) >= 6:
                    vals.append(v.lower())
    return vals


def read_lines(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8', errors='replace') as fh:
        return fh.read().splitlines()


def extract(work, logs):
    secret = subscriber_values()
    clean = lambda ln: not DROP.search(ln) and not any(v in ln.lower() for v in secret)
    os.makedirs(logs, exist_ok=True)
    for src, dst, keep in SOURCES:
        lines = read_lines(os.path.join(work, src))
        out = ['%d\t%s' % (i + 1, ln) for i, ln in enumerate(lines) if keep.search(ln) and clean(ln)]
        if lines:
            open(os.path.join(logs, dst), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    ping = [ln for ln in read_lines(os.path.join(work, 'ping.log')) if PING_KEEP.search(ln) and clean(ln)]
    if ping:
        open(os.path.join(logs, 'ping_replies.txt'), 'w', encoding='utf-8').write('\n'.join(ping) + '\n')
    for src, dst in (('events.txt', 'events.txt'), ('run_info.txt', 'run_info.txt'), ('controller.log', 'controller.log')):
        lines = [ln for ln in read_lines(os.path.join(work, src)) if clean(ln)]
        if os.path.exists(os.path.join(work, src)):
            open(os.path.join(logs, dst), 'w', encoding='utf-8').write('\n'.join(lines) + ('\n' if lines else ''))
    # last guard: no stored file may contain a subscriber value
    leaked = []
    for fn in os.listdir(logs):
        t = open(os.path.join(logs, fn), encoding='utf-8', errors='replace').read().lower()
        if any(v in t for v in secret):
            os.remove(os.path.join(logs, fn)); leaked.append(fn)
    return leaked


def ts_cu(line):
    return datetime.fromisoformat(line[:26]).replace(tzinfo=timezone.utc).timestamp()


def epoch(line):
    try:
        return float(line.split()[0])
    except (IndexError, ValueError):
        return None


def outcome(R):
    cu = runfiles.numbered(R, 'cu'); ue = runfiles.numbered(R, 'ue')
    ping = runfiles.plain(R, 'ping_replies.txt'); ev = runfiles.plain(R, 'events.txt')
    ctrl = runfiles.plain(R, 'controller.log')
    o = {}
    psa = next((l for _, l in cu if 'Path Switch Ack NCC=' in l), None)
    o['xn_arrival'] = any('"Path Switch Procedure" finished successfully' in l for _, l in cu)
    o['path_switch_ack_ncc'] = int(re.search(r'NCC=(\d+)', psa).group(1)) if psa else None
    trig = [k for k, (n, l) in enumerate(cu) if 'Trigger intra-CU' in l]
    o['handover'] = bool(trig)
    if trig:
        n0, l0 = cu[trig[-1]]; t0 = ts_cu(l0)
        seg = [l for n, l in cu if n0 <= n < n0 + 120]
        disp = next((re.search(r'HO dispatch: target_ue=(\d+) target_pci=(\d+) same_du=(\w+) key=(\S+)', l) for l in seg
                     if 'HO dispatch' in l), None)
        mv = next((re.search(r'vertical derivation from unused NH pci=(\d+) .*?ncc (\d+) -> (\d+) tag (\w+) -> (\w+)', l)
                   for l in seg if 'vertical derivation from unused NH' in l), None)
        mh = next((re.search(r'horizontal derivation pci=(\d+) .*?ncc=(\d+) tag (\w+) -> (\w+)', l)
                   for l in seg if 'horizontal derivation' in l), None)
        if mv:
            o.update(cu_derivation='vertical', cu_pci=int(mv.group(1)), cu_ncc_before=int(mv.group(2)),
                     cu_ncc_after=int(mv.group(3)), cu_key_id_before=mv.group(4), cu_key_id_after=mv.group(5))
        elif mh:
            o.update(cu_derivation='horizontal', cu_pci=int(mh.group(1)), cu_ncc_before=int(mh.group(2)),
                     cu_ncc_after=int(mh.group(2)), cu_key_id_before=mh.group(3), cu_key_id_after=mh.group(4))
        o['target_pci'] = int(disp.group(2)) if disp else o.get('cu_pci')
        routine = next((l for l in seg if 'Target Routine" finished' in l or 'Target Routine" failed' in l), '')
        o['target_routine'] = 'succeeded' if 'finished successfully' in routine else ('failed' if routine else 'not seen')
        o['target_routine_ms'] = round(1000 * (ts_cu(routine) - t0)) if routine else None
        tgt = re.search(r'ue=(\d+): "Intra CU Handover Target Routine" started', '\n'.join(seg))
        tu = tgt.group(1) if tgt else 'x'
        ci = [l for l in seg if f'Rx PDU du=0 ue={tu} ' in l and 'UEContextModificationResponse' in l]
        rel = [l for l in seg if 'UEContextReleaseComplete' in l and f'ue={tu} ' not in l]
        o['modification_response_ms'] = round(1000 * (ts_cu(ci[-1]) - t0)) if ci else None
        o['source_release_complete_ms'] = round(1000 * (ts_cu(rel[0]) - t0)) if rel else None
        o['handover_cu_time'] = l0[:26]
    sync = [k for k, (n, l) in enumerate(ue) if 'Received reconfigurationWithSync' in l]
    if sync:
        jk = sync[-1]; nj, lj = ue[jk]; tj = float(lj.split()[0])
        # the UE's threads may write the key line shortly before or after the reconfigurationWithSync line:
        # take the key line nearest to it within 20 raw log lines
        uek = sorted(((abs(n - nj), l) for n, l in ue if nj - 20 <= n < nj + 20 and 'EBAR-MC UE key' in l
                      and 'derivation' in l), key=lambda x: x[0])
        mu = re.search(r'(vertical|horizontal|rejected) derivation pci=(\d+).*?ncc (\d+) -> (\d+) tag (\w+) -> (\w+)',
                       uek[0][1]) if uek else None
        if mu:
            o.update(ue_derivation=mu.group(1), ue_pci=int(mu.group(2)), ue_ncc_before=int(mu.group(3)),
                     ue_ncc_after=int(mu.group(4)), ue_key_id_before=mu.group(5), ue_key_id_after=mu.group(6))
        o['ho_random_accesses'] = sum(1 for n, l in ue[jk:] if 'RA procedure succeeded' in l and float(l.split()[0]) < tj + 6)
    o['key_ids_equal'] = (bool(o.get('cu_key_id_after')) and
                          (o.get('cu_key_id_before'), o.get('cu_key_id_after')) == (o.get('ue_key_id_before'), o.get('ue_key_id_after')))
    # echo replies (UE -> UPF gateway every 20 ms): largest gap around the handover and over the whole run
    t = [float(re.match(r'\[(\d+\.\d+)\]', l).group(1)) for l in ping if l.startswith('[') and 'bytes from' in l]
    hot = [epoch(l) for l in ev if ' ho serving' in l] + [epoch(l) for l in ctrl if 'DUE reached' in l]
    hot = sorted(x for x in hot if x) or ([ts_cu(o['handover_cu_time'])] if trig else [])
    win = [x for x in t if hot and hot[-1] - 1 <= x <= hot[-1] + 8]
    o['echo_replies'] = len(t)
    o['echo_gap_ho_ms'] = round(1000 * max((b - a for a, b in zip(win, win[1:])), default=0)) if win else None
    o['echo_gap_max_ms'] = round(1000 * max((b - a for a, b in zip(t, t[1:])), default=0)) if t else None
    if ctrl:
        armed = next((l for l in ctrl if ' ARMED ' in l), None)
        dec = next((l for l in ctrl if ' CARRIED ' in l or ' DUE reached' in l), None)
        due_in = int(re.search(r'due_in=(\d+)s', armed).group(1)) if armed else None
        o['controller_branch'] = (('carried' if ' CARRIED ' in dec else 'dedicated') if dec else
                                  ('armed, no decision' if armed else 'not armed'))
        o['controller_armed_at'] = epoch(armed) if armed else None
        o['controller_due_in_s'] = due_in
        o['controller_due_at'] = epoch(armed) + due_in if armed else None
        o['controller_decision_at'] = epoch(dec) if dec else None
        o['controller_decision_after_armed_s'] = round(epoch(dec) - epoch(armed), 3) if dec and armed else None
        o['controller_done'] = any(' DONE ' in l for l in ctrl)
    return o


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ''


def stack():
    S2 = os.environ.get('EBAR_S2_ROOT', '')
    cmake = read_lines(os.path.join(S2, 'build', 'cmake-ocudu-mc.log'))
    ver = next((re.search(r'Building OCUDU version (\S+)', l).group(1) for l in cmake if 'Building OCUDU version' in l), None)
    hist = sh('docker', 'history', '--no-trunc', '--format', '{{.CreatedBy}}', CORE_IMAGE)
    o5 = re.search(r'OPEN5GS_VERSION=(v[\d.]+)', hist)
    src = lambda d: os.path.join(S2, 'src', d)
    # the UE's version: the nearest tag and the number of commits after it (git describe without the commit suffix)
    ue_ver = re.sub(r'-g[0-9a-f]+$', '', sh('git', '-C', src('oai-mc'), 'describe', '--tags', '--always'))
    return {
        'ocudu': {'version': ver, 'patch': sh('git', '-C', src('ocudu-mc'), 'diff', '--shortstat')},
        'ue': {'project': 'OpenAirInterface nrUE', 'version': ue_ver,
               'patch': sh('git', '-C', src('oai-mc'), 'diff', '--shortstat')},
        'open5gs': {'version': o5.group(1) if o5 else None},
    }


def steps(ev):
    t_att = next((epoch(l) for l in ev if l.split()[1:2] == ['attached']), None)
    out = []
    for l in ev:
        t = epoch(l)
        if t is None:
            continue
        out.append({'t': round(t, 3), 't_after_attach_s': round(t - t_att, 3) if t_att else None,
                    'step': l.split(None, 1)[1] if len(l.split(None, 1)) > 1 else ''})
    return out


def main():
    if sys.argv[1] == '--outcome':
        print(json.dumps(outcome(sys.argv[2]), indent=1)); return
    work, logs, scen, tag, switch, status = sys.argv[1:7]
    error = sys.argv[7] if len(sys.argv) > 7 else ''
    leaked = extract(work, logs)
    if leaked:
        status = 'FAILED'; error = (error + '; ' if error else '') + 'subscriber value found, file not stored: ' + ', '.join(leaked)
    res = {'scenario': scen, 'tag': tag, 'status': status}
    if status != 'OK':
        res['error'] = error
    ev = runfiles.plain(logs, 'events.txt')
    res.update({'stack': stack(), 'switch': int(switch), 'steps': steps(ev), 'outcome': outcome(logs)})
    with open(os.path.join(logs, 'result.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh, indent=1)
    o = res['outcome']
    print('%s %s: %s | %s %s ncc %s->%s pci %s | key ids equal %s | RA %s | routine %s %s ms | branch %s' % (
        tag, scen, status, o.get('cu_derivation'), o.get('ue_derivation'), o.get('cu_ncc_before'), o.get('cu_ncc_after'),
        o.get('target_pci'), o.get('key_ids_equal'), o.get('ho_random_accesses'), o.get('target_routine'),
        o.get('target_routine_ms'), o.get('controller_branch', '-')))


if __name__ == '__main__':
    main()
