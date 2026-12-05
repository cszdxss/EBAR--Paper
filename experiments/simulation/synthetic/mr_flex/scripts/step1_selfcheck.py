"""Step 1 (before any seeded MR-flex run): self-check of the MR-flex executor with the flex
admission DISABLED.

(a) Reference: the MR study's run records, from a rerun of mr_holdout step 3
    ($EBAR_HELDOUT_OUT/mr_holdout/study: ALL_RUNS.jsonl.gz and details/).
(b) With the account code, run on the original held-out seeds (925001-
    925020, both laws) every cell the MR study ran there: ED at 40 ms and WD / MR / WC at all
    14 grid dues -- plus MRF with flex=False at all 14 grid dues.  MRF with flex=False uses
    the envelope-by-due admission and a search capped at the old due, i.e. MR.  Every run is
    compared with the MR study's saved run record (study/ALL_RUNS.jsonl.gz): summary,
    extra, key/target delay lists, dedicated/consumed counts and refusal reasons.  For MRF
    the summary's `mode` field ('MRF' vs 'MR') is the only field allowed to differ, and the
    extra may only ADD the diagnostic keys listed in aggregate.NEW_EXTRA_KEYS.  Where the MR
    study saved full details (keys, requests, processes, watchdog), they are compared too.
Nothing here runs the flex admission, and no training / test seed is used.
Output: OUT/selfcheck/SELFCHECK.json.
"""
import json, gzip, sys, multiprocessing as mp
from common import (ROOT, OUT as RUNOUT, MRH_STUDY, PLAN, write, log, bridge_source, build, load, load_run_class, roundtrip,
                    input_path, core)
from aggregate import compact, MR_STUDY_COMPACT_KEYS, NEW_EXTRA_KEYS

OUT = RUNOUT / 'selfcheck'
OUT.mkdir(parents=True, exist_ok=True)
if not (MRH_STUDY / 'ALL_RUNS.jsonl.gz').exists():
    sys.exit(f'{MRH_STUDY}/ALL_RUNS.jsonl.gz not found: run mr_holdout/scripts/step3_run_study.py first (same EBAR_HELDOUT_OUT)')
P = PLAN['plan']
LAWS = P['laws']; GRID = P['due_grid_ms']
SEEDS = PLAN['seeds']['original_holdout']

saved = {}
with gzip.open(MRH_STUDY / 'ALL_RUNS.jsonl.gz', 'rt') as f:
    for line in f:
        rec = json.loads(line)
        if rec['key'][0] == 'original_holdout':
            saved[tuple(rec['key'])] = rec
details = {}
for p in (MRH_STUDY / 'details').glob('original_holdout_*.json.gz'):
    _, _, law, mode, due = p.name[:-8].rsplit('_', 4)
    for r in json.load(gzip.open(p, 'rt')):
        details[(law, mode, int(due), r['seed'])] = r

RUN = None


def init(so):
    global RUN
    RUN = load_run_class(ROOT / 'scripts/Run_mrflex.py', load(so))['Run']


def job(a):
    law, seed, mode, due = a
    ip = input_path('original_holdout', LAWS[law], seed)
    x = RUN(json.loads(ip.read_text()), mode, due, P['K'], flex=False).execute()
    x.summary.update(set='original_holdout', law=law, seed=seed)
    rec = compact(x)
    ref_mode = 'MR' if mode == 'MRF' else mode
    det = details.get((law, ref_mode, due, seed))
    det_mine = roundtrip(dict(keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                              watchdog=x.watchdog_results)) if det else None
    return a, rec, det_mine


def compare(a, rec, det_mine):
    law, seed, mode, due = a
    ref_mode = 'MR' if mode == 'MRF' else mode
    ref = saved[('original_holdout', law, ref_mode, due, seed)]
    mine = roundtrip({k: rec[k] for k in MR_STUDY_COMPACT_KEYS})
    bad = []
    s = dict(mine['summary'])
    if mode == 'MRF':
        if s['mode'] != 'MRF':
            bad.append('summary.mode')
        s['mode'] = 'MR'
    if s != ref['summary']:
        bad.append('summary')
    extra_new = set(mine['extra']) - set(ref['extra'])
    if not extra_new <= NEW_EXTRA_KEYS:
        bad.append(f'extra_unexpected_keys:{sorted(extra_new - NEW_EXTRA_KEYS)}')
    if {k: v for k, v in mine['extra'].items() if k in ref['extra']} != ref['extra'] or set(ref['extra']) - set(mine['extra']):
        bad.append('extra')
    for k in MR_STUDY_COMPACT_KEYS[2:]:
        if mine[k] != ref[k]:
            bad.append(k)
    det = details.get((law, ref_mode, due, seed))
    if det is not None:
        for part in ['keys', 'requests', 'processes', 'watchdog']:
            if det_mine[part] != det[part]:
                bad.append('detail.' + part)
    return bad, det is not None


def check(core_dir, tag):
    so = build(bridge_source(P['task_isolation']), f'bridge_selfcheck_{tag}_1', core_dir=core_dir)
    jobs = [(law, s, 'ED', P['ed_due_ms']) for law in LAWS for s in SEEDS]
    jobs += [(law, s, m, d) for law in LAWS for s in SEEDS for m in ['WD', 'MR', 'WC', 'MRF'] for d in GRID]
    mism, per_mode, ndet = [], {}, 0
    with mp.get_context('fork').Pool(10, initializer=init, initargs=(so,)) as pool:
        for a, rec, det_mine in pool.imap_unordered(job, jobs, chunksize=4):
            bad, had = compare(a, rec, det_mine)
            ndet += had
            pm = per_mode.setdefault(a[2], dict(runs=0, mismatching_runs=0, detail_compared=0))
            pm['runs'] += 1; pm['mismatching_runs'] += bool(bad); pm['detail_compared'] += had
            if bad:
                mism.append(dict(run=list(a), fields=bad))
    res = dict(build=tag,
               runs=len(jobs), runs_with_saved_details=ndet, per_mode=per_mode, mismatches=mism, identical=not mism)
    log(f'step1 selfcheck [{tag}]: runs={len(jobs)} mismatching_runs={len(mism)} detail_compared={ndet} '
        f'per_mode={ {m: per_mode[m]["mismatching_runs"] for m in sorted(per_mode)} }')
    res['per_mode'] = {m: per_mode[m] for m in sorted(per_mode)}
    return res


if __name__ == '__main__':
    out = dict(purpose=__doc__.strip(), flex_off=check(core(), 'flex_off'))
    out['self_check_passed'] = out['flex_off']['identical']
    write(OUT / 'SELFCHECK.json', out)
    log(f'step1 self_check_passed={out["self_check_passed"]}')
    sys.exit(0 if out['self_check_passed'] else 1)
