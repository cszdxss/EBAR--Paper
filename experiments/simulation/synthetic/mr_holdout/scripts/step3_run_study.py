"""Step 3: the MR held-out study, in this order:
  (1) training grid (training seeds only) -> (2) tuned dues written to TUNING.json
  -> (3) test seeds -> (4) original held-out seeds.
Output: OUT/study/ (ALL_RUNS.jsonl.gz, details/, TUNING.json, STUDY_DATA.json).
"""
import json, gzip, sys, multiprocessing as mp
from common import ROOT, SRC, OUT, PLAN, write, log, bridge_text, build, load, load_run_class, roundtrip, input_path
from aggregate import compact, population, per_seed

fz = PLAN
STUDY = OUT / 'study'
P = fz['plan']
LAWS = P['laws']                     # {'bounded': 'uniform', 'tail': 'near_boundary_tail'}
GRID = P['due_grid_ms']
TUNED_MODES = P['tuned_modes']
ED_DUE = P['ed_due_ms']
PRIMARY = P['primary_due_ms']

RUN = None


def init(so):
    global RUN
    RUN = load_run_class(ROOT / 'scripts/Run_mr.py', load(so))['Run']


def job(a):
    setname, law, seed, mode, due, detail = a
    ip = input_path(setname, LAWS[law], seed)
    x = RUN(json.loads(ip.read_text()), mode, due, P['K']).execute()
    x.summary.update(set=setname, law=law, seed=seed)
    rec = compact(x)
    if detail:
        rec['detail'] = roundtrip(dict(keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                                       watchdog=x.watchdog_results))
    return (setname, law, mode, due, seed), rec


def run_all(pool, jobs):
    out = {}
    for k, rec in pool.imap_unordered(job, jobs, chunksize=4):
        out[k] = rec
    return out


def cells_of(results, setname):
    cells = {}
    for (s, law, mode, due, seed), rec in results.items():
        if s == setname:
            cells.setdefault((law, mode, due), []).append(rec)
    for v in cells.values():
        v.sort(key=lambda r: r['summary']['seed'])
    return cells


def tune(train):
    """Rule: per law and mode, maximize timely keys + satisfied targets summed over the
    training traces; ties -> fewer physical processes -> smaller due."""
    t1, table = {}, []
    for law in LAWS:
        for mode in TUNED_MODES:
            scored = []
            for due in GRID:
                pop = population(train[(law, mode, due)])
                score = pop['timely_keys'] + pop['satisfied_targets']
                scored.append((-score, pop['physical_processes'], due))
                table.append(dict(law=law, mode=mode, due=due, objective=score, timely_keys=pop['timely_keys'],
                                  satisfied_targets=pop['satisfied_targets'], physical_processes=pop['physical_processes'],
                                  dedicated_synchronizations=pop['dedicated_synchronizations']))
            t1[f'{law}/{mode}'] = min(scored)[2]
    t2 = {f'{law}/{mode}': t1[f'{law}/WC'] for law in LAWS for mode in TUNED_MODES}
    return t1, t2, table


if __name__ == '__main__':
    if STUDY.exists():
        sys.exit(f'{STUDY} already exists; use a fresh EBAR_HELDOUT_OUT')
    STUDY.mkdir(parents=True)
    (STUDY / 'details').mkdir()
    base = (SRC / 'bridge.c').read_text() + (ROOT / 'scripts/bridge_mr_additions.c').read_text()
    so = build(bridge_text(base, P['task_isolation']), f'bridge_study_{P["task_isolation"]}')
    log('step3 start')
    ctx = mp.get_context('fork')
    with ctx.Pool(P['workers'], initializer=init, initargs=(so,)) as pool:
        # (1) training grid
        jobs = [('training', law, s, 'ED', ED_DUE, False) for law in LAWS for s in fz['seeds']['training']]
        jobs += [('training', law, s, m, d, False) for law in LAWS for s in fz['seeds']['training'] for m in TUNED_MODES for d in GRID]
        results = run_all(pool, jobs)
        log(f'step3 training runs complete: {len(jobs)}')
        # (2) tuning
        t1, t2, table = tune(cells_of(results, 'training'))
        tuning = dict(rule=P['tuning_rule'],
                      per_mode_tuned_due_ms=t1, shared_due_ms_WC_tuned=t2, training_seeds=fz['seeds']['training'], training_grid=table)
        write(STUDY / 'TUNING.json', tuning)
        log(f'step3 TUNING.json written per_mode={t1}')
        # (3)+(4) test and original held-out seeds: ED, full grid for the three waiting modes
        jobs = []
        for setname in ['test', 'original_holdout']:
            for law in LAWS:
                detail_dues = {m: {PRIMARY, t1[f'{law}/{m}'], t2[f'{law}/{m}']} for m in TUNED_MODES}
                for s in fz['seeds'][setname]:
                    jobs.append((setname, law, s, 'ED', ED_DUE, True))
                    for m in TUNED_MODES:
                        for d in GRID:
                            jobs.append((setname, law, s, m, d, d in detail_dues[m]))
        more = run_all(pool, jobs)
        log(f'step3 test and original-seed runs complete: {len(jobs)}')
        results.update(more)
    # persist
    with gzip.open(STUDY / 'ALL_RUNS.jsonl.gz', 'wt') as f:
        for k in sorted(results, key=str):
            rec = {kk: vv for kk, vv in results[k].items() if kk != 'detail'}
            f.write(json.dumps(dict(key=list(k), **rec)) + '\n')
    data = []
    for setname in ['training', 'test', 'original_holdout']:
        for (law, mode, due), runs in sorted(cells_of(results, setname).items(), key=str):
            data.append(dict(set=setname, law=law, mode=mode, due=due, population=population(runs), per_seed=per_seed(runs)))
            if 'detail' in runs[0]:
                with gzip.open(STUDY / 'details' / f'{setname}_{law}_{mode}_{due}.json.gz', 'wt') as f:
                    json.dump([dict(seed=r['summary']['seed'], summary=r['summary'], extra=r['extra'], **r['detail']) for r in runs], f)
    write(STUDY / 'STUDY_DATA.json', data)
    same = (STUDY / 'STUDY_DATA.json').read_bytes() == (ROOT / 'study/STUDY_DATA.json').read_bytes()
    log(f'step3 complete: runs={len(results)} cells={len(data)} STUDY_DATA '
        f'identical to stored={same}')
