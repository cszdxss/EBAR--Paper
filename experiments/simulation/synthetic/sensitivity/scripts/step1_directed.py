"""Step 1: directed tests of the (d, B_svc, B_req) parametrization on hand-built cells and
hand-built deterministic traces.  No generator seed is used.  For every distinct (d, B_svc)
of the planned settings a bridge is built with common.bridge_source() and checked:

  D1  install: due = o + (d - B_svc - J) is admitted, due + 1 is refused DL_BAD_TIME
      (start window [due, due+J] must end by last_authorize = o + d - B_svc)
  D2  confirm exactly at o + d books the confirmation; at o + d + 1 it is refused DL_BAD_TIME
      and the task FAILS (A11)
  D3  watchdog: an authorized, unconfirmed task is RUNNING at o + d and FAILED at o + d + 1
      (checked where the holding bound a + 800 lies beyond o + d, i.e. B_svc < 780)
  D4  MR-flex window: with the cell otherwise empty, an attempt at now = o + top - 840 is
      admitted with due' = o + top after 1 candidate; at now + 1 there is no candidate window
  D5  executor (Run_sens.py): one key, WD at due top; service chosen so that q = o + d is timely
      and q = o + d + 1 is 'accepted_then_failed / confirmation_after_deadline' (B_svc <= 758,
      where the procedure's holding stays under 800 ms); for B_svc = 800 a 759 ms service
      from a = o + top (holding 779 ms) is timely
  D6  executor B_req: a request with 400 ms validity is dispatched iff B_req <= 400
  D7  ED (due 40) installs in every setting
The baseline bridge text is checked to equal the MR-flex study's (inside
bridge_source()).  Output: selfcheck/DIRECTED_TESTS.json.
"""
import json
from common import OUT, SETTINGS, J_MS, build, bridge_source, load, load_run_class, RUNNER, write, log, grid
from outcomes import classify

OK, BAD_TIME = 0, 3
RUNNING, FAILED, DONE = 2, 4, 3
results, failed = [], []


def check(name, cond, **info):
    results.append(dict(test=name, passed=bool(cond), **info))
    if not cond:
        failed.append(name)


pairs = sorted({(s['d'], s['b']) for s in SETTINGS.values()})
breqs = sorted({s['breq'] for s in SETTINGS.values()})
for d, b in pairs:
    tag = f'd{d}_b{b}'
    so = build(bridge_source(d, b), f'bridge_directed_{tag}')
    L = load(so)
    Run = load_run_class(RUNNER, L)['Run']
    top = d - b - J_MS
    o = 100
    # D1
    m = L.model_new(2, 2); rc = L.model_install(m, 1, 1, o, o + top); L.model_free(m)
    m = L.model_new(2, 2); rc2 = L.model_install(m, 1, 1, o, o + top + 1); L.model_free(m)
    check(f'D1_{tag}_install_window', rc == OK and rc2 == BAD_TIME, rc_top=rc, rc_top_plus_1=rc2, top=top)
    # D2
    m = L.model_new(2, 2); L.model_install(m, 1, 1, o, o + top); ra = L.model_authorize(m, 1, 1, o + top, 0)
    rc = L.model_confirm(m, 1, 1, o + d); conf = L.model_confirmed(m, 1, 1); L.model_free(m)
    m = L.model_new(2, 2); L.model_install(m, 1, 1, o, o + top); L.model_authorize(m, 1, 1, o + top, 0)
    rc2 = L.model_confirm(m, 1, 1, o + d + 1); conf2 = L.model_confirmed(m, 1, 1); ph2 = L.model_phase(m, 1, 1); L.model_free(m)
    check(f'D2_{tag}_confirm_deadline', ra == OK and rc == OK and conf == 1 and rc2 == BAD_TIME and conf2 == 0 and ph2 == FAILED,
          authorize=ra, confirm_at_d=rc, confirmed_at_d=conf, confirm_at_d1=rc2, confirmed_at_d1=conf2, phase_after=ph2)
    # D3
    if b < 780:
        m = L.model_new(2, 2); L.model_install(m, 1, 1, o, o + top); L.model_authorize(m, 1, 1, o + top, 0)
        w1 = L.model_watchdog(m, o + d); p1 = L.model_phase(m, 1, 1)
        w2 = L.model_watchdog(m, o + d + 1); p2 = L.model_phase(m, 1, 1); L.model_free(m)
        check(f'D3_{tag}_watchdog_endpoint', p1 == RUNNING and p2 == FAILED, phase_at_d=p1, phase_at_d1=p2, wd=[w1, w2])
    else:
        results.append(dict(test=f'D3_{tag}_watchdog_endpoint', passed=None,
                            note='not applicable: with B_svc >= 780 the holding bound a+800 <= o+d, so the endpoint '
                                 'deadline can never be the first failure of an authorized task'))
    # D4
    if top >= 840:
        nw = o + top - 840
        m = L.model_new(2, 2); L.model_install(m, 1, 1, o, o + top)
        got = L.model_mrf_admit(m, 1, 1, 2000001, nw, 800); it = L.model_mrf_last_iterations(m); L.model_free(m)
        m = L.model_new(2, 2); L.model_install(m, 1, 1, o, o + top)
        got2 = L.model_mrf_admit(m, 1, 1, 2000001, nw + 1, 800); it2 = L.model_mrf_last_iterations(m); L.model_free(m)
        check(f'D4_{tag}_mrf_window', got == o + top and it == 1 and got2 == 0 and it2 == 0,
              due_prime=got, iterations=it, due_prime_plus1=got2, iterations_plus1=it2)
    # D5
    def one_key(service, tail=20):
        tr = dict(C_start=2, keys=[dict(id=1, t=o, u=1, sc_service=service, tail=tail, jitter=0)], requests=[])
        x = Run(tr, 'WD', top, 2, d_ms=d).execute()
        c = classify(list(x.keys.values()), d, x.first_broken, x.proc, install_source=x.install_source, key_failures=x.key_failures)
        return x, c
    if b <= 758:
        x, c = one_key(b + J_MS)
        x2, c2 = one_key(b + J_MS + 1)
        check(f'D5_{tag}_executor_deadline', x.summary['key_on_time'] == 1 and c['timely'] == 1
              and x2.summary['key_on_time'] == 0 and c2['sub'].get('accepted_then_failed/confirmation_after_deadline') == 1,
              q_minus_o=[x.keys[1].get('q_observed', 0) - o, x2.keys[1].get('q_observed', 0) - o], sub2=c2['sub'])
    else:
        x, c = one_key(759)
        check(f'D5_{tag}_executor_deadline', x.summary['key_on_time'] == 1 and c['timely'] == 1 and x.extra['tasks_failed'] == 0,
              q_minus_o=x.keys[1].get('q_observed', 0) - o, note='B_svc > 758: service 759 ms from a = o+top, holding 779 ms')
    # D7
    tr = dict(C_start=2, keys=[dict(id=1, t=o, u=1, sc_service=200, tail=20, jitter=5)], requests=[])
    x = Run(tr, 'ED', 40, 2, d_ms=d).execute()
    check(f'D7_{tag}_ED_40', x.summary['key_on_time'] == 1 and x.summary['accepted_keys'] == 1, summary_q=x.keys[1].get('q_observed'))
    results.append(dict(test=f'grid_{tag}', passed=None, grid=grid(d, b), top=top))
    L_last = (L, Run)

# D6 (B_req is independent of the bridge; the baseline bridge is used)
L, Run = L_last
for breq in sorted(set(breqs) | {400}):
    tr = dict(C_start=2, keys=[], requests=[dict(id=2, t=100, u=1, target='B', expires=500, eligible=True, f1_service=200, tail=20,
                                                 origin_key=None)])
    x = Run(tr, 'WD', 900, 2, breq_ms=breq).execute()
    r = x.reqs[2]
    want = breq <= 400
    check(f'D6_breq{breq}_validity', (r.get('satisfied') is not None) == want
          and (want or r.get('last_refusal') == 'insufficient_validity'), satisfied=r.get('satisfied'), last_refusal=r.get('last_refusal'))

out = dict(seeds_used=None, passed=sum(1 for r in results if r['passed'] is True), failed=len(failed),
           not_applicable=sum(1 for r in results if r['passed'] is None and not r['test'].startswith('grid_')),
           failed_tests=failed, results=results)
write(OUT / 'selfcheck/DIRECTED_TESTS.json', out)
log(f'step1 directed (no seeds): passed={out["passed"]} failed={out["failed"]} not_applicable={out["not_applicable"]} '
    f'failed_tests={failed}; selfcheck/DIRECTED_TESTS.json')
