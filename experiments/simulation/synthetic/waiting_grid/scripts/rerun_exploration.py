"""Rerun the three-seed waiting exploration (60 runs) and compare it with the saved runs.

Profiles uniform / near_boundary_tail, seeds 71801-71803, dues 40/500/900/1700/2580 ms,
modes WD and WC, K = C = 2, task isolation ON.  The traces are regenerated with the generator
in common/executor/ and checked against saved_exploration/inputs/.  The executor and bridge are the
ones in common/executor/; the core is the account code in ../../account_code, copied by
common/oai_core.py.

Output: $EBAR_HELDOUT_OUT/waiting_grid/runs/ and SUMMARY.json (default waiting_grid/rerun/).  Exit 0
only if every run file equals the saved file in saved_exploration/runs.tar.gz.
EBAR_MF=0 runs mode WC without the move of a UE before its refresh.
Requires Linux, python3 and gcc.
"""
from pathlib import Path
import sys, json, hashlib, random, subprocess, ctypes as C, collections, heapq, tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'common'))
from heldout import HELDOUT, EXECUTOR, out_dir, core_dir  # noqa: E402

S = HELDOUT / 'waiting_grid'
SAVED = S / 'saved_exploration'
plan = json.loads((S / 'plan.json').read_text())


def pct(xs, p): return sorted(xs)[round((len(xs) - 1) * p)] if xs else None


g = {'random': random, 'hashlib': hashlib}
exec((EXECUTOR / 'generator.py').read_text(), g)
for prof in plan['profiles']:
    for s in plan['seeds']:
        assert g['gen'](s, plan['profile_configs'][prof]) == json.loads((SAVED / 'inputs' / f'{prof}_{s}.json').read_text()), (prof, s)
print(f'{len(plan["profiles"]) * len(plan["seeds"])} traces regenerated identically')

D = out_dir('waiting_grid')
CORE = core_dir('waiting_grid')
lib = D / 'isolation.so'
BR = D / 'bridge_wc.c'
BR.write_text((EXECUTOR / 'bridge.c').read_text() + (EXECUTOR / 'bridge_wc_additions.c').read_text())
q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC', '-I', str(CORE), str(BR),
                    str(CORE / 'nr_ebar_deadline.c'), '-o', str(lib)], text=True, capture_output=True)
assert not q.returncode, q.stderr
L = C.CDLL(str(lib)); L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p; L.model_free.argtypes = [C.c_void_p]
for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
    f = getattr(L, 'model_' + n); f.restype = C.c_int
    f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
for n in ['watchdog', 'inflight']: getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
L.model_broken.argtypes = [C.c_void_p]; L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64; L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int
exec((EXECUTOR / 'Run_heldout.py').read_text(), globals())

saved = {}
with tarfile.open(SAVED / 'runs.tar.gz') as t:
    for m in t.getmembers():
        if m.isfile():
            saved[m.name] = json.loads(t.extractfile(m).read())
runs, bad, summ = 0, [], []
for profile in plan['profiles']:
    for due in plan['due_ms']:
        for mode in plan['modes']:
            for seed in plan['seeds']:
                ip = SAVED / 'inputs' / f'{profile}_{seed}.json'
                name = f'isolation_{profile}_due{due}_{mode}_{seed}'
                x = Run(json.loads(ip.read_text()), mode, due, plan['K']).execute()
                x.summary.update(implementation='isolation', profile=profile, due=due, seed=seed)
                d = D / 'runs' / name
                d.mkdir(parents=True, exist_ok=True)
                for part, obj in dict(summary=x.summary, keys=list(x.keys.values()), requests=list(x.reqs.values()),
                                      processes=x.proc, watchdog=x.watchdog_results).items():
                    obj = json.loads(json.dumps(obj))
                    (d / f'{part}.json').write_text(json.dumps(obj, indent=2))
                    if obj != saved[f'{name}/{part}.json']:
                        bad.append(f'{name}/{part}')
                summ.append(json.loads(json.dumps(x.summary)))
                runs += 1
(D / 'SUMMARY.json').write_text(json.dumps(summ, indent=2))     # the stored saved_exploration/SUMMARY.json
print(f'runs={runs} run files differing from saved_exploration/runs.tar.gz: {len(bad)} {bad[:5]}')
raise SystemExit(1 if bad else 0)
