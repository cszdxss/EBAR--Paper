#!/usr/bin/env python3
"""Test bench of the trace-driven simulation with further starts.  Linux, python3, gcc.

Uses the executor, trace generator, bridge and policies of ../synthetic (ED, WD, MR, MR-flex, WC) and the account
code in ../account_code, so K and C_start are enforced by the account itself:
ebar_dl_init(cell, 1, slot 450 ms, guard 20 ms, 0, C_start, K, 0).  Adds a subclass of the held-out runner in which a
policy chooses the due of each key, and an admission that tries several candidate dues (bridge_coord_additions.c).
Policies marked ORACLE read the future of the trace; the others see only what the executor has delivered so far.
"""
import collections, ctypes as C, hashlib, heapq, json, os, random, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True      # the shared code is read, never written: no __pycache__ next to oai_core.py

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1]                                    # experiments/simulation
HELDOUT = SIM / "synthetic"
BUILD = Path(os.environ.get("COORD_BUILD", "/tmp/ebar_traces_build"))
EXEC = HELDOUT / "common" / "executor"
MRS = HELDOUT / "mr_holdout" / "scripts"
MRF = HELDOUT / "mr_flex" / "scripts"
TEST_SEEDS = list(range(8200001, 8200041))
TRAIN_SEEDS = list(range(8100001, 8100021))
LAW = {"bounded": "uniform", "tail": "near_boundary_tail"}
LAW_CFG = {"bounded": dict(name="uniform", prob=0.7, lo=0, hi=3000, K=2, C=2, due=1700, tail=False),
           "tail": dict(name="near_boundary_tail", prob=0.7, lo=0, hi=3000, K=2, C=2, due=2580, tail=True)}


def pct(xs, p):
    return sorted(xs)[round((len(xs) - 1) * p)] if xs else None


def build(reopen=False):
    """Account code from ../account_code, bridge = held-out bridge + MR + MR-flex + this study's additions.
    reopen=True sets resume_after_release after both isolation lines (as the arms reopen_on_K*); every result of
    this directory uses it."""
    sys.path.insert(0, str(HELDOUT / "common"))
    import oai_core
    BUILD.mkdir(parents=True, exist_ok=True)
    core = oai_core.materialize(BUILD / "core")
    src = (EXEC / "bridge.c").read_text() + (MRS / "bridge_mr_additions.c").read_text() + \
        (MRF / "bridge_mrflex_additions.c").read_text() + (HERE / "bridge_coord_additions.c").read_text()
    if reopen:
        iso = "m->c.isolate_task_failure=true;"
        src = src.replace(iso, iso + "\n  m->c.resume_after_release=true;")
        assert src.count("m->c.resume_after_release=true;") == 2
    tag = "on" if reopen else "off"
    b = BUILD / f"bridge_{tag}.c"; b.write_text(src)
    so = BUILD / f"bridge_{tag}.so"
    q = subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-shared", "-fPIC", "-I", str(core), str(b),
                        str(Path(core) / "nr_ebar_deadline.c"), "-o", str(so)], text=True, capture_output=True)
    assert not q.returncode, q.stderr
    return so, None


def load(so):
    L = C.CDLL(str(so))
    L.model_new.argtypes = [C.c_uint, C.c_uint]; L.model_new.restype = C.c_void_p
    L.model_free.argtypes = [C.c_void_p]
    for n in ["install", "authorize", "confirm", "release", "book", "ord_release", "phase", "confirmed"]:
        f = getattr(L, "model_" + n); f.restype = C.c_int
        f.argtypes = [C.c_void_p] + [C.c_uint64] * ({"install": 4, "authorize": 4, "phase": 2, "confirmed": 2}.get(n, 3))
    for n in ["watchdog", "inflight"]:
        getattr(L, "model_" + n).argtypes = [C.c_void_p, C.c_uint64]
    L.model_broken.argtypes = [C.c_void_p]
    L.model_new_g.argtypes = [C.c_uint, C.c_uint, C.c_uint]; L.model_new_g.restype = C.c_void_p
    L.model_due.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_due.restype = C.c_uint64
    L.model_ord_state.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64]; L.model_ord_state.restype = C.c_int
    L.model_mr_search.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_mr_search.restype = C.c_uint64
    L.model_mr_last_iterations.argtypes = [C.c_void_p]; L.model_mr_last_iterations.restype = C.c_uint64
    L.model_mrf_admit.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_admit.restype = C.c_uint64
    L.model_mrf_mr_rule_probe.argtypes = [C.c_void_p] + [C.c_uint64] * 5; L.model_mrf_mr_rule_probe.restype = C.c_int
    for n in ["mrf_last_iterations", "mrf_last_install_ok", "mrf_version", "mrf_count", "mrf_ord_count"]:
        f = getattr(L, "model_" + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    for n in ["mrf_first_install_rc", "mrf_last_book_rc"]:
        f = getattr(L, "model_" + n); f.argtypes = [C.c_void_p]; f.restype = C.c_int
    L.model_install_search.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64, C.POINTER(C.c_uint64), C.c_uint64]
    L.model_install_search.restype = C.c_uint64
    L.model_coord_first_rc.argtypes = [C.c_void_p]; L.model_coord_first_rc.restype = C.c_int
    for n in ["coord_tried", "coord_armed", "coord_running"]:
        f = getattr(L, "model_" + n); f.argtypes = [C.c_void_p]; f.restype = C.c_uint64
    return L


def make_classes(L):
    ns = {"L": L, "heapq": heapq, "collections": collections, "pct": pct}
    exec((MRF / "Run_mrflex.py").read_text(), ns)
    Base = ns["Run"]

    class CoordRun(Base):
        """Held-out runner + (a) a due chosen per key by `policy(run, key) -> offset in ms`, (b) admission with
        candidate dues `search(run, key, preferred_abs) -> list of absolute dues`.  With both None it is the
        held-out runner."""

        def __init__(self, trace, mode, due, cap, policy=None, search=None):
            self.policy = policy; self.search = search; self._due = due
            self.searched = 0; self.search_moved = 0
            super().__init__(trace, mode, due, cap)
            n = max([k["u"] for k in trace["keys"]] + [r["u"] for r in trace["requests"]] + [6]) + 1
            if n > 7:                                   # the held-out runner sizes its per-UE lists for six UEs
                self.pending = [None] * n; self.pos = ["A"] * n; self.busy = [False] * n

        def _get_due(self):
            if self.policy is None or not self.keys:
                return self._due
            k = next(reversed(self.keys.values()))
            if "due" in k or k["t"] != self.t:
                return self._due
            off = int(self.policy(self, k))
            k["policy_due"] = off
            return off

        def _set_due(self, v):
            self._due = v
        due = property(_get_due, _set_due)

        def c(self, name, *args):
            if name == "install" and self.search is not None:
                u, op, now, due = args
                cands = [int(x) for x in self.search(self, self.keys[op], due)]
                arr = (C.c_uint64 * len(cands))(*cands)
                got = L.model_install_search(self.m, u, op, now, arr, len(cands))
                self.searched += 1
                if got:
                    if got != due:
                        self.search_moved += 1
                    self.keys[op]["due"] = got
                    return 0
                rc = L.model_coord_first_rc(self.m)
                return rc if rc > 0 else 5
            return super().c(name, *args)

    if os.environ.get("EBAR_MF", "1") == "1":                 # mode WC moves a UE first (see schemes.py, MF_ON)
        CoordRun = _coord_mf(CoordRun)
    return Base, CoordRun


def _coord_mf(CoordRun):
    """Mode WC of the held-out runner with the move of a UE before its refresh (see schemes.py, MF_ON).  try_request is the runner's
    own (Run_mrflex.py) with one branch changed: a request that cannot carry the ARMED refresh k starts as an ordinary
    handover (model_book, k's reservation kept) if the previous move of k is released and requalified and the 800 ms
    envelope ends by k's planned start (model_due).  Requalification is evaluated when the next request of the UE is
    handled (the UE is busy until the move's release, so no request reaches this branch earlier): booking RELEASED
    (model_ord_state == 2) and k ARMED (model_phase == 1).  The planned start never changes; the dedicated timer cannot
    meet a moving UE because the move's envelope ends by the planned start."""
    class CoordMF(CoordRun):
        def try_request(self, r):
            if self.mode != "WC":
                return super().try_request(r)
            if r.get('satisfied') is not None: return
            u = r['u']
            if not self.busy[u]: self.satisfy(u)
            if r.get('satisfied') is not None: return
            if self.t + 500 > r['expires']: r['last_refusal'] = 'insufficient_validity'; return
            reason = None; rc = None; k = self.pending[u]
            if self.busy[u]: reason = 'process_in_flight'
            elif k and self.c('phase', u, k['id']) == 1:
                if r['eligible']:
                    rc = self.start(k, r); reason = None if rc == 0 else 'ride_core_' + str(rc)
                    r['ride_attempts'] = r.get('ride_attempts', 0) + 1
                    if rc: r['ride_refusals'] = r.get('ride_refusals', 0) + 1
                else:
                    reason = self._mf_move(k, r)
            else:
                rc = self.start(None, r); reason = None if rc == 0 else 'ordinary_core_' + str(rc)
            r['attempts'] = r.get('attempts', 0) + 1
            if reason:
                r['refusals'] = r.get('refusals', 0) + 1; r['last_refusal'] = reason; r['last_real_refusal'] = reason
                if self.t + 100 <= r['expires']: self.push(self.t + 100, 4, 'retry', r)
            else: r['dispatched'] = self.t

        def _mf_move(self, k, r):
            u = r['u']
            if k.get('mf_moved') and not k.get('mf_requalified'):
                if self.c('ord_state', u, k['mf_op']) == 2 and self.c('phase', u, k['id']) == 1:
                    k['mf_requalified'] = True
            if k.get('mf_moved') and not k.get('mf_requalified'):
                reason = 'relocation_pending'
            elif self.t + 800 > self.c('due', u, k['id']):
                reason = 'relocation_near_due'
            else:
                rc = self.start(None, r)                   # Run.start: self.ord += 1; model_book
                if rc:
                    reason = 'relocation_core_' + str(rc)
                else:
                    p = self.proc[-1]; p['mf_key'] = k['id']
                    k['mf_moved'] = True; k['mf_requalified'] = False; k['mf_op'] = p['op']
                    k['mf_n_moves'] = k.get('mf_n_moves', 0) + 1; r['mf_moved'] = True
                    return None
            r.setdefault('mf_reasons', collections.Counter())[reason] += 1
            return reason
    return CoordMF


_traces = {}


def trace(law, seed, setname="test"):
    key = (law, seed, setname)
    if key not in _traces:
        _traces[key] = (HELDOUT / "mr_holdout" / "inputs" / setname / f"{LAW[law]}_{seed}.json").read_text()
    return json.loads(_traces[key])


def generate(seed, cfg):
    """The held-out trace generator, executed as the study does."""
    ns = {"random": random, "hashlib": hashlib}
    exec((EXEC / "generator.py").read_text(), ns)
    return ns["gen"](seed, cfg)


def metrics(run):
    """One row per run; times in ms.  A key is timely if confirmed within 3100 ms of its arrival."""
    s = run.summary
    keys = list(run.keys.values()); acc = [k for k in keys if k["accepted"]]
    conf = [k for k in acc if k.get("confirmed", 10 ** 20) <= k["t"] + 3100]
    delays = [k["confirmed"] - k["t"] for k in conf]
    reqs = list(run.reqs.values())
    reasons = collections.Counter()
    for r in reqs:
        if r.get("satisfied") is None:
            reasons[r.get("last_refusal", "none")] += 1
    return dict(offered_keys=len(keys), accepted_keys=len(acc), timely_keys=len(conf),
                key_accept_rc={str(k): v for k, v in collections.Counter(k["accept_rc"] for k in keys).items()},
                offered_requests=len(reqs), satisfied_targets=s["valid_target_arrivals"],
                procedures=s["physical_processes"], dedicated=s["samecell_processes"], rides=s["consumed_processes"],
                ordinary=s["ordinary_processes"], ride_attempts=s["ride_attempts"], ride_refusals=s["ride_refusals"],
                entry_refusals=s["entry_refusals"], key_delay_sum=sum(delays), key_delay_n=len(delays),
                unsatisfied_reasons=dict(reasons), broken=s["broken"], peak=s["peak"],
                runs_peak_above_K=int(s["peak"] > s["K"]), runs_with_failstop=int(s["first_broken_ms"] is not None),
                searched=getattr(run, "searched", 0), search_moved=getattr(run, "search_moved", 0))


def total(rows):
    out = collections.Counter(); sub = collections.defaultdict(collections.Counter)
    for r in rows:
        for k, v in r.items():
            if isinstance(v, dict):
                sub[k].update(v)
            elif isinstance(v, bool):
                out[k] += int(v)
            else:
                out[k] += v
    d = dict(out); d.update({k: dict(v) for k, v in sub.items()})
    d["mean_key_delay"] = round(d["key_delay_sum"] / d["key_delay_n"], 1) if d.get("key_delay_n") else None
    return d
