"""Self-check of the availability executor against the stored records of the reopening/K study.

Step 1 (generator): gen_av.gen(seed, cfg, N=6, faults=False) must equal every stored trace file
         (mr_holdout/inputs/{training,test}/{uniform,near_boundary_tail}_<seed>.json).
Step 2 (executor, held-out path): Run_av.py with av=None, compiled against the account code
         in account_code/ (retire option off), must reproduce reopening_k/study/STUDY_DATA.json.gz:
         every per-seed row and every cell population of the arms reopen_on_K2, reopen_on_K4, reopen_off_K2, both
         sets, both laws, all 57 (mode, due) cells.  Run twice: core 'std' (32/8 table) and 'big' (1024/256).
Step 3 (executor, study path): Run_av.py in study mode with p = 0, policy P0, one account, on the
         stored test traces (N = 6, K = C_start = 2, ED 40 and WC 900), compared key by key and
         request by request with step 2's run of the same trace.  SELFCHECK.json lists the
         differences, which come from the study path's extra watchdog events.
Writes out/selfcheck/SELFCHECK.json.  Uses at most 3 worker processes.
"""
import sys, json, gzip, time, multiprocessing as mp
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent / 'shim'), str(Path(__file__).resolve().parent)]
from common_av import REF, OUT, build, load, load_run_class, roundtrip
sys.path[2:2] = [str(REF / 'reopening_k/scripts'), str(REF / 'sensitivity/scripts'), str(REF / 'mr_flex/scripts')]
from rk import compact_rk, per_seed_rk, population_rk   # noqa: E402
import gen_av, policies                                  # noqa: E402

LAWS = {'bounded': 'uniform', 'tail': 'near_boundary_tail'}
ARMS = {'reopen_on_K2': (True, 2), 'reopen_on_K4': (True, 4), 'reopen_off_K2': (False, 2)}
PLAN = json.loads((REF / 'reopening_k/study_plan.json').read_text())
RUN = None; K = None


def ipath(setname, law, seed):
    return REF / 'mr_holdout' / 'inputs' / setname / f'{LAWS[law]}_{seed}.json'


def init(so, k):
    global RUN, K
    RUN = load_run_class(load(so)); K = k


def job(a):
    setname, law, seed, mode, due = a
    ip = ipath(setname, law, seed)
    tr = json.loads(ip.read_text()); tr['C_start'] = K
    x = RUN(tr, mode, due, K, d_ms=3100, breq_ms=500, rk_diag=True).execute()
    x.summary.update(set=setname, law=law, seed=seed)
    return a, compact_rk(x, 3100, True)


def outcome_view(keys, reqs):
    k = {x['id']: (x.get('accepted'), x.get('authorized'), x.get('confirmed')) for x in keys}
    r = {x['id']: (x.get('dispatched'), x.get('satisfied'), x.get('refusals', 0)) for x in reqs}
    return k, r


def job_pair(a):
    """Step 3: held-out path vs study path (p = 0, P0) on one trace."""
    law, seed, mode, due = a
    ip = ipath('test', law, seed)
    tr = json.loads(ip.read_text()); tr['C_start'] = K
    x = RUN(json.loads(json.dumps(tr)), mode, due, K, rk_diag=False).execute()
    tr2 = json.loads(json.dumps(tr)); tr2['N'] = 6
    for kk in tr2['keys']: kk['fz'] = gen_av.fault_draws(seed, f'k{kk["id"]}')
    for rr in tr2['requests']: rr['fz'] = gen_av.fault_draws(seed, f'r{rr["id"]}')
    y = RUN(tr2, mode, due, K, rk_diag=False, av=policies.av_cfg('P0', 0.0, 'mix')).execute()
    ka, ra = outcome_view(x.keys.values(), x.reqs.values())
    kb, rb = outcome_view(y.keys.values(), y.reqs.values())
    dk = sorted(i for i in ka if ka[i] != kb.get(i)); dr = sorted(i for i in ra if ra[i] != rb.get(i))
    return a, dict(keys=len(ka), reqs=len(ra), keys_diff=dk, reqs_diff=dr,
                   unsafe=y.result['unsafe'], live_peak=y.result['live_peak'], failures=y.result['failures'],
                   stored_tasks_failed=x.extra['tasks_failed'])


def main():
    t0 = time.time(); res = {}
    # ---- step 1: generator
    bad = []; n = 0
    for setname in ('training', 'test'):
        for law, cfg in (('bounded', gen_av.UNIFORM), ('tail', gen_av.TAIL)):
            for seed in PLAN['seeds'][setname]:
                pub = json.loads(ipath(setname, law, seed).read_text())
                mine = gen_av.gen(seed, cfg, N=6, faults=False)
                n += 1
                if any(pub[f] != mine[f] for f in ('seed', 'config', 'C_start', 'keys', 'requests')):
                    bad.append(f'{setname}/{law}/{seed}')
    res['step1_generator'] = dict(traces_compared=n, differing=len(bad), differing_list=bad[:20])
    print('step1', res['step1_generator'], flush=True)
    # ---- step 2: held-out path vs the stored records
    cells = json.load(gzip.open(REF / 'reopening_k/study/STUDY_DATA.json.gz', 'rt'))
    step2 = {}
    for variant in ('std', 'big'):
        for arm, (reopen, k) in ARMS.items():
            so = build(variant, reopen)
            mine = [c for c in cells if c['arm'] == arm]
            jobs = [(c['set'], c['law'], r['seed'], c['mode'], c['due']) for c in mine for r in c['per_seed']]
            with mp.Pool(3, initializer=init, initargs=(str(so), k)) as pool:
                out = dict(pool.imap_unordered(job, jobs, chunksize=16))
            rows = diff_rows = pops = diff_pops = 0; where = []
            for c in mine:
                runs = [out[(c['set'], c['law'], r['seed'], c['mode'], c['due'])] for r in c['per_seed']]
                refrows = {r['seed']: r for r in c['per_seed']}
                for r in roundtrip(per_seed_rk(runs)):
                    rows += 1
                    if r != refrows[r['seed']]:
                        diff_rows += 1; where.append(f'{c["set"]}/{c["law"]}/{c["mode"]}/{c["due"]}/{r["seed"]}')
                pops += 1
                if roundtrip(population_rk(runs)) != c['population']:
                    diff_pops += 1; where.append(f'{c["set"]}/{c["law"]}/{c["mode"]}/{c["due"]}/population')
            step2[f'{variant}/{arm}'] = dict(cells=len(mine), runs=len(jobs), per_seed_rows=rows, rows_differing=diff_rows,
                                             populations=pops, populations_differing=diff_pops, where=where[:30])
            print('step2', variant, arm, step2[f'{variant}/{arm}'], f'{time.time()-t0:.0f}s', flush=True)
    res['step2_stored_path'] = step2
    # ---- step 3: study path at p = 0 vs held-out path, N = 6, K = 2
    so = build('big', True)
    jobs = [(law, s, mode, due) for law in LAWS for s in PLAN['seeds']['test'] for mode, due in (('ED', 40), ('WC', 900))]
    with mp.Pool(3, initializer=init, initargs=(str(so), 2)) as pool:
        out = dict(pool.imap_unordered(job_pair, jobs, chunksize=8))
    s3 = {}
    for law in LAWS:
        for mode in ('ED', 'WC'):
            sel = [v for a, v in out.items() if a[0] == law and a[2] == mode]
            s3[f'{law}/{mode}'] = dict(traces=len(sel), traces_differing=sum(bool(v['keys_diff'] or v['reqs_diff']) for v in sel),
                                       keys=sum(v['keys'] for v in sel), keys_differing=sum(len(v['keys_diff']) for v in sel),
                                       reqs=sum(v['reqs'] for v in sel), reqs_differing=sum(len(v['reqs_diff']) for v in sel),
                                       unsafe_releases=sum(v['unsafe'] for v in sel),
                                       max_live_contexts=max(v['live_peak'] for v in sel),
                                       study_failures=sum(v['failures'] for v in sel),
                                       stored_tasks_failed=sum(v['stored_tasks_failed'] for v in sel))
    res['step3_study_path_p0'] = s3
    print('step3', json.dumps(s3, indent=1), flush=True)
    res['wall_s'] = round(time.time() - t0, 1)
    (OUT / 'selfcheck').mkdir(parents=True, exist_ok=True)
    (OUT / 'selfcheck' / 'SELFCHECK.json').write_text(json.dumps(res, indent=2) + '\n')


if __name__ == '__main__':
    main()
