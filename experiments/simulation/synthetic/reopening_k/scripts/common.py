"""Shared helpers for the reopening / K study (reopening_k).

Derived from the sensitivity study's common.py (../../sensitivity/scripts/common.py).  Runs
under Linux with python3 + gcc, except the figure script (python + matplotlib).  Stored
results under reopening_k/ are only read; a rerun writes below OUT
($EBAR_HELDOUT_OUT/reopening_k, default reopening_k/rerun/).

Every arm compiles the account code in ../../account_code (copied by ../../common/oai_core.py).
What varies between arms:
  reopen_queries  whether the four reopening queries of bridge_rk_additions.c read the cell
                  (true) or report 0 (false: compiled with -DRK_NO_REOPEN_QUERIES; only ref_K2)
  reopen  resume_after_release (needs both isolation flags, which the bridge sets)
  K       K = C_start: the in-flight cap cap_k (executor `cap`) and the per-slot start credit
          cap_c (the trace's C_start, overridden at load time; the trace files are unchanged)
ref_K2 and reopen_off_K2 have the same account code, reopening setting and K; they differ only in
reopen_queries, which no decision of the account code, the bridge or the executor reads.
Everything else is the setting of the held-out studies: d = 3100, B_svc = 500, B_req = 500, J = 20,
L = 800, guard 20, slot 450, both isolation flags on, the 14-point grid, the laws, the traces.

The bridge text of an arm is the held-out bridge text with,
when reopening is on, one line `m->c.resume_after_release=true;` after each of the two
`m->c.isolate_task_failure=true;` lines (model_new, model_new_g), followed by the pure-query
additions scripts/bridge_rk_additions.c.  Reopening off => the held-out bridge text + queries.

Code used from elsewhere in experiments/simulation/synthetic/: common/executor/bridge.c,
mr_holdout/scripts/bridge_mr_additions.c, mr_flex/scripts/ (bridge_mrflex_additions.c,
aggregate.py), sensitivity/scripts/ (sens.py, outcomes.py).  The checks against the other
studies read reruns of mr_flex step 3 and sensitivity step 4 under the same EBAR_HELDOUT_OUT.
"""
from pathlib import Path
import ctypes as C, datetime, hashlib, json, subprocess, sys

HERE = Path(__file__).resolve().parent            # .../reopening_k/scripts
ROOT = HERE.parent                                 # .../reopening_k (stored results)
HELDOUT = ROOT.parent
sys.path.insert(0, str(HELDOUT / 'common'))
from heldout import EXECUTOR, out_dir, core_dir, load_plan  # noqa: E402
sys.path.append(str(HELDOUT / 'sensitivity' / 'scripts'))  # sens.py, outcomes.py
sys.path.append(str(HELDOUT / 'mr_flex' / 'scripts'))      # aggregate.py

MR_ADD = HELDOUT / 'mr_holdout' / 'scripts' / 'bridge_mr_additions.c'
MRF_ADD = HELDOUT / 'mr_flex' / 'scripts' / 'bridge_mrflex_additions.c'
MRF_STORED = HELDOUT / 'mr_flex' / 'study'                     # stored MR-flex TUNING_MRFLEX.json
SAVED_MRF = out_dir('mr_flex', create=False) / 'study'      # rerun of the MR-flex study (ALL_RUNS, details)
SAVED_SENS = out_dir('sensitivity', create=False) / 'study' # rerun of the sensitivity study (ALL_RUNS)
RK_ADD = HERE / 'bridge_rk_additions.c'
OUT = out_dir('reopening_k')
BUILD = OUT / 'build'
LOG = OUT / 'run_log.txt'
RUNNER = HERE / 'Run_rk.py'
PLAN = load_plan('reopening_k')

D_MS, B_SVC, B_REQ, J_MS = 3100, 500, 500, 20
GRID = [40, 100, 300, 500, 700, 900, 1100, 1300, 1500, 1700, 1900, 2100, 2300, 2580]
LAWS = {'bounded': 'uniform', 'tail': 'near_boundary_tail'}
MODES = ['ED', 'WD', 'MR', 'MRF', 'WC']
WAIT = ['WD', 'MR', 'MRF', 'WC']
ED_DUE = 40
PRIMARY_DUE = 900
KS = [1, 2, 4, 8, 32]

# The study arms.  'ref_K2' is compared with the records of the sensitivity and MR-flex studies.
ARMS = {'ref_K2': dict(reopen_queries=False, reopen=False, K=2)}
for _r in (False, True):
    for _k in KS:
        ARMS[f'reopen_{"on" if _r else "off"}_K{_k}'] = dict(reopen_queries=True, reopen=_r, K=_k)
REFERENCE_ARM = 'ref_K2'
assert ARMS == PLAN['plan']['arms']




def write(p, x):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(x, indent=2) + '\n', newline='\n')


def pct(xs, p):
    """Same order statistic as the original held-out analysis."""
    return sorted(xs)[round((len(xs) - 1) * p)] if xs else None


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def log(msg):
    line = f'[{now()}] {msg}'
    print(line, flush=True)
    with LOG.open('a') as f:
        f.write(line + '\n')


def roundtrip(x):
    """JSON round trip, so in-memory objects compare exactly with saved JSON."""
    return json.loads(json.dumps(x))


def read_json(p):
    """JSON or gzip-compressed JSON (p or p + '.gz')."""
    import gzip
    p = Path(p)
    if p.exists():
        return json.loads(p.read_text())
    return json.load(gzip.open(str(p) + '.gz', 'rt'))


ISO_LINE = 'm->c.isolate_task_failure=true;'


def stored_bridge_text():
    """bridge.c || MR study additions || MR-flex additions, exactly as the sensitivity
    study's bridge_source(3100, 500) (isolation substitution is the identity at flag = 1)."""
    text = (EXECUTOR / 'bridge.c').read_text() + MR_ADD.read_text() + MRF_ADD.read_text()
    return text


def bridge_source(reopen, additions=True):
    text = stored_bridge_text()
    assert text.count(ISO_LINE) == 2
    if reopen:
        text = text.replace(ISO_LINE, ISO_LINE + '\n  m->c.resume_after_release=true;')
        assert text.count('m->c.resume_after_release=true;') == 2
    if additions:
        text = text + RK_ADD.read_text()
    return text


def build(bridge_src_text, name, reopen_queries=True):
    """Compile bridge + account code with the original runner's gcc flags (+ -DRK_NO_REOPEN_QUERIES
    when reopen_queries is false, which only selects the stubbed reopening queries)."""
    cd = core_dir('reopening_k')
    BUILD.mkdir(parents=True, exist_ok=True)
    b = BUILD / f'{name}.c'
    b.write_text(bridge_src_text)
    so = BUILD / f'{name}.so'
    extra = [] if reopen_queries else ['-DRK_NO_REOPEN_QUERIES']
    q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC'] + extra + ['-I', str(cd),
                        str(b), str(cd / 'nr_ebar_deadline.c'), '-o', str(so)], text=True, capture_output=True)
    (BUILD / f'{name}.log').write_text(q.stdout + q.stderr)
    assert not q.returncode, q.stderr
    return so


def build_arm(arm, tag):
    a = ARMS[arm]
    return build(bridge_source(a['reopen']), f'bridge_{tag}_{arm}', a['reopen_queries'])


def load(so, rk=True):
    """Load a bridge library with the original runner's ctypes signatures, the MR and MR-flex
    additions (as the sensitivity study's common.load) and, when rk, this study's
    pure-query additions."""
    L = C.CDLL(str(so))
    L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p
    L.model_free.argtypes = [C.c_void_p]
    for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
        f = getattr(L, 'model_' + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
    for n in ['watchdog', 'inflight']:
        getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_broken.argtypes = [C.c_void_p]
    L.model_new_g.argtypes = [C.c_uint, C.c_uint, C.c_uint]; L.model_new_g.restype = C.c_void_p
    L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64
    L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int
    L.model_mr_search.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_mr_search.restype = C.c_uint64
    L.model_mr_last_iterations.argtypes = [C.c_void_p]; L.model_mr_last_iterations.restype = C.c_uint64
    L.model_mrf_admit.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_admit.restype = C.c_uint64
    L.model_mrf_mr_rule_probe.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_mr_rule_probe.restype = C.c_int
    for n in ['mrf_last_iterations', 'mrf_last_install_ok', 'mrf_version', 'mrf_count', 'mrf_ord_count']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    for n in ['mrf_first_install_rc', 'mrf_last_book_rc']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    if rk:
        for n in ['rk_resume_count', 'rk_last_resume', 'rk_cap_k', 'rk_cap_c', 'rk_holders', 'rk_failed_records',
                  'rk_quarantined']:
            f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
        for n in ['rk_capacity_stop_only', 'rk_resume_enabled', 'rk_isolation']:
            f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    return L


def load_run_class(path, L):
    """exec a Run class file with global L, exactly as the original runner did."""
    import heapq, collections
    ns = {'L': L, 'heapq': heapq, 'collections': collections, 'pct': pct}
    exec(Path(path).read_text(), ns)
    return ns


def input_rel(setname, profile, seed):
    return f'inputs/{setname}/{profile}_{seed}.json'


def input_path(setname, profile, seed):
    """Stored traces: holdout/inputs (original seeds), mr_holdout/inputs/{training,test}."""
    if setname == 'original_holdout':
        return HELDOUT / 'holdout' / 'inputs' / f'{profile}_{seed}.json'
    return HELDOUT / 'mr_holdout' / 'inputs' / setname / f'{profile}_{seed}.json'
