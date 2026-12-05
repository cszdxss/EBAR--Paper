#!/usr/bin/env python3
"""Replay of recorded handover sequences on the account simulation of ../../simulation (library module).

Used by run_replay.py, start_sweep.py, openireland.py and selftest.py. Each key has its own UE, which follows a record:
handovers inside the CU are requests that may carry the refresh, and at the leave instant the UE requests an outgoing
handover (see ReplayRun). The bridge is the corridor's build plus replay_additions.c, compiled in $COORD_BUILD.
"""
import collections, csv, ctypes as C, gzip, hashlib, json, os, random, re, shutil, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SIM = HERE.parent.parent / "simulation"
DATA = HERE.parent / "data"
os.environ.setdefault("COORD_BUILD", "/tmp/ebar_replay_build")
sys.path.insert(0, str(SIM / "corridor"))
import common as CM          # noqa: E402  (../../simulation/corridor/common.py: imports schemes, run_study, wc_sb_run)
import corridor as CR        # noqa: E402
S, RS, WSB, H, E = CM.S, CM.RS, CM.WSB, CM.H, CM.E
L_ENV, J, GUARD, B_SVC, TICK, INF = S.L_ENV, S.J, S.GUARD, S.B_SVC, S.TICK, S.INF


# ------------------------------------------------------------------ build
def build(D, big=True, tag=None):
    """The corridor's bridge (bridge + MR + MR-flex + coordination additions, reopening on, task window of D) with the
    account code (if big, the enlarged tables of 128 records and 32 bookings), the re-planning module and
    replay_additions.c."""
    tag = tag or f"replay_D{D}_{'big' if big else 'std'}"
    b = H.BUILD / tag; b.mkdir(parents=True, exist_ok=True)
    acc = CM.big_account() if big else CM.SIM / "account_code"
    for f in ("nr_ebar_deadline.c", "nr_ebar_deadline.h"):
        shutil.copyfile(acc / f, b / f)
    for f in ("nr_ebar_room.c", "nr_ebar_room.h"):
        shutil.copyfile(CM.SIM / "account_code" / f, b / f)
    src = (H.EXEC / "bridge.c").read_text() + (H.MRS / "bridge_mr_additions.c").read_text() + \
        (H.MRF / "bridge_mrflex_additions.c").read_text() + (H.HERE / "bridge_coord_additions.c").read_text()
    iso = "m->c.isolate_task_failure=true;"
    src = src.replace(iso, iso + "\n  m->c.resume_after_release=true;")
    assert src.count("m->c.resume_after_release=true;") == 2
    if D != 3100:
        src, n1 = re.subn(r"now\s*\+\s*2600", f"now+{D - 500}", src)
        src, n2 = re.subn(r"now\s*\+\s*3100", f"now+{D}", src)
        assert n1 == 2 and n2 == 2, (n1, n2)
    assert src.count("m->c.collect_unauthorized_failed=true;") == 2
    src += (HERE / "replay_additions.c").read_text()
    (b / "bridge.c").write_text(src)
    so = b / "bridge.so"
    q = subprocess.run(["gcc", "-std=c11", "-O2", "-shared", "-fPIC", "-I", str(b), str(b / "bridge.c"),
                        str(b / "nr_ebar_deadline.c"), "-o", str(so)], text=True, capture_output=True)
    assert not q.returncode, q.stderr
    return str(so)


CLASSES = {}


def classes(D, big=True, so=None):
    key = (D, big)
    if key not in CLASSES:
        L = H.load(so or build(D, big))
        L.model_leave.argtypes = [C.c_void_p, C.c_uint64, C.c_uint64, C.c_uint64]; L.model_leave.restype = C.c_int
        Base, Coord, BRun = S.make_classes(L)
        CLASSES[key] = (Base, Coord, BRun, replay_run(BRun))
    return CLASSES[key]


# ------------------------------------------------------------------ the runner with leave events
def replay_run(BRun):
    class ReplayRun(BRun):
        """BRun with the UE's outgoing handover. A trace key may carry `leave` (absolute ms); then the UE requests an
        outgoing handover, admitted like any procedure and retried every 100 ms within its validity of 2.4 s.

        out_mode 2 (evaluated configuration): it takes a waiting refresh over. For the EBAR schemes the takeover is
          authorized against the account without re-planning and retried when refused; the request goes as an
          ordinary handover only once the UE has no live task. For the timers it carries the open key when the
          instantaneous gate admits it.
        out_mode 1: takeover off; refused while the UE's task waits, ordinary once the task has run (EBAR schemes).
        out_mode 0: ordinary at once; the UE leaves without the refresh (timers).
        An ordinary outgoing handover takes no permit, slot or start credit. The task ends at the release of the UE's
        outgoing procedure, or when an unadmitted outgoing request expires (out_expired)."""

        def __init__(self, trace, cap, scheme, D, out_mode=0):
            outs = [dict(id=200000 + k["id"], t=k["leave"], u=k["u"], target="OUT", expires=k["leave"] + 2400, eligible=True,
                         f1_service=k["out_service"], tail=k["out_tail"], origin_key=k["id"], outgoing=True)
                    for k in trace["keys"] if k.get("leave") is not None]
            trace = dict(trace, requests=sorted(trace["requests"] + outs, key=lambda r: (r["t"], r["id"])))
            super().__init__(trace, cap, scheme, D)
            self.out_mode = int(out_mode)
            self.out_takeover = self.out_mode == 2
            on_rel = self.scheme.on_release

            def rel(run, p, f=on_rel):
                if p.get("nobook"):
                    run.n_running += 1          # BRun's release takes one off; this procedure was not counted at its start
                    return None
                return f(run, p)
            self.scheme.on_release = rel
            self.left = set(); self.leave_stats = collections.Counter()
            for r in outs:                      # at the end of its validity an outgoing request not admitted ends the task
                self.push(r["expires"], 0, "sched", dict(fn=lambda run, rid=r["id"]: run.out_expired(rid)))

        @staticmethod
        def replay_req(r):
            return bool(r.get("outgoing")) or 100000 <= r["id"] < 200000

        def satisfy(self, u):
            # a request of a record (or an outgoing request) is completed only by its own procedure
            for r in self.reqs.values():
                if r["u"] == u and r.get("satisfied") is None and r["t"] <= self.t <= r["expires"] and self.pos[u] == r["target"]:
                    if self.replay_req(r) and "dispatched" not in r:
                        continue
                    r["satisfied"] = self.t; r["at_arrival"] = self.t == r["t"]; r["actual_target"] = self.pos[u]

        def start(self, k, r):
            # no dedicated refresh for a UE that is executing a procedure (one procedure per UE context) or has left
            if k is not None and r is None and (self.busy[k["u"]] or k["u"] in self.left):
                self.leave_stats["dedicated_refused_ue_busy_or_left"] += 1
                return 8
            kk = None
            if r is not None and k is None and self.scheme.core and r.get("origin_key") is not None:
                kk = self.keys.get(r["origin_key"])
                ph = self.c("phase", kk["u"], kk["id"]) if (kk is not None and kk.get("accept_rc") == 0) else None
            rc = super().start(k, r)
            if (rc and k is not None and r is not None and not r.get("outgoing") and S.MF_ON
                    and self.scheme.core and self.scheme.mode == "WC"):
                # a request inside the CU whose takeover is refused moves the UE first (the bench's mf_move rule)
                reason = self.scheme.mf_move(self, k, r)
                if reason is None:
                    r["moved_first"] = self.t; self.leave_stats["moved_first"] += 1
                    return 0
                r["last_move_refusal"] = reason
            if rc == 0 and kk is not None and ph == 4:
                kk.setdefault("ho_after_fail", self.t)      # a handover of a UE whose task had failed
            return rc

        def execute(self):
            # the phase of every accepted task at the end of the run, read before the bench frees the model
            L_ = self.L_; free = L_.model_free

            def final(m, run=self, free=free):
                if run.scheme.core:
                    for k in run.keys.values():
                        if k.get("accept_rc") == 0:
                            k["final_phase"] = run.c("phase", k["u"], k["id"])
                return free(m)
            L_.model_free = final
            try:
                return super().execute()
            finally:
                L_.model_free = free

        def out_expired(self, rid):
            """The UE's outgoing request expired unadmitted. The CU no longer serves the UE: its task ends, no dedicated
            refresh starts for it and it holds no reservation."""
            r = self.reqs.get(rid)
            if r is None or "dispatched" in r or r.get("satisfied") is not None:
                return
            u = r["u"]; k = self.keys.get(r["origin_key"]); r["expired_unadmitted"] = self.t
            self.left.add(u); self.leave_stats["out_expired_unadmitted"] += 1
            for q in self.reqs.values():
                if q is not r and q["u"] == u and q.get("satisfied") is None and "dispatched" not in q:
                    q["withdrawn"] = self.t; q["expires"] = self.t - 1
            if k is None or k.get("accept_rc") not in (0, None) or k.get("confirmed") is not None:
                return
            k["out_not_admitted"] = self.t
            if self.scheme.core:
                k["leave_rc"] = self.L_.model_leave(self.m, u, k["id"], self.t)
            k["open"] = False
            if self.pending[u] is k:
                self.pending[u] = None

        def waiting(self, k):
            sch = self.scheme
            if sch.core:
                return sch.mode == "WC" and self.c("phase", k["u"], k["id"]) == 1
            return isinstance(sch, S.NoReservation) and sch.variant == "timer" and bool(k.get("open"))

        def try_request(self, r):
            if not r.get("outgoing"):
                if self.replay_req(r) and not r.get("target_set"):
                    # the target is a cell other than the UE's position when the request arrives
                    r["target"] = "B" if self.pos[r["u"]] != "B" else "C"; r["target_set"] = True
                return super().try_request(r)
            if r.get("satisfied") is not None or "dispatched" in r:
                return
            u = r["u"]; k = self.keys.get(r["origin_key"])
            if self.t + 500 > r["expires"]:
                r["last_refusal"] = "insufficient_validity"; return
            reason = None; how = None
            if self.busy[u]:
                reason = "process_in_flight"
            elif self.out_mode == 1 and k is not None and self.scheme.core and self.c("phase", u, k["id"]) == 1:
                reason = "out_refresh_first"                     # takeover off: refused while the UE's task is ARMED
            elif self.out_takeover and k is not None and self.live(k):
                if self.takes_over(k):
                    how = "takeover"; rc = self.start_noroom(k, r)
                    if rc:
                        reason = f"out_takeover_{rc}"          # refused and retried; never ordinary while the task is live
                else:
                    reason = "out_task_live_no_takeover"         # a task that does not ride (ED-S): refused while live
            else:
                how = "ordinary"
                rc = self.start_nobook(r)
                if rc:
                    reason = f"out_ordinary_{rc}"
            r["attempts"] = r.get("attempts", 0) + 1
            if reason:
                r["refusals"] = r.get("refusals", 0) + 1; r["last_refusal"] = reason; r["last_real_refusal"] = reason
                if self.t + 100 <= r["expires"]:
                    self.push(self.t + 100, 4, "retry", r)
                return
            r["dispatched"] = self.t; r["admitted_as"] = how
            self.depart(r, k, how)

        def live(self, k):
            """The UE has a live task: ARMED or RUNNING (account), an open timer (timer schemes)."""
            if self.scheme.core:
                return self.c("phase", k["u"], k["id"]) in (1, 2)
            return self.waiting(k)

        def takes_over(self, k):
            """The outgoing handover may carry the task: an ARMED task of a scheme that rides, or an open timer."""
            if self.scheme.core:
                return self.scheme.rides and self.c("phase", k["u"], k["id"]) == 1
            return True

        def start_noroom(self, k, r):
            mk = S.MK_ON; S.MK_ON = False
            try:
                return self.start(k, r)
            finally:
                S.MK_ON = mk

        def start_nobook(self, r):
            adm = self.scheme.admit; self.scheme.admit = lambda run, k, r: 0
            try:
                rc = self.start(None, r)
            finally:
                del self.scheme.admit
                assert self.scheme.admit == adm
            if rc == 0:
                p = self.proc[-1]; p["nobook"] = True
                self.n_running -= 1; self.slot_starts[p["start"] // S.SLOT] -= 1   # no slot, no start credit
            return rc

        def depart(self, r, k, how):
            u = r["u"]; self.left.add(u)
            for q in self.reqs.values():                       # the UE's other requests still waiting are withdrawn
                if q is not r and q["u"] == u and q.get("satisfied") is None and "dispatched" not in q:
                    q["withdrawn"] = self.t; q["expires"] = self.t - 1
            p = self.proc[-1]
            if how == "takeover":
                p["outgoing"] = True; k["carried_out"] = self.t   # its holding settles at the release (bench release event)
                return
            # the UE's context goes at the release of the outgoing procedure: priority 0, after the release event and
            # before any timer of that instant
            self.push(p["z"], 0, "sched", dict(fn=lambda run, k=k: run.end_task(k)))

        def end_task(self, k):
            if k is None or k.get("confirmed") is not None or k.get("authorized") is not None or k.get("accept_rc") not in (0, None):
                return                                         # confirmed, or its procedure ran, or refused at o
            u = k["u"]; k["ended_by_leaving"] = self.t
            if self.scheme.core:
                k["leave_rc"] = self.L_.model_leave(self.m, u, k["id"], self.t)
            k["open"] = False
            if self.pending[u] is k:
                self.pending[u] = None
    return ReplayRun


def scheme(name, due, LA):
    if name == "ED-S":
        return S.CoreScheme("ED", 40, search=S.earliest(LA))
    if name == "TC":
        return S.NoReservation("timer", due)
    if name == "TC-ST":
        return S.SpreadTimer(due)
    if name == "WC":
        return S.CoreScheme("WC", due)
    if name == "WC-SB":
        return WSB.CoreBusyPlan("WC", due, S.alternates(LA))
    raise ValueError(name)


# ------------------------------------------------------------------ records
def usable(rec, D):
    """A record is drawn for deadline D when, at W = D - 0.5 s, the sampling steps before the arrival and before the
    first event are at most W/3, and either the UE leaves within the observation or the observation reaches d."""
    W = (D - 500) / 1000.0; lim = W / 3.0
    if rec.get("step_arrival") is not None and rec["step_arrival"] > lim:
        return False
    first = None
    if rec["inside"] and rec["inside"][0][0] <= W:
        first = rec["inside"][0]
    if rec.get("leave") is not None and rec["leave"][0] <= W and (first is None or rec["leave"][0] < first[0]):
        first = rec["leave"]
    if first is not None and first[1] is not None and first[1] > lim:
        return False
    return rec.get("leave") is not None or rec["end"] >= D / 1000.0


REC_DIR = Path(os.environ.get("REPLAY_RECORDS", str(DATA / "records")))
_SIDES = {}


def read_records(ds, cls, N, variant):
    """The records of one data set, class, N and variant, or None when the file is absent (see ../README.md)."""
    name = f"records_{ds}_{cls}_N{N}{'' if variant == 'logged' else '_noreturns'}.jsonl"
    for p in (REC_DIR / (name + ".gz"), REC_DIR / name):
        if p.exists():
            text = gzip.open(p, "rt", encoding="utf-8").read() if p.suffix == ".gz" else p.read_text(encoding="utf-8")
            return [json.loads(l) for l in text.splitlines() if l.strip()]
    return None


def side_map(ds, cls):
    """One side per unit, fixed per data set and class: the data set's units of data/units.csv in name order,
    alternately to training and evaluation (the first to training); the same map at every N and in both variants.
    UCC 5G: the units named in units_referenced.csv, which derive.py writes next to the records it rebuilds.
    SIGCOMM 2022 is split by run (its unit is the file): the runs of the class's N = 1 records in name order."""
    if (ds, cls) not in _SIDES:
        if ds == "sigcomm22":
            units = sorted({r["trace"] for r in read_records(ds, cls, 1, "logged") or []})
        else:
            with open(REC_DIR / "units_referenced.csv" if ds == "ucc5g" else DATA / "units.csv", encoding="utf-8") as fh:
                units = sorted({r["unit"] for r in csv.DictReader(fh) if r["dataset"] == ds and r["class"] == cls})
        _SIDES[(ds, cls)] = {u: ("train" if i % 2 == 0 else "eval") for i, u in enumerate(units)}
    return _SIDES[(ds, cls)]


def unit_of(r):
    return r["trace"] if r["ds"] == "sigcomm22" else r["unit"]


def halves(recs):
    """Training and evaluation halves by the side of each record's unit; also the number of units on each side."""
    if not recs:
        return [], [], 0, 0
    ds, cls = recs[0]["ds"], recs[0]["cls"]
    side = side_map(ds, cls)
    missing = {unit_of(r) for r in recs if unit_of(r) not in side}
    assert not missing, f"units without a side: {sorted(missing)[:3]}"
    tr = [r for r in recs if side[unit_of(r)] == "train"]; ev = [r for r in recs if side[unit_of(r)] == "eval"]
    return tr, ev, len({unit_of(r) for r in tr}), len({unit_of(r) for r in ev})


def pick(pool, seed, i):
    h = int(hashlib.sha256(f"replay:{seed}:{i}".encode()).hexdigest()[:16], 16)
    return pool[random.Random(h).randrange(len(pool))]


def replay_trace(seed, pool, D, K=2, records=None):
    """The base regime's trace of `seed` (keys, service times, background load) with each key's mobility from a
    record drawn with replacement from `pool` (the same record for every scheme)."""
    g = dict(E.BASE, K=K, C=K)
    tr = E.gen2(seed, g)
    keys = []; reqs = []
    for i, k in enumerate(tr["keys"]):
        rec = records[i] if records is not None else pick(pool, seed, i)
        k = dict(k, u=i + 1, out_service=E.service(seed, i, "replay_out", False, False),
                 out_tail=E.rng(seed, i, "replay_out_tail").randrange(20, 81)); o = k["t"]
        lv = rec.get("leave")
        if lv is not None and lv[0] * 1000 <= D:
            k["leave"] = o + int(round(lv[0] * 1000))
        keys.append(k)
        for n, (x, _) in enumerate(rec["inside"]):
            at = o + int(round(x * 1000))
            if at - o > D or (k.get("leave") is not None and at >= k["leave"]):
                break
            reqs.append(dict(id=100000 + 100 * i + n, t=at, u=i + 1, target="BC"[n % 2], expires=at + 2400, eligible=True,
                             f1_service=E.service(seed, i, f"replay_ho_{n}", False, False),
                             tail=E.rng(seed, i, f"replay_tail_{n}").randrange(20, 81), origin_key=k["id"]))
    for r in tr["requests"]:
        if r.get("origin_key") is None:                     # background load: UEs without a refresh
            reqs.append(dict(r, u=100 + r["u"]))
    tr = dict(tr, keys=keys, requests=sorted(reqs, key=lambda r: (r["t"], r["id"])), C_start=K)
    return tr


def summary(run, D):
    m = S.metrics(run, D)
    # time above K and slots over C count only booked procedures, so ordinary outgoing handovers are left out
    allp = run.proc; run.proc = [p for p in allp if not p.get("nobook")]
    _, above, over_c, _ = S.physical(run); run.proc = allp
    m = dict(m, ms_above_K=above, slots_over_C=over_c)
    keys = list(run.keys.values()); reqs = list(run.reqs.values())
    conf = [k for k in keys if k.get("confirmed", INF) <= k["t"] + D]
    out = sum(1 for p in run.proc if p.get("outgoing"))
    # Key classes at t + D: refused at o; confirmed by d (whatever happened to the outgoing request); not confirmed
    # because the outgoing request expired unadmitted by t + D; left without a refresh (task ended at the release of
    # the outgoing procedure by t + D); not confirmed while still here (left_after_d: of these, UEs that left later).
    # out_not_admitted counts expired outgoing requests; conf_after_out, confirmed keys whose request expired.
    oexp = {r["origin_key"]: r["expired_unadmitted"] for r in reqs if r.get("outgoing") and r.get("expired_unadmitted") is not None}
    outcome = collections.Counter(); ended = []; ended_after = []; conf_after_out = 0
    for k in keys:
        dl = k["t"] + D; e = k.get("ended_by_leaving"); eo = k.get("out_not_admitted")
        if k.get("accept_rc") not in (0, None):
            outcome["refused_at_o"] += 1
        elif k.get("confirmed", INF) <= dl:
            outcome["carried_out" if k.get("carried_out") is not None else "dedicated" if k.get("carrier") == "samecell" else "carried_inside"] += 1
            conf_after_out += k["id"] in oexp
        elif eo is not None and eo <= dl:
            outcome["not_confirmed_out_expired"] += 1
        elif e is not None and e <= dl:
            outcome["left_without_refresh"] += 1; ended.append(k)
        else:
            outcome["not_confirmed_here"] += 1
            if e is not None:
                outcome["left_after_d_unconfirmed"] += 1; ended_after.append(k)
            if eo is not None:
                outcome["out_not_admitted_after_d"] += 1
    n_conf = outcome["carried_out"] + outcome["dedicated"] + outcome["carried_inside"]
    if not (outcome["refused_at_o"] + outcome["left_without_refresh"] + n_conf + outcome["not_confirmed_here"]
            + outcome["not_confirmed_out_expired"] == len(keys) and n_conf == m["timely_keys"]):
        raise AssertionError(f"the key classes do not add up: {dict(outcome)}, keys {len(keys)}, timely {m['timely_keys']}")
    live = [r for r in reqs if r.get("withdrawn") is None]
    outs = [r for r in live if r.get("outgoing")]; ins = [r for r in live if not r.get("outgoing")]
    never = lambda rs: sum("dispatched" not in r and r.get("satisfied") is None for r in rs)
    odel = [r["dispatched"] - r["t"] for r in outs if "dispatched" in r]
    all_in = [r for r in reqs if not r.get("outgoing")]; all_out = [r for r in reqs if r.get("outgoing")]
    # tasks that failed (not ended by the UE's leaving or by an expired outgoing request), split by whether they had
    # been authorized, and how many of their UEs then started a handover
    gone = lambda k: k.get("ended_by_leaving") is not None or k.get("out_not_admitted") is not None
    failed = [k for k in keys if run.scheme.core and k.get("final_phase") == 4 and not gone(k)]
    fb = [k for k in failed if k.get("authorized") is None]; fa = [k for k in failed if k.get("authorized") is not None]
    return dict(keys=len(keys), confirmed=m["timely_keys"],
                tasks_failed_before_auth=len(fb), tasks_failed_after_auth=len(fa),
                failed_then_ho_before=sum(k.get("ho_after_fail") is not None for k in fb),
                failed_then_ho_after=sum(k.get("ho_after_fail") is not None for k in fa),
                moved_first=sum(r.get("moved_first") is not None for r in reqs),
                plain_out_unbooked=sum(bool(p.get("nobook")) for p in run.proc), dedicated=m["dedicated"], carried=m["rides"] - out, carried_out=out,
                ended_by_leaving=len(ended), left_after_d=len(ended_after), refused_at_o=outcome["refused_at_o"],
                out_not_admitted=sum(r.get("outgoing", False) and r.get("expired_unadmitted") is not None for r in reqs),
                conf_after_out=conf_after_out, not_confirmed_out_expired=outcome["not_confirmed_out_expired"],
                out_not_admitted_after_d=outcome["out_not_admitted_after_d"],
                accepted_not_confirmed=outcome["not_confirmed_here"], outcome=dict(outcome),
                requests=len(live), withdrawn=len(reqs) - len(live),
                delayed=sum(r.get("refusals", 0) > 0 for r in live), never=never(live),
                in_delayed=sum(r.get("refusals", 0) > 0 for r in ins), in_never=never(ins),
                out_requests=len(outs), out_delayed=sum(r.get("refusals", 0) > 0 for r in outs), out_never=never(outs),
                out_at_once=sum(d == 0 for d in odel), out_after_delay=sum(d > 0 for d in odel), out_delay_sum=sum(odel),
                out_as_takeover=sum(r.get("admitted_as") == "takeover" for r in outs),
                out_as_ordinary=sum(r.get("admitted_as") == "ordinary" for r in outs),
                exp_sum=sum(k["confirmed"] - k["t"] for k in conf), exp_n=len(conf), procedures=m["procedures"],
                exp_list=[k["confirmed"] - k["t"] for k in conf],
                in_all=len(all_in), in_completed=sum(r.get("satisfied") is not None for r in all_in),
                in_withdrawn=sum(r.get("withdrawn") is not None for r in all_in),
                out_all=len(all_out), out_completed=sum(r.get("satisfied") is not None for r in all_out),
                targets_sat=m["satisfied_targets"],
                ms_above_K=m["ms_above_K"], slots_over_C=m["slots_over_C"], overlap=m["per_ue_overlap"], stop=m["stop"],
                leave_rc=dict(collections.Counter(str(k.get("leave_rc")) for k in ended)),
                leave_rc_after_d=dict(collections.Counter(str(k.get("leave_rc")) for k in ended_after)))


def add(acc, s):
    for k, v in s.items():
        if isinstance(v, dict):
            d = acc.setdefault(k, {})
            for kk, vv in v.items():
                d[kk] = d.get(kk, 0) + vv
        elif isinstance(v, list):
            acc.setdefault(k, []).extend(v)
        else:
            acc[k] = acc.get(k, 0) + v
    return acc


def fin(acc):
    acc["mean_conf_ms"] = round(acc["exp_sum"] / acc["exp_n"], 1) if acc.get("exp_n") else None
    xs = sorted(acc.pop("exp_list", []))
    acc["p95_conf_ms"] = xs[round((len(xs) - 1) * .95)] if xs else None
    return acc


def run_one(name, due, tr, D, K, out_mode=0):
    Base, Coord, BRun, RRun = classes(D)
    run = RRun(tr, K, scheme(name, due, D - B_SVC), D, out_mode).execute()
    return summary(run, D)
