#!/usr/bin/env python3
"""Check that the test bench reproduces the stored totals of the trace study exactly.

Totals over the 40 test traces, K = C_start = 2 (timely keys / satisfied targets / physical
procedures / dedicated synchronizations).  Also checks that the held-out trace generator reproduces a stored input
and that the runner with no policy and no search equals the held-out runner run by run.

    python3 selfcheck_harness.py        (exit status 0 only if every check passes)
"""
import json, sys
import harness as H

EXPECT = {  # (law, mode, due): (timely, targets, procedures, dedicated)
    ("bounded", "ED", 40): (2217, 2364, 3738, 2217), ("bounded", "WD", 900): (2338, 2264, 3717, 2338),
    ("bounded", "MR", 900): (2342, 2290, 3757, 2342), ("bounded", "MRF", 900): (2323, 2348, 3808, 2323),
    ("bounded", "WC", 900): (2245, 2364, 3377, 1857), ("bounded", "WC", 1100): (2297, 2364, 3330, 1811),
    ("bounded", "MR", 1500): (2329, 2307, 3749, 2329),
    ("tail", "ED", 40): (1870, 2176, 3259, 1920), ("tail", "WD", 900): (1862, 2074, 3115, 1916),
    ("tail", "MR", 900): (1844, 2102, 3129, 1898), ("tail", "MRF", 900): (1780, 2155, 3137, 1834),
    ("tail", "WC", 900): (1761, 2172, 2828, 1498),
}
so, _ = H.build()
L = H.load(so)
Base, CoordRun = H.make_classes(L)
print("account code built, reopening off")
so2, _ = H.build(reopen=True)
Base2, CoordRun2 = H.make_classes(H.load(so2))
print("account code built, reopening on")
ok = True
for (law, mode, due), exp in EXPECT.items():
    R = Base if law == "bounded" else Base2      # long-tailed rows: reopening on, as in arm reopen_on_K2
    rows = [H.metrics(R(H.trace(law, s), mode, due, 2).execute()) for s in H.TEST_SEEDS]
    t = H.total(rows)
    got = (t["timely_keys"], t["satisfied_targets"], t["procedures"], t["dedicated"])
    print(f"{law:8s} {mode:4s} due {due:5d}: {got}  expected {exp}  {'OK' if got == exp else 'MISMATCH'}")
    ok &= got == exp
# the bounded rows with reopening on
for (law, mode, due), exp in EXPECT.items():
    if law != "bounded":
        continue
    t = H.total([H.metrics(Base2(H.trace(law, s), mode, due, 2).execute()) for s in H.TEST_SEEDS])
    got = (t["timely_keys"], t["satisfied_targets"], t["procedures"], t["dedicated"])
    print(f"reopening on: {law} {mode} {due}: {got}  {'= stored' if got == exp else 'differs from the stored row ' + str(exp)}")
# the generator reproduces a stored input
g = H.generate(8200001, dict(H.LAW_CFG["bounded"]))
pub = H.trace("bounded", 8200001)
same = json.dumps(g, sort_keys=True) == json.dumps(pub, sort_keys=True)
print("generator reproduces the stored input uniform_8200001:", same); ok &= same
# the subclass without policy/search is the held-out runner
for mode, due in (("WC", 900), ("MRF", 900), ("ED", 40)):
    a = [Base(H.trace("bounded", s), mode, due, 2).execute().summary for s in H.TEST_SEEDS[:10]]
    b = [CoordRun(H.trace("bounded", s), mode, due, 2).execute().summary for s in H.TEST_SEEDS[:10]]
    same = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    print(f"subclass == held-out runner ({mode} {due}, 10 traces):", same); ok &= same
# admission with candidate dues, given the single candidate [preferred due], equals the stored installation
# (reopening on; every stored row, all 40 traces; summaries and the admission code of every key)
single = lambda run, k, pref: [pref]
for (law, mode, due) in EXPECT:
    same = True
    for s in H.TEST_SEEDS:
        a = Base2(H.trace(law, s), mode, due, 2).execute()
        b = CoordRun2(H.trace(law, s), mode, due, 2, search=single).execute()
        same &= a.summary == b.summary
        same &= [(k["accept_rc"], k.get("due"), k.get("confirmed")) for k in a.keys.values()] == \
                [(k["accept_rc"], k.get("due"), k.get("confirmed")) for k in b.keys.values()]
    print(f"search with one candidate == stored installation ({law} {mode} {due}, 40 traces):", same); ok &= same
print("SELFCHECK", "PASSED" if ok else "FAILED")
sys.exit(0 if ok else 1)
