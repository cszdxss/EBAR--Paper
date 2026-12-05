#!/usr/bin/env python3
"""Breadth-first search (shortest counterexamples) of a timer-based scheme and of the EBAR rules, standard library only.

Models: A admission, B take-over racing the timer, C evidence and identifiers, D uncertain outcome and retry,
G the take-over checks compared on model A (run_Aguard).

    python timer_scheme_search.py            # all models -> runs/model_*.txt, RESULTS.json
    python timer_scheme_search.py A          # one model
"""
import collections, json, os, sys

# ------------------------------------------------------------------ generic explorer
def explore(inits, succ, props, end_props=None, is_end=None, limit=5_000_000):
    parent, order = {}, []
    q = collections.deque()
    for lab, s in inits:
        if s not in parent:
            parent[s] = (None, lab); order.append(s); q.append(s)
    first, count = {}, collections.Counter()
    while q:
        s = q.popleft()
        for p in props(s):
            count[p] += 1
            first.setdefault(p, s)
        if is_end and is_end(s):
            count["end_states"] += 1
            for p in (end_props(s) if end_props else ()):
                count[p] += 1
                first.setdefault(p, s)
        for lab, t in succ(s):
            count["tr:" + lab.split("(")[0]] += 1
            if t not in parent:
                parent[t] = (s, lab); order.append(t); q.append(t)
                if len(order) > limit:
                    raise RuntimeError("state limit")
    return dict(states=len(order), first=first, count=count, parent=parent)


def trace(r, s):
    out = []
    while s is not None:
        p, lab = r["parent"][s]
        out.append(lab)
        s = p
    return list(reversed(out))


def fval(v):
    """A state field as plain text: tuples joined by '/', None and the empty string as an en dash."""
    if isinstance(v, (tuple, list)):
        return "/".join(fval(x) for x in v) if v else "–"
    if v is None or v == "":
        return "–"
    return str(v)


def fstate(s):
    """A state as `field=value` pairs."""
    return " ".join(f"{k}={fval(getattr(s, k))}" for k in s._fields)


def report(name, r, props_all, extra=()):
    lines = [f"== {name}: states {r['states']}"]
    res = dict(states=r["states"], violated={}, traces={})
    for p in props_all:
        if p in r["first"]:
            tr = trace(r, r["first"][p])
            lines.append(f"  {p}: VIOLATED, shortest run {len(tr) - 1} steps: " + " > ".join(tr))
            lines.append(f"      state: {fstate(r['first'][p])}")
            res["violated"][p] = len(tr) - 1
            res["traces"][p] = tr
        else:
            lines.append(f"  {p}: holds")
    for k in extra:
        lines.append(f"  {k}: {r['count'].get(k, 0)}")
        res[k] = r["count"].get(k, 0)
    return lines, res


# ================================================================== model A: admission
L, J, B = 3, 1, 2
DUES = range(1, 6)
HOR_A = max(DUES) + J + L + 1
SA = collections.namedtuple("SA", "now u0 u1 hq0 hq1 ord orda hd0 hd1 late")
# u = (st, due, a, ex): st 'A' armed (reservation if the scheme reserves), 'R' started, 'M' missed, 'X' not accepted


class CA:
    K = 1
    C = None            # start credit per tick (None: unlimited)
    reserve = True      # reservation [due, due+J+L) and start credit in [due, due+J] made at acceptance
    g_timer = "full"    # inst | full
    g_take = "full"     # inst | own | contain | full | fullK | none
    g_ord = "full"      # inst | full | fullK
    window = True       # take-over only if now + BH <= d
    BH = B
    HU = (0,)           # UEs that receive a handover request
    ORD = True          # one ordinary procedure of a third UE
    def __init__(self, **kw):
        for k, v in kw.items():
            assert hasattr(CA, k), k
            setattr(self, k, v)


def us(s):
    return (s.u0, s.u1)


def live_at(s, t):
    n = 0
    for st, due, a, ex in us(s):
        if st == "R" and a <= t < a + L:
            n += 1
    if s.ord == "L" and s.orda <= t < s.orda + L:
        n += 1
    for h in (s.hd0, s.hd1):
        if h >= 0 and h <= t < h + L:
            n += 1
    return n


def starts_at(s, t):
    n = sum(1 for st, due, a, ex in us(s) if st == "R" and a == t)
    n += 1 if (s.ord == "L" and s.orda == t) else 0
    n += sum(1 for h in (s.hd0, s.hd1) if h == t)
    return n


def load(s, c, t, excl):
    n = live_at(s, t)
    if c.reserve:
        for v, (st, due, a, ex) in enumerate(us(s)):
            if st == "A" and v != excl and due <= t < due + J + L:
                n += 1
    return n


def sload(s, c, t, excl):
    n = starts_at(s, t)
    if c.reserve:
        for v, (st, due, a, ex) in enumerate(us(s)):
            if st == "A" and v != excl and due <= t <= due + J:
                n += 1
    return n


def admit(s, c, kind, excl=None):
    now = s.now
    if kind == "none":
        return True
    if kind == "inst":
        return live_at(s, now) + 1 <= c.K and (c.C is None or starts_at(s, now) + 1 <= c.C)
    if kind in ("full", "fullK"):
        ok = all(load(s, c, t, excl) + 1 <= c.K for t in range(now, now + L))
        if kind == "full" and c.C is not None:
            ok = ok and sload(s, c, now, excl) + 1 <= c.C
        return ok
    raise ValueError(kind)


def set_u(s, v, u):
    return s._replace(u0=u) if v == 0 else s._replace(u1=u)


def init_A(c):
    for d0 in DUES:
        for d1 in DUES:
            s = SA(0, ("A", d0, -1, ""), ("A", d1, -1, ""), 0, 0, "n" if c.ORD else "-", -1, -1, -1, 0)
            if c.reserve:     # acceptance check of the second obligation against the first
                ok = all(load(s, c, t, None) <= c.K for t in range(0, HOR_A))
                if c.C is not None:
                    ok = ok and all(sload(s, c, t, None) <= c.C for t in range(0, HOR_A))
                if not ok:
                    s = s._replace(u1=("X", d1, -1, ""))
            yield (f"init: due0={d0} due1={d1}" + (" (UE1 refused at acceptance)" if s.u1[0] == "X" else ""), s)


def succ_A(s, c):
    out = []
    now = s.now
    # handover requests (once per UE in HU)
    for v in c.HU:
        hq = s.hq0 if v == 0 else s.hq1
        st, due, a, ex = us(s)[v]
        if hq or now < 1:
            continue
        t = s._replace(hq0=1) if v == 0 else s._replace(hq1=1)
        d = due + J + B
        if st == "A":
            g = c.g_take
            if g == "own":
                ok = True
            elif g == "contain":
                ok = due <= now <= due + J
            else:
                ok = admit(s, c, g, excl=v)
            if c.window and now + c.BH > d:
                ok = False
            if ok:
                t2 = set_u(t, v, ("R", due, now, "H"))
                if now + c.BH > d:
                    t2 = t2._replace(late=1)
                out.append((f"UE{v}_handover_takes_over(t={now})", t2))
                continue
        # not a take-over: the handover runs as an ordinary procedure if admitted
        if admit(s, c, c.g_ord):
            out.append((f"UE{v}_handover_as_ordinary(t={now})", t._replace(hd0=now) if v == 0 else t._replace(hd1=now)))
        else:
            out.append((f"UE{v}_handover_refused(t={now})", t))
    # ordinary procedure of a third UE
    if s.ord == "n":
        if admit(s, c, c.g_ord):
            out.append((f"ordinary_starts(t={now})", s._replace(ord="L", orda=now)))
        else:
            out.append((f"ordinary_refused(t={now})", s._replace(ord="F")))
    # timers
    for v in (0, 1):
        st, due, a, ex = us(s)[v]
        if st == "A" and due <= now <= due + J and admit(s, c, c.g_timer, excl=v):
            out.append((f"UE{v}_timer_starts_refresh(t={now})", set_u(s, v, ("R", due, now, "D"))))
    # time
    must = any(st == "A" and now == due + J and admit(s, c, c.g_timer, excl=v)
               for v, (st, due, a, ex) in enumerate(us(s)))
    if now < HOR_A and not must:
        t = s._replace(now=now + 1)
        for v in (0, 1):
            st, due, a, ex = us(t)[v]
            if st == "A" and now + 1 > due + J:
                t = set_u(t, v, ("M", due, -1, ""))
        out.append(("tick", t))
    return out


def props_A(s, c):
    v = []
    if live_at(s, s.now) > c.K:
        v.append("CAP")
    if c.C is not None and starts_at(s, s.now) > c.C:
        v.append("CSTART")
    if s.u0[0] == "M" or s.u1[0] == "M" or s.late:
        v.append("PROMISE")
    return v


def run_A(out):
    P = ("CAP", "CSTART", "PROMISE")
    rows = [
        # name, config, what it stands for
        ("A0 timer scheme, K=1, two timers only (no handover, no ordinary procedure)", dict(K=1, reserve=False, g_timer="inst", g_take="inst", g_ord="inst", HU=(), ORD=False)),
        ("A1 timer scheme, K=1, no handover (dedicated only)", dict(K=1, reserve=False, g_timer="inst", g_take="inst", g_ord="inst", HU=())),
        ("A2 timer scheme, K=1, handover of UE0", dict(K=1, reserve=False, g_timer="inst", g_take="inst", g_ord="inst")),
        ("A3 timer scheme, K=2, handovers of UE0 and UE1", dict(K=2, reserve=False, g_timer="inst", g_take="inst", g_ord="inst", HU=(0, 1))),
        ("A4 dedicated only, reservations, ordinary admitted on instantaneous count", dict(K=1, g_ord="inst", HU=())),
        ("A5 dedicated only, reservations, ordinary admitted on full account", dict(K=1, g_ord="full", HU=())),
        ("A6 dedicated only, reservations, K=2, ordinary on instantaneous count", dict(K=2, g_ord="inst", HU=())),
        ("A7 reservations, take-over on instantaneous count (reservations, without R1)", dict(K=1, g_take="inst")),
        ("A8 reservations, take-over checks own reservation only (ticket)", dict(K=1, g_take="own")),
        ("A9 reservations, take-over only inside own reservation (containment, no account read)", dict(K=1, g_take="contain")),
        ("A10 reservations, take-over on full account minus own reservation (R1)", dict(K=1, g_take="full")),
        ("A11 = A10, K=2, handovers of both UEs", dict(K=2, g_take="full", HU=(0, 1))),
        ("A12 K=2, C=1, take-over checks K but not the start credit", dict(K=2, C=1, g_take="fullK", g_ord="full", HU=(0, 1))),
        ("A13 K=2, C=1, take-over checks K and start credit (R1 with C_start)", dict(K=2, C=1, g_take="full", g_ord="full", HU=(0, 1))),
        ("A14 R1, no window, handover as fast as the refresh (B_H=2)", dict(K=1, g_take="full", window=False, BH=2)),
        ("A15 R1, no window, handover slower (B_H=3)", dict(K=1, g_take="full", window=False, BH=3)),
        ("A16 R1 and window, handover slower (B_H=3)", dict(K=1, g_take="full", window=True, BH=3)),
        ("A17 containment, no window, handover slower (B_H=3)", dict(K=1, g_take="contain", window=False, BH=3)),
        ("A18 dedicated only, reservations, K=2, C=1, ordinary checks K only", dict(K=2, C=1, g_ord="fullK", HU=())),
    ]
    res = {}
    for name, kw in rows:
        c = CA(**kw)
        r = explore(list(init_A(c)), lambda s: succ_A(s, c), lambda s: props_A(s, c))
        lines, rr = report(name, r, P, extra=("tr:UE0_handover_takes_over", "tr:UE1_handover_takes_over",
                                              "tr:UE0_handover_as_ordinary", "tr:ordinary_refused"))
        rr["config"] = kw
        out.extend(lines); res[name] = rr
    return res


def run_Aguard(out):
    """Model G: one probe take-over per run ignores R1 and the window; every other step follows R1.

    A probe s -> t is unsafe if CAP, CSTART or PROMISE is reachable from t.  Each probe is classed by what
    R1 + window, containment, and the ordinary admission without the credit of the own reservation say at s."""
    res = {}
    for name, kw in (("G1 K=1, handover of UE0", dict(K=1)),
                     ("G2 K=2, handovers of UE0 and UE1", dict(K=2, HU=(0, 1))),
                     ("G3 K=2, C=1, handovers of UE0 and UE1", dict(K=2, C=1, HU=(0, 1))),
                     ("G4 K=1, B_H=3 (slower handover)", dict(K=1, BH=3))):
        c = CA(g_take="full", g_ord="full", window=True, **kw)
        def succ_p(s):
            base, probe = s
            out_ = [(lab, (t, probe)) for lab, t in succ_A(base, c)]
            if not probe:
                for v in c.HU:
                    st, due, a, ex = us(base)[v]
                    hq = base.hq0 if v == 0 else base.hq1
                    if st == "A" and not hq and base.now >= 1:
                        t = base._replace(hq0=1) if v == 0 else base._replace(hq1=1)
                        t = set_u(t, v, ("R", due, base.now, "H"))
                        if base.now + c.BH > due + J + B:
                            t = t._replace(late=1)
                        out_.append((f"PROBE_UE{v}_takes_over(t={base.now})", (t, 1)))
            return out_
        inits = [(lab, (s, 0)) for lab, s in init_A(c)]
        r = explore(inits, succ_p, lambda s: props_A(s[0], c))
        states = list(r["parent"].keys())
        idx = {s: i for i, s in enumerate(states)}
        rev = [[] for _ in states]
        probes = []
        for s in states:
            for lab, t in succ_p(s):
                rev[idx[t]].append(idx[s])
                if lab.startswith("PROBE"):
                    probes.append((s, int(lab[8]), t))
        bad = [bool(props_A(s[0], c)) for s in states]
        stack = [i for i, b in enumerate(bad) if b]
        while stack:
            j = stack.pop()
            for i in rev[j]:
                if not bad[i]:
                    bad[i] = True; stack.append(i)
        tab = collections.Counter(); ex = {}
        for s, v, t in probes:
            base = s[0]
            st, due, a, _ = us(base)[v]
            d = due + J + B
            win = base.now + c.BH <= d
            g_r1 = win and admit(base, c, "full", excl=v)
            g_cont = win and due <= base.now <= due + J
            g_nocredit = win and admit(base, c, "full", excl=None)
            unsafe = bad[idx[t]]
            for gname, g in (("R1+window", g_r1), ("containment+window", g_cont), ("no-credit+window", g_nocredit)):
                cell = (gname, "admits" if g else "refuses", "unsafe" if unsafe else "safe")
                tab[cell] += 1
                ex.setdefault(cell, (base, v))
        out.append(f"== {name}: states {r['states']}, probe take-overs {len(probes)}")
        rr = {}
        for gname in ("R1+window", "containment+window", "no-credit+window"):
            row = {f"{a}/{b}": tab.get((gname, a, b), 0) for a in ("admits", "refuses") for b in ("safe", "unsafe")}
            out.append(f"  {gname:20s} " + "  ".join(f"{k}={v}" for k, v in row.items()))
            for bad_cell in (("admits", "unsafe"), ("refuses", "safe")):
                if (gname,) + bad_cell in ex and gname == "R1+window":
                    st, who = ex[(gname,) + bad_cell]
                    out.append(f"      e.g. {bad_cell[0]}/{bad_cell[1]}: probe of UE{who} in state {fstate(st)}")
            rr[gname] = row
        res[name] = rr
    return res


# ================================================================== model B: take-over racing the timer
SB = collections.namedtuple("SB", "now ob use hl ha dl da mtx cmsg tc tf hs")
DUE_B, LB, HOR_B = 2, 2, 7


class CB:
    cancel = "async"   # sync | async
    cb_check = False   # timer callback re-checks the obligation state
    atomic = True      # take-over check and commit in one step of the owner
    mutex = True       # per-UE one procedure at a time (a starter waits while the other is live)
    def __init__(self, **kw):
        for k, v in kw.items():
            assert hasattr(CB, k), k
            setattr(self, k, v)


def succ_B(s, c):
    out = []
    busy = c.mutex and (s.hl or s.dl)
    if s.hs == 0 and s.now >= 1:
        out.append(("handover_request", s._replace(hs=1)))
    def commit(t):
        t = t._replace(use=t.use + 1, ob="H", hl=1, ha=t.now, hs=3)
        return t._replace(tc=1) if c.cancel == "sync" else t._replace(cmsg=1)
    if c.atomic:
        if s.hs == 1:
            if s.ob != "A":
                out.append(("handover_runs_without_NH", s._replace(hs=4)))
            elif not busy:
                out.append(("owner_takes_over: check+derive+cancel", commit(s)))
    else:
        if s.hs == 1:
            out.append(("owner_checks_obligation", s._replace(hs=2) if s.ob == "A" else s._replace(hs=4)))
        if s.hs == 2 and not busy:
            out.append(("owner_commits: derive+cancel", commit(s)))
    if s.cmsg:
        out.append(("cancel_reaches_timer_service", s._replace(cmsg=0, tc=1)))
    if s.tf == 0 and not s.tc and s.now >= DUE_B:
        out.append(("timer_fires: callback queued", s._replace(tf=1)))
    if s.tf == 1:
        if c.cb_check and s.ob != "A":
            out.append(("callback_drops (obligation taken)", s._replace(tf=2)))
        elif not busy:
            out.append(("callback_derives_and_starts_refresh",
                        s._replace(tf=2, use=s.use + 1, ob="D" if s.ob == "A" else s.ob, dl=1, da=s.now)))
    must = s.tf == 0 and not s.tc and s.now >= DUE_B
    if s.now < HOR_B and not must:
        t = s._replace(now=s.now + 1)
        if t.hl and t.now >= t.ha + LB:
            t = t._replace(hl=0)
        if t.dl and t.now >= t.da + LB:
            t = t._replace(dl=0)
        out.append(("tick", t))
    return out


def props_B(s, c):
    v = []
    if s.use > 1:
        v.append("ONCE")
    if s.hl and s.dl:
        v.append("PERUE")
    return v


def run_B(out):
    P = ("ONCE", "PERUE")
    rows = [
        ("B1 timer scheme: async cancel, no callback check, atomic take-over, per-UE mutex", dict()),
        ("B2 timer scheme with synchronous cancel, no callback check", dict(cancel="sync")),
        ("B3 timer scheme without per-UE mutex", dict(mutex=False)),
        ("B4 callback check, but take-over check and commit split", dict(cb_check=True, atomic=False)),
        ("B5 callback check, take-over split, synchronous cancel", dict(cb_check=True, atomic=False, cancel="sync")),
        ("B6 callback check + atomic take-over (EBAR serialized commit)", dict(cb_check=True)),
        ("B7 = B6 without per-UE mutex", dict(cb_check=True, mutex=False)),
        ("B8 = B6 with synchronous cancel", dict(cb_check=True, cancel="sync")),
    ]
    res = {}
    init = [("init: obligation ARMED, timer armed for t=%d" % DUE_B,
             SB(0, "A", 0, 0, -1, 0, -1, None, 0, 0, 0, 0))]
    for name, kw in rows:
        c = CB(**kw)
        r = explore(init, lambda s: succ_B(s, c), lambda s: props_B(s, c))
        lines, rr = report(name, r, P, extra=("tr:owner_takes_over: check+derive+cancel", "tr:callback_drops (obligation taken)",
                                              "tr:callback_derives_and_starts_refresh"))
        rr["config"] = kw
        out.extend(lines); res[name] = rr
    return res


# ================================================================== model C: evidence and identifiers
# p1: 0 live, 1 confirmed (still live), 2 release requested (still live), 3 physically gone
# du: owner of DU UE id x at the DU: 'A', 'N' or '-'; cm: owner of x in the CU's map
# n: UE N's counted procedure: '-' none, 'c' context only (initial access), 'L' live, 'G' gone
SC = collections.namedtuple("SC", "now p1 h1 du cm n h2 rc rcmd nrel fb rst unrel attr")
HOR_C = 7
T_TIMEOUT = 3


class CC:
    K = 2
    settle = "evid_tx"   # confirm | timeout | evid_id | evid_tx
    resend = False       # resend the release command on a timeout (timer scheme, 'safe time-out')
    reset = "settle"     # what a DU reset does to holdings: ignore | settle (by association epoch)
    F = 1                # fault budget: release evidence lost, DU reset
    reuse = True         # the DU may give id x to a new UE once its context is gone
    def __init__(self, **kw):
        for k, v in kw.items():
            assert hasattr(CC, k), k
            setattr(self, k, v)


def held(s):
    return s.h1 + s.h2


def succ_C(s, c):
    out = []
    # UE A's Complete: confirmation
    if s.p1 == 0:
        t = s._replace(p1=1)
        if c.settle == "confirm":
            t = t._replace(h1=0)
        out.append(("UE_A_Complete_confirmed", t))
    if s.p1 == 1:
        out.append(("CU_sends_release_command(gen1)", s._replace(p1=2, rcmd=s.rcmd + (1,), nrel=1)))
    # DU executes a release command: it matches by DU UE id only (as the host DU model)
    if s.rcmd:
        g, rest = s.rcmd[0], s.rcmd[1:]
        t = s._replace(rcmd=rest)
        if s.du == "A":
            t = t._replace(p1=3, du="-", rc=t.rc + (g,))
        elif s.du == "N":
            t = t._replace(n="G" if s.n == "L" else s.n, du="-", rc=t.rc + (g,),
                           unrel=1 if g == 1 else s.unrel)
        else:
            t = t._replace(rc=t.rc + (g,))   # unknown id: the DU echoes a Release Complete
        out.append((f"DU_executes_release(gen{g})", t))
    # Release Complete delivered to the CU
    for i, g in enumerate(s.rc):
        rest = s.rc[:i] + s.rc[i + 1:]
        t = s._replace(rc=rest)
        if c.settle == "evid_id":
            if s.cm == "A":
                t = t._replace(h1=0, cm="-")
            elif s.cm == "N":   # the id now names N's record: N is taken as released
                t = t._replace(h2=0, cm="-", attr=1 if g == 1 else s.attr)
        elif c.settle in ("evid_tx", "timeout"):
            if g == 1:
                t = t._replace(h1=0, cm="-" if s.cm == "A" else s.cm)
            elif g == 2:
                t = t._replace(h2=0)
        out.append((f"CU_receives_Release_Complete(gen{g})", t))
        if s.fb < c.F:
            out.append((f"F_Release_Complete_lost(gen{g})", s._replace(rc=rest, fb=s.fb + 1)))
    # timer scheme, 'safe time-out': settle, or resend the release command
    if c.settle == "timeout" and s.h1 and s.p1 >= 1 and s.now >= T_TIMEOUT:
        out.append(("CU_timeout_settles_P1", s._replace(h1=0)))
    if c.resend and s.h1 and s.p1 >= 2 and s.nrel == 1 and s.now >= T_TIMEOUT:
        out.append(("CU_timeout_resends_release_command(gen1)", s._replace(rcmd=s.rcmd + (1,), nrel=2)))
    # a new UE N gets DU UE id x (initial access), then a counted procedure if the account admits it
    if c.reuse and s.du == "-" and s.n == "-":
        out.append(("UE_N_initial_access_reuses_id_x", s._replace(du="N", cm="N", n="c")))
    if s.n == "c" and held(s) + 1 <= c.K:
        out.append(("UE_N_procedure_admitted(gen2)", s._replace(n="L", h2=1)))
    # DU reset: every context gone, in-flight F1 messages die with the association
    if s.fb < c.F and not s.rst:
        t = s._replace(p1=3 if s.p1 < 3 else s.p1, du="-", n="G" if s.n in ("L", "c") else s.n, rc=(), rcmd=(),
                       rst=1, fb=s.fb + 1)
        if c.reset == "settle":
            t = t._replace(h1=0, h2=0, cm="-")
        out.append(("F_DU_reset_then_Reset_Ack", t))
    if s.now < HOR_C:
        out.append(("tick", s._replace(now=s.now + 1)))
    return out


def props_C(s, c):
    v = []
    if (s.p1 < 3 and not s.h1) or (s.n == "L" and not s.h2):
        v.append("SOUND")          # a physically live counted procedure is not held
    if (1 if s.p1 < 3 else 0) + (1 if s.n == "L" else 0) > c.K:
        v.append("CAP")
    if s.unrel:
        v.append("UNREL")          # a release command removed another UE's context
    if s.attr:
        v.append("ATTR")           # evidence of P1 settled UE N's holding
    return v


def is_end_C(s):
    return s.now == HOR_C and not s.rc and not s.rcmd


def end_C(s):
    v = []
    if (s.h1 and s.p1 == 3) or (s.h2 and s.n == "G"):
        v.append("LEAK")           # a holding whose procedure is gone is never settled
    return v


def run_C(out):
    P = ("SOUND", "CAP", "UNREL", "ATTR", "LEAK")
    rows = [
        ("C1 settle on confirmation (R3 removed), no faults", dict(settle="confirm", F=0)),
        ("C2 settle on release evidence or on a timeout (timer scheme, safe time-out)", dict(settle="timeout", F=0)),
        ("C3 evidence matched by DU UE id only, id reused, no faults", dict(settle="evid_id", F=0)),
        ("C4 evidence matched by id + exchange tag, resend of the release command on timeout", dict(settle="evid_tx", resend=True, F=0)),
        ("C5 evidence matched by id + exchange tag, one command per context, DU reset ignored", dict(settle="evid_tx", reset="ignore", F=1)),
        ("C6 id + exchange tag, one command per context, reset settles by epoch, one fault", dict(settle="evid_tx", reset="settle", F=1)),
        ("C7 = C6 without identifier reuse, id-only matching", dict(settle="evid_id", reset="settle", F=1, reuse=False)),
    ]
    res = {}
    init = [("init: P1 of UE A live and held, DU UE id x", SC(0, 0, 1, "A", "A", "-", 0, (), (), 0, 0, 0, 0, 0))]
    for name, kw in rows:
        c = CC(**kw)
        r = explore(init, lambda s: succ_C(s, c), lambda s: props_C(s, c), end_props=end_C, is_end=is_end_C)
        lines, rr = report(name, r, P, extra=("end_states", "LEAK"))
        rr["config"] = kw
        out.extend(lines); res[name] = rr
    return res


# ================================================================== model D: uncertain outcome and retry
# ue: 0 old key, 1 attempt-1 key applied, 9 horizontal key (derived from the active key on a second command
# with the same NCC), cq: commands in flight (attempt numbers), cp: Completes in flight (attempt numbers)
SD = collections.namedtuple("SD", "now att cq ue cp conf inj fb obs")
HOR_D, T_RETRY, DL_D = 6, 3, 5


class CD:
    policy = "none"     # none (R4) | retry (timer scheme: re-derive from the same NH toward the same cell after a timeout)
    match = "tx"        # tx: Complete matched to its attempt (RRC transaction id); ue: any Complete under the key
    F = 1
    def __init__(self, **kw):
        for k, v in kw.items():
            assert hasattr(CD, k), k
            setattr(self, k, v)


def succ_D(s, c):
    out = []
    if s.cq:
        a, rest = s.cq[0], s.cq[1:]
        if s.ue == 0:
            out.append((f"UE_applies_attempt{a}", s._replace(cq=rest, ue=1, cp=s.cp + (a,))))
        elif s.ue == 1:
            # same NCC as the active key: the UE derives horizontally (TS 33.501 6.9.2.3.4)
            out.append((f"UE_derives_horizontally_on_attempt{a}", s._replace(cq=rest, ue=9)))
        if s.fb < c.F:
            out.append((f"F_command{a}_lost_or_access_fails", s._replace(cq=rest, fb=s.fb + 1)))
    for i, a in enumerate(s.cp):
        rest = s.cp[:i] + s.cp[i + 1:]
        t = s._replace(cp=rest, obs=s.obs + ("C%d" % a,))
        if not s.conf and s.now <= DL_D:
            if c.match == "ue" or a == s.att:
                t = t._replace(conf=s.att, inj=1 if a != s.att else s.inj)
        out.append((f"CU_receives_Complete(attempt{a})", t))
        if s.fb < c.F:
            out.append((f"F_Complete{a}_lost", s._replace(cp=rest, fb=s.fb + 1)))
    if c.policy == "retry" and not s.conf and s.att == 1 and s.now >= T_RETRY:
        out.append(("CU_timeout_rederives_attempt2", s._replace(att=2, cq=s.cq + (2,), obs=s.obs + ("R",))))
    if s.now < HOR_D:
        out.append(("tick", s._replace(now=s.now + 1, obs=s.obs + ("t",))))
    return out


def props_D(s, c):
    v = []
    if s.att > 1:
        v.append("ONCE")            # two derivations from the accepted NH (toward the same cell: SAMECELL too)
    if s.inj:
        v.append("INJ")             # a Complete of attempt 1 confirmed attempt 2
    if s.conf and s.ue == 9:
        v.append("MISMATCH")        # the CU confirmed a key the UE no longer holds
    return v


def run_D(out):
    P = ("ONCE", "INJ", "MISMATCH")
    res = {}
    init = [("init: refresh committed, attempt 1 derived, command sent", SD(0, 1, (1,), 0, (), 0, 0, 0, ()))]
    rows = [
        ("D1 R4: no retry", dict(policy="none")),
        ("D2 timer scheme: retry after timeout, Completes matched by transaction id", dict(policy="retry", match="tx")),
        ("D3 timer scheme: retry after timeout, Completes matched by key only", dict(policy="retry", match="ue")),
    ]
    for name, kw in rows:
        c = CD(**kw)
        r = explore(init, lambda s: succ_D(s, c), lambda s: props_D(s, c))
        lines, rr = report(name, r, P)
        rr["config"] = kw
        out.extend(lines); res[name] = rr
    # indistinguishability: for the R4 policy, CU observation sequences at the horizon that occur both with
    # the UE on the new key and with the UE on the old key, neither confirmed
    c = CD(policy="none")
    r = explore(init, lambda s: succ_D(s, c), lambda s: props_D(s, c))
    applied, not_applied = set(), set()
    for s in r["parent"]:
        if s.now == HOR_D and not s.conf and not s.cq and not s.cp:
            (applied if s.ue == 1 else not_applied).add(s.obs)
    both = sorted(applied & not_applied)
    out.append(f"== D4 indistinguishability (policy none): CU observation sequences shared by 'UE applied, "
               f"not confirmed' and 'UE never applied': {len(both)}; example: {' '.join(fval(x) for x in both[:1])}")
    res["D4 indistinguishability"] = dict(shared_observations=len(both), example=both[:1])
    return res


MODELS = dict(A=run_A, G=run_Aguard, B=run_B, C=run_C, D=run_D)

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "runs"), exist_ok=True)
    which = sys.argv[1:] or list(MODELS)
    path = os.path.join(here, "RESULTS.json")
    allres = json.load(open(path)) if os.path.exists(path) else {}
    for m in which:
        out = []
        allres[m] = MODELS[m](out)
        with open(os.path.join(here, "runs", f"model_{m}.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        print("\n".join(out))
    json.dump(allres, open(path, "w", newline="\n"), indent=1, sort_keys=True, default=str)
