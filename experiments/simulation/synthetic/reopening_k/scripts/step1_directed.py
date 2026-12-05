"""Step 1: directed tests on hand-built cells and hand-built deterministic traces (no generator
seed).  Every arm's library is built with common.build_arm() and checked:

  R0  bridge texts: reopening off = the held-out bridge text + the pure-query
      additions; reopening on = the same with exactly one line `m->c.resume_after_release=true;`
      after each of the two `isolate_task_failure=true;` lines.
  R1  configuration reaches the core: cap_k = K, cap_c = C_start = K, both isolation flags on,
      resume_after_release on only in the reopen_on arms (ref_K2's query reports 0).
  R2  bridge-level reopening semantics at K = C = 2 (scenario A): UE1 authorized at 100, holds past
      its reserved end 900 -> FAILED + quarantined claim [100, inf); with UE2 / UE3 reservations at
      1000 / 1100 the complete family exceeds K -> CAPACITY stop.  UE1's attributed late release at
      950: reopening on -> account reopens (resume_count 1), UE1 stays FAILED, UE2 authorizes at
      1000, UE1's next install is refused DL_BUSY (FAILED record blocks its UE), UE4's install that
      would make 3 holders is refused DL_CAPACITY; reopening off -> the stop stays,
      UE2's authorization and every install answer DL_BROKEN.  Same scenario at K = 4: no stop;
      at K = 1: UE3's install is refused DL_CAPACITY and the stop still occurs.
  R3  a hard stop (clock regression) is not reopened by a later release (reopening on).
  R4  an ordinary booking past its envelope (TIMEOUT, quarantined) stops the account; its late
      release reopens it (reopening on) and not otherwise.
  R5  executor (Run_rk.py), hand-built trace, WD due 900: key 1 (UE1, service 850) is authorized
      at 1000 and FAILED at its holding bound; the executor delivers its release at its drawn
      physical time z = 1000 + 850 + 20 = 1870 attributed to that procedure; keys 2 and 3 (UE2,
      UE3, fallbacks at 1900 / 1950) are timely with reopening on and refused at authorization
      (account stop) otherwise; key 4 (UE1 at 2100) is refused at installation because UE1's
      FAILED record blocks it (reopening on) or because the account is stopped (off).  K = 4: no
      stop.  K = 1: key 3's install is refused for capacity.
  R6  on R5's trace, ref_K2 and reopen_off_K2 give identical records (stored fields and this
      study's diagnostics except capacity_stop_only_at_end, which ref_K2 reports as 0);
      C_start override reaches the core.
Output: selfcheck/DIRECTED_TESTS.json.
"""
import json
from common import (OUT, ARMS, RK_ADD, D_MS, build_arm, bridge_source, stored_bridge_text, load, load_run_class,
                    RUNNER, write, log, roundtrip)
from rk import compact_rk

OK, BAD_TIME, CAPACITY, BUSY, BROKEN = 0, 3, 5, 8, 10
FAILED = 4
results, failed = [], []


def check(name, cond, **info):
    results.append(dict(test=name, passed=bool(cond), **info))
    if not cond:
        failed.append(name)


# R0
pub = stored_bridge_text()
off = bridge_source(False)
on = bridge_source(True)
check('R0_off_is_stored_plus_queries', off.startswith(pub) and off[len(pub):] == RK_ADD.read_text())
check('R0_on_differs_by_two_resume_lines',
      on.replace('\n  m->c.resume_after_release=true;', '') == off and on.count('m->c.resume_after_release=true;') == 2)

libs = {}
for arm in ARMS:
    libs[arm] = load(build_arm(arm, 'directed'))


def scenario_a(L, k):
    m = L.model_new(k, k)
    r = {}
    r['install_op1'] = L.model_install(m, 1, 1, 0, 100)
    r['authorize_op1'] = L.model_authorize(m, 1, 1, 100, 0)
    r['install_op2'] = L.model_install(m, 2, 2, 100, 1000)
    r['install_op3'] = L.model_install(m, 3, 3, 100, 1100)
    r['watchdog_900'] = L.model_watchdog(m, 900)
    r['broken_after_900'] = L.model_broken(m)
    r['phase_op1_after_900'] = L.model_phase(m, 1, 1)
    r['release_op1_950'] = L.model_release(m, 1, 1, 950)
    r['broken_after_release'] = L.model_broken(m)
    r['resume_count'] = L.model_rk_resume_count(m)
    r['phase_op1_after_release'] = L.model_phase(m, 1, 1)
    r['authorize_op2_1000'] = L.model_authorize(m, 2, 2, 1000, 0)
    r['authorize_op3_1100'] = L.model_authorize(m, 3, 3, 1100, 0)
    r['install_ue1_op4_1200'] = L.model_install(m, 1, 4, 1200, 1300)
    r['install_ue4_op5_1200'] = L.model_install(m, 4, 5, 1200, 1300)
    r['failed_records'] = L.model_rk_failed_records(m)
    L.model_free(m)
    return r


for arm, a in ARMS.items():
    L = libs[arm]
    m = L.model_new(a['K'], a['K'])
    cfg = dict(cap_k=L.model_rk_cap_k(m), cap_c=L.model_rk_cap_c(m), isolation=L.model_rk_isolation(m),
               resume_enabled=L.model_rk_resume_enabled(m))
    L.model_free(m)
    reopen = a['reopen']
    check(f'R1_{arm}_config', cfg == dict(cap_k=a['K'], cap_c=a['K'], isolation=3, resume_enabled=int(reopen)), **cfg)
    for k in (2, 4, 1):
        r = scenario_a(L, k)
        if k == 2:
            common_ok = (r['install_op1'] == OK and r['authorize_op1'] == OK and r['install_op2'] == OK and r['install_op3'] == OK
                         and r['watchdog_900'] == BROKEN and r['broken_after_900'] == 1 and r['phase_op1_after_900'] == FAILED
                         and r['phase_op1_after_release'] == FAILED)
            if reopen:
                ok = common_ok and r['release_op1_950'] == BAD_TIME and r['broken_after_release'] == 0 and r['resume_count'] == 1 \
                    and r['authorize_op2_1000'] == OK and r['authorize_op3_1100'] == OK and r['install_ue1_op4_1200'] == BUSY \
                    and r['install_ue4_op5_1200'] == CAPACITY and r['failed_records'] == 1
            else:
                ok = common_ok and r['release_op1_950'] == BROKEN and r['broken_after_release'] == 1 and r['resume_count'] == 0 \
                    and r['authorize_op2_1000'] == BROKEN and r['install_ue1_op4_1200'] == BROKEN and r['install_ue4_op5_1200'] == BROKEN
            check(f'R2_{arm}_scenarioA_K2', ok, **r)
        elif k == 4:
            check(f'R2_{arm}_scenarioA_K4_no_stop', r['watchdog_900'] == OK and r['broken_after_900'] == 0 and
                  r['phase_op1_after_900'] == FAILED and r['authorize_op2_1000'] == OK and r['install_ue1_op4_1200'] == BUSY, **r)
        else:
            check(f'R2_{arm}_scenarioA_K1', r['install_op2'] == OK and r['install_op3'] == CAPACITY and r['watchdog_900'] == BROKEN
                  and (r['broken_after_release'] == (0 if reopen else 1)), **r)
    # R3 hard stop
    m = L.model_new(2, 2)
    h = dict(install=L.model_install(m, 1, 1, 0, 100), authorize=L.model_authorize(m, 1, 1, 100, 0),
             wd200=L.model_watchdog(m, 200), wd150=L.model_watchdog(m, 150), broken=L.model_broken(m),
             cap_only=L.model_rk_capacity_stop_only(m))
    h['release_300'] = L.model_release(m, 1, 1, 300)
    h['broken_after_release'] = L.model_broken(m)
    h['resume_count'] = L.model_rk_resume_count(m)
    L.model_free(m)
    check(f'R3_{arm}_hard_stop_not_reopened', h['wd150'] == BAD_TIME and h['broken'] == 1 and h['cap_only'] == 0 and
          h['broken_after_release'] == 1 and h['resume_count'] == 0, **h)
    # R4 ordinary timeout
    m = L.model_new(2, 2)
    o = dict(book=L.model_book(m, 1, 1000001, 0), install2=L.model_install(m, 2, 2, 10, 850),
             install3=L.model_install(m, 3, 3, 10, 900), wd800=L.model_watchdog(m, 800), broken=L.model_broken(m),
             ord_state=L.model_ord_state(m, 1, 1000001))
    o['ord_release_820'] = L.model_ord_release(m, 1, 1000001, 820)
    o['broken_after_release'] = L.model_broken(m)
    o['resume_count'] = L.model_rk_resume_count(m)
    L.model_free(m)
    base_ok = o['book'] == OK and o['install2'] == OK and o['install3'] == OK and o['wd800'] == BROKEN and o['ord_state'] == 4
    check(f'R4_{arm}_ordinary_timeout', base_ok and (o['broken_after_release'] == 0 and o['resume_count'] == 1 and o['ord_release_820'] == BAD_TIME
                                                     if reopen else o['broken_after_release'] == 1 and o['resume_count'] == 0), **o)


# R5 / R6: executor
def trace_r5():
    ks = [dict(id=1, t=100, u=1, sc_service=850, tail=20, jitter=0), dict(id=2, t=1000, u=2, sc_service=200, tail=20, jitter=0),
          dict(id=3, t=1050, u=3, sc_service=200, tail=20, jitter=0), dict(id=4, t=2100, u=1, sc_service=200, tail=20, jitter=0)]
    return dict(C_start=2, keys=ks, requests=[])


def run_r5(arm, k):
    Run = load_run_class(RUNNER, libs[arm])['Run']
    tr = trace_r5()
    tr['C_start'] = k
    x = Run(tr, 'WD', 900, k, d_ms=D_MS).execute()
    x.summary.update(set='directed', law='none', seed=0)
    return x, compact_rk(x, D_MS)


r5 = {}
for arm, a in ARMS.items():
    reopen = a['reopen']
    x, rec = run_r5(arm, a['K'])
    sub = rec['rk']['outcomes']['sub']
    rel1 = [e for e in x.release_diag if e['key'] == 1]
    info = dict(sub=sub, resume_count=rec['rk']['resume_count'], broken_at_end=rec['rk']['broken_at_end'],
                release_key1=rel1, C_start=x.summary['C_start'], K=x.summary['K'], cap_c=rec['rk']['cap_c'])
    r5[arm] = rec
    rel_ok = len(rel1) == 1 and rel1[0]['t'] == 1870 and rel1[0]['state_before'] == FAILED and rel1[0]['hold_ms'] == 870
    cfg_ok = x.summary['C_start'] == a['K'] and rec['rk']['cap_c'] == a['K'] and rec['rk']['cap_k'] == a['K']
    if a['K'] == 2:
        exp = {'accepted_then_not_timely/holding_bound_failure': 1}
        if reopen:
            exp.update({'timely/timely': 2, 'refused_at_installation/ue_blocked_by_failed_record': 1})
            ok = sub == exp and rec['rk']['resume_count'] == 1 and not rec['rk']['broken_at_end'] and rel1[0]['reopened'] \
                and rel1[0]['rc'] == BAD_TIME and rec['rk']['releases_to_failed_task'] == 1
        else:
            exp.update({'refused_at_authorization/account_stop': 2, 'refused_at_installation/account_stop': 1})
            ok = sub == exp and rec['rk']['resume_count'] == 0 and rec['rk']['broken_at_end'] and rel1[0]['rc'] == BROKEN
        check(f'R5_{arm}_executor_K2', ok and rel_ok and cfg_ok, **info)
    elif a['K'] == 1:
        exp = {'accepted_then_not_timely/holding_bound_failure': 1, 'refused_at_installation/core_capacity': 1}
        exp.update({'timely/timely': 1, 'refused_at_installation/ue_blocked_by_failed_record': 1} if reopen else
                   {'refused_at_authorization/account_stop': 1, 'refused_at_installation/account_stop': 1})
        check(f'R5_{arm}_executor_K1', sub == exp and rel_ok and cfg_ok, **info)
    else:
        exp = {'accepted_then_not_timely/holding_bound_failure': 1, 'timely/timely': 2,
               'refused_at_installation/ue_blocked_by_failed_record': 1}
        check(f'R5_{arm}_executor_K{a["K"]}_no_stop', sub == exp and rel_ok and cfg_ok and rec['rk']['resume_count'] == 0
              and not rec['rk']['broken_at_end'], **info)

def no_cap_only(rec):
    """ref_K2's capacity_stop_only query reports 0, so that one diagnostic is excluded from
    the comparison of ref_K2 with reopen_off_K2."""
    r = roundtrip(rec)
    r['rk'].pop('capacity_stop_only_at_end')
    return r


same = no_cap_only(r5['ref_K2']) == no_cap_only(r5['reopen_off_K2'])
check('R6_ref_K2_equals_reopen_off_K2_on_R5', same, reopen_off_capacity_stop_only_at_end=r5['reopen_off_K2']['rk']['capacity_stop_only_at_end'])
out = dict(passed=sum(r['passed'] is True for r in results), failed=len(failed), failed_tests=failed,
           not_applicable=sum(r['passed'] is None for r in results), results=results)
write(OUT / 'selfcheck/DIRECTED_TESTS.json', out)
log(f'step1 directed (no seeds): passed={out["passed"]} failed={out["failed"]} failed_tests={failed}; '
    f'selfcheck/DIRECTED_TESTS.json')
