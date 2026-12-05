#!/usr/bin/env python3
"""Self-check of the trace bench.  Linux: python3 -B selfcheck_schemes.py   (exit 0 only if every check passes)

1. The generator (experiments.gen2) reproduces the stored traces (R0 and R1, test and training).
2. S0 (= ED-S) and S4 (= WC at the tuned due time) on the bench's runner reproduce the stored totals
   (the table of ED-S and the waiting modes, bounded service times): timely keys / satisfied targets / procedures /
   dedicated synchronizations, on R0 and R1.
3. BRun driven by CoreScheme (the held-out runner's decisions on the account core) reproduces the same totals.
4. The deadline variants of the bridge (D = 1600, 2100) build; each replaces exactly the two task-deadline
   expressions of bridge.c and bridge_coord_additions.c (asserted in schemes.build).  D = 3100 uses the study's
   own build.
"""
import json, sys
import schemes as S

H, E = S.H, S.E
PUB = {  # (regime, scheme): (timely, targets, procedures, dedicated)
    ("R0_bounded", "ED-S"): (2333, 2364, 3853, 2333),
    ("R0_bounded", "WC@1100"): (2297, 2364, 3330, 1811),
    ("R0_bounded", "WC@900"): (2245, 2364, 3377, 1857),
    ("R0_bounded", "ED@40"): (2217, 2364, 3738, 2217),
    ("R1_tail", "ED-S"): (1938, 2170, 3319, 1989),
    ("R1_tail", "WC@2300"): (1964, 2194, 2593, 1253),
    ("R1_tail", "WC@900"): (1761, 2172, 2828, 1498),
}
ok = True
n = 0
for law, regime in (("bounded", "R0_bounded"), ("tail", "R1_tail")):
    for setname, seeds in (("test", H.TEST_SEEDS), ("training", H.TRAIN_SEEDS)):
        for sd in seeds:
            same = json.dumps(E.gen2(sd, E.REGIMES[regime]), sort_keys=True) == json.dumps(H.trace(law, sd, setname), sort_keys=True)
            ok &= same; n += same
print(f"1. gen2 reproduces {n} of 120 stored traces")

so, _ = S.build(3100)
L = H.load(so)
Base, Coord, BRun = S.make_classes(L)
print("account code built, reopening on")


def tup(rows):
    return tuple(sum(r[f] for r in rows) for f in ("timely_keys", "satisfied_targets", "procedures", "dedicated"))


for (regime, name), exp in PUB.items():
    g = E.REGIMES[regime]; K = g["K"]
    a = []; b = []
    for sd in H.TEST_SEEDS:
        tr = E.gen2(sd, g)
        if name == "ED-S":
            r1 = Coord(tr, "ED", 40, K, search=S.earliest(2600)); sch = S.CoreScheme("ED", 40, S.earliest(2600))
        else:
            mode, due = name.split("@"); due = int(due)
            r1 = Coord(tr, mode, due, K); sch = S.CoreScheme(mode, due)
        a.append(S.metrics(r1.execute()))
        b.append(S.metrics(BRun(E.gen2(sd, g), K, sch).execute()))
    ta, tb = tup(a), tup(b)
    print(f"2/3. {regime:22s} {name:8s} stored {exp}  bench runner {ta} {'OK' if ta == exp else 'MISMATCH'}"
          f"  BRun+CoreScheme {tb} {'OK' if tb == exp else 'MISMATCH'}")
    ok &= ta == exp and tb == exp
for regime, due in (("R0_bounded", 1100), ("R0_bounded", 900), ("R1_tail", 2300), ("R1_tail", 900)):
    g = E.REGIMES[regime]; K = g["K"]
    a = tup([S.metrics(Coord(E.gen2(sd, g), "WC", due, K).execute()) for sd in H.TEST_SEEDS])
    b = tup([S.metrics(BRun(E.gen2(sd, g), K, S.Reserving(due, **S.S3_AS_WC)).execute()) for sd in H.TEST_SEEDS])
    print(f"info: {regime:22s} WC@{due} on the account core {a}  S3 calendar with WC's switches {b}  {'equal' if a == b else 'differs'}")
for D in (1600, 2100):
    so_d, _ = S.build(D)
    print(f"4. deadline variant D={D} built: {so_d}")
print("SELFCHECK", "PASSED" if ok else "FAILED")
sys.exit(0 if ok else 1)
