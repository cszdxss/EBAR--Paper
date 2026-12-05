"""The held-out study: 40 traces x (ED 40, WD 900, WC 900) x task isolation OFF/ON.

  python3 run_holdout.py --inputs   regenerate the 40 traces with the generator in common/executor/ and
                                    check them against inputs/ (no run)
  python3 run_holdout.py            run all 240 executions and write runs/, SUMMARY.json,
                                    PAIRED_TRACE_ANALYSIS.json and AGGREGATES.json/.csv
                                    to the output directory, then compare them with the
                                    stored files (runs.tar.gz and the JSON next to it)

Mode WC moves a UE first when a request cannot carry its refresh; EBAR_MF=0 refuses
such a request instead (the comparison with the stored files then reports the WC runs as differing).
Requires Linux, python3 and gcc.  The core is the account code in ../../account_code, copied by
common/oai_core.py.  Output: $EBAR_HELDOUT_OUT/holdout, default holdout/rerun/.
"""
from pathlib import Path
import sys, json, hashlib, random, subprocess, datetime, ctypes as C, collections, heapq, statistics, copy, csv, tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'common'))
from heldout import HELDOUT, EXECUTOR, out_dir, core_dir  # noqa: E402

S = HELDOUT / 'holdout'
INPUTS = S / 'inputs'


def write(p, x): p.write_text(json.dumps(x, indent=2) + '\n')
def pct(xs, p): return sorted(xs)[round((len(xs) - 1) * p)] if xs else None


plan = json.loads((S / 'plan.json').read_text())['plan']
if '--inputs' in sys.argv:
    g = {'random': random, 'hashlib': hashlib}
    exec((EXECUTOR / 'generator.py').read_text(), g)
    cfgs = json.loads((S / 'plan.json').read_text())['profile_configs']
    bad = [f'{c}_{s}' for c in plan['profiles'] for s in plan['seeds']
           if g['gen'](s, cfgs[c]) != json.loads((INPUTS / f'{c}_{s}.json').read_text())]
    print(f'{len(plan["profiles"]) * len(plan["seeds"])} traces regenerated; differing from inputs/: {bad}')
    raise SystemExit(1 if bad else 0)

D = out_dir('holdout')
CORE = core_dir('holdout')
assert not (D / 'runs').exists(), f'{D / "runs"} exists; use a fresh EBAR_HELDOUT_OUT'
(D / 'runs').mkdir()
libs = {}
for flag in [0, 1]:
    bridge = D / f'bridge_{flag}.c'
    bridge.write_text(((EXECUTOR / 'bridge.c').read_text() + (EXECUTOR / 'bridge_wc_additions.c').read_text()).replace('m->c.isolate_task_failure=true;',
                                                                 f'm->c.isolate_task_failure={"true" if flag else "false"};'))
    lib = D / f'core_{flag}.so'
    q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC', '-I', str(CORE), str(bridge),
                        str(CORE / 'nr_ebar_deadline.c'), '-o', str(lib)], text=True, capture_output=True)
    (D / f'build_{flag}.log').write_text(q.stdout + q.stderr)
    assert not q.returncode
    L = C.CDLL(str(lib)); L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p; L.model_free.argtypes = [C.c_void_p]
    for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
        f = getattr(L, 'model_' + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
    for n in ['watchdog', 'inflight']: getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_broken.argtypes = [C.c_void_p]; L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64; L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int; libs[flag] = L
exec((EXECUTOR / 'Run_heldout.py').read_text(), globals()); rows = []
for profile in plan['profiles']:
    for seed in plan['seeds']:
        ip = INPUTS / f'{profile}_{seed}.json'
        for policy in plan['policies']:
            for flag in plan['task_isolation']:
                L = libs[flag]; x = Run(json.loads(ip.read_text()), policy['mode'], policy['due'], 2).execute()
                name = f'{profile}_{seed}_{policy["mode"]}_{flag}'; d = D / 'runs' / name; d.mkdir()
                x.summary.update(profile=profile, seed=seed, task_isolation=flag); rows.append(x.summary)
                for n, obj in dict(summary=x.summary, keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                                   watchdog=x.watchdog_results).items():
                    write(d / (n + '.json'), obj)
        print(profile, seed, 'complete', flush=True)
write(D / 'SUMMARY.json', rows)
metrics = ['accepted_keys', 'key_on_time', 'valid_target_arrivals', 'physical_processes', 'consumed_processes', 'samecell_processes',
           'ordinary_processes', 'requests_ever_refused', 'entry_refusals', 'waiting_without_saving', 'accepted_without_timely', 'broken']
paired = []; aggregates = []
for profile in plan['profiles']:
    for pol in plan['policies']:
        mode = pol['mode']
        pairs = []
        for seed in plan['seeds']:
            off = next(x for x in rows if x['profile'] == profile and x['seed'] == seed and x['mode'] == mode and x['task_isolation'] == 0)
            on = next(x for x in rows if x['profile'] == profile and x['seed'] == seed and x['mode'] == mode and x['task_isolation'] == 1)
            pairs.append(dict(seed=seed, **{m: int(on[m]) - int(off[m]) for m in metrics}))
        deltas = {}
        for m in metrics:
            ds = [p[m] for p in pairs]; rng = random.Random(20260922); means = sorted(statistics.mean(rng.choices(ds, k=len(ds))) for _ in range(10000))
            deltas[m] = dict(sum=sum(ds), mean=statistics.mean(ds), median=statistics.median(ds), minimum=min(ds), maximum=max(ds),
                             positive=sum(v > 0 for v in ds), zero=ds.count(0), negative=sum(v < 0 for v in ds),
                             paired_trace_bootstrap95=[pct(means, .025), pct(means, .975)])
        paired.append(dict(profile=profile, mode=mode, due=pol['due'], n_traces=len(pairs), by_seed=pairs, deltas=deltas))
        for flag in plan['task_isolation']:
            ss = [x for x in rows if x['profile'] == profile and x['mode'] == mode and x['task_isolation'] == flag]; ks = []; reqs = []
            for seed in plan['seeds']:
                d = D / 'runs' / f'{profile}_{seed}_{mode}_{flag}'; ks += json.loads((d / 'keys.json').read_text()); reqs += json.loads((d / 'requests.json').read_text())
            q = [k['confirmed'] - k['t'] for k in ks if 'confirmed' in k]; waiting = [k for k in ks if k['accepted'] and k.get('carrier') == 'samecell']
            ad = sum(x['accepted_keys'] for x in ss)
            aggregates.append(dict(profile=profile, mode=mode, due=pol['due'], task_isolation=flag, n_traces=len(ss),
                                   offered_keys=sum(x['offered_keys'] for x in ss), offered_requests=sum(x['offered_movements'] for x in ss),
                                   **{m: sum(int(x[m]) for x in ss) for m in metrics},
                                   confirmation_delay_median_ms=statistics.median(q) if q else None, confirmation_delay_p95_ms=pct(q, .95),
                                   waiting_no_sync_saved_fraction=len(waiting) / ad if mode != 'ED' and ad else None,
                                   target_delay_median_ms=statistics.median([r['satisfied'] - r['t'] for r in reqs if r.get('satisfied') is not None])
                                   if any(r.get('satisfied') is not None for r in reqs) else None))
write(D / 'PAIRED_TRACE_ANALYSIS.json', paired); write(D / 'AGGREGATES.json', aggregates)
with (D / 'AGGREGATES.csv').open('w', newline='') as f: w = csv.DictWriter(f, fieldnames=list(aggregates[0])); w.writeheader(); w.writerows(aggregates)
print('HOLDOUT_COMPLETE', len(rows), flush=True)

# ---- comparison with the stored results
bad = []
with tarfile.open(S / 'runs.tar.gz') as t:
    for m in t.getmembers():
        if m.isfile() and t.extractfile(m).read() != (D / 'runs' / m.name).read_bytes():
            bad.append(m.name)
same = {n: (D / n).read_bytes() == (S / n).read_bytes()
        for n in ['SUMMARY.json', 'PAIRED_TRACE_ANALYSIS.json', 'AGGREGATES.json', 'AGGREGATES.csv']}
print(f'run files differing from runs.tar.gz: {len(bad)} {bad[:5]}; identical to stored: {same}')
raise SystemExit(1 if bad or not all(same.values()) else 0)
