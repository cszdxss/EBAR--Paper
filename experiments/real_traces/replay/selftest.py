#!/usr/bin/env python3
"""Self-test of the replay on hand-made records with the outcome stated in advance, the check that the enlarged
record tables do not change the base regime, the fixed sides of the units, and the determinism of two cells across
interpreters with different string-hash seeds.  Prints one line per check; exit 1 on any failure.
  python3 -B selftest.py"""
import json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def child():
    """One Vienna replay cell (N = 7, K = 2, D = 15 s, latest start, TC and WC-SB, evaluated configuration) and one
    OpenIreland cell (D = 15 s, K = 2, WC-SB at the latest start, recorded order, evaluation files), as JSON."""
    import replay as R
    import run_replay as RR
    import openireland as OI
    D, K = 15000, 2
    out = {}
    RR.init("on")
    P = RR.pools(("vienna_lte", "vehicle", 7, "logged", D))
    for f in ("TC", "WC-SB"):
        out[f"vienna|{f}"] = RR.tot(f, R.CR.latest(D), P["eval"], R.H.TEST_SEEDS, D, K)
    OI.G["groups"] = OI.groups(OI.events())
    out["openireland|WC-SB"] = OI.run_set((OI.EVAL_FILES, D, K, "WC-SB", R.CR.latest(D), False))[1]
    print(json.dumps(out, sort_keys=True))


if len(sys.argv) > 1 and sys.argv[1] == "child":
    child(); sys.exit(0)

import replay as R  # noqa: E402

S, E, H = R.S, R.E, R.H
D = 3100; LAT = D - 500 - 20
L = []; fails = 0


def check(name, cond, detail):
    global fails
    fails += not cond
    L.append(f"{'PASS' if cond else 'FAIL'} {name}: {detail}")


def key(i, t, leave=None):
    k = dict(id=i, t=t, u=i, sc_service=200, tail=50, jitter=0, out_service=250, out_tail=50)
    if leave is not None:
        k["leave"] = leave
    return k


def req(i, u, at):
    return dict(id=1000 + i, t=at, u=u, target="B", expires=at + 2400, eligible=True, f1_service=250, tail=50, origin_key=u)


def trace(keys, reqs, K=2):
    return dict(seed=1, config={}, C_start=K, keys=keys, requests=reqs)


def run(name, tr, K=2, due=LAT, mode=0):
    return R.run_one(name, due, tr, D, K, mode)


FORMS = ["ED-S", "TC", "TC-ST", "WC", "WC-SB"]
# 1. a handover inside the CU at 0.5 s, before the planned start: the waiting schemes carry the refresh; ED-S executes
#    a dedicated refresh at 40 ms and the handover is an ordinary one
for f in FORMS:
    s = run(f, trace([key(1, 100)], [req(1, 1, 600)]))
    exp = (1, 1, 0) if f == "ED-S" else (1, 0, 1)
    check(f"handover inside the CU before the planned start, {f}", (s["confirmed"], s["dedicated"], s["carried"]) == exp,
          f"confirmed/dedicated/carried {s['confirmed']}/{s['dedicated']}/{s['carried']}, expected {exp}")
# 2. the UE leaves at 1.0 s with nothing before (the outgoing handover goes as an ordinary one): every scheme except
#    ED-S ends the task by leaving, without an account stop; ED-S confirms the key before 1.0 s
for f in FORMS:
    s = run(f, trace([key(1, 100, leave=1100)], []))
    exp = (1, 1, 0) if f == "ED-S" else (0, 0, 1)
    check(f"the UE leaves at 1.0 s without the takeover, {f}", (s["confirmed"], s["dedicated"], s["ended_by_leaving"]) == exp and s["stop"] == 0,
          f"confirmed/dedicated/ended by leaving {s['confirmed']}/{s['dedicated']}/{s['ended_by_leaving']}, stop {s['stop']}, expected {exp}, no stop")
# the same with the takeover: the waiting schemes carry the refresh out and confirm it; ED-S as before
for f in FORMS:
    s = run(f, trace([key(1, 100, leave=1100)], []), mode=2)
    exp = (1, 1, 0, 0) if f == "ED-S" else (1, 0, 1, 0)
    got = (s["confirmed"], s["dedicated"], s["carried_out"], s["ended_by_leaving"])
    check(f"the UE leaves at 1.0 s with the takeover, {f}", got == exp and s["stop"] == 0, f"confirmed/dedicated/carried out/ended {got}, expected {exp}")
# K = 1, another UE executes a handover 1050..1350 (+ tail 50) when UE 1 asks to leave at 1100: refused for capacity,
# retried every 100 ms, admitted at 1400 as a takeover while the task is ARMED
for f in ("TC", "WC", "WC-SB"):
    s = R.run_one(f, LAT, trace([key(1, 100, leave=1100), key(2, 1000)], [req(2, 2, 1050)], K=1), D, 1, 2)
    got = (s["carried_out"], s["out_as_takeover"], s["out_after_delay"], s["out_delay_sum"], s["ended_by_leaving"], s["confirmed"])
    check(f"outgoing takeover refused for capacity, then admitted, {f}", got == (1, 1, 1, 300, 0, 2),
          f"carried out / takeover / after delay / delay ms / ended / confirmed {got}, expected (1, 1, 1, 300, 0, 2)")
# the same without the takeover: the ordinary outgoing handover takes no slot and is dispatched at once
for f in ("TC", "WC"):
    s = R.run_one(f, LAT, trace([key(1, 100, leave=1100), key(2, 1000)], [req(2, 2, 1050)], K=1), D, 1, 0)
    got = (s["out_as_ordinary"], s["out_after_delay"], s["out_delay_sum"], s["ended_by_leaving"])
    check(f"ordinary outgoing handover takes no slot, {f}", got == (1, 0, 0, 1), f"ordinary / after delay / delay ms / ended {got}, expected (1, 0, 0, 1)")
# the leave request comes at 2.9 s, while the dedicated refresh (2680..2930, + tail 50 = 2980) executes: refused while
# the UE is busy, admitted as an ordinary handover at 3000; the key is confirmed by the dedicated refresh
for f in ("TC", "WC", "WC-SB"):
    s = R.run_one(f, LAT, trace([key(1, 100, leave=2900)], []), D, 2, 2)
    got = (s["outcome"].get("dedicated", 0), s["out_as_ordinary"], s["out_delay_sum"], s["carried_out"])
    check(f"outgoing request during the dedicated refresh, {f}", got == (1, 1, 100, 0), f"dedicated / ordinary / delay ms / carried out {got}, expected (1, 1, 100, 0)")
# K = 1, another UE holds the only permit from 1050 for 3 s; UE 1's takeover is refused while its timer is open, and
# once the timer has failed the UE leaves at once as an ordinary handover
long = dict(req(2, 2, 1050), f1_service=3000)
s = R.run_one("TC", LAT, trace([key(1, 100, leave=1100), key(2, 1000)], [long], K=1), D, 1, 2)
check("timer that cannot start, then an ordinary outgoing handover, TC", (s["out_never"], s["ended_by_leaving"], s["out_as_takeover"], s["confirmed"]) == (0, 1, 0, 1),
      f"out never / ended / as takeover / confirmed (key 2, carried by its own request) {(s['out_never'], s['ended_by_leaving'], s['out_as_takeover'], s['confirmed'])}, expected (0, 1, 0, 1)")
# takeover switched off: WC, leave request at 1100 while the task is ARMED: refused until the dedicated refresh
# (2680..2880, released 2930) has confirmed the key; admitted as ordinary at 3000 (delay 1900 ms)
s = R.run_one("WC", LAT, trace([key(1, 100, leave=1100)], []), D, 2, 1)
got = (s["outcome"].get("dedicated", 0), s["out_as_ordinary"], s["out_delay_sum"], s["ended_by_leaving"])
check("takeover switched off: the outgoing handover waits for the refresh, WC", got == (1, 1, 1900, 0), f"dedicated / ordinary / delay ms / ended {got}, expected (1, 1, 1900, 0)")
# classification at t + D: key at 100 (d = 3200), K = 1; another UE executes 2550..2950 (+ tail 50), so the timer cannot
# start by its latest start; the UE's outgoing request at 3050 is admitted at once and released at 3350, after d
blocker = dict(id=5000, t=2550, u=50, target="B", expires=2550 + 2400, eligible=True, f1_service=400, tail=50, origin_key=None)
s = R.run_one("TC", LAT, trace([key(1, 100, leave=3050)], [blocker], K=1), D, 1, 0)
got = (s["outcome"].get("not_confirmed_here", 0), s["ended_by_leaving"], s["left_after_d"])
check("key classed at its deadline", got == (1, 0, 1), f"not confirmed at d / left by d / left after d {got}, expected (1, 0, 1)")
D2 = 15000; LAT2 = D2 - 520
# takeover switched off, D = 15 s, the UE leaves at 1.0 s: the outgoing request is refused while ARMED and expires
# unadmitted at 3,500 ms; the task, not yet started, ends there and no dedicated refresh follows
for f in ("WC", "WC-SB"):
    s = R.run_one(f, LAT2, trace([key(1, 100, leave=1100)], []), D2, 2, 1)
    got = (s["out_not_admitted"], s["not_confirmed_out_expired"], s["confirmed"], s["conf_after_out"], s["dedicated"], s["ended_by_leaving"])
    check(f"outgoing request expires unadmitted, {f}", got == (1, 1, 0, 0, 0, 0),
          f"requests not admitted / not confirmed (expired) / confirmed / confirmed with expired request / dedicated / left {got}, expected (1, 1, 0, 0, 0, 0)")
# a dedicated procedure already running at the expiry (start 3,450, released 3,650) confirms the key
for f in ("WC", "WC-SB"):
    s = R.run_one(f, 3350, trace([key(1, 100, leave=1100)], []), D2, 2, 1)
    got = (s["out_not_admitted"], s["not_confirmed_out_expired"], s["confirmed"], s["conf_after_out"], s["dedicated"])
    check(f"procedure running at the expiry confirms the key, {f}", got == (1, 0, 1, 1, 1),
          f"requests not admitted / not confirmed (expired) / confirmed / confirmed with expired request / dedicated {got}, expected (1, 0, 1, 1, 1)")
# a planned start on the expiry instant (3,500) is refused (the expiry runs first)
s = R.run_one("WC", 3400, trace([key(1, 100, leave=1100)], []), D2, 2, 1)
got = (s["not_confirmed_out_expired"], s["confirmed"], s["dedicated"])
check("planned start on the expiry instant, WC", got == (1, 0, 0), f"not confirmed (expired) / confirmed / dedicated {got}, expected (1, 0, 0)")
s = R.run_one("WC", LAT2, trace([key(1, 100, leave=1100)], []), D2, 2, 0)
check("the same record with an ordinary outgoing handover, WC", (s["ended_by_leaving"], s["out_not_admitted"], s["not_confirmed_out_expired"]) == (1, 0, 0),
      f"left / requests not admitted / not confirmed (expired) {(s['ended_by_leaving'], s['out_not_admitted'], s['not_confirmed_out_expired'])}, expected (1, 0, 0)")
# evaluated configuration, ED-S (a task that does not ride), the UE leaves at 120 ms, before the dedicated start at 140:
# refused while the task is live, ordinary after the confirmation
Base2, Coord2, BRun2, RRun2 = R.classes(D)
rr = RRun2(trace([key(1, 100, leave=120)], []), 2, R.scheme("ED-S", None, D - 500), D, 2).execute()
s = R.summary(rr, D); o = [q for q in rr.reqs.values() if q.get("outgoing")][0]
got = (s["confirmed"], s["dedicated"], s["ended_by_leaving"], o.get("admitted_as"), o.get("dispatched"))
check("outgoing request of ED-S while its task is live", got == (1, 1, 0, "ordinary", 420), f"confirmed / dedicated / left / admitted as / at {got}, expected (1, 1, 0, 'ordinary', 420)")
# WC, K = 2, two other keys reserved at 2,580 and the UE (key at 2,000) leaving at 2,100: the takeover is refused for
# capacity, the re-planning module is not asked, the request is retried and takes the refresh over at 2,900
rr = RRun2(trace([key(2, 0), key(3, 0), key(1, 2000, leave=2100)], []), 2, R.scheme("WC", LAT, D - 500), D, 2).execute()
s = R.summary(rr, D); o = [q for q in rr.reqs.values() if q.get("outgoing")][0]
got = (bool(rr.mkstat.get("refused_ride")), o.get("admitted_as"), o.get("dispatched"), s["confirmed"])
check("outgoing takeover without re-planning, WC", got == (False, "takeover", 2900, 3), f"re-planning asked / admitted as / at / confirmed {got}, expected (False, 'takeover', 2900, 3)")
# an ordinary outgoing handover of a UE without a live task is not booked: ED-S, K = 1, key 1 confirmed at 340, its UE
# leaves at 450 while key 2's reservation holds the permit: dispatched at 450 at once
for mode in (1, 2):
    rr = RRun2(trace([key(1, 100, leave=450), key(2, 200)], [], K=1), 1, R.scheme("ED-S", None, D - 500), D, mode).execute()
    s = R.summary(rr, D); o = [q for q in rr.reqs.values() if q.get("outgoing")][0]
    got = (o.get("dispatched"), o.get("attempts"), s["plain_out_unbooked"], s["ms_above_K"])
    check(f"ordinary outgoing handover not booked, ED-S, out_mode {mode}", got == (450, 1, 1, 0), f"dispatched / attempts / unbooked / ms above K {got}, expected (450, 1, 1, 0)")
# the same for the timers: TC, K = 1, planned start o + 300; key 1's UE (no live task) leaves at 750 while key 2's
# refresh (700..950) holds the only slot: it goes at once
rr = RRun2(trace([key(1, 100, leave=750), key(2, 400)], [], K=1), 1, R.scheme("TC", 300, D - 500), D, 2).execute()
s = R.summary(rr, D); o = [q for q in rr.reqs.values() if q.get("outgoing")][0]
got = (o.get("dispatched"), o.get("attempts"), s["plain_out_unbooked"])
check("ordinary outgoing handover not booked, TC", got == (750, 1, 1) and s["confirmed"] == 2, f"dispatched / attempts / unbooked {got}, confirmed {s['confirmed']}, expected (750, 1, 1) and 2")
# moving first: WC, K = 1, key 2 reserved at 2,580, key 1 (o = 900, planned start 3,480) asks for a handover inside the
# CU whose takeover is refused for capacity; at 2,000 the move is asked (and refused by the account); at 2,700 it is
# refused as near the planned start; with EBAR_MF=0 it is not asked


def rq(i, u, at):
    return dict(id=100000 + 100 * (u - 1) + i, t=at, u=u, target="B", expires=at + 2400, eligible=True, f1_service=250, tail=50, origin_key=u)


mf0 = S.MF_ON
for mf, at, exp in ((True, 2000, "relocation_core"), (True, 2700, "relocation_near_due"), (False, 2000, None)):
    S.MF_ON = mf
    rr = RRun2(trace([key(2, 0), key(1, 900)], [rq(0, 1, at)], K=1), 1, R.scheme("WC", LAT, D - 500), D, 2).execute()
    q = [x for x in rr.reqs.values() if x["id"] >= 100000][0]
    first = sorted(q.get("mf_reasons", {}))
    got = None if not first else next((x for x in first if exp and x.startswith(exp)), first[0])
    ok = (not first) if exp is None else (got is not None and got.startswith(exp))
    check(f"moving first {'on' if mf else 'off'}, request at {at}", ok and (q.get("ride_refusals") or 0) > 0,
          f"refused moves {dict(q.get('mf_reasons', {}))}, refused takeovers {q.get('ride_refusals')}, expected {exp}")
S.MF_ON = mf0
# the side of every unit is the same in every record file of a data set and class (the files present)
import run_replay as RR  # noqa: E402
bad = 0; nunits = 0; nfiles = 0
for ds, cls in RR.DSETS:
    for N in ((1,) if ds == "sigcomm22" else (1, 3, 7, 19)):
        for v in RR.VARIANTS:
            recs = R.read_records(ds, cls, N, v)
            if recs is None:
                continue
            sm = R.side_map(ds, cls); nfiles += 1
            tr, ev, _, _ = R.halves(recs)
            bad += sum(sm[R.unit_of(r)] != "train" for r in tr) + sum(sm[R.unit_of(r)] != "eval" for r in ev)
            nunits += len({R.unit_of(r) for r in recs})
check("one side per unit", bad == 0 and nunits > 0, f"{bad} records on a side other than their unit's ({nfiles} record files, {nunits} unit appearances)")
# K = 1, another UE holds the only permit 650..3700; the UE's record requests at 300, 700 and 3300: none is completed
# without its own procedure
for f in ("TC", "WC", "WC-SB"):
    reqs = [dict(req(0, 1, 300), id=100000), dict(req(0, 1, 700), id=100001), dict(req(0, 1, 3300), id=100002),
            dict(id=5000, t=650, u=50, target="B", expires=650 + 2400, eligible=True, f1_service=3000, tail=50, origin_key=None)]
    rr = RRun2(trace([key(1, 100)], reqs, K=1), 1, R.scheme(f, LAT, D - 500), D, 0).execute()
    own = {p["request"] for p in rr.proc if p["request"] is not None}
    free = sum(1 for r in rr.reqs.values() if 100000 <= r["id"] < 200000 and r.get("satisfied") is not None and r["id"] not in own)
    check(f"no request completed without its own procedure, {f}", free == 0, f"record requests completed without their own procedure: {free}, expected 0")
# planned start on the release instant of the UE's own outgoing procedure (600..900): the task ends first
for f in ("TC", "WC", "WC-SB", "TC-ST"):
    s = R.run_one(f, 800, trace([key(1, 100, leave=600)], []), D, 2, 0)
    check(f"task ends before a timer of the same instant, {f}", (s["confirmed"], s["dedicated"], s["ended_by_leaving"]) == (0, 0, 1),
          f"confirmed / dedicated / left {(s['confirmed'], s['dedicated'], s['ended_by_leaving'])}, expected (0, 0, 1)")
# K = 1, UE 1 (key at 500, planned start 3080) leaves at 600 (ordinary handover 600..900, + tail 50); UE 2's key arrives
# at 650 with planned start 3230, within one occupancy of UE 1's: refused at o, because UE 1's reservation lasts until
# its outgoing procedure is released (950)
s = R.summary(RRun2(trace([key(1, 500, leave=600), key(2, 650)], [], K=1), 1, R.scheme("WC", LAT, D - 500), D, 0).execute(), D)
check("reservation of a leaving UE held until its outgoing procedure is released", s["refused_at_o"] == 1, f"UE 2 refused at o: {s['refused_at_o']}, expected 1")
# the reservation of a UE that left is released at the release of its outgoing procedure: key 2, arriving at 1000,
# overlaps key 1's planned start and is accepted; without the leave it is refused
s = run("WC", trace([key(1, 500, leave=600), key(2, 1000)], [], K=1), K=1)
check("reservation released after the UE left, WC", (s["refused_at_o"], s["confirmed"], s["ended_by_leaving"]) == (0, 1, 1),
      f"refused at o / confirmed / ended {s['refused_at_o']}/{s['confirmed']}/{s['ended_by_leaving']}, expected 0/1/1")
s = run("WC", trace([key(1, 500), key(2, 1000)], [], K=1), K=1)
check("the same without the leave, WC", s["refused_at_o"] == 1, f"refused at o {s['refused_at_o']}, expected 1 (key 1's reservation holds)")
# nothing until the end of the observation: every scheme executes one dedicated refresh and confirms the key
for f in FORMS:
    s = run(f, trace([key(1, 100)], []))
    check(f"no event, {f}", (s["confirmed"], s["dedicated"], s["carried"]) == (1, 1, 0), f"{s['confirmed']}/{s['dedicated']}/{s['carried']}, expected 1/1/0")
# a handover at 2.9 s, after the latest authorization: no scheme carries the refresh
for f in FORMS:
    s = run(f, trace([key(1, 100)], [req(1, 1, 2900)]))
    check(f"handover after the latest authorization, {f}", (s["confirmed"], s["dedicated"], s["carried"]) == (1, 1, 0), f"{s['confirmed']}/{s['dedicated']}/{s['carried']}, expected 1/1/0")
# an observation that ends at 2.0 s without an event is not drawn for D = 3.1 s
rec = dict(inside=[], leave=None, end=2.0, step_arrival=0.5)
check("short observation not drawn", not R.usable(rec, D) and R.usable(dict(rec, end=3.2), D), "end 2.0 s excluded for D 3.1 s, end 3.2 s used")
# TC-ST: three keys arriving 10 ms apart, K = 2, planned start latest: the third is moved to the first candidate at
# least 820 ms away from both, 2580 - 900 ms after its arrival
r = RRun2(trace([key(1, 100), key(2, 110), key(3, 120)], [], K=2), 2, R.scheme("TC-ST", LAT, D - 500), D)
r.execute()
starts = [r.keys[i]["tcst_start"] - r.keys[i]["t"] for i in (1, 2, 3)]
check("TC-ST staggering", starts == [LAT, LAT, LAT - 900], f"start offsets {starts}, expected {[LAT, LAT, LAT - 900]}")
# the enlarged record tables do not change the base regime (generator traces, no record), test seeds
same = 0; tot = 0
C32 = R.classes(D, big=False); C128 = R.classes(D, big=True)
for f in FORMS:
    for due in (1100, LAT):
        for sd in H.TEST_SEEDS:
            a = S.metrics(C32[2](E.gen2(sd, E.BASE), 2, R.scheme(f, due, D - 500), D).execute(), D)
            b = S.metrics(C128[2](E.gen2(sd, E.BASE), 2, R.scheme(f, due, D - 500), D).execute(), D)
            tot += 1; same += R.CM.comparable(a) == R.CM.comparable(b)
check("record tables of 32 and 128 records", same == tot, f"{same} of {tot} (scheme, start, trace) runs identical")


# determinism: the two cells of child() in interpreters with PYTHONHASHSEED 1 and 2
def flat(x, p=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flat(v, f"{p}/{k}")
    else:
        yield p, x


res = []
for seed in ("1", "2"):
    q = subprocess.run([sys.executable, "-B", str(HERE / "selftest.py"), "child"], env=dict(os.environ, PYTHONHASHSEED=seed),
                       capture_output=True, text=True, cwd=HERE)
    assert q.returncode == 0, q.stderr[-2000:]
    res.append(dict(flat(json.loads(q.stdout.strip().splitlines()[-1]))))
diff = [k for k in set(res[0]) | set(res[1]) if res[0].get(k) != res[1].get(k)]
check("determinism across string-hash seeds", len(res[0]) > 0 and not diff, f"{len(res[0])} fields compared, {len(diff)} differ")
L += ["", f"{fails} failures of {len(L)} checks"]
print("\n".join(L))
sys.exit(1 if fails else 0)
