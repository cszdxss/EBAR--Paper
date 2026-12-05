#!/usr/bin/env python3
"""Run the attribution matrix (Linux, SPIN 6.5.2).

usage: python3 run_matrix.py [--jobs N] [--only SUBSTR]
Rows go to $EBAR_RUNS/release_complete/runs/<row>/result.json (a rerun resumes); RESULTS.json and trails/ to
$EBAR_RUNS/release_complete/out.  A violated row is searched again with -DBFS and its trail saved (STEP lines only).
"""
import json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_attr  # noqa: E402

SPIN = os.environ.get('SPIN', 'spin')
M2 = os.path.join(os.environ.get('EBAR_RUNS', '/tmp/ebar_runs'), 'release_complete')
WORK = os.path.join(M2, 'runs')
OUT = os.path.join(M2, 'out')
TRAILS = os.path.join(OUT, 'trails')

PROPS = {1: 'P1', 2: 'P1w', 3: 'P2', 4: 'P3', 5: 'W1', 6: 'W2', 7: 'W3'}
ABL = ['none', 'A_NOTX', 'A_NOEP', 'A_NOEPC', 'A_NOEPT', 'A_NODU', 'A_NOONCE', 'A_NOEXCL']
TRN = {1: 'T1', 2: 'T2a', 3: 'T2b', 4: 'T3'}
BASE = dict(NU=1, MAXG=4, NHO=3, MAXF=2, QCAP=3, ICAP=3, NUNT=1, NREP=1, NCAN=1, NCLOSE=1,
            DUL=0, UNK=1, DUDELAY=0, HOREL=0)
CUB = {'rep': dict(NREP=1), 'norep': dict(NREP=0)}


def rows():
    out = []
    # main matrix: one UE, T1 / T2b / T3, both CU behaviour classes, all ablations, P1..P3
    for tr in (1, 3, 4):
        for cb, cbv in CUB.items():
            for ab in ABL:
                for chk in (1, 2, 3, 4):
                    cfg = dict(BASE, TR=tr, CHK=chk, **cbv)
                    if ab != 'none':
                        cfg[ab] = 1
                    out.append(('main', '%s_%s_%s_%s' % (TRN[tr], cb, ab, PROPS[chk]), cfg))
            for chk in (5, 6, 7):  # non-vacuity witnesses, all checks on
                out.append(('witness', '%s_%s_none_%s' % (TRN[tr], cb, PROPS[chk]), dict(BASE, TR=tr, CHK=chk, **cbv)))
    # sensitivity (all checks on): DU and CU-RRC behaviour switches
    sens = {'DUpair': dict(DUL=1), 'DUsilent': dict(UNK=0), 'DUdelay': dict(DUDELAY=1),
            'HOafterREL': dict(HOREL=1), 'F3': dict(MAXF=3)}
    for tr in (1, 3):
        for cb, cbv in CUB.items():
            for sn, sv in sens.items():
                for chk in (1, 2, 3, 4):
                    cfg = dict(BASE, TR=tr, CHK=chk, **cbv)
                    cfg.update(sv)
                    out.append(('sens', '%s_%s_%s_%s' % (TRN[tr], cb, sn, PROPS[chk]), cfg))
    # two UEs (smaller budgets): T1, T2a (stream per UE), T2b
    for tr in (1, 2, 3):
        for cb, cbv in CUB.items():
            for chk in (1, 2, 3, 4):
                cfg = dict(BASE, NU=2, MAXG=4, NHO=2, MAXF=1, TR=tr, CHK=chk, **cbv)
                out.append(('twoUE', '%s_%s_2UE_%s' % (TRN[tr], cb, PROPS[chk]), cfg))
    return out


def parse(txt):
    r = {}
    m = re.search(r'errors: (\d+)', txt); r['errors'] = int(m.group(1)) if m else None
    m = re.search(r'(\d+) states, stored', txt); r['states'] = int(m.group(1)) if m else None
    m = re.search(r'(\d+) states, matched', txt); r['matched'] = int(m.group(1)) if m else None
    m = re.search(r'depth reached (\d+)', txt); r['depth'] = int(m.group(1)) if m else None
    r['full_search'] = 'Full statespace search' in txt
    r['truncated'] = bool(re.search(r'max search depth too small|out of memory|search not completed|aborted', txt))
    m = re.search(r'assertion violated (.*?) \(at depth (\d+)\)', txt)
    r['violated'] = m.group(1) if m else None
    return r


def run(row, timeout=1800):
    kind, name, cfg = row
    d = os.path.join(WORK, name)
    os.makedirs(d, exist_ok=True)
    cache = os.path.join(d, 'result.json')
    if os.path.exists(cache):  # resumable: reuse a finished row with the identical configuration
        old = json.load(open(cache))
        if old.get('cfg') == cfg and old.get('status') in ('HOLDS', 'VIOLATED'):
            return old
    res = _run(kind, name, cfg, d, timeout)
    json.dump(res, open(cache, 'w'))
    return res


def _run(kind, name, cfg, d, timeout):
    pml = os.path.join(d, 'm.pml')
    open(pml, 'w').write(gen_attr.gen(cfg))
    res = dict(kind=kind, name=name, cfg=cfg)
    t0 = time.time()
    subprocess.run([SPIN, '-a', 'm.pml'], cwd=d, check=True, capture_output=True)
    subprocess.run(['gcc', '-O1', '-DCOLLAPSE', '-DSAFETY', '-DNOCLAIM', '-DVECTORSZ=4096', '-DMEMLIM=1900',
                    '-w', '-o', 'pan', 'pan.c'], cwd=d, check=True)
    for f in ('m.pml.trail',):
        if os.path.exists(os.path.join(d, f)):
            os.remove(os.path.join(d, f))
    try:
        p = subprocess.run(['./pan', '-m200000'], cwd=d, capture_output=True, text=True, timeout=timeout)
        out = p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        res.update(status='TIMEOUT', seconds=round(time.time() - t0, 1)); return res
    open(os.path.join(d, 'dfs.out'), 'w').write(out)
    res['dfs'] = parse(out)
    if res['dfs']['errors'] == 0 and not res['dfs']['truncated']:
        res['status'] = 'HOLDS'
    elif res['dfs']['errors']:
        res['status'] = 'VIOLATED'
        os.remove(os.path.join(d, 'm.pml.trail'))
        subprocess.run(['gcc', '-O1', '-DBFS', '-DSAFETY', '-DNOCLAIM', '-DVECTORSZ=4096', '-DMEMLIM=1900',
                        '-w', '-o', 'panb', 'pan.c'], cwd=d, check=True)
        try:
            pb = subprocess.run(['./panb'], cwd=d, capture_output=True, text=True, timeout=timeout)
            outb = pb.stdout + pb.stderr
            res['bfs'] = parse(outb)
            if os.path.exists(os.path.join(d, 'm.pml.trail')):
                tr = subprocess.run([SPIN, '-t', 'm.pml'], cwd=d, capture_output=True, text=True)
                steps = [l.strip()[5:] for l in tr.stdout.splitlines() if l.strip().startswith('STEP ')]
                res['trail_steps'] = len(steps)
                os.makedirs(TRAILS, exist_ok=True)
                with open(os.path.join(TRAILS, name + '.txt'), 'w') as fh:
                    fh.write('# %s  violated %s  shortest (BFS) trail, %d protocol steps\n' % (name, res['bfs']['violated'], len(steps)))
                    fh.write('# config: %s\n' % json.dumps(cfg, sort_keys=True))
                    for i, s in enumerate(steps, 1):
                        fh.write('%2d %s\n' % (i, s))
        except subprocess.TimeoutExpired:
            res['bfs'] = 'TIMEOUT'
    else:
        res['status'] = 'INCOMPLETE'
    res['seconds'] = round(time.time() - t0, 1)
    return res


def main():
    jobs, only = 2, None
    a = sys.argv[1:]
    if '--jobs' in a: jobs = int(a[a.index('--jobs') + 1])
    if '--only' in a: only = a[a.index('--only') + 1]
    rs = [r for r in rows() if not only or only in r[1]]
    os.makedirs(WORK, exist_ok=True)
    results = []
    with ThreadPoolExecutor(jobs) as ex:
        for res in ex.map(run, rs):
            results.append(res)
            d = res.get('dfs', {})
            print('%-34s %-9s states=%s depth=%s trail=%s %.0fs' % (res['name'], res['status'], d.get('states'), d.get('depth'),
                  res.get('trail_steps'), res.get('seconds', 0)), flush=True)
    fn = os.path.join(OUT, 'RESULTS.json' if not only else 'RESULTS_partial.json')
    meta = dict(spin=subprocess.run([SPIN, '-V'], capture_output=True, text=True).stdout.strip(),
                generated=time.strftime('%Y-%m-%d %H:%M:%S'), props=PROPS, transports=TRN)
    json.dump(dict(meta=meta, results=results), open(fn, 'w'), indent=1)


if __name__ == '__main__':
    main()
