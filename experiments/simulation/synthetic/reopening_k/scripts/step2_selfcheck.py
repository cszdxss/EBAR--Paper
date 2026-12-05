"""Step 2: self-check.

At the setting of the held-out studies (d = 3100, B_svc = 500, B_req = 500, K = C_start = 2, both isolation
flags on) and on the original held-out seeds 925001-925020 (not used by the study), ED 40 and
WD/MR/MRF/WC at all 14 dues of the grid in both laws (2280 runs per library) are run with:
  S1  the held-out bridge text alone, compiled with the account code, reopening off,
      executor diagnostics off;
  S2  the study's reopen_off_K2 library (held-out bridge + pure queries, reopening off),
      diagnostics on;
  S3  the study's reference library ref_K2 (held-out bridge + pure queries with the reopening
      queries reporting 0, reopening off), diagnostics on.
Every compact run record of S1, S2 and S3 must equal the MR-flex study's saved record
(summary, extra, qd, td, accepted_dedicated, accepted_consumed, refusal_reasons, opp), and the
380 saved per-run details (keys, requests, processes, watchdog, summary, extra) must be equal
too.  S2 and S3 must also agree on this study's added blocks ('sens' and 'rk', except the rk
field capacity_stop_only_at_end, which ref_K2 reports as 0).
"""
import gzip, json, sys, multiprocessing as mp
from common import (OUT, PLAN, MRF_STORED, SAVED_MRF, LAWS, WAIT, GRID, write, log, build, build_arm,
                    stored_bridge_text, roundtrip)
from runner import init, run_all, compare, load_mrflex_all_runs, MRF_COMPACT_KEYS

if not (SAVED_MRF / 'ALL_RUNS.jsonl.gz').exists():
    sys.exit(f'{SAVED_MRF}/ALL_RUNS.jsonl.gz not found: run mr_flex/scripts/step3_run_study.py first (same EBAR_HELDOUT_OUT)')
SEEDS = PLAN['seeds']['original_holdout_selfcheck_only']
tun = json.loads((MRF_STORED / 'TUNING_MRFLEX.json').read_text())
detail_dues = {(law, m): {900, tun['per_mode_tuned_due_ms'][f'{law}/{m}'], tun['shared_due_ms_WC_tuned'][f'{law}/{m}']}
               for law in LAWS for m in WAIT}


def jobs():
    out = []
    for law in LAWS:
        for s in SEEDS:
            out.append(('original_holdout', law, s, 'ED', 40, True))
            for m in WAIT:
                for d in GRID:
                    out.append(('original_holdout', law, s, m, d, d in detail_dues[(law, m)]))
    return out


def details_equal(res):
    n, bad = 0, []
    for law in LAWS:
        for m in ['ED'] + WAIT:
            for due in ([40] if m == 'ED' else sorted(detail_dues[(law, m)])):
                ref = json.load(gzip.open(SAVED_MRF / 'details' / f'original_holdout_{law}_{m}_{due}.json.gz', 'rt'))
                for r in ref:
                    mine = res[('original_holdout', law, r['seed'], m, due)]
                    n += 1
                    same = all(mine['detail'][f] == r[f] for f in ['keys', 'requests', 'processes', 'watchdog']) \
                        and roundtrip(mine['summary']) == r['summary'] and roundtrip(mine['extra']) == r['extra']
                    if not same:
                        bad.append([law, m, due, r['seed']])
    return n, bad


def strip_cap_only(rec):
    r = roundtrip({k: v for k, v in rec.items() if k != 'detail'})
    r['rk'].pop('capacity_stop_only_at_end', None)
    return r


if __name__ == '__main__':
    libs = {'S1_bridge_as_stored': (build(stored_bridge_text(), 'bridge_selfcheck_S1_held_out_bridge'), False),
            'S2_reopen_off_K2': (build_arm('reopen_off_K2', 'selfcheck'), True),
            'S3_ref_K2': (build_arm('ref_K2', 'selfcheck'), True)}
    J = jobs()
    saved = {k: v for k, v in load_mrflex_all_runs(SAVED_MRF / 'ALL_RUNS.jsonl.gz').items() if k[0] == 'original_holdout'}
    log(f'step2 selfcheck start: {len(J)} runs per library on the original held-out seeds at the stored '
        f'setting (K = C_start = 2, reopening off); libraries {list(libs)}')
    out = dict(setting=dict(d=3100, b_svc=500, b_req=500, K=2, C_start=2, reopening=False, isolation='both on'),
               seeds='original_holdout (925001-925020)', runs_per_library=len(J), libraries={})
    res_all = {}
    for name, (so, diag) in libs.items():
        with mp.get_context('fork').Pool(10, initializer=init, initargs=(str(so), 2, diag)) as pool:
            res = run_all(pool, J)
        res_all[name] = res
        rep = compare(res, saved, MRF_COMPACT_KEYS)
        n, bad = details_equal(res)
        out['libraries'][name] = dict(diagnostics=diag,
                                      reproduction_vs_mrflex_all_runs=rep, detail_runs_compared=n, detail_mismatches=bad,
                                      identical=rep['identical'] and not bad)
    a, b = res_all['S2_reopen_off_K2'], res_all['S3_ref_K2']
    diff_blocks = [list(k) for k in a if strip_cap_only(a[k]) != strip_cap_only(b[k])]
    cap_only = sum(bool(a[k]['rk']['capacity_stop_only_at_end']) for k in a)
    stopped = sum(bool(a[k]['rk']['broken_at_end']) for k in a)
    out['S2_vs_S3_all_blocks_except_capacity_stop_only'] = dict(compared=len(a), mismatching=len(diff_blocks), mismatches=diff_blocks[:100],
                                                                reopen_runs_stopped_at_end=stopped,
                                                                reopen_runs_capacity_stop_only_at_end=cap_only)
    out['self_check_passed'] = all(v['identical'] for v in out['libraries'].values()) and not diff_blocks
    write(OUT / 'selfcheck/SELFCHECK.json', out)
    log('step2 selfcheck: ' + '; '.join(
        f'{n}: runs identical to MR-flex={v["reproduction_vs_mrflex_all_runs"]["identical"]} (mismatching '
        f'{v["reproduction_vs_mrflex_all_runs"]["mismatching_runs"]}/{v["reproduction_vs_mrflex_all_runs"]["compared_runs"]}), details '
        f'{v["detail_runs_compared"]} compared, {len(v["detail_mismatches"])} mismatching' for n, v in out['libraries'].items())
        + f'; S2 vs S3 (sens + rk blocks) mismatching={len(diff_blocks)}/{len(a)} (reopen runs stopped at end {stopped}, of them '
        f'capacity-only {cap_only}); passed={out["self_check_passed"]}; selfcheck/SELFCHECK.json')
