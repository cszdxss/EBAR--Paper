"""Step 0 (before any seeded run): directed tests of the MR-flex implementation.

Part A drives model_mrf_admit / model_mr_search directly on hand-built cells (guard 20 ms,
slot 450 ms, task envelope 800 ms, J 20 ms, d = o + 3100, B_svc 500) and checks hand-derived
expectations: the due' chosen, the cell after admission, and that every refusal leaves the
cell untouched.  Part B runs the executor (Run_mrflex.py) on hand-built deterministic traces
(no generator, no seed) and checks one fully hand-derived trace plus structural invariants.
No generator seed is used anywhere in this script.
"""
import json, time, collections
from common import ROOT, OUT as RUNOUT, write, log, bridge_source, build, load, load_run_class, roundtrip

OUT = RUNOUT / 'selfcheck'
OUT.mkdir(parents=True, exist_ok=True)
so = build(bridge_source(1), 'bridge_directed_1')
L = load(so)
DL = {0: 'OK', 1: 'DUPLICATE', 2: 'BAD_ID', 3: 'BAD_TIME', 4: 'BAD_VERSION', 5: 'CAPACITY', 6: 'BAD_PLAN', 7: 'FROZEN',
      8: 'BUSY', 9: 'NOT_DUE', 10: 'BROKEN'}
results = []


def check(name, cond, **facts):
    results.append(dict(name=name, passed=bool(cond), **facts))


def snap(m, ids):
    return dict(version=L.model_mrf_version(m), count=L.model_mrf_count(m), ord_count=L.model_mrf_ord_count(m),
                dues={f'{u}/{op}': L.model_due(m, u, op) for u, op in ids})


def cell(K, C, installs):
    m = L.model_new(K, C)
    for u, op, t, due in installs:
        rc = L.model_install(m, u, op, t, due)
        assert rc == 0, (u, op, t, due, rc)
    return m


def admit_case(name, K, C, installs, u, op, now, expect, books=(), mr_rule=None, expect_first_rc=None, expect_book_rc=None,
               expect_iterations=None):
    m = L.model_new(K, C)
    for bu, bop, bt in books:
        assert L.model_book(m, bu, bop, bt) == 0
    for iu, iop, it, idue in installs:
        rc = L.model_install(m, iu, iop, it, idue)
        assert rc == 0, (name, iu, iop, rc)
    ids = [(iu, iop) for iu, iop, _, _ in installs]
    before = snap(m, ids)
    old_due = L.model_due(m, u, op)
    probe = L.model_mrf_mr_rule_probe(m, u, op, 2000001, now, 800)
    after_probe = snap(m, ids)
    got = L.model_mrf_admit(m, u, op, 2000001, now, 800)
    it = L.model_mrf_last_iterations(m); iok = L.model_mrf_last_install_ok(m)
    frc = L.model_mrf_first_install_rc(m); brc = L.model_mrf_last_book_rc(m)
    after = snap(m, ids)
    facts = dict(K=K, C=C, now=now, old_due=old_due, expected_due=expect, got_due=got, iterations=it, install_ok=iok,
                 first_install_rc=DL.get(frc, frc), last_book_rc=DL.get(brc, brc), mr_rule_probe=probe, before=before, after=after)
    ok = got == expect and after_probe == before
    if mr_rule is not None:
        ok &= probe == mr_rule
    if expect_first_rc is not None:
        ok &= frc == expect_first_rc
    if expect_book_rc is not None:
        ok &= brc == expect_book_rc
    if expect_iterations is not None:
        ok &= it == expect_iterations
    if got:
        # replacement: only this task's due changed, movement booked, two version bumps
        others_same = all(after['dues'][k] == before['dues'][k] for k in before['dues'] if k != f'{u}/{op}')
        ok &= after['dues'][f'{u}/{op}'] == got and others_same and after['count'] == before['count'] \
              and after['ord_count'] == before['ord_count'] + 1 and after['version'] == before['version'] + 2 \
              and L.model_ord_state(m, u, 2000001) == 1
    else:
        ok &= after == before and L.model_ord_state(m, u, 2000001) == -1   # refusal: cell untouched
    check(name, ok, **facts)
    return m


# ---------------------------------------------------------------- Part A: the C admission
# A1: the motivating case.  Due 900 accepted at 0; request at 500: MR's envelope (500+800)
# ends after the due, so MR refuses; MR-flex places the refresh at the earliest candidate
# 500+800+2*20 = 1340.
admit_case('A1_mr_constraint_K2C2', 2, 2, [(1, 1, 0, 900)], 1, 1, 500, 1340, mr_rule=0)
# A2: same at K=C=1: the movement [500,1300) overlaps the task's OWN old reservation
# [900,1720); only the own reservation is excluded, so MR-flex admits.
admit_case('A2_own_reservation_excluded_K1C1', 1, 1, [(1, 1, 0, 900)], 1, 1, 500, 1340, mr_rule=0)
# A3: another UE's reservation [1000,1820) at K=1: every due' in [890,1819] overlaps it,
# so the first feasible replacement is 1820 (931 candidates examined).
admit_case('A3_other_reservation_K1C1', 1, 1, [(1, 1, 0, 100), (2, 2, 0, 1000)], 1, 1, 50, 1820, expect_iterations=931)
# A4: the task's own due is inside the guard zone (100 <= 85+20): the production install
# refuses to move it (DL_FROZEN) for every candidate -> flex_no_plan, cell untouched.
admit_case('A4_running_task', 2, 2, [(1, 1, 0, 100)], 1, 1, 85, 0, expect_first_rc=7)
# A5: K=1 with another UE's movement physically in flight: every replacement installs, but
# the movement booking is refused DL_BUSY -> flex_no_plan, cell untouched.
admit_case('A5_movement_refused_busy_K1', 1, 2, [(1, 1, 0, 900)], 1, 1, 100, 0, books=[(2, 1000001, 0)],
           expect_book_rc=8, expect_iterations=2580 - 940 + 1)
# A6: the old due (2580) is later than the earliest candidate: MR-flex takes the first
# feasible due' (940), i.e. it moves the fallback EARLIER at admission; MR's rule admits too.
admit_case('A6_earlier_than_old_due', 2, 2, [(1, 1, 0, 2580)], 1, 1, 100, 940, mr_rule=1)
# A7: no candidate window: now+840 > o+2580.
admit_case('A7_no_window', 2, 2, [(1, 1, 0, 2580)], 1, 1, 1800, 0, expect_iterations=0)
# A8: another UE's reservation is not moved: u2 due 1500 stays; u1 due' 1340 (K=2, C=2).
admit_case('A8_others_unchanged_K2C2', 2, 2, [(1, 1, 0, 900), (2, 2, 10, 1500)], 1, 1, 500, 1340)
# A9: start credit C=1: u2's start window lies in slot 3 [1350,1800); u1's window
# [d, d+20] may not touch slot 3, so the first feasible due' is 1800.
admit_case('A9_start_credit_C1', 2, 1, [(1, 1, 0, 900), (2, 2, 0, 1350)], 1, 1, 500, 1800)
# A10: MR's rule admits (50+800 <= 900) and so does MR-flex, at 890 (10 ms earlier).
admit_case('A10_both_admit', 2, 2, [(1, 1, 0, 900)], 1, 1, 50, 890, mr_rule=1)
# A11: the first re-plan after arrival is MR's unchanged search, bounded by due' (1340):
# after the movement's release at 900, the search starts at 940 and advances to 940.
m = admit_case('A11_setup', 2, 2, [(1, 1, 0, 900)], 1, 1, 500, 1340)
rel = L.model_ord_release(m, 1, 2000001, 900)
new = L.model_mr_search(m, 1, 1, 900)
check('A11_requalification_search_bounded_by_due_prime', rel == 0 and L.model_ord_state(m, 1, 2000001) == 2 and new == 940
      and L.model_due(m, 1, 1) == 940, release_rc=rel, search_result=new, iterations=L.model_mr_last_iterations(m))
# A12: the search bound is due', not the old due.  Old due 900 lies before the release at
# 1250, so a search bounded by the old due would examine nothing; bounded by due' = 1340 it
# examines [1290, 1340) and advances to 1290.  (u2's install at 850 is refused by the
# in-flight movement at K=1 and leaves only a never-admitted tombstone.)  u2's due 900 lies
# outside its own guard zone (900 > 850+20), so the refusal is DL_CAPACITY, not DL_FROZEN.
m = L.model_new(1, 2)
assert L.model_install(m, 1, 1, 0, 900) == 0
got = L.model_mrf_admit(m, 1, 1, 2000001, 500, 800)          # due' = 1340
rc2 = L.model_install(m, 2, 2, 850, 900)                      # u2 [900,1720) at K=1 -> refused (movement [500,1300))
rel = L.model_ord_release(m, 1, 2000001, 1250)
new = L.model_mr_search(m, 1, 1, 1250)                        # candidates 1290..1339, all < 1340
check('A12_search_bounded_by_due_prime_not_old_due', got == 1340 and rc2 == 5 and rel == 0 and new == 1290
      and L.model_due(m, 1, 1) == 1290 and L.model_mr_last_iterations(m) == 1,
      admit=got, other_install_rc=DL.get(rc2, rc2), search_result=new, final_due=L.model_due(m, 1, 1),
      iterations=L.model_mr_last_iterations(m))

# ---------------------------------------------------------------- Part B: executor
Run = load_run_class(ROOT / 'scripts/Run_mrflex.py', L)['Run']


def trace_one():
    """Hand-derived single-UE trace: key at 100 (due 1000 at 900 ms), request at 600."""
    return dict(seed=None, config=dict(name='hand_one'), C_start=2,
                keys=[dict(id=1, t=100, u=1, sc_service=200, tail=50, jitter=5)],
                requests=[dict(id=1, t=600, u=1, target='B', expires=3000, eligible=True, f1_service=300, tail=40, origin_key=1)])


def trace_many():
    """Deterministic multi-UE trace (no RNG): 24 keys on 6 UEs every 300 ms; each key has a
    request at a fixed offset from a cycle of offsets, eligibility alternates, services cycle."""
    keys, reqs = [], []
    offs = [0, 150, 450, 700, 880, 1200, 2000]
    for i in range(24):
        t = 100 + 300 * i; u = i % 6 + 1
        keys.append(dict(id=i + 1, t=t, u=u, sc_service=100 + 25 * (i % 9), tail=20 + 7 * (i % 9), jitter=i % 11))
        at = t + offs[i % len(offs)]
        reqs.append(dict(id=2 * i + 1, t=at, u=u, target='BC'[i % 2], expires=at + 2400, eligible=i % 4 != 3,
                         f1_service=180 + 37 * (i % 7) if i % 10 else 950, tail=20 + 11 * (i % 6), origin_key=i + 1))
        if i % 3 == 0:
            bt = t + 50 * (i % 5)
            reqs.append(dict(id=2 * i + 2, t=bt, u=(i + 2) % 6 + 1, target='ABC'[i % 3], expires=bt + 2400, eligible=True,
                             f1_service=200 + 13 * (i % 8), tail=30, origin_key=None))
    return dict(seed=None, config=dict(name='hand_many'), C_start=2, keys=keys, requests=reqs)


def run(tr, mode, due, K=2, flex=True):
    return Run(json.loads(json.dumps(tr)), mode, due, K, flex=flex).execute()


t1 = trace_one()
x = {m: run(t1, m, 900 if m != 'ED' else 40) for m in ['ED', 'WD', 'MR', 'MRF', 'WC']}
k = {m: x[m].keys[1] for m in x}; q = {m: x[m].reqs[1] for m in x}
check('B1_hand_trace_MR', k['MR'].get('confirmed') == 1205 and q['MR'].get('satisfied') == 1600
      and x['MR'].extra['relocations'] == 0 and x['MR'].extra['relocation_refusal_reasons'].get('relocation_near_due') == 5,
      key_confirmed=k['MR'].get('confirmed'), target=q['MR'].get('satisfied'), reasons=x['MR'].extra['relocation_refusal_reasons'],
      expected='near_due refusals at 600,700,800,900,1000; fallback at 1005 confirms 1205; movement at 1300 arrives 1600')
check('B1_hand_trace_MRF', k['MRF'].get('flex_due') == 1440 and k['MRF'].get('advanced_to') == 980 and k['MRF'].get('confirmed') == 1185
      and q['MRF'].get('satisfied') == 900 and x['MRF'].summary['physical_processes'] == 2
      and x['MRF'].summary['samecell_processes'] == 1 and x['MRF'].extra['flex_beyond_old_due'] == 1,
      flex_due=k['MRF'].get('flex_due'), advanced_to=k['MRF'].get('advanced_to'), key_confirmed=k['MRF'].get('confirmed'),
      target=q['MRF'].get('satisfied'),
      expected="flex at 600: due' 1440, movement 600-900 (arrives 900, released 940); requalified at 940, search -> 980; "
               'fallback 985 confirms 1185')
check('B1_hand_trace_WC', k['WC'].get('carrier') == 'ride' and k['WC'].get('confirmed') == 900 and q['WC'].get('satisfied') == 900,
      key_confirmed=k['WC'].get('confirmed'), target=q['WC'].get('satisfied'))
xd = run(t1, 'MRF', 900, flex=False)
check('B1_hand_trace_MRF_flex_disabled_equals_MR',
      roundtrip({**xd.summary, 'mode': 'MR'}) == roundtrip(x['MR'].summary)
      and roundtrip(list(xd.keys.values())) == roundtrip(list(x['MR'].keys.values()))
      and roundtrip(list(xd.reqs.values())) == roundtrip(list(x['MR'].reqs.values())) and roundtrip(xd.proc) == roundtrip(x['MR'].proc))

tm = trace_many()
timing = {}
for K in [1, 2]:
    for due in [40, 300, 900, 1700, 2580]:
        for mode in ['MR', 'MRF']:
            t0 = time.perf_counter()
            r = run(tm, mode, due, K=K)
            timing[f'{mode}/K{K}/{due}'] = round(time.perf_counter() - t0, 4)
            if mode == 'MRF':
                rel = [kk for kk in r.keys.values() if kk.get('relocation_used')]
                inv = all(kk['relocation_start'] + 840 <= kk['flex_due'] <= kk['t'] + 2580 for kk in rel)
                once = collections.Counter(p['mr_relocation_key'] for p in r.proc if p.get('mr_relocation_key') is not None)
                reqd = all(kk.get('requalification') in (None, 'requalified', 'source_not_released', 'task_not_armed') for kk in rel)
                adv_bound = all(kk['advanced_to'] < kk['flex_due'] for kk in rel if 'advanced_to' in kk)
                off = run(tm, 'MRF', due, K=K, flex=False)
                mr = run(tm, 'MR', due, K=K)
                same = roundtrip({**off.summary, 'mode': 'MR'}) == roundtrip(mr.summary) and roundtrip(off.proc) == roundtrip(mr.proc)
                check(f'B2_hand_many_K{K}_due{due}', inv and max(once.values(), default=1) == 1 and reqd and adv_bound and same,
                      relocations=len(rel), flex_refusals=r.extra['flex_refusal_causes'], due_prime_in_window=inv,
                      at_most_one_relocation=max(once.values(), default=1) == 1, search_below_due_prime=adv_bound,
                      flex_disabled_equals_MR=same, summary=dict((kk, r.summary[kk]) for kk in
                                                                 ['key_on_time', 'valid_target_arrivals', 'physical_processes', 'samecell_processes']))



def trace_long():
    """Deterministic 60-key trace shaped like the generator's bounded law but with NO RNG:
    every value is an explicit arithmetic function of the key index; services <= 400 ms, so
    no movement overruns its envelope and the account does not stop early."""
    keys, reqs = [], []
    for i in range(60):
        t = 100 + 600 * i + (i * 7) % 30; u = i % 6 + 1
        keys.append(dict(id=i + 1, t=t, u=u, sc_service=100 + (i * 37) % 201, tail=20 + (i * 13) % 61, jitter=i % 11))
        if i % 10 not in (3, 6, 9):
            at = t + (i * 211) % 3001
            reqs.append(dict(id=2 * i + 1, t=at, u=u, target='BC'[i % 2], expires=at + 2400, eligible=i % 7 != 0,
                             f1_service=180 + (i * 53) % 221, tail=20 + (i * 17) % 61, origin_key=i + 1))
        if i % 3 == 0:
            bt = t + (i * 97) % 600
            reqs.append(dict(id=2 * i + 2, t=bt, u=(i * 5) % 6 + 1, target='ABC'[i % 3], expires=bt + 2400, eligible=True,
                             f1_service=180 + (i * 29) % 221, tail=20 + (i * 11) % 61, origin_key=None))
    return dict(seed=None, config=dict(name='hand_long'), C_start=2, keys=keys, requests=reqs)


tl = trace_long()
for due in [300, 900, 1500, 2580]:
    r = run(tl, 'MRF', due)
    rel = [kk for kk in r.keys.values() if kk.get('relocation_used')]
    inv = all(kk['relocation_start'] + 840 <= kk['flex_due'] <= kk['t'] + 2580 for kk in rel)
    once = collections.Counter(p['mr_relocation_key'] for p in r.proc if p.get('mr_relocation_key') is not None)
    adv_bound = all(kk['advanced_to'] < kk['flex_due'] for kk in rel if 'advanced_to' in kk)
    timely = all(kk.get('confirmed', 10 ** 9) <= kk['t'] + 3100 for kk in rel)
    off = run(tl, 'MRF', due, flex=False); mr = run(tl, 'MR', due)
    same = roundtrip({**off.summary, 'mode': 'MR'}) == roundtrip(mr.summary) and roundtrip(off.proc) == roundtrip(mr.proc) \
        and roundtrip(list(off.keys.values())) == roundtrip(list(mr.keys.values()))
    check(f'B3_hand_long_K2_due{due}', inv and max(once.values(), default=1) == 1 and adv_bound and timely and same
          and not r.summary['broken'] and len(rel) > 0,
          relocations=len(rel), mr_relocations=mr.extra['relocations'], flex_refusals=r.extra['flex_refusal_causes'],
          refusal_reasons=r.extra['relocation_refusal_reasons'], due_prime_in_window=inv, at_most_one_relocation=max(once.values(), default=1) == 1,
          search_below_due_prime=adv_bound, relocated_all_timely=timely, flex_disabled_equals_MR=same, broken=r.summary['broken'],
          summary={m: dict((kk, x.summary[kk]) for kk in ['key_on_time', 'valid_target_arrivals', 'physical_processes', 'samecell_processes'])
                   for m, x in [('MRF', r), ('MR', mr)]})

out = dict(purpose=__doc__.strip(),
           tests=results, passed=sum(r['passed'] for r in results),
           failed=sum(not r['passed'] for r in results), wall_seconds_hand_many=timing)
write(OUT / 'DIRECTED_TESTS.json', out)
log(f'step0 directed: passed={out["passed"]} failed={out["failed"]} (no seeds used); '
    f'failed={[r["name"] for r in results if not r["passed"]]}')
