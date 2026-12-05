"""Shared helpers of the simulation of release certificates (experiments/simulation/certificates/src).

Layout (relative to experiments/simulation):
  synthetic/                    the held-out simulation (inputs, bridge, records), read only
  SIM_CORE                      the account code nr_ebar_deadline.c/.h, account_code/
                                (override with the environment variable EBAR_SIM_CORE)
  src/                          this simulation's sources
  out/                          builds, raw results, tables (default; with EBAR_RUNS set: $EBAR_RUNS/failure_safe_simulation)
Core variants built from copies of SIM_CORE:
  std  EBAR_DL_MAX 32, EBAR_DL_ORD_MAX 8  (as shipped)
  big  EBAR_DL_MAX 1024, EBAR_DL_ORD_MAX 256  (the same #define change as the scalability host test)
Bridge text = held-out bridge (bridge.c || MR additions || MR-flex additions)
[+ `resume_after_release=true` after both isolation lines, as reopening_k's reopen_on arms]
|| reopening_k pure-query additions || src/av_additions.c.
"""
from pathlib import Path
import ctypes as C, hashlib, json, os, subprocess, sys, heapq, collections, random, re

SIM = Path(__file__).resolve().parents[1]                  # experiments/simulation/certificates
REF = SIM.parent / 'synthetic'                             # experiments/simulation/synthetic
SRC = SIM / 'src'
OUT = Path(os.environ['EBAR_RUNS']) / 'failure_safe_simulation' if os.environ.get('EBAR_RUNS') else SIM / 'out'
CORE = Path(os.environ.get('EBAR_SIM_CORE', str(SIM.parent / 'account_code')))
BUILD = OUT / 'build'
ISO_LINE = 'm->c.isolate_task_failure=true;'
LIMITS = {'std': (32, 8), 'big': (1024, 256)}


def pct(xs, p):
    """Same order statistic as the original held-out analysis."""
    return sorted(xs)[round((len(xs) - 1) * p)] if xs else None




def core_dir(variant):
    n, o = LIMITS[variant]
    d = BUILD / f'core_{variant}'
    d.mkdir(parents=True, exist_ok=True)
    h = (CORE / 'nr_ebar_deadline.h').read_text()
    h2, c1 = re.subn(r'^#define EBAR_DL_MAX 32(\s*)$', rf'#define EBAR_DL_MAX {n}\1', h, flags=re.M)
    h2, c2 = re.subn(r'^#define EBAR_DL_ORD_MAX 8(\s*)$', rf'#define EBAR_DL_ORD_MAX {o}\1', h2, flags=re.M)
    assert c1 == 1 and c2 == 1, (c1, c2)
    (d / 'nr_ebar_deadline.h').write_text(h2)
    (d / 'nr_ebar_deadline.c').write_text((CORE / 'nr_ebar_deadline.c').read_text())
    return d


def bridge_text(reopen):
    ex = REF / 'common' / 'executor'
    text = (ex / 'bridge.c').read_text() + (REF / 'mr_holdout/scripts/bridge_mr_additions.c').read_text() \
        + (REF / 'mr_flex/scripts/bridge_mrflex_additions.c').read_text()
    assert text.count(ISO_LINE) == 2
    if reopen:
        text = text.replace(ISO_LINE, ISO_LINE + '\n  m->c.resume_after_release=true;')
    return text + (REF / 'reopening_k/scripts/bridge_rk_additions.c').read_text() + (SRC / 'av_additions.c').read_text()


def build(variant, reopen):
    cd = core_dir(variant)
    name = f'bridge_{variant}_{"on" if reopen else "off"}'
    b = BUILD / f'{name}.c'
    b.write_text(bridge_text(reopen))
    so = BUILD / f'{name}.so'
    q = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-shared', '-fPIC', '-I', str(cd), str(b),
                        str(cd / 'nr_ebar_deadline.c'), '-o', str(so)], text=True, capture_output=True)
    (BUILD / f'{name}.log').write_text(q.stdout + q.stderr)
    assert not q.returncode, q.stderr
    return so


def load(so):
    L = C.CDLL(str(so))
    L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p
    L.model_free.argtypes = [C.c_void_p]
    for n in ['install', 'authorize', 'confirm', 'release', 'book', 'ord_release', 'phase', 'confirmed']:
        f = getattr(L, 'model_' + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({'install': 4, 'authorize': 4, 'phase': 2, 'confirmed': 2}.get(n, 3))
    for n in ['watchdog', 'inflight']:
        getattr(L, 'model_' + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_inflight.restype = C.c_uint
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
    for n in ['rk_resume_count', 'rk_last_resume', 'rk_cap_k', 'rk_cap_c', 'rk_holders', 'rk_failed_records',
              'rk_quarantined']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    for n in ['rk_capacity_stop_only', 'rk_resume_enabled', 'rk_isolation']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    # study additions
    L.model_av_set_retire.argtypes = [C.c_void_p, C.c_int]; L.model_av_set_retire.restype = None
    for n in ['av_retire']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    for n in ['av_held', 'av_quarantined', 'av_due_set']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; f.restype = C.c_int
    L.model_av_ctx_released.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_av_ctx_released.restype = C.c_int
    L.model_av_collect.argtypes = [C.c_void_p, C.c_uint64]; L.model_av_collect.restype = C.c_int64
    for n in ['av_count', 'av_ord_count', 'av_collected_records', 'av_ord_reclaimed', 'av_failed_any']:
        f = getattr(L, 'model_' + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    for n in ['av_max_records', 'av_max_ords']:
        f = getattr(L, 'model_' + n); f.argtypes = []; f.restype = C.c_uint64
    return L


def load_run_class(L, path=SRC / 'Run_av.py'):
    ns = {'L': L, 'heapq': heapq, 'collections': collections, 'pct': pct, 'random': random, 'hashlib': hashlib}
    exec(Path(path).read_text(), ns)
    return ns['Run']


def roundtrip(x):
    return json.loads(json.dumps(x))
