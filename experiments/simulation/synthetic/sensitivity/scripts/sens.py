"""Aggregation for the sensitivity study.  The MR-flex study's aggregate.py is used as it is;
this file adds fields:
  * per run: the outcome classification (exact, and the Part 1 reconstruction on the same run),
    counts of install-refusal sources and of fallback-authorization refusal codes, and the
    lower-bound exposure sum;
  * per cell: the same totals, key-confirmation delay mean / median / p95 over confirmed keys
    (the exposure proxy), the lower-bound exposure per offered key, and per-offered-key cost.
Every offered key and every offered request stays in every denominator.
"""
import collections, statistics
from aggregate import compact, population, per_seed
from outcomes import classify, add, CATS, reconstruct_install_source, reconstruct_rc8_failed_on_ue
from common import pct


def compact_sens(x, d_ms):
    """x is an executed Run (Run_sens.py)."""
    rec = compact(x)
    keys = list(x.keys.values())
    exact = classify(keys, d_ms, x.first_broken, x.proc, install_source=x.install_source, key_failures=x.key_failures)
    recon = classify(keys, d_ms, x.first_broken, x.proc)
    qd = rec['qd']
    assert all(v <= d_ms for v in qd), 'a confirmed key beyond d'
    assert exact['timely'] == x.summary['key_on_time'] == len(qd)
    assert exact['refused_at_installation'] == x.summary['offered_keys'] - x.summary['accepted_keys']
    assert exact['deadline_misses_after_acceptance'] == x.summary['accepted_without_timely']
    rsrc = reconstruct_install_source(keys, x.proc)
    r8 = reconstruct_rc8_failed_on_ue(keys, x.proc, d_ms, rsrc)
    rec['sens'] = dict(
        d_ms=d_ms,
        outcomes=exact,
        outcomes_reconstructed=recon,
        core_rc8_with_failed_task_on_ue=sum(bool(v) for v in x.core_rc8_failed_on_ue.values()),
        core_rc8_with_failed_task_on_ue_reconstructed=sum(r8.values()),
        core_rc8_total=len(x.core_rc8_failed_on_ue),
        install_source=dict(collections.Counter(v for kid, v in x.install_source.items() if v != 'core_rc0')),
        fallback_authorization_refusal_rc=dict(collections.Counter(str(f['rc']) for f in x.key_failures)),
        exposure_lb_sum_ms=sum(qd) + d_ms * (len(keys) - len(qd)))
    return rec


def population_sens(runs):
    pop = population(runs)
    q = [v for r in runs for v in r['qd']]
    oc, rc = None, None
    for r in runs:
        oc = add(oc, r['sens']['outcomes'])
        rc = add(rc, r['sens']['outcomes_reconstructed'])
    src = collections.Counter()
    far = collections.Counter()
    for r in runs:
        src.update(r['sens']['install_source'])
        far.update(r['sens']['fallback_authorization_refusal_rc'])
    off = pop['offered_keys']
    pop['sens'] = dict(
        outcomes=oc, outcomes_reconstructed=rc,
        install_refusals=oc['refused_at_installation'],
        install_refusals_executor=sum(v for k, v in src.items() if k.startswith('executor_')),
        install_refusals_core=sum(v for k, v in src.items() if k.startswith('core_')),
        install_source=dict(sorted(src.items())),
        core_rc8_total=sum(r['sens']['core_rc8_total'] for r in runs),
        core_rc8_with_failed_task_on_ue=sum(r['sens']['core_rc8_with_failed_task_on_ue'] for r in runs),
        core_rc8_with_failed_task_on_ue_reconstructed=sum(r['sens']['core_rc8_with_failed_task_on_ue_reconstructed'] for r in runs),
        fallback_authorization_refusal_rc=dict(sorted(far.items())),
        deadline_misses_after_acceptance=oc['deadline_misses_after_acceptance'],
        confirmed_keys=len(q),
        key_delay_mean_ms=statistics.mean(q) if q else None,
        key_delay_median_ms=statistics.median(q) if q else None,
        key_delay_p95_ms=pct(q, .95),
        key_delay_max_ms=max(q) if q else None,
        exposure_lb_mean_ms=sum(r['sens']['exposure_lb_sum_ms'] for r in runs) / off,
        procedures_per_offered_key=pop['physical_processes'] / off,
        dedicated_per_offered_key=pop['dedicated_synchronizations'] / off,
        consumed_fraction_of_accepted=pop['accepted_tasks_consumed'] / pop['accepted_keys'] if pop['accepted_keys'] else None,
        without_dedicated_fraction_of_accepted=(pop['accepted_keys'] - pop['accepted_tasks_with_dedicated_sync']) / pop['accepted_keys']
        if pop['accepted_keys'] else None)
    return pop


def per_seed_sens(runs):
    out = per_seed(runs)
    for row, r in zip(out, runs):
        assert row['seed'] == r['summary']['seed']
        o = r['sens']['outcomes']
        row.update(install_refusals=o['refused_at_installation'],
                   deadline_misses_after_acceptance=o['deadline_misses_after_acceptance'],
                   refused_at_authorization_or_other=o['refused_at_authorization_or_other'],
                   accepted_then_failed=o['accepted_then_failed'],
                   key_delay_mean_ms=statistics.mean(r['qd']) if r['qd'] else None,
                   exposure_lb_mean_ms=r['sens']['exposure_lb_sum_ms'] / r['summary']['offered_keys'])
    return out
