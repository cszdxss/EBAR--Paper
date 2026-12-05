"""Step 2: self-check.

The parametrized executor and bridge at the setting of the held-out studies (d = 3100, B_svc = 500,
B_req = 500) are run on the original held-out seeds 925001-925020 (not used by this
study): ED 40 and WD/MR/MRF/WC at all 14 dues of the grid, both laws (2280 runs).  Every
compact run record must be identical to the MR-flex study's saved record (ALL_RUNS), and the
saved per-run details (keys, requests, processes, watchdog; 19 cells x 20 seeds) must be
identical too.  The same runs validate the Part 1 reconstruction (outcomes.py) against the
executor's exact diagnostics: install-refusal source, fallback-refusal reason, and the
core-DL_BUSY 'earlier task of the UE FAILED' flag.
"""
import gzip, json, collections, multiprocessing as mp
import sys
from common import OUT, PLAN, MRFS, MRF_STORED, LAWS, WAIT, STORED_GRID, write, log, build, bridge_source, roundtrip
from runner import init, run_all, compare_to_mrflex, load_mrflex_all_runs
from outcomes import CATS

if not (MRFS / 'ALL_RUNS.jsonl.gz').exists():
    sys.exit(f'{MRFS}/ALL_RUNS.jsonl.gz not found: run mr_flex/scripts/step3_run_study.py first (same EBAR_HELDOUT_OUT)')
SEEDS = PLAN['seeds']['original_holdout_selfcheck_only']
tun = json.loads((MRF_STORED / 'TUNING_MRFLEX.json').read_text())
detail_dues = {(law, m): {900, tun['per_mode_tuned_due_ms'][f'{law}/{m}'], tun['shared_due_ms_WC_tuned'][f'{law}/{m}']}
               for law in LAWS for m in WAIT}

if __name__ == '__main__':
    so = build(bridge_source(3100, 500), 'bridge_selfcheck_d3100_b500')
    jobs = []
    for law in LAWS:
        for s in SEEDS:
            jobs.append(('original_holdout', law, s, 'ED', 40, True))
            for m in WAIT:
                for d in STORED_GRID:
                    jobs.append(('original_holdout', law, s, m, d, d in detail_dues[(law, m)]))
    log(f'step2 selfcheck start: {len(jobs)} runs on the original held-out seeds at d=3100, B_svc=500, B_req=500; '
        'bridge built (= MR-flex study bridge)')
    with mp.get_context('fork').Pool(10, initializer=init, initargs=(str(so), 3100, 500)) as pool:
        res = run_all(pool, jobs)
    saved = {k: v for k, v in load_mrflex_all_runs(MRFS / 'ALL_RUNS.jsonl.gz').items() if k[0] == 'original_holdout'}
    repro = compare_to_mrflex(res, saved)
    # details
    dcmp, dbad = 0, []
    for law in LAWS:
        for m in ['ED'] + WAIT:
            for due in ([40] if m == 'ED' else sorted(detail_dues[(law, m)])):
                ref = json.load(gzip.open(MRFS / 'details' / f'original_holdout_{law}_{m}_{due}.json.gz', 'rt'))
                for r in ref:
                    mine = res[('original_holdout', law, r['seed'], m, due)]
                    dcmp += 1
                    same = all(mine['detail'][f] == r[f] for f in ['keys', 'requests', 'processes', 'watchdog']) \
                        and roundtrip(mine['summary']) == r['summary'] and roundtrip(mine['extra']) == r['extra']
                    if not same:
                        dbad.append([law, m, due, r['seed']])
    # reconstruction validation
    cat_mismatch, src_ex, src_rc, na_ex, na_rc, r8 = 0, collections.Counter(), collections.Counter(), collections.Counter(), \
        collections.Counter(), collections.Counter()
    for k, rec in res.items():
        e, r = rec['sens']['outcomes'], rec['sens']['outcomes_reconstructed']
        cat_mismatch += any(e[c] != r[c] for c in CATS)
        for s, v in e['sub'].items():
            if s.startswith('refused_at_installation/'):
                src_ex[s] += v
            if s.startswith('refused_at_authorization_or_other/'):
                na_ex[s] += v
        for s, v in r['sub'].items():
            if s.startswith('refused_at_installation/'):
                src_rc[s] += v
            if s.startswith('refused_at_authorization_or_other/'):
                na_rc[s] += v
        r8['core_rc8_total'] += rec['sens']['core_rc8_total']
        r8['exact_failed_task_on_ue'] += rec['sens']['core_rc8_with_failed_task_on_ue']
        r8['reconstructed_failed_task_on_ue'] += rec['sens']['core_rc8_with_failed_task_on_ue_reconstructed']
    per_run_src_equal = sum(all(rec['sens']['outcomes']['sub'].get(s, 0) == rec['sens']['outcomes_reconstructed']['sub'].get(s, 0)
                                for s in set(rec['sens']['outcomes']['sub']) | set(rec['sens']['outcomes_reconstructed']['sub'])
                                if s.startswith('refused_at_installation/')) for rec in res.values())
    recon = dict(runs=len(res), top_level_category_mismatch_runs=cat_mismatch,
                 install_source_exact=dict(sorted(src_ex.items())), install_source_reconstructed=dict(sorted(src_rc.items())),
                 install_source_equal_in_runs=per_run_src_equal,
                 never_authorized_exact=dict(sorted(na_ex.items())), never_authorized_reconstructed=dict(sorted(na_rc.items())),
                 core_rc8=dict(r8))
    ok = repro['identical'] and not dbad and cat_mismatch == 0
    out = dict(setting=dict(d=3100, b=500, breq=500), seeds='original_holdout (925001-925020)', runs=len(jobs),
               reproduction_vs_mrflex_all_runs=repro, detail_runs_compared=dcmp, detail_mismatches=dbad,
               reconstruction_validation=recon, self_check_passed=ok)
    write(OUT / 'selfcheck/SELFCHECK.json', out)
    log(f'step2 selfcheck: runs={len(jobs)} identical_to_mrflex={repro["identical"]} (mismatching={repro["mismatching_runs"]}); '
        f'details compared={dcmp} mismatching={len(dbad)}; reconstruction: install-source equal in {per_run_src_equal}/{len(res)} runs, '
        f'rc8 {dict(r8)}; never-authorized exact={dict(na_ex)} reconstructed={dict(na_rc)}; passed={ok}; '
        f'selfcheck/SELFCHECK.json')
