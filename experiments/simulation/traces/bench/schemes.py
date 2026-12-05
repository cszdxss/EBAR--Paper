#!/usr/bin/env python3
"""Schemes S0-S4 of the comparison on the trace bench (S0 = ED-S, S2 = TC, S3 = RC, S4 = WC).  Linux: python3 -B, gcc.

S0 = ED-S and S4 = WC run on the held-out runner (harness CoordRun) and the account core.  S1, S2 and S3 run on BRun,
a subclass of the held-out runner that keeps its event order, service draws, request retry and target satisfaction
and hands the decision points to a scheme object:
  on_key (o), on_timer, admit (any start), try_request's branch for a UE with an open key, confirm/release hooks.
CoreScheme drives BRun with the account core as the held-out runner does; selfcheck_schemes.py checks that the two
give the stored totals.  Builds go to $COORD_BUILD; nothing is written next to the imported code.

Time unit: ms.  Constants of every scheme: d = o + D (default 3100), latest authorization LA = D - 500 (B_svc),
occupancy envelope L = 800, jitter J = 20, slot 450, guard 20.
"""
import collections, heapq, json, os, re, subprocess, hashlib, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STUDY = HERE                                              # harness.py and experiments.py
os.environ.setdefault("COORD_BUILD", "/tmp/ebar_traces_build")   # never the study's build directory
sys.path.insert(0, str(STUDY))
import harness as H          # noqa: E402
import experiments as E      # noqa: E402

L_ENV, J, SLOT, GUARD, B_SVC = 800, 20, 450, 20, 500
# Moving first (../../README.md): CoreScheme in mode 'WC' and CoreBusyPlan (WC, WC-S, WC-SB), harness.CoordRun in
# mode 'WC', and Reserving (RC) on its own state.  EBAR_MF=0 refuses such a request instead.
# For a request of a UE whose accepted refresh k is open and that cannot carry k:
#   an earlier move of k not yet released and requalified -> refuse 'relocation_pending';
#   now + 800 > k's planned start -> refuse 'relocation_near_due';
#   otherwise the request starts as an ordinary handover, admitted like any ordinary handover (account: model_book,
#   joint check with k's reservation kept; RC: executing count < K and the calendar, with k's reservation in it, feasible
#   with the new holding); refused -> 'relocation_core_<rc>' / 'relocation_cal_<rc>'.  Refused requests retry every
#   100 ms.  On the move's release k is requalified (account: booking RELEASED and k ARMED; RC: reservation still in the
#   calendar and k open); then a further move may follow.  k's planned start never changes.
MF_ON = os.environ.get("EBAR_MF", "1") == "1"
MF_ENV = 800
# Re-planning (../../README.md) applies when the account refuses a handover request with DL_CAPACITY (5) only because
# of other UEs' reservations.  Used by CoreScheme in mode 'WC' and CoreBusyPlan, harness.CoordRun and the synthetic
# runners in mode 'WC', and by RC on its own state (Reserving.mk_room).  For the account the decision is made by
# account_code/nr_ebar_room.c (model_room_admit in the bridge); this file only applies the result: each re-planned
# task gets its new planned start and a new timer, and the timer of its old start is ignored.  EBAR_MK=0 leaves such
# a request refused.
MK_ON = os.environ.get("EBAR_MK", "1") == "1"
MK_MARGIN = 800               # a re-planned start is never later than max(latest start - 800, current start)
MK_MAX = 256
_MK_BUF = {}


def mk_bind(L):
    """ctypes signature of the bridge's model_room_admit (account_code/nr_ebar_room.c)."""
    import ctypes as C
    if getattr(L, "_mk_bound", False):
        return L
    P = C.POINTER(C.c_uint64)
    L.model_room_admit.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_int, C.c_uint64, P, P, P, C.c_uint64]
    L.model_room_admit.restype = C.c_int
    L._mk_bound = True
    return L


MK_IMPL = "module"


def mk_call(run, L, u, op, ride):
    """model_room_admit of the bridge: None (refused, nothing changed) or [(operation, old start, new start)]."""
    import ctypes as C
    m, now = run.m, run.t
    mk_bind(L)
    if "b" not in _MK_BUF:
        _MK_BUF["b"] = tuple((C.c_uint64 * MK_MAX)() for _ in range(3))
    o, a, b = _MK_BUF["b"]
    n = L.model_room_admit(m, u, op, int(ride), now, o, a, b, MK_MAX)
    if n <= 0:
        return None
    return [(int(o[i]), int(a[i]), int(b[i])) for i in range(n)]
TICK = 10                     # retry tick of the S2/S3 timers (the bench retries a request every 100 ms)
INF = 10 ** 15


# ------------------------------------------------------------------ build (deadline variants of the bridge)
def build(D=3100):
    """The study's build (reopening on).  For D != 3100 a copy of the sources with the task's
    last_authorize = now + D - 500 and endpoint_deadline = now + D (bridge.c and bridge_coord_additions.c)."""
    if D == 3100:
        return H.build(reopen=True)
    sys.path.insert(0, str(H.HELDOUT / "common"))
    import oai_core
    H.BUILD.mkdir(parents=True, exist_ok=True)
    core = oai_core.materialize(H.BUILD / "core")
    src = (H.EXEC / "bridge.c").read_text() + (H.MRS / "bridge_mr_additions.c").read_text() + \
        (H.MRF / "bridge_mrflex_additions.c").read_text() + (H.HERE / "bridge_coord_additions.c").read_text()
    iso = "m->c.isolate_task_failure=true;"
    src = src.replace(iso, iso + "\n  m->c.resume_after_release=true;")
    src, n1 = re.subn(r"now\s*\+\s*2600", f"now+{D - 500}", src)
    src, n2 = re.subn(r"now\s*\+\s*3100", f"now+{D}", src)
    assert n1 == 2 and n2 == 2, (n1, n2)
    b = H.BUILD / f"bridge_on_D{D}.c"; b.write_text(src)
    so = H.BUILD / f"bridge_on_D{D}.so"
    q = subprocess.run(["gcc", "-std=c11", "-O2", "-shared", "-fPIC", "-I", str(core), str(b),
                        str(Path(core) / "nr_ebar_deadline.c"), "-o", str(so)], text=True, capture_output=True)
    assert not q.returncode, q.stderr
    return so, None


# ------------------------------------------------------------------ candidate due times (D-aware copies)
def alternates(LA, step=100):
    """experiments.alternates with the bound t + 2580 replaced by t + LA - J (identical at D = 3100)."""
    def f(run, k, pref):
        t = k["t"]; hi = t + LA - J; out = [pref]; d = step
        while pref + d <= hi or pref - d >= t + 40:
            if pref + d <= hi:
                out.append(pref + d)
            if pref - d >= t + 40:
                out.append(pref - d)
            d += step
        return out
    return f


def earliest(LA, step=100, cap=None):
    """experiments.earliest with the bound t + 2581 replaced by t + LA - J + 1; `cap` limits the last candidate
    offset (used by the equal-exposure frontier)."""
    def f(run, k, pref):
        t = k["t"]; hi = t + LA - J if cap is None else min(t + LA - J, t + cap)
        return [c for c in [pref] + list(range(pref + step, hi + 1, step)) if c <= hi] or [pref]
    return f


# ------------------------------------------------------------------ calendar of interval claims (S3)
class Calendar:
    """Generic reservation record: each claim is an interval of one of K units plus start credits per 450 ms slot.
    res : reserved dedicated start at s: [s, s+J+L), credits in every slot touched by [s, s+J]
    hold: an executing procedure started at s: [s, s+L), ending at release evidence; with release_on_evidence an
          unreleased holding past s+L extends to infinity (fail-safe: its end is unknown)."""

    def __init__(self, K, C, release_on_evidence=True, global_check=False):
        self.K, self.C, self.roe, self.glob = K, C, release_on_evidence, global_check
        self.claims = {}

    @staticmethod
    def res(s):
        return dict(kind="res", s=s, rel=None, slots=sorted({s // SLOT, (s + J) // SLOT}))

    @staticmethod
    def hold(s):
        return dict(kind="hold", s=s, rel=None, slots=[s // SLOT])

    def iv(self, c, now):
        if c["kind"] == "res":
            return c["s"], c["s"] + J + L_ENV
        e = c["s"] + L_ENV
        if c["rel"] is not None:
            return c["s"], (c["rel"] if self.roe else min(c["rel"], e))
        if not self.roe:
            return c["s"], e                       # timer-based release: the claim ends at s+L whatever happens
        return c["s"], (e if now < e else INF)

    def feasible(self, now, add=(), remove=(), glob=None):
        glob = self.glob if glob is None else glob
        rest = [c for o, c in self.claims.items() if o not in remove]
        ivs = [x for x in (self.iv(c, now) for c in rest) if x[1] > now]
        new = [(max(c["s"], now), self.iv(c, now)[1]) for c in add]
        allv = ivs + new
        if glob:
            pts = {now} | {s for s, e in allv if s >= now}
        else:
            pts = {s for s, e in new} | {s for s, e in ivs if any(ns <= s < ne for ns, ne in new)}
        for p in pts:
            if sum(1 for s, e in allv if s <= p < e) > self.K:
                return False
        used = collections.Counter(sl for c in rest for sl in c["slots"])
        addc = collections.Counter(sl for c in add for sl in c["slots"])
        check = set(addc) if not glob else {sl for sl in set(used) | set(addc) if sl >= now // SLOT}
        return all(used[sl] + addc[sl] <= self.C for sl in check)

    def prune(self, now):
        cur = now // SLOT
        for o in [o for o, c in self.claims.items() if self.iv(c, now)[1] <= now and max(c["slots"]) < cur]:
            del self.claims[o]


# ------------------------------------------------------------------ runner
def make_classes(L):
    Base, Coord = H.make_classes(L)

    class BRun(Base):
        """Held-out runner with the decision points delegated to `scheme`.  Physics unchanged."""
        L_ = L

        def __init__(self, trace, cap, scheme, D=3100):
            self.scheme = scheme; self.D = D; self.LA = D - B_SVC
            super().__init__(trace, scheme.mode, 0, cap)
            n = max([k["u"] for k in trace["keys"]] + [r["u"] for r in trace["requests"]] + [6]) + 1
            if n > 7:
                self.pending = [None] * n; self.pos = ["A"] * n; self.busy = [False] * n
            self.n_running = 0; self.slot_starts = collections.Counter(); self.viol = collections.Counter()
            scheme.bind(self)

        def gate(self):
            """Instantaneous admission: fewer than K procedures executing now and start credit left in this slot."""
            return self.n_running < self.cap and self.slot_starts[self.t // SLOT] < self.trace["C_start"]

        def start(self, k, r):
            u = k["u"] if k else r["u"]; ride = bool(k and r)
            if not k:
                self.ord += 1
            rc = self.scheme.admit(self, k, r)
            if rc:
                return rc
            if self.busy[u]:
                self.viol["per_ue_overlap_started"] += 1
            service = r["f1_service"] if r else k["sc_service"]; tail = r["tail"] if r else k["tail"]
            p = dict(u=u, op=k["id"] if k else self.ord, key=k["id"] if k else None, request=r["id"] if r else None,
                     kind="ride" if ride else "ordinary" if r else "samecell", start=self.t, q=self.t + service,
                     z=self.t + service + tail, source=self.pos[u], target=r["target"] if r else self.pos[u])
            self.proc.append(p); self.busy[u] = True; self.n_running += 1; self.slot_starts[self.t // SLOT] += 1
            if k:
                k.update(authorized=self.t, carrier=p["kind"])
            self.push(p["q"], 0, "confirm", p); self.push(p["z"], 0, "release", p)
            self.scheme.started(self, p, k, r)
            return 0

        def try_request(self, r):
            if r.get("satisfied") is not None:
                return
            u = r["u"]
            if not self.busy[u]:
                self.satisfy(u)
            if r.get("satisfied") is not None:
                return
            if self.t + 500 > r["expires"]:
                r["last_refusal"] = "insufficient_validity"; return
            reason = None; k = self.pending[u]
            if self.busy[u]:
                reason = "process_in_flight"
            elif k is not None and self.scheme.key_open(self, k):
                if r["eligible"] and self.scheme.rides:
                    rc = self.start(k, r); reason = None if rc == 0 else "ride_core_" + str(rc)
                    r["ride_attempts"] = r.get("ride_attempts", 0) + 1
                    if rc:
                        r["ride_refusals"] = r.get("ride_refusals", 0) + 1
                else:
                    reason = self.scheme.ineligible_while_open(self, k, r)
            else:
                rc = self.start(None, r); reason = None if rc == 0 else "ordinary_core_" + str(rc)
            r["attempts"] = r.get("attempts", 0) + 1
            if reason:
                r["refusals"] = r.get("refusals", 0) + 1; r["last_refusal"] = reason
                r["last_real_refusal"] = reason                    # last refusal other than the validity check
                if self.t + 100 <= r["expires"]:
                    self.push(self.t + 100, 4, "retry", r)
            else:
                r["dispatched"] = self.t

        def execute(self):
            S = self.scheme
            while self.events:
                self.t, _, _, kind, x = heapq.heappop(self.events)
                S.tick(self)
                if kind == "key":
                    self.keys[x["id"]] = x; S.on_key(self, x)
                elif kind in ("request", "retry"):
                    if kind == "request":
                        self.reqs[x["id"]] = x
                    self.try_request(x)
                elif kind == "timer":
                    S.on_timer(self, x)
                elif kind == "sched":
                    x["fn"](self)
                elif kind == "confirm":
                    u = x["u"]; self.pos[u] = x["target"]; self.satisfy(u)
                    if x["key"]:
                        k = self.keys[x["key"]]; k["q_observed"] = self.t
                        if S.on_confirm(self, x, k):
                            k["confirmed"] = self.t
                elif kind == "release":
                    u = x["u"]; S.on_release(self, x); x["released"] = self.t
                    self.busy[u] = False; self.n_running -= 1
                    if x["key"] and self.pending[u] is self.keys[x["key"]]:
                        self.pending[u] = None
                S.after(self)
            self.summary = dict(peak=self.peak, broken=bool(self.c("broken")) if S.core else False,
                                first_broken_ms=self.first_broken, K=self.cap)
            L.model_free(self.m)
            return self

    return Base, Coord, BRun


def sched(run, t, fn):
    run.push(t, 1, "sched", dict(fn=fn))


# ------------------------------------------------------------------ schemes
class Scheme:
    core = False; rides = True; mode = "WC"

    def bind(self, run): pass
    def tick(self, run): pass
    def after(self, run): pass
    def started(self, run, p, k, r): pass
    def on_release(self, run, p): pass
    def on_confirm(self, run, p, k): return True
    def key_open(self, run, k): return bool(k.get("open"))

    def task_failed(self, run, k): pass

    def fail(self, run, k, reason, at=None):
        if k.get("fail") is None:
            k["fail"] = (reason, run.t if at is None else at)
        if k.get("accepted"):
            self.task_failed(run, k)
        k["open"] = False
        if run.pending[k["u"]] is k and not getattr(self, "keep_pending", False):
            run.pending[k["u"]] = None

    def deadline_watch(self, run, k):
        def chk(run, k=k):
            if k.get("confirmed") is None and k.get("fail") is None:
                k["fail"] = ("unconfirmed_at_d", k["t"] + run.D); self.task_failed(run, k)
        sched(run, k["t"] + run.D + 1, chk)


class CoreScheme(Scheme):
    """The held-out runner's decisions, through BRun, on the account core (validation of BRun only)."""
    core = True

    def __init__(self, mode, due, search=None):
        self.mode = mode; self.due = due; self.search = search; self.rides = mode == "WC"

    def bind(self, run):
        self.L = run.c
        self.mstat = collections.Counter()                 # counters of the moves (diagnostic)
        self.mkstat = collections.Counter(); run.mkstat = self.mkstat   # counters of the re-planning (diagnostic)

    def tick(self, run):
        wrc = run.c("watchdog", run.t)
        if wrc:
            run.watchdog_results.append(dict(t=run.t, rc=wrc))

    def after(self, run):
        run.peak = max(run.peak, run.c("inflight", run.t))
        if run.c("broken") and run.first_broken is None:
            run.first_broken = run.t

    def on_key(self, run, x):
        u = x["u"]; x["due"] = run.t + self.due
        if run.busy[u] or run.pending[u]:
            rc = 8
        elif self.search is not None:
            import ctypes as C
            cands = [int(c) for c in self.search(run, x, x["due"])]
            arr = (C.c_uint64 * len(cands))(*cands)
            got = run.L_.model_install_search(run.m, u, x["id"], run.t, arr, len(cands))
            if got:
                x["due"] = got; rc = 0
            else:
                rc = run.L_.model_coord_first_rc(run.m); rc = rc if rc > 0 else 5
        else:
            rc = run.c("install", u, x["id"], run.t, x["due"])
        x["accept_rc"] = rc; x["accepted"] = rc == 0
        if not rc:
            run.pending[u] = x; run.push(x["due"] + x["jitter"], 1, "timer", x)

    def on_timer(self, run, x, gen=0):
        if MK_ON and x.get("mk_gen", 0) != gen:
            return                                         # timer of a planned start that was re-planned
        if MF_ON and x.get("mf_moved") and run.busy[x["u"]] and run.c("phase", x["u"], x["id"]) == 1:
            self.mstat["timer_blocked_while_moving"] += 1; return      # no second procedure on a moving UE
        if run.c("phase", x["u"], x["id"]) == 1:
            rc = run.start(x, None)
            if rc:
                run.key_failures.append(dict(id=x["id"], at=run.t, rc=rc))

    def key_open(self, run, k):
        return run.c("phase", k["u"], k["id"]) == 1

    def ineligible_while_open(self, run, k, r):
        if MF_ON and self.mode == "WC":
            return self.mf_move(run, k, r)
        return "ride_ineligible" if self.mode == "WC" else "source_protection"

    def mf_move(self, run, k, r):
        """On the account code: the request moves the UE as an ordinary handover; k keeps its reservation."""
        u = r["u"]
        if k.get("mf_moved") and not k.get("mf_requalified"):
            reason = "relocation_pending"
        elif run.t + MF_ENV > run.c("due", u, k["id"]):
            reason = "relocation_near_due"
        else:
            rc = run.start(None, r)                        # -> admit -> model_book (ebar_dl_ordinary_book)
            if rc:
                reason = "relocation_core_" + str(rc)
            else:
                p = run.proc[-1]; p["mf_key"] = k["id"]
                k["mf_moved"] = True; k["mf_requalified"] = False; k["mf_n_moves"] = k.get("mf_n_moves", 0) + 1
                r["mf_moved"] = True
                return None
        r.setdefault("mf_reasons", collections.Counter())[reason] += 1
        return reason

    def mf_requalify(self, run, p):
        k = run.keys[p["mf_key"]]; u = p["u"]
        if run.c("ord_state", u, p["op"]) != 2 or run.c("phase", u, k["id"]) != 1:
            self.mstat["requalify_refused"] += 1; return
        k["mf_requalified"] = True; self.mstat["requalified"] += 1
        if run.t >= run.c("due", u, k["id"]):              # cannot happen: the envelope ends by the planned start
            self.mstat["due_passed_at_release"] += 1

            def go(run, k=k):
                if run.c("phase", k["u"], k["id"]) == 1 and not run.busy[k["u"]]:
                    run.start(k, None)
            sched(run, run.t, go)

    def admit(self, run, k, r):
        if k:
            rc = run.c("authorize", k["u"], k["id"], run.t, int(bool(r)))
        else:
            rc = run.c("book", r["u"], run.ord, run.t)
        if MK_ON and rc == 5 and r is not None and self.mode == "WC":
            ride = k is not None
            if self.mk_room(run, r["u"], k["id"] if ride else run.ord, ride):
                return 0
        return rc

    def mk_room(self, run, u, op, ride):
        """nr_ebar_room.c decides; on admission every re-planned task gets its new start and timer."""
        tag = "ride" if ride else "ord"
        self.mkstat[f"refused_{tag}"] += 1
        moves = mk_call(run, run.L_, u, op, ride)
        if not moves:
            return False
        self.mkstat[f"admitted_{tag}"] += 1; self.mkstat["moves"] += len(moves)
        for o, old, new in moves:
            kv = run.keys[o]; g = kv.get("mk_gen", 0) + 1
            kv["mk_gen"] = g; kv["due"] = new; kv["mk_n"] = kv.get("mk_n", 0) + 1
            kv.setdefault("mk_first_due", old)
            self.mkstat["moves_earlier"] += new < old
            sched(run, new + kv["jitter"], lambda run, kv=kv, g=g: self.on_timer(run, kv, g))
        return True

    def on_confirm(self, run, p, k):
        rc = run.c("confirm", p["u"], p["op"], run.t); k["confirm_rc"] = rc
        return bool(run.c("confirmed", p["u"], p["op"]))

    def on_release(self, run, p):
        p["release_rc"] = run.c("release" if p["key"] else "ord_release", p["u"], p["op"], run.t)
        if MF_ON and p.get("mf_key") is not None:
            self.mf_requalify(run, p)


class NoReservation(Scheme):
    """S1a (variant 'a'), S1b ('b'), S2 ('timer').  No obligation record, no reservation; every start (dedicated,
    carrying or ordinary handover) is admitted by the instantaneous gate (procedures executing now < K, start
    credit left in the current slot).  A key's NH stays unused ('open') until a procedure carries it; a newer key of
    the same UE replaces an open older one."""

    def __init__(self, variant, due=None, latest=None):
        self.variant = variant; self.due = due; self.latest = latest     # latest: S1b's attempt offset (default LA)

    def on_key(self, run, k):
        u = k["u"]; old = run.pending[u]
        if old is not None and old.get("open"):
            self.fail(run, old, "replaced_by_newer_nh")
        k["open"] = True; run.pending[u] = k
        k["accepted"] = self.variant == "timer"; k["accept_rc"] = 0 if self.variant == "timer" else None
        if self.variant == "timer":
            k["timer_at"] = k["t"] + self.due + k["jitter"]
        elif self.variant == "b":
            k["timer_at"] = k["t"] + (run.LA if self.latest is None else self.latest)
        else:
            return
        run.push(k["timer_at"], 1, "timer", k)

    def on_timer(self, run, k):
        if not k.get("open") or run.t != k.get("timer_at"):
            return                                     # cancelled (carried) or stale
        u = k["u"]
        if run.busy[u]:
            if not k.get("busy_counted"):
                run.viol["timer_fired_while_ue_busy"] += 1; k["busy_counted"] = True
            ok = False                                 # S2 as written would start a second procedure on the UE;
        else:                                          # simulated as serialized (deferred), counted above
            ok = run.gate() and run.start(k, None) == 0
        if ok:
            return
        if self.variant == "timer" and run.t + TICK <= k["t"] + run.LA:
            k["timer_at"] = run.t + TICK; run.push(k["timer_at"], 1, "timer", k)
        else:
            self.fail(run, k, "no_start_by_latest_start")

    def ineligible_while_open(self, run, k, r):
        rc = run.start(None, r)                        # proceeds as an ordinary handover; the NH stays unused
        return None if rc == 0 else "ordinary_core_" + str(rc)

    def admit(self, run, k, r):
        return 0 if run.gate() else 5

    def started(self, run, p, k, r):
        if k:
            k["open"] = False
            if self.variant != "a":
                self.deadline_watch(run, k)


class SpreadTimer(NoReservation):
    """TC-ST: the timer TC whose starts are spread by arrival order.  A key arriving at t with planned start
    s = t + due is staggered against the timers already set: candidates c = s, s - 100, s - 200, ... down to t + 40; the
    first c at which fewer than K open timers of other keys (accepted and neither started, carried nor ended) have a
    start c' with |c - c'| < L + J is taken; if no candidate passes, c = s.  Everything else is TC: no reservation, the
    instantaneous gate at the start, a retry every 10 ms until the latest start, and a handover that carries the
    refresh cancels the timer."""

    def __init__(self, due):
        super().__init__("timer", due)

    def bind(self, run):
        super().bind(run); self.starts = {}

    def on_key(self, run, k):
        u = k["u"]; old = run.pending[u]
        if old is not None and old.get("open"):
            self.fail(run, old, "replaced_by_newer_nh")
        t = k["t"]; s = t + self.due
        live = [c2 for kid, c2 in self.starts.items() if run.keys[kid].get("open") and kid != k["id"]]
        start = s; c = s
        while c >= t + 40:
            if sum(abs(c - c2) < L_ENV + J for c2 in live) < run.cap:
                start = c; break
            c -= 100
        self.starts[k["id"]] = start; k["tcst_start"] = start
        k["open"] = True; run.pending[u] = k; k["accepted"] = True; k["accept_rc"] = 0
        k["timer_at"] = start + k["jitter"]; run.push(k["timer_at"], 1, "timer", k)


class Reserving(Scheme):
    """S3 and its construction steps.  Switches (True = the generic choice of S3, unless noted):
      reserve        reservation at o in a calendar (False: S2 behaviour)
      via_calendar   ordinary handovers are admitted against the calendar
      ride_cas       a carrying handover replaces the reservation by compare-and-swap with a recheck of the
                     calendar (False: instantaneous gate, reservation dropped, holding added unchecked)
      trust          start a reserved refresh at its due time without looking at the procedures executing (only
                     in the construction steps)
      roe            release only on evidence: an unreleased holding past s+L extends to infinity
      retry          a refresh that cannot start at its due retries every TICK until LA (re-admitted by CAS)
      busy_plan      a key that arrives while its UE executes a procedure is planned after that procedure's
                     declared envelope (False: refused, as the bench's ED/WC do)
      search         admission tries the bench's alternate due times (experiments.alternates)
      glob           EBAR-like: the complete claim family must fit for every admission (else refuse = stop)
      fail_overrun   EBAR-like: a refresh still held at s+L fails (its key, if not yet confirmed, is lost)
      fence          EBAR-like (bench): after a committed task of a UE fails, that UE gets no new obligation and
                     no ordinary handover for the rest of the run (the core's isolation; the bench models no
                     retirement of the UE context, so the fence never lifts)
    """

    def __init__(self, due, search=False, reserve=True, via_calendar=True, ride_cas=True, trust=False, roe=True,
                 retry=True, busy_plan=True, glob=False, fail_overrun=False, keep_pending=False, fence=False):
        self.due = due; self.search = search; self.reserve = reserve; self.via_calendar = via_calendar
        self.ride_cas = ride_cas; self.trust = trust; self.roe = roe; self.retry = retry; self.busy_plan = busy_plan
        self.glob = glob; self.fail_overrun = fail_overrun; self.keep_pending = keep_pending
        self.fence = fence; self.fenced = set()

    def bind(self, run):
        self.cal = Calendar(run.cap, run.trace["C_start"], self.roe, self.glob)
        self.cur = {}                                  # u -> executing procedure

    def tick(self, run):
        if run.t % 1000 < 5:
            self.cal.prune(run.t)

    def after(self, run):
        """Over-commitment of the complete claim family (an overrun past L with outstanding reservations).  With
        glob (EBAR-like) this is the account stop; without it S3 keeps admitting what fits locally."""
        if self.reserve and not self.cal.feasible(run.t, glob=True):
            run.viol["family_infeasible_events"] += 1
            if run.first_broken is None:
                run.first_broken = run.t

    def task_failed(self, run, k):
        if self.fence:
            self.fenced.add(k["u"])

    def phys_ok(self, run):
        return run.n_running < run.cap

    def on_key(self, run, k):
        u = k["u"]; t = run.t; rc = 0
        if run.pending[u] is not None or (run.busy[u] and not self.busy_plan) or u in self.fenced:
            rc = 8
        elif not self.reserve:
            k["due"] = t + self.due
        else:
            lo = t + 40
            if run.busy[u]:
                lo = max(lo, self.cur[u]["start"] + L_ENV + GUARD)
            pref = max(t + self.due, lo)
            cands = alternates(run.LA)(run, k, pref) if self.search else [pref]
            cands = [c for c in cands if c >= lo and c > t + GUARD and c + J <= t + run.LA]
            if self.glob and not self.cal.feasible(t):
                cands = []
            for c in cands:
                cl = Calendar.res(c)
                if self.cal.feasible(t, add=[cl]):
                    self.cal.claims[k["id"]] = cl; k["due"] = c; break
            else:
                rc = 5
            if rc == 0 and k["due"] != t + self.due:
                k["moved"] = True
        k["accept_rc"] = rc; k["accepted"] = rc == 0
        if rc:
            k["fail"] = ("refused_at_o", t); return
        run.pending[u] = k; k["open"] = True
        k["timer_at"] = k["due"] + k["jitter"]; run.push(k["timer_at"], 1, "timer", k)

    def on_timer(self, run, k):
        if not k.get("open") or run.t != k.get("timer_at"):
            return
        if not run.busy[k["u"]] and run.start(k, None) == 0:
            return
        if run.busy[k["u"]] and not k.get("busy_counted"):
            run.viol["due_while_ue_busy"] += 1; k["busy_counted"] = True
        if self.retry and run.t + TICK <= k["t"] + run.LA:
            k["timer_at"] = run.t + TICK; run.push(k["timer_at"], 1, "timer", k)
        elif self.retry:
            self.drop(k); self.fail(run, k, "no_start_by_latest_start")
        else:                                          # EBAR-like: the task stays ARMED until due+J, then fails
            def late(run, k=k):
                if k.get("open"):
                    self.drop(k); self.fail(run, k, "not_started_by_due_plus_J")
            sched(run, max(run.t, k["due"] + J) + 1, late)

    def drop(self, k):
        self.cal.claims.pop(k["id"], None)

    def ineligible_while_open(self, run, k, r):
        if MF_ON:
            return self.mf_move(run, k, r)
        return "ride_ineligible"                       # the UE is pinned while its refresh is reserved, as in WC

    def mf_move(self, run, k, r):
        """On RC's own state: the move is an ordinary start admitted against the calendar (admit's ordinary branch,
        which keeps k's reservation claim in the calendar); k's reservation and start are not touched."""
        c = self.cal.claims.get(k["id"]) if self.reserve else None
        start = c["s"] if (c is not None and c["kind"] == "res") else k.get("timer_at", k.get("due"))
        if k.get("mf_moving"):
            reason = "relocation_pending"
        elif start is None or run.t + MF_ENV > start:
            reason = "relocation_near_due"
        else:
            rc = run.start(None, r)                        # BRun.start -> Reserving.admit, ordinary branch
            if rc:
                reason = "relocation_cal_" + str(rc)
            else:
                p = run.proc[-1]; p["mf_key"] = k["id"]
                k["mf_moving"] = True; k["mf_moved"] = True; k["mf_n_moves"] = k.get("mf_n_moves", 0) + 1
                r["mf_moved"] = True
                return None
        r.setdefault("mf_reasons", collections.Counter())[reason] += 1
        return reason

    def admit(self, run, k, r):
        t = run.t; cal = self.cal
        if self.glob and not cal.feasible(t):          # EBAR-like account stop
            return 9
        if k and not r:                                # dedicated refresh
            if not self.reserve:
                return 0 if run.gate() else 5
            c = cal.claims.get(k["id"])
            inside = c is not None and c["kind"] == "res" and c["s"] <= t <= c["s"] + J
            if self.trust and inside:
                if not self.phys_ok(run):
                    run.viol["reserved_start_over_K"] += 1
                if run.slot_starts[t // SLOT] >= run.trace["C_start"]:
                    run.viol["reserved_start_over_C"] += 1
                cal.claims[k["id"]] = Calendar.hold(t); return 0
            if not self.phys_ok(run):
                if inside:
                    run.viol["reserved_start_found_K_busy"] += 1
                return 6
            if inside:
                cal.claims[k["id"]] = Calendar.hold(t); return 0
            h = Calendar.hold(t)
            if cal.feasible(t, add=[h], remove=[k["id"]]):
                cal.claims[k["id"]] = h; return 0
            return 5
        if k and r:                                    # carrying handover
            if t > k["t"] + run.LA:
                return 7
            if not self.reserve or not self.ride_cas:
                if not run.gate():
                    return 5
                if self.reserve:
                    cal.claims[k["id"]] = Calendar.hold(t)     # takeover without a recheck
                return 0
            h = Calendar.hold(t)
            if self.phys_ok(run) and cal.feasible(t, add=[h], remove=[k["id"]]):
                cal.claims[k["id"]] = h; return 0
            if MK_ON and self.reserve and self.via_calendar and self.mk_room(run, r["u"], k["id"], h):
                return 0
            return 5
        if r["u"] in self.fenced:
            return 8
        if not self.reserve or not self.via_calendar:  # ordinary handover
            return 0 if run.gate() else 5
        h = Calendar.hold(t)
        if self.phys_ok(run) and cal.feasible(t, add=[h]):
            cal.claims[("o", run.ord)] = h; return 0
        if MK_ON and self.mk_room(run, r["u"], ("o", run.ord), h):
            return 0
        return 5

    # ---- re-planning on RC's own state (see the note at the top): the same procedure as nr_ebar_room.c, written on
    # the calendar.  P = the holding h of the refused request under the claim key `pkey` (the takeover replaces the
    # UE's own reservation, an ordinary handover adds a claim).
    def mk_p_ok(self, run, claims, pkey, h):
        cal = Calendar(self.cal.K, self.cal.C, self.cal.roe, False); cal.claims = claims
        return self.phys_ok(run) and cal.feasible(run.t, add=[h], remove=[pkey])

    def mk_family_ok(self, run, claims):
        cal = Calendar(self.cal.K, self.cal.C, self.cal.roe, True); cal.claims = claims
        return cal.feasible(run.t, glob=True)

    def mk_room(self, run, u, pkey, h):
        t = run.t; st = run.__dict__.setdefault("mkstat", collections.Counter())
        tag = "ride" if isinstance(pkey, int) else "ord"
        st[f"refused_{tag}"] += 1
        base = self.cal.claims
        others = sorted(((o, c["s"]) for o, c in base.items() if c["kind"] == "res" and not isinstance(o, tuple)
                         and run.keys[o]["u"] != u and c["s"] > t + GUARD and run.keys[o].get("open")), key=lambda x: (x[1], x[0]))

        def view(aside, placed, with_p):
            cl = {o: c for o, c in base.items() if o not in aside}
            for o, s in placed:
                cl[o] = Calendar.res(s)
            if with_p:
                cl[pkey] = h
            return cl

        def p_ok(aside, placed):
            return self.mk_p_ok(run, view(aside, placed, False), pkey, h)

        if not others or not p_ok({o for o, _ in others}, []):
            return False                               # the cause is not other UEs' reservations
        M = list(others)
        for v in list(others):
            if p_ok({o for o, _ in M if o != v[0]}, []):
                M.remove(v)
        placed = []
        for i, (vo, vs) in enumerate(M):
            kv = run.keys[vo]; uv = kv["u"]; lo = t + GUARD + 1
            if run.busy[uv]:
                lo = max(lo, self.cur[uv]["start"] + L_ENV + GUARD)
            top = max(kv["t"] + run.LA - J - MK_MARGIN, vs)
            rest = {o for o, _ in M[i + 1:]}
            got = None
            for c in alternates(run.LA)(run, kv, vs):
                if c == vs or c < lo or c > top:
                    continue
                trial = placed + [(vo, c)]
                if p_ok(rest, trial) and self.mk_family_ok(run, view(rest, trial, True)):
                    got = c; break
            if got is None:
                return False
            placed.append((vo, got))
        final = view(set(), placed, True)
        if not (p_ok(set(), placed) and self.mk_family_ok(run, final)):
            return False
        self.cal.claims = final
        st[f"admitted_{tag}"] += 1; st["moves"] += len(placed)
        for (vo, c), (_, vs) in zip(placed, M):
            kv = run.keys[vo]; kv.setdefault("mk_first_due", vs)
            kv["due"] = c; kv["mk_n"] = kv.get("mk_n", 0) + 1; kv["mk_gen"] = kv.get("mk_gen", 0) + 1
            st["moves_earlier"] += c < vs
            kv["timer_at"] = c + kv["jitter"]; run.push(kv["timer_at"], 1, "timer", kv)
        return True

    def started(self, run, p, k, r):
        self.cur[p["u"]] = p
        if k:
            k["open"] = False
            self.deadline_watch(run, k)
            if self.fail_overrun:
                def ov(run, p=p, k=k):
                    if p.get("released") is None:
                        if k.get("confirmed") is None and k.get("fail") is None:
                            k["fail"] = ("held_unconfirmed_at_a_plus_L", run.t)
                        self.task_failed(run, k)
                sched(run, p["start"] + L_ENV, ov)

    def on_confirm(self, run, p, k):
        f = k.get("fail")
        return not (f is not None and f[1] <= run.t)

    def on_release(self, run, p):
        o = p["key"] if p["key"] else ("o", p["op"])
        c = self.cal.claims.get(o)
        if c is not None and c["kind"] == "hold":
            c["rel"] = run.t
        if MF_ON and p.get("mf_key") is not None:        # requalified when its move's holding is released
            k = run.keys[p["mf_key"]]; k["mf_moving"] = False
            k["mf_requalified"] = bool(k.get("open"))


S3_FINAL = dict(reserve=True, via_calendar=True, ride_cas=True, trust=False, roe=True, retry=True, busy_plan=True)
S3_AS_WC = dict(S3_FINAL, retry=False, busy_plan=False, glob=True, fail_overrun=True, keep_pending=True, fence=True)
# construction steps from S2 (each adds one fix to the previous one)
LADDER = [
    ("S2 (timer, cancel, instantaneous gate)", None),
    ("+reservation at o; reserved start trusted; handovers not in the calendar",
     dict(reserve=True, via_calendar=False, ride_cas=False, trust=True, roe=False, retry=False, busy_plan=False)),
    ("+ordinary handovers admitted against the calendar",
     dict(reserve=True, via_calendar=True, ride_cas=False, trust=True, roe=False, retry=False, busy_plan=False)),
    ("+carrying handover by compare-and-swap with recheck",
     dict(reserve=True, via_calendar=True, ride_cas=True, trust=True, roe=False, retry=False, busy_plan=False)),
    ("+release only on evidence, executing-count check at start",
     dict(reserve=True, via_calendar=True, ride_cas=True, trust=False, roe=True, retry=False, busy_plan=False)),
    ("+retry until latest start (S3 without busy planning)",
     dict(S3_FINAL, busy_plan=False)),
    ("S3 final (+plan a key that arrives during a procedure)", dict(S3_FINAL)),
]


# ------------------------------------------------------------------ metrics (uniform for every scheme)
def physical(run):
    ev = sorted([(p["start"], 1) for p in run.proc] + [(p["z"], -1) for p in run.proc])
    cur = peak = above = 0; last = None
    for t, d in ev:
        if last is not None and cur > run.cap:
            above += t - last
        cur += d; peak = max(peak, cur); last = t
    starts = collections.Counter(p["start"] // SLOT for p in run.proc)
    over_c = sum(1 for v in starts.values() if v > run.trace["C_start"])
    by_u = collections.defaultdict(list)
    for p in run.proc:
        by_u[p["u"]].append(p)
    overlap = 0
    for ps in by_u.values():
        ps.sort(key=lambda p: p["start"])
        for a, b in zip(ps, ps[1:]):
            overlap += b["start"] < a["z"]
    return peak, above, over_c, overlap


def detect(run, k, D):
    """(category, detection offset after o) for a key not confirmed by d."""
    t = k["t"]
    if "fail" in k and k["fail"] is not None:
        return k["fail"][0], k["fail"][1] - t
    if k.get("accept_rc") not in (0, None):
        return "refused_at_o", 0
    if k.get("accepted") is None or (k.get("accept_rc") is None):
        return "no_obligation_never_reported", None
    if "authorized" not in k:
        return "not_started_by_due_plus_J", k.get("due", t) + J - t
    p = next((p for p in run.proc if p["key"] == k["id"]), None)
    if p is not None and p["z"] - p["start"] >= L_ENV and p["start"] + L_ENV < t + D and \
            (k.get("q_observed") is None or k["q_observed"] > p["start"] + L_ENV):
        return "held_unconfirmed_at_a_plus_L", p["start"] + L_ENV - t
    return "unconfirmed_at_d", D


def metrics(run, D=3100):
    keys = list(run.keys.values()); reqs = list(run.reqs.values())
    timely = [k for k in keys if k.get("confirmed", INF) <= k["t"] + D]
    exp = [k["confirmed"] - k["t"] for k in timely]
    miss = collections.Counter(); det = collections.defaultdict(list)
    for k in keys:
        if k.get("confirmed", INF) <= k["t"] + D:
            continue
        cat, when = detect(run, k, D); miss[cat] += 1
        if when is not None:
            det[cat].append(when)
    served = [r for r in reqs if r.get("satisfied") is not None]
    pk, above, over_c, overlap = physical(run)
    kinds = collections.Counter(p["kind"] for p in run.proc)
    s = getattr(run, "summary", {}) or {}
    extra = mf_metrics(run)
    if MK_ON:
        extra.update(mk_metrics(run, D))
    return dict(**extra,
        offered_keys=len(keys), accepted_keys=sum(bool(k.get("accepted")) for k in keys), timely_keys=len(timely),
        exposure=exp, misses=dict(miss), detect={c: sum(v) for c, v in det.items()}, detect_n={c: len(v) for c, v in det.items()},
        procedures=len(run.proc), dedicated=kinds["samecell"], rides=kinds["ride"], ordinary=kinds["ordinary"],
        offered_requests=len(reqs), satisfied_targets=len(served),
        requests_delayed=sum(r.get("refusals", 0) > 0 for r in reqs),
        target_delay=[r["satisfied"] - r["t"] for r in served],
        physical_peak=pk, ms_above_K=above, slots_over_C=over_c, per_ue_overlap=overlap,
        viol=dict(getattr(run, "viol", {})), stop=int(s.get("first_broken_ms") is not None),
        overrun_holdings=sum(p["z"] - p["start"] >= L_ENV for p in run.proc),
        moved=sum(bool(k.get("moved")) for k in keys))


def mk_metrics(run, D):
    """With EBAR_MK=1 only: requests the re-planning admitted (takeovers / ordinary bookings), requests it could not admit,
    re-planned reservations and what became of the re-planned tasks.  Same fields for every runner (BRun, CoordRun)."""
    keys = list(run.keys.values()); st = getattr(run, "mkstat", None) or {}
    mv = [k for k in keys if k.get("mk_n")]
    return dict(mk_moves=sum(k.get("mk_n", 0) for k in keys), mk_keys_moved=len(mv),
                mk_keys_moved_twice=sum(k.get("mk_n", 0) >= 2 for k in mv),
                mk_moved_confirmed=sum(k.get("confirmed", INF) <= k["t"] + D for k in mv),
                mk_moved_carried=sum(k.get("carrier") == "ride" for k in mv),
                mk_moved_dedicated=sum(k.get("carrier") == "samecell" for k in mv),
                mk_moves_earlier=sum(k["due"] < k["mk_first_due"] for k in mv),
                mk_admitted_ride=st.get("admitted_ride", 0), mk_admitted_ord=st.get("admitted_ord", 0),
                mk_refused_ride=st.get("refused_ride", 0) - st.get("admitted_ride", 0),
                mk_refused_ord=st.get("refused_ord", 0) - st.get("admitted_ord", 0))


def mf_metrics(run):
    """Moves of a UE before its refresh and the refusals of such moves, never-authorized requests (nv_all) and their
    last refusal, waiting time of the authorized requests (arrival to authorization).  Computed from flags that the
    runners of BRun (this file) and CoordRun (harness.py) set in the same way; with EBAR_MF=0 the move counters are 0."""
    keys = list(run.keys.values()); reqs = list(run.reqs.values())
    mv = [k for k in keys if k.get("mf_moved")]
    rb = collections.Counter()
    for r in reqs:
        rb.update(r.get("mf_reasons", {}))
    nev = [r for r in reqs if "dispatched" not in r and r.get("satisfied") is None]
    return dict(mf_moves=sum(k.get("mf_n_moves", 0) for k in keys), mf_keys_moved=len(mv),
                mf_keys_moved_twice=sum(k.get("mf_n_moves", 0) >= 2 for k in mv), mf_refused=dict(rb),
                mf_carried_after_move=sum(k.get("carrier") == "ride" for k in mv),
                mf_dedicated_after_move=sum(k.get("carrier") == "samecell" for k in mv),
                nv_all=len(nev), nv_nq=sum(not r["eligible"] for r in nev), nv_q=sum(bool(r["eligible"]) for r in nev),
                nv_reason=dict(collections.Counter(r.get("last_real_refusal", "never_refused") for r in nev)),
                req_wait=[r["dispatched"] - r["t"] for r in reqs if "dispatched" in r])