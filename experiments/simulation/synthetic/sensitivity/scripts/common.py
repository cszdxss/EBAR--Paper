"""Shared helpers for the deadline / service-reserve sensitivity study (sensitivity).

Derived from the MR-flex study's common.py (../../mr_flex/scripts/common.py).  Runs under
Linux with python3 + gcc, except the figure script (python + matplotlib).  Stored inputs
and results under sensitivity/ are only read; a rerun writes below OUT
($EBAR_HELDOUT_OUT/sensitivity, default sensitivity/rerun/).

Parameters:
  d      the confirmation deadline after the key origin o (3100 ms in the held-out studies)
  B_svc  the reserve from authorization to confirmation (500 ms in the held-out studies)
  B_req  the executor's request-side declared service budget, i.e. a movement request is
         not dispatched when fewer than B_req ms of its validity remain (500 ms in the held-out studies;
         changed only in the secondary 'coupled' arm, where B_req = B_svc)
The bridge text is bridge.c || MR study additions || MR-flex additions with the single
task-fact line of model_install() rewritten; at d=3100, B_svc=500 the text equals the MR-flex
study's bridge (checked by bridge_source()).

Code used from elsewhere in experiments/simulation/synthetic/: common/executor/ (bridge.c, generator),
mr_holdout/scripts/bridge_mr_additions.c, mr_flex/scripts/ (bridge_mrflex_additions.c,
aggregate.py), and the account code in ../../account_code, copied by common/oai_core.py.  The checks against the
MR-flex study's run records read a rerun of mr_flex step 3 under the same EBAR_HELDOUT_OUT.
"""
from pathlib import Path
import ctypes as C, datetime, hashlib, json, subprocess, sys

HERE = Path(__file__).resolve().parent            # .../sensitivity/scripts
ROOT = HERE.parent                                 # .../sensitivity (stored results)
HELDOUT = ROOT.parent
sys.path.insert(0, str(HELDOUT / 'common'))
from heldout import EXECUTOR, out_dir, core_dir, load_plan  # noqa: E402
sys.path.append(str(HELDOUT / 'mr_flex' / 'scripts'))      # aggregate.py of the MR-flex study

SRC = EXECUTOR                                     # bridge.c, generator.py
MRF = HELDOUT / 'mr_flex' / 'scripts'              # MR-flex runner files
MR_ADD = HELDOUT / 'mr_holdout' / 'scripts' / 'bridge_mr_additions.c'
MRF_STORED = HELDOUT / 'mr_flex' / 'study'            # stored MR-flex records (TUNING_MRFLEX.json, STUDY_DATA.json)
MRFS = out_dir('mr_flex', create=False) / 'study'  # a rerun of the MR-flex study (ALL_RUNS.jsonl.gz, details/)
OUT = out_dir('sensitivity')
BUILD = OUT / 'build'
LOG = OUT / 'run_log.txt'
RUNNER = HERE / 'Run_sens.py'
PLAN = load_plan('sensitivity')

J_MS = 20                  # task jitter J (bridge .jitter), not varied
STORED = dict(d=3100, b=500, breq=500)
STORED_GRID = [40, 100, 300, 500, 700, 900, 1100, 1300, 1500, 1700, 1900, 2100, 2300, 2580]
LAWS = {'bounded': 'uniform', 'tail': 'near_boundary_tail'}
MODES = ['ED', 'WD', 'MR', 'MRF', 'WC']
WAIT = ['WD', 'MR', 'MRF', 'WC']
ED_DUE = 40
PRIMARY_DUE = 900
K = 2

# The study settings.  'family' only labels the report.
SETTINGS = {
    'd1600_b500': dict(d=1600, b=500, breq=500, family='deadline'),
    'd2100_b500': dict(d=2100, b=500, breq=500, family='deadline'),
    'd3100_b500': dict(d=3100, b=500, breq=500, family='baseline'),
    'd5100_b500': dict(d=5100, b=500, breq=500, family='deadline'),
    'd10100_b500': dict(d=10100, b=500, breq=500, family='deadline'),
    'd3100_b300': dict(d=3100, b=300, breq=500, family='bsvc_task'),
    'd3100_b800': dict(d=3100, b=800, breq=500, family='bsvc_task'),
    'd3100_b300_coupled': dict(d=3100, b=300, breq=300, family='bsvc_coupled'),
    'd3100_b800_coupled': dict(d=3100, b=800, breq=800, family='bsvc_coupled'),
}
assert SETTINGS == PLAN['plan']['settings']


def grid(d, b, j=J_MS):
    """Descriptive/tuning grid of one setting: 40, then 100 + 200i while <= top - 100, then
    top = d - B_svc - J (the last due whose start window [due, due+J] ends by d - B_svc).
    At d=3100, B_svc=500 this is the 14-point due grid of the held-out studies."""
    top = d - b - j
    assert top > 140, (d, b)
    g = [40] + [100 + 200 * i for i in range(10000) if 100 + 200 * i <= top - 100]
    return g + [top]


assert grid(3100, 500) == STORED_GRID


def core():
    return core_dir('sensitivity')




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


STORED_LINE = '.last_authorize=now+2600,.endpoint_deadline=now+3100,\n    .issue_activation_budget=500,'


def bridge_source(d_ms, b_ms, flag=1):
    """bridge.c || MR study's bridge_mr_additions.c || MR-flex additions, with the original
    runner's isolation-flag substitution and the task-fact line of model_install()
    rewritten for (d, B_svc): last_authorize = o + d - B_svc, endpoint_deadline = o + d,
    issue_activation_budget = B_svc."""
    base = (SRC / 'bridge.c').read_text() + MR_ADD.read_text() + (MRF / 'bridge_mrflex_additions.c').read_text()
    base = base.replace('m->c.isolate_task_failure=true;',
                        f'm->c.isolate_task_failure={"true" if flag else "false"};')
    assert base.count(STORED_LINE) == 1
    assert 0 < b_ms < d_ms
    text = base.replace(STORED_LINE, f'.last_authorize=now+{d_ms - b_ms},.endpoint_deadline=now+{d_ms},\n'
                                        f'    .issue_activation_budget={b_ms},')
    return text


def build(bridge_src_text, name, core_dir=None):
    """Compile bridge + core with the original runner's gcc flags."""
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


def build_setting(d_ms, b_ms, tag):
    return build(bridge_source(d_ms, b_ms), f'bridge_{tag}_d{d_ms}_b{b_ms}')


def load(so):
    """Load a bridge library with the original runner's ctypes signatures, plus the MR and
    MR-flex additions (as the MR-flex study's common.load)."""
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
