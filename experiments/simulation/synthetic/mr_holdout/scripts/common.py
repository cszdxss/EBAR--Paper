"""Shared helpers for the MR held-out study (mr_holdout).

Runs under Linux with python3 + gcc.  Stored inputs and results under mr_holdout/ are
only read; a rerun writes below OUT ($EBAR_HELDOUT_OUT/mr_holdout, default mr_holdout/rerun/).
The executor, bridge and generator come from ../common/executor/, the core is the account code in
../../account_code, copied by ../common/oai_core.py.
"""
from pathlib import Path
import ctypes as C, datetime, hashlib, json, subprocess, sys

HERE = Path(__file__).resolve().parent            # .../mr_holdout/scripts
ROOT = HERE.parent                                 # .../mr_holdout (stored inputs and results)
sys.path.insert(0, str(ROOT.parent / 'common'))
from heldout import EXECUTOR, out_dir, core_dir, load_plan  # noqa: E402

SRC = EXECUTOR                                     # bridge.c, generator.py, Run_heldout.py
ORIG = ROOT.parent / 'holdout'                     # original held-out study (inputs, runs.tar.gz, AGGREGATES.json)
OUT = out_dir('mr_holdout')
BUILD = OUT / 'build'
LOG = OUT / 'run_log.txt'
PLAN = load_plan('mr_holdout')


def core():
    return core_dir('mr_holdout')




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


def bridge_text(base, flag):
    """The original runner's isolation-flag substitution."""
    return base.replace('m->c.isolate_task_failure=true;',
                        f'm->c.isolate_task_failure={"true" if flag else "false"};')


def build(bridge_src_text, name):
    """Compile bridge + core with the original runner's gcc flags."""
    cd = core()
    BUILD.mkdir(parents=True, exist_ok=True)
    b = BUILD / f'{name}.c'
    b.write_text(bridge_src_text)
    so = BUILD / f'{name}.so'
    q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC', '-I', str(cd),
                        str(b), str(cd / 'nr_ebar_deadline.c'), '-o', str(so)], text=True, capture_output=True)
    (BUILD / f'{name}.log').write_text(q.stdout + q.stderr)
    assert not q.returncode, q.stderr
    return so


def load(so):
    """Load a bridge library with the original runner's ctypes signatures, plus the
    queries and MR additions when they are present."""
    L = C.CDLL(str(so))
    L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p
    L.model_free.argtypes = [C.c_void_p]
    for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
        f = getattr(L, 'model_' + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
    for n in ['watchdog', 'inflight']:
        getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_broken.argtypes = [C.c_void_p]
    if hasattr(L, 'model_due'):
        L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64
        L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int
    if hasattr(L, 'model_mr_search'):
        L.model_new_g.argtypes = [C.c_uint, C.c_uint, C.c_uint]; L.model_new_g.restype = C.c_void_p
        L.model_mr_search.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_mr_search.restype = C.c_uint64
        L.model_mr_last_iterations.argtypes = [C.c_void_p]; L.model_mr_last_iterations.restype = C.c_uint64
    return L


def load_run_class(path, L):
    """exec a Run class file with global L, exactly as the original runner did."""
    import heapq, collections
    ns = {'L': L, 'heapq': heapq, 'collections': collections, 'pct': pct}
    exec(Path(path).read_text(), ns)
    return ns


def input_path(setname, profile, seed):
    """training/test traces live in mr_holdout/inputs/, the original 20 seeds in holdout/inputs/."""
    if setname == 'original_holdout':
        return ORIG / 'inputs' / f'{profile}_{seed}.json'
    return ROOT / 'inputs' / setname / f'{profile}_{seed}.json'
