"""Aggregation over complete request populations.

`stored_aggregate` transcribes the aggregate block of the held-out study (holdout/;
same metrics, same median / p95 definitions) to check exact reproduction.
`compact` + `population` produce the MR-study report; every offered key and every
offered request of every trace is counted.
"""
import statistics
from common import pct

AGGREGATE_METRICS = ['accepted_keys', 'key_on_time', 'valid_target_arrivals', 'physical_processes', 'consumed_processes',
                  'samecell_processes', 'ordinary_processes', 'requests_ever_refused', 'entry_refusals',
                  'waiting_without_saving', 'accepted_without_timely', 'broken']
PER_SEED = ['offered_keys', 'accepted_keys', 'key_on_time', 'offered_movements', 'valid_target_arrivals', 'physical_processes',
            'samecell_processes', 'consumed_processes', 'ordinary_processes', 'entry_refusals', 'requests_ever_refused',
            'accepted_without_timely']


def stored_aggregate(runs, profile, mode, due, flag):
    """runs: list of dict(summary=..., keys=[...], requests=[...]) for one profile/mode/flag, seed order."""
    ss = [r['summary'] for r in runs]
    ks = [k for r in runs for k in r['keys']]
    reqs = [q for r in runs for q in r['requests']]
    q = [k['confirmed'] - k['t'] for k in ks if 'confirmed' in k]
    waiting = [k for k in ks if k['accepted'] and k.get('carrier') == 'samecell']
    ad = sum(x['accepted_keys'] for x in ss)
    return dict(profile=profile, mode=mode, due=due, task_isolation=flag, n_traces=len(ss),
                offered_keys=sum(x['offered_keys'] for x in ss), offered_requests=sum(x['offered_movements'] for x in ss),
                **{m: sum(int(x[m]) for x in ss) for m in AGGREGATE_METRICS},
                confirmation_delay_median_ms=statistics.median(q) if q else None,
                confirmation_delay_p95_ms=pct(q, .95),
                waiting_no_sync_saved_fraction=len(waiting) / ad if mode != 'ED' and ad else None,
                target_delay_median_ms=statistics.median([r['satisfied'] - r['t'] for r in reqs if r.get('satisfied') is not None])
                if any(r.get('satisfied') is not None for r in reqs) else None)


def compact(x):
    """Per-run record small enough to ship between processes; x is an executed Run_mr.Run."""
    ks = list(x.keys.values()); reqs = list(x.reqs.values())
    ex = {k: v for k, v in x.extra.items() if k != 'phase_by_key'}
    return dict(summary=x.summary, extra=ex,
                qd=[k['confirmed'] - k['t'] for k in ks if 'confirmed' in k],
                td=[r['satisfied'] - r['t'] for r in reqs if r.get('satisfied') is not None],
                accepted_dedicated=sum(1 for k in ks if k['accepted'] and k.get('carrier') == 'samecell'),
                accepted_consumed=sum(1 for k in ks if k['accepted'] and k.get('carrier') == 'ride'),
                refusal_reasons=_reasons(reqs))


def _reasons(reqs):
    out = {}
    for r in reqs:
        if r.get('refusals'):
            out[r.get('last_refusal', 'unknown')] = out.get(r.get('last_refusal', 'unknown'), 0) + 1
    return out


def population(runs):
    """Complete-population report for one (set, law, mode, due) cell; runs are `compact` records."""
    ss = [r['summary'] for r in runs]; ex = [r['extra'] for r in runs]
    s = lambda f: sum(int(x[f]) for x in ss)
    q = [v for r in runs for v in r['qd']]; td = [v for r in runs for v in r['td']]
    out = dict(n_traces=len(runs), offered_keys=s('offered_keys'), accepted_keys=s('accepted_keys'), timely_keys=s('key_on_time'),
               offered_requests=s('offered_movements'), satisfied_targets=s('valid_target_arrivals'),
               physical_processes=s('physical_processes'),
               dedicated_synchronizations=s('samecell_processes'),
               consumed_movements=s('consumed_processes'),
               ordinary_movements=s('ordinary_processes'),
               requests_ever_refused=s('requests_ever_refused'), refusals=s('entry_refusals'),
               unserved_requests=s('unserved'),
               key_install_refusals=s('offered_keys') - s('accepted_keys'),
               accepted_without_timely=s('accepted_without_timely'),
               tasks_failed=sum(x['tasks_failed'] for x in ex),
               authorization_failures=sum(x['authorization_failures'] for x in ex),
               broken_traces=s('broken'),
               confirmation_delay_median_ms=statistics.median(q) if q else None,
               confirmation_delay_p95_ms=pct(q, .95),
               target_delay_median_ms=statistics.median(td) if td else None,
               service_over_500=s('service_over_500'), holding_at_or_over_800=s('holding_at_or_over_800'),
               timely_key_fraction_of_offered=s('key_on_time') / s('offered_keys'),
               satisfied_target_fraction_of_offered=s('valid_target_arrivals') / s('offered_movements'),
               accepted_tasks_with_dedicated_sync=sum(r['accepted_dedicated'] for r in runs),
               accepted_tasks_consumed=sum(r['accepted_consumed'] for r in runs),
               final_refusal_reasons_of_ever_refused_requests={k: sum(r['refusal_reasons'].get(k, 0) for r in runs)
                                                               for k in sorted({k for r in runs for k in r['refusal_reasons']})})
    if any('relocations' in x for x in ex):
        adv = [a for x in ex for a in x['advance_ms']]
        it = [a for x in ex for a in x['search_iterations']]
        out.update(mr_relocations=sum(x['relocations'] for x in ex),
                   mr_requalified=sum(x['requalified'] for x in ex),
                   mr_due_advanced=sum(x['due_advanced'] for x in ex),
                   mr_advance_median_ms=statistics.median(adv) if adv else None,
                   mr_relocated_timely=sum(x['relocated_timely'] for x in ex),
                   mr_relocated_failed=sum(x['relocated_failed'] for x in ex),
                   mr_fallback_blocked_by_pending_relocation=sum(x['fallback_blocked_by_pending_relocation'] for x in ex),
                   mr_relocation_attempts=sum(x['relocation_attempts'] for x in ex),
                   mr_relocation_refusals=sum(x['relocation_refusals'] for x in ex),
                   mr_search_iterations_max=max(it) if it else None,
                   mr_search_iterations_median=statistics.median(it) if it else None,
                   mr_requalification_outcomes={k: sum(x['requalification_outcomes'].get(k, 0) for x in ex)
                                                for k in sorted({k for x in ex for k in x['requalification_outcomes']})})
    if any('mf' in x for x in ex):
        out['mf'] = mf_sum([x['mf'] for x in ex if 'mf' in x])
    if any('mk' in x for x in ex):
        out['mk'] = mf_sum([x['mk'] for x in ex if 'mk' in x])
    return out


def mf_sum(ms):
    """Sum of the per-run counters of the moves in mode WC (numbers and nested count dicts)."""
    out = {}
    for m in ms:
        for k, v in m.items():
            if isinstance(v, dict):
                d = out.setdefault(k, {})
                for kk, vv in v.items():
                    d[kk] = d.get(kk, 0) + vv
            else:
                out[k] = out.get(k, 0) + v
    return {k: (dict(sorted(v.items())) if isinstance(v, dict) else v) for k, v in out.items()}


def per_seed(runs):
    return [{m: int(r['summary'][m]) for m in PER_SEED} | dict(seed=r['summary']['seed'], tasks_failed=r['extra']['tasks_failed'])
            for r in runs]
