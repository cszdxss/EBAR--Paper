"""Step 4: the reopening / K study.  Refuses to run if OUT/study/ exists.  Order inside this one process:
  (A) training seeds, every arm: ED 40; WD, MR, MRF, WC at every due of the grid, both laws
  (B) study/TUNING.json for every arm
  (C) test seeds, every arm: the same cells; per-run details saved for ED and for each waiting mode
      at its T1 due and at 900
  (D) checks: the reference arm's training and test records vs the sensitivity study's saved
      d3100_b500 records (stored fields + 'sens'); the reference arm's T1 vs the stored tuned
      dues; reopen_off_K2 vs the reference arm (every block except rk.capacity_stop_only_at_end, which
      the reference arm reports as 0); every arm's configuration as read back from its cell (cap_k, cap_c,
      isolation, resume_after_release).
"""
import json, gzip, sys, collections, multiprocessing as mp
from common import ROOT, OUT as RUNOUT, PLAN, SAVED_SENS, LAWS, WAIT, ED_DUE, PRIMARY_DUE, REFERENCE_ARM, write, log, build_arm, roundtrip
from runner import init, run_all, strip, compare, load_sens_all_runs, MRF_COMPACT_KEYS
from rk import population_rk, per_seed_rk
from aggregate import population


def cells_of(results, setname):
    cells = {}
    for (s, law, seed, mode, due), rec in results.items():
        if s == setname:
            cells.setdefault((law, mode, due), []).append(rec)
    for v in cells.values():
        v.sort(key=lambda r: r['summary']['seed'])
    return cells


def tune(train, grid):
    """Selection rule: per law and mode, maximize timely keys + satisfied targets over the training
    traces; ties -> fewer physical processes -> smaller due."""
    t1, table = {}, []
    for law in LAWS:
        for mode in WAIT:
            scored = []
            for due in grid:
                pop = population(train[(law, mode, due)])
                score = pop['timely_keys'] + pop['satisfied_targets']
                scored.append((-score, pop['physical_processes'], due))
                table.append(dict(law=law, mode=mode, due=due, objective=score, timely_keys=pop['timely_keys'],
                                  satisfied_targets=pop['satisfied_targets'], physical_processes=pop['physical_processes'],
                                  dedicated_synchronizations=pop['dedicated_synchronizations']))
            t1[f'{law}/{mode}'] = min(scored)[2]
    t2 = {f'{law}/{mode}': t1[f'{law}/WC'] for law in LAWS for mode in WAIT}
    return t1, t2, table


def jobs_for(setname, seeds, grid, detail_dues=None):
    jobs = []
    for law in LAWS:
        for s in seeds:
            jobs.append((setname, law, s, 'ED', ED_DUE, detail_dues is not None))
            for m in WAIT:
                for d in grid:
                    jobs.append((setname, law, s, m, d, bool(detail_dues) and d in detail_dues[(law, m)]))
    return jobs


def no_cap_only(rec):
    r = roundtrip(strip(rec))
    r['rk'].pop('capacity_stop_only_at_end', None)
    return r


def main(fz, OUT, dry=None):
    """dry (dry run only): dict(input_map=..., saved_set_map=...)."""
    dry = dry or {}
    P = fz['plan']
    ARMS = P['arms']
    SEEDS = fz['seeds']
    GRID = P['grid']
    WORKERS = P['workers']
    imap = dry.get('input_map')
    OUT.mkdir(parents=True)
    (OUT / 'details').mkdir()
    ctx = mp.get_context('fork')
    tag = 'step2b dryrun' if dry else 'step4'
    so = {arm: build_arm(arm, 'dryrun' if dry else 'study') for arm in ARMS}
    log(f'{tag} start; {len(ARMS)} arms; libraries '
    'built')
    results = {arm: {} for arm in ARMS}
    # (A) training
    for arm, a in ARMS.items():
        jobs = jobs_for('training', SEEDS['training'], GRID)
        with ctx.Pool(WORKERS, initializer=init, initargs=(str(so[arm]), a['K'], True, imap)) as pool:
            results[arm].update(run_all(pool, jobs))
        log(f'{tag} training {arm}: {len(jobs)} runs complete')
    # (B) tuning
    tuning = dict(rule=P['tuning_rule'], training_seeds=SEEDS['training'], arms={})
    for arm in ARMS:
        t1, t2, table = tune(cells_of(results[arm], 'training'), GRID)
        tuning['arms'][arm] = dict(per_mode_tuned_due_ms=t1, shared_due_ms_WC_tuned=t2, training_grid=table)
    pub = P['stored_tuning']
    tuning['reference_equals_stored'] = {k: tuning['arms'][REFERENCE_ARM]['per_mode_tuned_due_ms'][k] == v for k, v in pub.items()}
    write(OUT / 'TUNING.json', tuning)
    log(f'{tag} TUNING.json written; T1 per arm: '
        f'{ {arm: v["per_mode_tuned_due_ms"] for arm, v in tuning["arms"].items()} }; reference equals stored: '
        f'{all(tuning["reference_equals_stored"].values())}')
    # (C) test
    for arm, a in ARMS.items():
        t1 = tuning['arms'][arm]['per_mode_tuned_due_ms']
        dd = {(law, m): {PRIMARY_DUE, t1[f'{law}/{m}']} for law in LAWS for m in WAIT}
        jobs = jobs_for('test', SEEDS['test'], GRID, dd)
        with ctx.Pool(WORKERS, initializer=init, initargs=(str(so[arm]), a['K'], True, imap)) as pool:
            results[arm].update(run_all(pool, jobs))
        log(f'{tag} test {arm}: {len(jobs)} runs complete')
    # (D) checks
    checks = {}
    if not dry:
        if (SAVED_SENS / 'ALL_RUNS.jsonl.gz').exists():
            saved = load_sens_all_runs(SAVED_SENS / 'ALL_RUNS.jsonl.gz')
            checks['reference_vs_sensitivity_study'] = compare(results[REFERENCE_ARM], saved, MRF_COMPACT_KEYS + ['sens'])
        else:
            checks['reference_vs_sensitivity_study'] = dict(
                skipped=f'{SAVED_SENS}/ALL_RUNS.jsonl.gz not found (run sensitivity step 4 first)', compared_runs=0,
                missing_in_saved=None, mismatching_runs=None, identical=None)
    else:
        from runner import load_mrflex_all_runs
        from common import SAVED_MRF
        saved = load_mrflex_all_runs(SAVED_MRF / 'ALL_RUNS.jsonl.gz')
        checks['reference_vs_mrflex_study'] = compare(results[REFERENCE_ARM], saved, MRF_COMPACT_KEYS, dry.get('saved_set_map'))
    checks['reference_tuning_equals_stored'] = tuning['reference_equals_stored']
    if 'reopen_off_K2' in results:
        a, b = results['reopen_off_K2'], results[REFERENCE_ARM]
        bad = [list(k) for k in a if no_cap_only(a[k]) != no_cap_only(b[k])]
        checks['reopen_off_K2_vs_reference'] = dict(compared=len(a), mismatching=len(bad), mismatches=bad[:200], identical=not bad)
    cfg = {}
    for arm, a in ARMS.items():
        seen = collections.Counter((r['rk']['cap_k'], r['rk']['cap_c'], r['rk']['isolation'], r['rk']['resume_enabled'])
                                   for r in results[arm].values())
        exp = (a['K'], a['K'], 3, int(a['reopen']))
        cfg[arm] = dict(expected=list(exp), seen={str(k): v for k, v in seen.items()}, ok=list(seen) == [exp])
    checks['arm_configuration'] = cfg
    write(OUT / 'CHECKS.json', checks)
    ref_key = 'reference_vs_sensitivity_study' if not dry else 'reference_vs_mrflex_study'
    log(f'{tag} checks: reference vs saved {ref_key}: compared={checks[ref_key]["compared_runs"]} '
        f'mismatching={checks[ref_key]["mismatching_runs"]}; reference tuning equals stored='
        f'{all(checks["reference_tuning_equals_stored"].values())}; reopen_off_K2 vs reference mismatching='
        f'{checks.get("reopen_off_K2_vs_reference", {}).get("mismatching")}; arm configuration ok='
        f'{all(v["ok"] for v in cfg.values())}')
    # persist
    with gzip.open(OUT / 'ALL_RUNS.jsonl.gz', 'wt') as f:
        for arm in ARMS:
            for k in sorted(results[arm], key=str):
                f.write(json.dumps(dict(arm=arm, key=list(k), **strip(results[arm][k]))) + '\n')
    data = []
    for arm in ARMS:
        for setname in ['training', 'test']:
            for (law, mode, due), runs in sorted(cells_of(results[arm], setname).items(), key=str):
                data.append(dict(arm=arm, set=setname, law=law, mode=mode, due=due, population=population_rk(runs),
                                 per_seed=per_seed_rk(runs)))
                if 'detail' in runs[0]:
                    with gzip.open(OUT / 'details' / f'{arm}_{setname}_{law}_{mode}_{due}.json.gz', 'wt') as f:
                        json.dump([dict(seed=r['summary']['seed'], summary=r['summary'], extra=r['extra'], sens=r['sens'], rk=r['rk'],
                                        **r['detail']) for r in runs], f)
    write(OUT / 'STUDY_DATA.json', data)
    log(f'{tag} complete: runs={sum(len(v) for v in results.values())} cells={len(data)} '
        f'STUDY_DATA.json ALL_RUNS.jsonl.gz')
    return checks


if __name__ == '__main__':
    fz = dict(PLAN)
    if (RUNOUT / 'study').exists():
        sys.exit(f'{RUNOUT / "study"} already exists; use a fresh EBAR_HELDOUT_OUT')
    main(fz, RUNOUT / 'study')
