#!/usr/bin/env python3
"""Write a trail with the compiled depth-first pan and pan -i for VIOLATED rows that have none
(rows where the -DBFS build of SPIN 6.5.2 reports no error).

Usage: python3 regen_trails.py ROW [ROW ...]   (in $EBAR_RUNS/release_complete)
"""
import json, os, subprocess, sys
SPIN = os.environ.get('SPIN', 'spin')
M2 = os.path.join(os.environ.get('EBAR_RUNS', '/tmp/ebar_runs'), 'release_complete')
WORK = os.path.join(M2, 'runs')
TRAILS = os.path.join(M2, 'out', 'trails')
os.makedirs(TRAILS, exist_ok=True)
for name in sys.argv[1:]:
    d = os.path.join(WORK, name)
    res = json.load(open(os.path.join(d, 'result.json')))
    if res['status'] != 'VIOLATED':
        print(name, 'not violated, skipped'); continue
    t = os.path.join(d, 'm.pml.trail')
    if os.path.exists(t):
        os.remove(t)
    try:
        p = subprocess.run(['./pan', '-i', '-m1200'], cwd=d, capture_output=True, text=True, timeout=900)
        out = p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        print(name, 'timeout'); continue
    open(os.path.join(d, 'dfs_i.out'), 'w').write(out)
    if not os.path.exists(t):
        print(name, 'no trail'); continue
    tr = subprocess.run([SPIN, '-t', 'm.pml'], cwd=d, capture_output=True, text=True)
    steps = [l.strip()[5:] for l in tr.stdout.splitlines() if l.strip().startswith('STEP ')]
    viol = [l for l in tr.stdout.splitlines() if 'assertion violated' in l]
    with open(os.path.join(TRAILS, name + '.txt'), 'w') as fh:
        fh.write('# %s  %s  DFS trail shortened with pan -i, %d protocol steps\n' % (name, viol[0].strip() if viol else '?', len(steps)))
        fh.write('# config: %s\n' % json.dumps(res['cfg'], sort_keys=True))
        for i, s in enumerate(steps, 1):
            fh.write('%2d %s\n' % (i, s))
    res['trail_steps'] = len(steps); res['trail_method'] = 'dfs -i'
    json.dump(res, open(os.path.join(d, 'result.json'), 'w'))
    print(name, 'trail', len(steps), 'steps', flush=True)
