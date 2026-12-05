"""Step 3: the MR-flex study.  Refuses to run if OUT/study/ exists.  Order inside this one process:
  (1) training grid (training seeds only): ED 40; WD, MR, MRF, WC at every grid due
  (2) tuned dues written to study/TUNING_MRFLEX.json
  (3) test and original seeds: ED 40; WD, MR, MRF, WC at every grid due
  (4) opportunity-sparsity sweep on the thinned test traces: ED 40; WD, MR, MRF, WC at 900
  (5) check: ED/WD/MR/WC run records vs the MR study's ALL_RUNS (a rerun of mr_holdout step 3
      under the same EBAR_HELDOUT_OUT; skipped if absent).
Output: OUT/study/.
"""
import json, gzip, sys, multiprocessing as mp
from common import (ROOT, OUT as RUNOUT, MRH_STUDY, PLAN, write, log, bridge_source, build, load, load_run_class, roundtrip,
                    input_path)
from aggregate import compact, population, per_seed, MR_STUDY_COMPACT_KEYS, NEW_EXTRA_KEYS

fz = PLAN
OUT = RUNOUT / 'study'

P = fz['plan']
LAWS = P['laws']
GRID = P['due_grid_ms']
TUNED = P['tuned_modes']
ED_DUE = P['ed_due_ms']
PRIMARY = P['primary_due_ms']
SW = fz['sweep']

RUN = None


def init(so):
    global RUN
    RUN = load_run_class(ROOT / 'scripts/Run_mrflex.py', load(so))['Run']


def job(a):
    """a = (set, arm, p, law, seed, mode, due, detail)"""
    setname, arm, p, law, seed, mode, due, detail = a
    ip = input_path(setname, LAWS[law], seed, arm, p)
    x = RUN(json.loads(ip.read_text()), mode, due, P['K']).execute()
    x.summary.update(set=setname, law=law, seed=seed)
    if setname == 'sweep':
        x.summary.update(arm=arm, p=p)
    rec = compact(x)
    if detail:
        rec['detail'] = roundtrip(dict(keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                                       watchdog=x.watchdog_results))
    return a[:7], rec


def run_all(pool, jobs):
    out = {}
    for k, rec in pool.imap_unordered(job, jobs, chunksize=4):
        out[k] = rec
    return out


def cells_of(results, setname):
    cells = {}
    for (s, arm, p, law, seed, mode, due), rec in results.items():
        if s == setname:
            cells.setdefault((arm, p, law, mode, due), []).append(rec)
    for v in cells.values():
        v.sort(key=lambda r: r['summary']['seed'])
    return cells


def tune(train):
    """Rule: per law and mode, maximize timely keys + satisfied targets over the training
    traces; ties -> fewer physical processes -> smaller due."""
    t1, table = {}, []
    for law in LAWS:
        for mode in TUNED:
            scored = []
            for due in GRID:
                pop = population(train[(None, None, law, mode, due)])
                score = pop['timely_keys'] + pop['satisfied_targets']
                scored.append((-score, pop['physical_processes'], due))
                table.append(dict(law=law, mode=mode, due=due, objective=score, timely_keys=pop['timely_keys'],
                                  satisfied_targets=pop['satisfied_targets'], physical_processes=pop['physical_processes'],
                                  dedicated_synchronizations=pop['dedicated_synchronizations'],
                                  relocations=pop.get('mr_relocations')))
            t1[f'{law}/{mode}'] = min(scored)[2]
    t2 = {f'{law}/{mode}': t1[f'{law}/WC'] for law in LAWS for mode in TUNED}
    return t1, t2, table


def jobs_main(sets, detail_dues=None):
    jobs = []
    for setname in sets:
        for law in LAWS:
            for s in fz['seeds'][setname]:
                jobs.append((setname, None, None, law, s, 'ED', ED_DUE, detail_dues is not None))
                for m in TUNED:
                    for d in GRID:
                        jobs.append((setname, None, None, law, s, m, d, bool(detail_dues) and d in detail_dues[(law, m)]))
    return jobs


def jobs_sweep():
    jobs = []
    for arm in SW['arms']:
        for p in SW['p_thinned']:
            for law in LAWS:
                for s in SW['seeds']:
                    for m, d in SW['modes'].items():
                        jobs.append(('sweep', arm, p, law, s, m, d, m in ('MRF', 'WC')))
    return jobs


def mr_study_reproduction(results):
    """ED/WD/MR/WC run records of this study vs the MR study's saved records."""
    saved = {}
    if not (MRH_STUDY / 'ALL_RUNS.jsonl.gz').exists():
        return dict(skipped=f'{MRH_STUDY}/ALL_RUNS.jsonl.gz not found (run mr_holdout step 3 first)', identical=None,
                    compared_runs=0, mismatching_runs=None)
    with gzip.open(MRH_STUDY / 'ALL_RUNS.jsonl.gz', 'rt') as f:
        for line in f:
            rec = json.loads(line)
            saved[tuple(rec['key'])] = rec
    n, bad = 0, []
    for (s, arm, p, law, seed, mode, due), rec in results.items():
        if s == 'sweep' or mode == 'MRF':
            continue
        n += 1
        ref = saved.get((s, law, mode, due, seed))
        mine = roundtrip({k: rec[k] for k in MR_STUDY_COMPACT_KEYS})
        ok = ref is not None and mine['summary'] == ref['summary'] and set(mine['extra']) - set(ref['extra']) <= NEW_EXTRA_KEYS \
            and {k: v for k, v in mine['extra'].items() if k in ref['extra']} == ref['extra'] \
            and all(mine[k] == ref[k] for k in MR_STUDY_COMPACT_KEYS[2:])
        if not ok:
            bad.append([s, law, mode, due, seed])
    return dict(compared_runs=n, mr_study_records=len(saved), mismatching_runs=len(bad), mismatches=bad[:200], identical=not bad)


def strip(rec):
    return {k: v for k, v in rec.items() if k != 'detail'}


if __name__ == '__main__':
    if OUT.exists():
        sys.exit(f'{OUT} already exists; use a fresh EBAR_HELDOUT_OUT')
    OUT.mkdir(parents=True)
    (OUT / 'details').mkdir()
    so = build(bridge_source(P['task_isolation']), f'bridge_study_{P["task_isolation"]}')
    log('step3 start')
    ctx = mp.get_context('fork')
    with ctx.Pool(P['workers'], initializer=init, initargs=(so,)) as pool:
        # (1) training grid
        jobs = jobs_main(['training'])
        results = run_all(pool, jobs)
        log(f'step3 training runs complete: {len(jobs)}')
        # (2) tuning
        t1, t2, table = tune(cells_of(results, 'training'))
        mtun = fz['plan']['mr_study_tuning']
        same = {k: t1[k] == mtun['per_mode'][k] for k in mtun['per_mode']}
        tuning = dict(rule=P['tuning_rule'], per_mode_tuned_due_ms=t1,
                      shared_due_ms_WC_tuned=t2, training_seeds=fz['seeds']['training'],
                      wd_mr_wc_equal_to_mr_study=same, training_grid=table)
        write(OUT / 'TUNING_MRFLEX.json', tuning)
        log(f'step3 TUNING_MRFLEX.json written per_mode={t1} '
            f'WD/MR/WC equal to MR study={all(same.values())}')
        # (3) test and original seeds; details at the primary and tuned dues
        dd = {(law, m): {PRIMARY, t1[f'{law}/{m}'], t2[f'{law}/{m}']} for law in LAWS for m in TUNED}
        jobs = jobs_main(['test', 'original_holdout'], dd)
        more = run_all(pool, jobs)
        log(f'step3 test and original-seed runs complete: {len(jobs)}')
        results.update(more)
        # (4) opportunity-sparsity sweep
        jobs = jobs_sweep()
        more = run_all(pool, jobs)
        log(f'step3 sweep runs complete: {len(jobs)}')
        results.update(more)
    # (5a) reproduction of the MR study
    repro = mr_study_reproduction(results)
    write(OUT / 'REPRODUCTION_VS_MR_STUDY.json', repro)
    log(f'step3 MR-study reproduction: compared={repro["compared_runs"]} mismatching={repro["mismatching_runs"]}')
    # persist
    with gzip.open(OUT / 'ALL_RUNS.jsonl.gz', 'wt') as f:
        for k in sorted(results, key=str):
            f.write(json.dumps(dict(key=list(k), **strip(results[k]))) + '\n')
    data = []
    for setname in ['training', 'test', 'original_holdout', 'sweep']:
        for (arm, p, law, mode, due), runs in sorted(cells_of(results, setname).items(), key=str):
            data.append(dict(set=setname, arm=arm, p=p, law=law, mode=mode, due=due, population=population(runs),
                             per_seed=per_seed(runs)))
            if 'detail' in runs[0]:
                name = f'{setname}_{law}_{mode}_{due}' if setname != 'sweep' else f'sweep_{arm}_p{int(round(p * 100)):03d}_{law}_{mode}_{due}'
                with gzip.open(OUT / 'details' / f'{name}.json.gz', 'wt') as f:
                    json.dump([dict(seed=r['summary']['seed'], summary=r['summary'], extra=r['extra'], **r['detail']) for r in runs], f)
    write(OUT / 'STUDY_DATA.json', data)
    same = (OUT / 'STUDY_DATA.json').read_bytes() == (ROOT / 'study/STUDY_DATA.json').read_bytes()
    log(f'step3 complete: runs={len(results)} cells={len(data)} STUDY_DATA '
        f'identical to stored={same}')
