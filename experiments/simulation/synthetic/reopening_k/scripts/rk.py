"""Aggregation for the reopening / K study.  The sensitivity study's sens.py, outcomes.py and
aggregate.py are used as they are; this file adds the block rec['rk'] per run and pop['rk']
per cell:
  * the four-way key classification with this study's causes (outcomes_rk.classify_rk), whose
    four category totals are asserted equal to the sensitivity classification on every run;
  * account stops: reopenings (the core's resume_count), stopped at the end, any stop
    (= reopenings > 0 or stopped at the end; every stop ends in a reopening or lasts to the end),
    stops observed at event boundaries and the observed stopped time;
  * core refusals by kind and code, the core-capacity refusals and the R1-relevant refusals
    (a waiting mode's handover attempt refused by the complete-account check), counted per
    attempt (a request is retried every 100 ms, so attempts repeat) and per distinct request;
  * release deliveries: to a FAILED task, late (DL_BAD_TIME), on a stopped account, and those
    that reopened the account;
  * the FAILED-record census at the end of the trace.
Every offered key and every offered request stays in every denominator.
"""
import collections, statistics
from sens import compact_sens, population_sens, per_seed_sens
from outcomes_rk import classify_rk, add_rk, cause_groups

CAT_MAP = {'timely': 'timely', 'refused_at_installation': 'refused_at_installation',
           'refused_at_authorization': 'refused_at_authorization_or_other', 'accepted_then_not_timely': 'accepted_then_failed'}
CAPACITY_KEYS = ['fallback_rc5', 'fallback_rc8', 'ride_rc5', 'ride_rc8', 'booking_rc5', 'booking_rc8_holders']


def r1_relevant(core_refusals, extra):
    """Refusals of a waiting mode's handover attempt by the complete-account check:
    WC rides refused DL_CAPACITY / DL_BUSY(holders); MR relocation bookings refused DL_CAPACITY /
    DL_BUSY; MR-flex admissions with no feasible plan because every candidate's install or the
    movement booking was refused DL_CAPACITY / DL_BUSY."""
    n = core_refusals.get('ride_rc5', 0) + core_refusals.get('ride_rc8', 0)
    rr = extra.get('relocation_refusal_reasons', {}) or {}
    n += rr.get('relocation_core_5', 0) + rr.get('relocation_core_8', 0)
    fc = extra.get('flex_refusal_causes', {}) or {}
    n += sum(v for c, v in fc.items() if c in ('replacement_refused_rc5', 'replacement_refused_rc8',
                                               'movement_refused_rc5', 'movement_refused_rc8'))
    return n


def capacity_refusals(core_refusals, install_source_counts, extra):
    """Every core refusal that is a K / C_start answer: install DL_CAPACITY, fallback / ride
    DL_CAPACITY or DL_BUSY(holders >= K), booking (ordinary or MR relocation) DL_CAPACITY or
    DL_BUSY(holders), MR-flex no-plan with a capacity code."""
    n = install_source_counts.get('core_rc5', 0) + sum(core_refusals.get(k, 0) for k in CAPACITY_KEYS)
    fc = extra.get('flex_refusal_causes', {}) or {}
    n += sum(v for c, v in fc.items() if c in ('replacement_refused_rc5', 'replacement_refused_rc8',
                                               'movement_refused_rc5', 'movement_refused_rc8'))
    return n


def compact_rk(x, d_ms, rk_diag=True):
    rec = compact_sens(x, d_ms)
    if not rk_diag:
        return rec
    keys = list(x.keys.values())
    o = classify_rk(keys, d_ms, x.proc, x.install_source, x.key_failures, x.core_rc8_failed_on_ue)
    for c, cs in CAT_MAP.items():
        assert o[c] == rec['sens']['outcomes'][cs], (c, o[c], rec['sens']['outcomes'][cs])
    r = x.rk
    last_t = x.t
    obs = [[a, b if b is not None else last_t] for a, b in r['stop_intervals']]
    rel = x.release_diag
    reop = [e for e in rel if e['reopened']]
    rec['rk'] = dict(
        outcomes=o, causes=cause_groups(o['sub']),
        resume_count=r['resume_count'], broken_at_end=r['broken_at_end'],
        capacity_stop_only_at_end=r['capacity_stop_only_at_end'],
        stops=r['resume_count'] + int(r['broken_at_end']),
        any_stop=bool(r['resume_count'] > 0 or r['broken_at_end']),
        stop_observed=x.first_broken is not None,
        stop_intervals_observed=len(obs), stopped_ms_observed=sum(b - a for a, b in obs),
        first_stop_observed_ms=x.first_broken,
        cap_k=r['cap_k'], cap_c=r['cap_c'], isolation=r['isolation'], resume_enabled=r['resume_enabled'],
        core_refusals=r['core_refusals'],
        capacity_refusals=capacity_refusals(r['core_refusals'], rec['sens']['install_source'], x.extra),
        r1_relevant_refusals=r1_relevant(r['core_refusals'], x.extra),
        core_refusal_requests=r['core_refusal_requests'], capacity_refusal_requests=r['capacity_refusal_requests'],
        r1_relevant_requests=r['r1_relevant_requests'],
        releases=len(rel),
        releases_to_failed_task=sum(1 for e in rel if e['key'] is not None and e['state_before'] == 4),
        releases_ordinary_timeout=sum(1 for e in rel if e['key'] is None and e['state_before'] == 4),
        releases_late_rc3=sum(1 for e in rel if e['rc'] == 3),
        releases_on_stopped_account=sum(1 for e in rel if e['broken_before']),
        reopening_releases=len(reop),
        reopening_release_kinds=dict(collections.Counter(
            ('task_' if e['key'] is not None else 'ordinary_') + {2: 'running', 3: 'done', 4: 'failed_or_timeout', 1: 'booked'}.get(
                e['state_before'], str(e['state_before'])) for e in reop)),
        failed_tasks_authorized=r['failed_tasks_authorized'], failed_tasks_never_authorized=r['failed_tasks_never_authorized'],
        ues_with_failed_task_at_end=r['ues_with_failed_task_at_end'], failed_records_at_end=r['failed_records_at_end'],
        quarantined_at_end=r['quarantined_at_end'], holders_at_end=r['holders_at_end'])
    return rec


def _sum(runs, f):
    return sum(r['rk'][f] for r in runs)


def _counter(runs, f):
    c = collections.Counter()
    for r in runs:
        c.update(r['rk'][f])
    return dict(sorted(c.items()))


def population_rk(runs):
    pop = population_sens(runs)
    if not all('rk' in r for r in runs):
        return pop
    oc = None
    for r in runs:
        oc = add_rk(oc, r['rk']['outcomes'])
    pop['rk'] = dict(
        outcomes=oc, causes=cause_groups(oc['sub']),
        traces_with_account_stop=sum(r['rk']['any_stop'] for r in runs),
        traces_with_stop_observed=sum(r['rk']['stop_observed'] for r in runs),
        traces_stopped_at_end=sum(bool(r['rk']['broken_at_end']) for r in runs),
        traces_with_reopening=sum(r['rk']['resume_count'] > 0 for r in runs),
        reopenings=_sum(runs, 'resume_count'), stops=_sum(runs, 'stops'),
        stops_remaining_at_end=sum(bool(r['rk']['broken_at_end']) for r in runs),
        capacity_only_stop_at_end=sum(bool(r['rk']['broken_at_end']) and bool(r['rk']['capacity_stop_only_at_end']) for r in runs),
        stop_intervals_observed=_sum(runs, 'stop_intervals_observed'), stopped_ms_observed=_sum(runs, 'stopped_ms_observed'),
        core_refusals=_counter(runs, 'core_refusals'),
        capacity_refusals=_sum(runs, 'capacity_refusals'), r1_relevant_refusals=_sum(runs, 'r1_relevant_refusals'),
        core_refusal_requests=_counter(runs, 'core_refusal_requests'),
        capacity_refusal_requests=_sum(runs, 'capacity_refusal_requests'), r1_relevant_requests=_sum(runs, 'r1_relevant_requests'),
        releases=_sum(runs, 'releases'), releases_to_failed_task=_sum(runs, 'releases_to_failed_task'),
        releases_ordinary_timeout=_sum(runs, 'releases_ordinary_timeout'), releases_late_rc3=_sum(runs, 'releases_late_rc3'),
        releases_on_stopped_account=_sum(runs, 'releases_on_stopped_account'),
        reopening_releases=_sum(runs, 'reopening_releases'), reopening_release_kinds=_counter(runs, 'reopening_release_kinds'),
        failed_tasks_authorized=_sum(runs, 'failed_tasks_authorized'),
        failed_tasks_never_authorized=_sum(runs, 'failed_tasks_never_authorized'),
        ues_with_failed_task_at_end=_sum(runs, 'ues_with_failed_task_at_end'),
        failed_records_at_end=_sum(runs, 'failed_records_at_end'), quarantined_at_end=_sum(runs, 'quarantined_at_end'),
        cap_k=sorted({r['rk']['cap_k'] for r in runs}), cap_c=sorted({r['rk']['cap_c'] for r in runs}),
        isolation=sorted({r['rk']['isolation'] for r in runs}), resume_enabled=sorted({r['rk']['resume_enabled'] for r in runs}))
    return pop


def per_seed_rk(runs):
    out = per_seed_sens(runs)
    for row, r in zip(out, runs):
        assert row['seed'] == r['summary']['seed']
        if 'rk' in r:
            row.update(any_stop=int(r['rk']['any_stop']), reopenings=r['rk']['resume_count'],
                       stopped_at_end=int(bool(r['rk']['broken_at_end'])), capacity_refusals=r['rk']['capacity_refusals'],
                       r1_relevant_refusals=r['rk']['r1_relevant_refusals'])
    return out
