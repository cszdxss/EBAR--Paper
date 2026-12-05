"""Runner of the availability study (fixed seeds, resumable, at most 3 worker processes).

  python3 run_study.py [--law uniform|tail] [--mode ED|WC] [--due 40] [--tag main] [--ns 4,8,16,32]
                       [--ks 2,4] [--policies P0,...] [--mixes mix,a,...] [--ps 0,0.05,...]

Every run is one (N, K, p, mix, policy, seed).  The trace depends only on (seed, N, law) and
C_start = K; the fault draws are attached to the trace's keys and requests, so all policies and
all p values of a seed see the same arrivals and the same draws (paired comparison).
Raw results: out/raw/<tag>/results_N<N>_K<K>.jsonl, one JSON object per run, appended as runs
finish (partial results are kept; a rerun skips the runs already present).
"""
import sys, json, time, argparse, multiprocessing as mp
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent / 'shim'), str(Path(__file__).resolve().parent)]
from common_av import OUT, build, load, load_run_class
import gen_av, policies

RUN = None; ARGS = None


def init(so, args):
    global RUN, ARGS
    RUN = load_run_class(load(so)); ARGS = args


def job(a):
    N, K, p, mix, pol, seed = a
    law, mode, due = ARGS
    cfg = dict(gen_av.UNIFORM if law == 'uniform' else gen_av.TAIL, C=K)
    tr = gen_av.gen(seed, cfg, N=N)
    t0 = time.time()
    x = RUN(tr, mode, due, K, av=policies.av_cfg(pol, p, mix)).execute()
    r = x.result; r['wall_ms'] = round(1000 * (time.time() - t0), 1)
    return a, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--law', default='uniform'); ap.add_argument('--mode', default=policies.MODE)
    ap.add_argument('--due', type=int, default=policies.DUE); ap.add_argument('--tag', default='main')
    ap.add_argument('--ns', default=','.join(map(str, policies.NS))); ap.add_argument('--ks', default=','.join(map(str, policies.KS)))
    ap.add_argument('--policies', default=','.join(policies.POLICY_ORDER)); ap.add_argument('--mixes', default=None)
    ap.add_argument('--ps', default=None); ap.add_argument('--procs', type=int, default=3)
    a = ap.parse_args()
    assert a.procs <= 3
    ns = [int(x) for x in a.ns.split(',')]; ks = [int(x) for x in a.ks.split(',')]; pols = a.policies.split(',')
    mixes = a.mixes.split(',') if a.mixes else None; ps = [float(x) for x in a.ps.split(',')] if a.ps else None
    cells = [c for c in policies.grid() if c[0] in ns and c[1] in ks and (mixes is None or c[3] in mixes or c[2] == 0)
             and (ps is None or c[2] in ps)]
    d = OUT / 'raw' / a.tag; d.mkdir(parents=True, exist_ok=True)
    done = set()
    for f in d.glob('results_N*_K*.jsonl'):
        for line in f.read_text().splitlines():
            r = json.loads(line); done.add((r['N'], r['K'], r['p'], r['mix'], r['policy'], r['seed']))
    jobs = [(N, K, p, mix, pol, s) for (N, K, p, mix) in cells for pol in pols for s in policies.SEEDS
            if (N, K, p, mix, pol, s) not in done]
    jobs.sort(key=lambda j: (j[0], j[1]))
    meta = dict(law=a.law, mode=a.mode, due=a.due, policies={k: policies.POLICIES[k] for k in pols},
                mixes=policies.MIXES, seeds=policies.SEEDS, t_end=policies.T_END, lease_margin=policies.LEASE_MARGIN,
                cells=len(cells), jobs_total=len(jobs) + len(done), jobs_todo=len(jobs))
    (d / 'META.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(f'{len(jobs)} runs to do ({len(done)} already present) in {d}', flush=True)
    so = build('big', True)
    files = {}
    t0 = time.time(); n = 0
    with mp.Pool(a.procs, initializer=init, initargs=(str(so), (a.law, a.mode, a.due))) as pool:
        for (N, K, p, mix, pol, s), r in pool.imap_unordered(job, jobs, chunksize=4):
            key = (N, K)
            if key not in files:files[key] = open(d / f'results_N{N}_K{K}.jsonl', 'a')
            files[key].write(json.dumps(dict(N=N, K=K, p=p, mix=mix, policy=pol, seed=s, law=a.law, mode=a.mode, **r)) + '\n')
            files[key].flush(); n += 1
            if n % 2000 == 0:print(f'{n}/{len(jobs)} {time.time()-t0:.0f}s', flush=True)
    for f in files.values():f.close()
    print(f'done {n} runs in {time.time()-t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
