"""Step 4: the sensitivity study.  Refuses to run if OUT/study/ exists.  Order inside this one process:
  (A) training seeds, every setting: ED 40; WD, MR, MRF, WC at every due of the setting's grid
  (B) study/TUNING.json for every setting
  (C) test seeds, every setting: ED 40; WD, MR, MRF, WC at every due of the setting's grid;
      per-run details saved for ED and for each waiting mode at its T1 due and at 900
  (D) checks: baseline setting vs the MR-flex study's saved runs (training + test); baseline
      tuned dues vs the stored ones; Part 1 reconciliation (exact outcomes of the baseline
      test runs vs part1/DEADLINE_MISS_BREAKDOWN.json); reconstruction accuracy per setting.
"""
import json, gzip, sys, collections, multiprocessing as mp
from common import ROOT, OUT as RUNOUT, PLAN, MRFS, LAWS, WAIT, ED_DUE, PRIMARY_DUE, write, log, build, bridge_source
from runner import init, run_all, strip, compare_to_mrflex, load_mrflex_all_runs
from sens import population_sens, per_seed_sens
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


def main(fz, OUT, dry=None):
    """dry (dry run only): dict(input_map=..., saved_set_map=..., part1_set=...)."""
    dry = dry or {}
    P = fz['plan']
    SETTINGS = P['settings']
    SEEDS = fz['seeds']
    WORKERS = P['workers']
    imap = dry.get('input_map')
    OUT.mkdir(parents=True)
    (OUT / 'details').mkdir()
    ctx = mp.get_context('fork')
    so = {}
    for sid, st in SETTINGS.items():
        key = (st['d'], st['b'])
        if key not in so:
            so[key] = build(bridge_source(*key), f'bridge_{"dryrun" if dry else "study"}_d{key[0]}_b{key[1]}')
    tag = 'step2b dryrun' if dry else 'step4'
    log(f'{tag} start; {len(SETTINGS)} settings; bridges '
    'built')
    results = {sid: {} for sid in SETTINGS}
    # (A) training
    for sid, st in SETTINGS.items():
        jobs = jobs_for('training', SEEDS['training'], P['grids'][sid])
        with ctx.Pool(WORKERS, initializer=init, initargs=(str(so[(st['d'], st['b'])]), st['d'], st['breq'], imap)) as pool:
            results[sid].update(run_all(pool, jobs))
        log(f'{tag} training {sid}: {len(jobs)} runs complete')
    # (B) tuning
    tuning = dict(rule=P['tuning_rule'], training_seeds=SEEDS['training'], settings={})
    for sid in SETTINGS:
        t1, t2, table = tune(cells_of(results[sid], 'training'), P['grids'][sid])
        tuning['settings'][sid] = dict(per_mode_tuned_due_ms=t1, shared_due_ms_WC_tuned=t2, training_grid=table)
    pub = P['stored_tuning']
    tuning['baseline_equals_stored'] = {k: tuning['settings']['d3100_b500']['per_mode_tuned_due_ms'][k] == v for k, v in pub.items()}
    write(OUT / 'TUNING.json', tuning)
    log(f'{tag} TUNING.json written; T1 per setting: '
        f'{ {sid: v["per_mode_tuned_due_ms"] for sid, v in tuning["settings"].items()} }; baseline equals stored: '
        f'{all(tuning["baseline_equals_stored"].values())}')
    # (C) test
    for sid, st in SETTINGS.items():
        t1 = tuning['settings'][sid]['per_mode_tuned_due_ms']
        dd = {(law, m): {PRIMARY_DUE, t1[f'{law}/{m}']} for law in LAWS for m in WAIT}
        jobs = jobs_for('test', SEEDS['test'], P['grids'][sid], dd)
        with ctx.Pool(WORKERS, initializer=init, initargs=(str(so[(st['d'], st['b'])]), st['d'], st['breq'], imap)) as pool:
            results[sid].update(run_all(pool, jobs))
        log(f'{tag} test {sid}: {len(jobs)} runs complete')
    # (D) checks
    checks = {}
    base = dict(results['d3100_b500'])
    if (MRFS / 'ALL_RUNS.jsonl.gz').exists():
        saved = load_mrflex_all_runs(MRFS / 'ALL_RUNS.jsonl.gz')
        checks['baseline_vs_mrflex_study'] = compare_to_mrflex(base, saved, dry.get('saved_set_map'))
    else:
        checks['baseline_vs_mrflex_study'] = dict(skipped=f'{MRFS}/ALL_RUNS.jsonl.gz not found (run mr_flex step 3 first)',
                                                  compared_runs=0, mismatching_runs=None, identical=None)
    checks['baseline_tuning_equals_stored'] = tuning['baseline_equals_stored']
    p1 = RUNOUT / 'part1/DEADLINE_MISS_BREAKDOWN.json'
    part1 = json.loads((p1 if p1.exists() else ROOT / 'part1/DEADLINE_MISS_BREAKDOWN.json').read_text())
    rec_cells, bad = 0, []
    cb = cells_of(base, 'test')
    for name, c in part1['cells'].items():
        if c['set'] != dry.get('part1_set', 'test'):
            continue
        runs = cb[(c['law'], c['mode'], c['due_ms'])]
        ex = population_sens(runs)['sens']['outcomes']
        rec_cells += 1
        same = all(ex[k] == c['counts'][k] for k in ['timely', 'refused_at_installation', 'refused_at_authorization_or_other',
                                                         'accepted_then_failed']) and ex['sub'] == c['counts']['sub']
        if not same:
            bad.append(dict(cell=name, exact=ex, part1=c['counts']))
    checks['part1_reconciliation'] = dict(cells=rec_cells, mismatching=len(bad), mismatches=bad, identical=not bad)
    racc = {}
    for sid in SETTINGS:
        n = eq = 0
        r8 = collections.Counter()
        for rec in results[sid].values():
            n += 1
            e, r = rec['sens']['outcomes']['sub'], rec['sens']['outcomes_reconstructed']['sub']
            eq += all(e.get(s, 0) == r.get(s, 0) for s in set(e) | set(r) if s.startswith('refused_at_installation/'))
            r8['total'] += rec['sens']['core_rc8_total']
            r8['exact'] += rec['sens']['core_rc8_with_failed_task_on_ue']
            r8['reconstructed'] += rec['sens']['core_rc8_with_failed_task_on_ue_reconstructed']
        racc[sid] = dict(runs=n, install_source_equal_runs=eq, core_rc8=dict(r8))
    checks['reconstruction_accuracy'] = racc
    write(OUT / 'CHECKS.json', checks)
    log(f'{tag} checks: baseline vs MR-flex study compared={checks["baseline_vs_mrflex_study"]["compared_runs"]} '
        f'mismatching={checks["baseline_vs_mrflex_study"]["mismatching_runs"]}; baseline tuning equals stored='
        f'{all(checks["baseline_tuning_equals_stored"].values())}; part1 reconciliation cells={rec_cells} mismatching={len(bad)}; '
        f'reconstruction {racc}')
    # persist
    with gzip.open(OUT / 'ALL_RUNS.jsonl.gz', 'wt') as f:
        for sid in SETTINGS:
            for k in sorted(results[sid], key=str):
                f.write(json.dumps(dict(setting=sid, key=list(k), **strip(results[sid][k]))) + '\n')
    data = []
    for sid in SETTINGS:
        for setname in ['training', 'test']:
            for (law, mode, due), runs in sorted(cells_of(results[sid], setname).items(), key=str):
                data.append(dict(setting=sid, set=setname, law=law, mode=mode, due=due, population=population_sens(runs),
                                 per_seed=per_seed_sens(runs)))
                if 'detail' in runs[0]:
                    with gzip.open(OUT / 'details' / f'{sid}_{setname}_{law}_{mode}_{due}.json.gz', 'wt') as f:
                        json.dump([dict(seed=r['summary']['seed'], summary=r['summary'], extra=r['extra'], sens=r['sens'],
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
