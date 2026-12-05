"""Shared helpers for the MR-flex study (mr_flex).

Derived from the MR study's common.py (../../mr_holdout/scripts/common.py).  Runs under Linux
with python3 + gcc.  Stored inputs and results under mr_flex/ are only read; a rerun writes
below OUT ($EBAR_HELDOUT_OUT/mr_flex, default mr_flex/rerun/).

Code used from elsewhere in experiments/simulation/synthetic/:
  common/executor/      bridge.c, generator.py, Run_heldout.py (the held-out executor)
  mr_holdout/scripts/   bridge_mr_additions.c (MR additions), the MR study's aggregate.py
  core                  the account code in ../../account_code, copied by common/oai_core.py; the
                        second-build check compiles it a second time into its own library
  MR study rerun        $EBAR_HELDOUT_OUT/mr_holdout/study (ALL_RUNS.jsonl.gz, details/), used by
                        the reproduction checks of step 1 and step 3
"""
from pathlib import Path
import ctypes as C, datetime, hashlib, json, subprocess, sys

HERE = Path(__file__).resolve().parent            # .../mr_flex/scripts
ROOT = HERE.parent                                 # .../mr_flex (stored inputs and results)
HELDOUT = ROOT.parent
sys.path.insert(0, str(HELDOUT / 'common'))
from heldout import EXECUTOR, out_dir, core_dir, load_plan  # noqa: E402

SRC = EXECUTOR                                     # bridge.c, generator.py, Run_heldout.py
MRS = HELDOUT / 'mr_holdout' / 'scripts'           # MR study runner files
MR_TUNING = HELDOUT / 'mr_holdout' / 'study' / 'TUNING.json'
MRH_STUDY = out_dir('mr_holdout', create=False) / 'study'   # a rerun of the MR study (step3)
OUT = out_dir('mr_flex')
BUILD = OUT / 'build'
LOG = OUT / 'run_log.txt'
MRF_ADDITIONS = HERE / 'bridge_mrflex_additions.c'
RUNNER = HERE / 'Run_mrflex.py'
PLAN = load_plan('mr_flex')


def core():
    return core_dir('mr_flex')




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


def bridge_source(flag=1):
    """bridge.c || MR study's bridge_mr_additions.c || MR-flex additions."""
    base = (SRC / 'bridge.c').read_text() + (MRS / 'bridge_mr_additions.c').read_text() + MRF_ADDITIONS.read_text()
    return bridge_text(base, flag)


def build(bridge_src_text, name, core_dir=None):
    """Compile bridge + account code with the original runner's gcc flags."""
    core_dir = Path(core_dir or core())
    BUILD.mkdir(parents=True, exist_ok=True)
    b = BUILD / f'{name}.c'
    b.write_text(bridge_src_text)
    so = BUILD / f'{name}.so'
    q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC', '-I', str(core_dir),
                        str(b), str(core_dir / 'nr_ebar_deadline.c'), '-o', str(so)], text=True, capture_output=True)
    (BUILD / f'{name}.log').write_text(q.stdout + q.stderr)
    assert not q.returncode, q.stderr
    return so


def load(so):
    """Load a bridge library with the original runner's ctypes signatures, plus the MR and
    MR-flex additions."""
    L = C.CDLL(str(so))
    L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p
    L.model_free.argtypes = [C.c_void_p]
    for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
        f = getattr(L, 'model_' + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
    for n in ['watchdog', 'inflight']:
        getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_broken.argtypes = [C.c_void_p]
    # MR study additions
    L.model_new_g.argtypes = [C.c_uint, C.c_uint, C.c_uint]; L.model_new_g.restype = C.c_void_p
    L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64
    L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int
    L.model_mr_search.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_mr_search.restype = C.c_uint64
    L.model_mr_last_iterations.argtypes = [C.c_void_p]; L.model_mr_last_iterations.restype = C.c_uint64
    # MR-flex additions
    L.model_mrf_admit.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_admit.restype = C.c_uint64
    L.model_mrf_mr_rule_probe.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_mr_rule_probe.restype = C.c_int
    for n in ['mrf_last_iterations', 'mrf_last_install_ok', 'mrf_version', 'mrf_count', 'mrf_ord_count']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    for n in ['mrf_first_install_rc', 'mrf_last_book_rc']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    return L


def load_run_class(path, L):
    """exec a Run class file with global L, exactly as the original runner did."""
    import heapq, collections
    ns = {'L': L, 'heapq': heapq, 'collections': collections, 'pct': pct}
    exec(Path(path).read_text(), ns)
    return ns


def input_rel(setname, profile, seed, arm=None, p=None):
    """Relative name of one input trace, as recorded inside the sweep traces."""
    if setname == 'original_holdout':
        return f'original_holdout/inputs/{profile}_{seed}.json'
    if setname == 'sweep':
        return f'inputs/sweep/{arm}/p{int(round(p * 100)):03d}/{profile}_{seed}.json'
    return f'inputs/{setname}/{profile}_{seed}.json'


def input_path(setname, profile, seed, arm=None, p=None):
    """Stored location: holdout/inputs (original seeds), mr_holdout/inputs (training, test),
    mr_flex/inputs/sweep (thinned test traces)."""
    if setname == 'original_holdout':
        return HELDOUT / 'holdout' / 'inputs' / f'{profile}_{seed}.json'
    if setname == 'sweep':
        return ROOT / input_rel(setname, profile, seed, arm, p)
    return HELDOUT / 'mr_holdout' / 'inputs' / setname / f'{profile}_{seed}.json'
