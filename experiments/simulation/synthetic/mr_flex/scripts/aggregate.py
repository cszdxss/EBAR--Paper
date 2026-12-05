"""Aggregation over complete request populations (MR-flex study).

Based on the MR study's aggregate.py.  `compact` and `population` keep every metric of that file
and add the opportunity split (associated vs background requests, eligibility, rides and
relocations by origin) and the MR-flex diagnostics.  Every offered key and every offered
request of every trace is counted.
"""
import statistics
from common import pct

PER_SEED = ['offered_keys', 'accepted_keys', 'key_on_time', 'offered_movements', 'valid_target_arrivals', 'physical_processes',
            'samecell_processes', 'consumed_processes', 'ordinary_processes', 'entry_refusals', 'requests_ever_refused',
            'accepted_without_timely']
MR_STUDY_COMPACT_KEYS = ['summary', 'extra', 'qd', 'td', 'accepted_dedicated', 'accepted_consumed', 'refusal_reasons']
NEW_EXTRA_KEYS = {'relocation_refusal_reasons', 'flex_enabled', 'flex_admitted', 'flex_beyond_old_due', 'flex_due_later',
                  'flex_due_earlier', 'flex_due_same', 'flex_shift_ms', 'flex_due_after_accept_ms', 'flex_iterations',
                  'flex_final_due_after_accept_ms', 'flex_refusal_causes', 'flex_refused_where_mr_rule_would_admit'}


def compact(x):
    """Per-run record small enough to ship between processes; x is an executed Run."""
    ks = list(x.keys.values()); reqs = list(x.reqs.values())
    ex = {k: v for k, v in x.extra.items() if k != 'phase_by_key'}
    byid = {r['id']: r for r in reqs}
    assoc = [r for r in reqs if r['origin_key'] is not None]; bg = [r for r in reqs if r['origin_key'] is None]
    origin = lambda p: 'assoc' if byid[p['request']]['origin_key'] is not None else 'bg'
    opp = dict(assoc_requests=len(assoc), assoc_eligible=sum(bool(r['eligible']) for r in assoc),
               bg_requests=len(bg), bg_eligible=sum(bool(r['eligible']) for r in bg),
               rides_assoc=sum(p['kind'] == 'ride' and origin(p) == 'assoc' for p in x.proc),
               rides_bg=sum(p['kind'] == 'ride' and origin(p) == 'bg' for p in x.proc),
               relocations_assoc=sum(p.get('mr_relocation_key') is not None and origin(p) == 'assoc' for p in x.proc),
               relocations_bg=sum(p.get('mr_relocation_key') is not None and origin(p) == 'bg' for p in x.proc))
    return dict(summary=x.summary, extra=ex,
                qd=[k['confirmed'] - k['t'] for k in ks if 'confirmed' in k],
                td=[r['satisfied'] - r['t'] for r in reqs if r.get('satisfied') is not None],
                accepted_dedicated=sum(1 for k in ks if k['accepted'] and k.get('carrier') == 'samecell'),
                accepted_consumed=sum(1 for k in ks if k['accepted'] and k.get('carrier') == 'ride'),
                refusal_reasons=_reasons(reqs), opp=opp)


def _reasons(reqs):
    out = {}
    for r in reqs:
        if r.get('refusals'):
            out[r.get('last_refusal', 'unknown')] = out.get(r.get('last_refusal', 'unknown'), 0) + 1
    return out


def _sumdict(ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            out[k] = out.get(k, 0) + v
    return dict(sorted(out.items()))


def population(runs):
    """Complete-population report for one cell; runs are `compact` records.  The first
    block has the content of the MR study's population()."""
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
                                                for k in sorted({k for x in ex for k in x['requalification_outcomes']})},
                   relocation_refusal_reasons=_sumdict(x.get('relocation_refusal_reasons', {}) for x in ex))
    if any('flex_admitted' in x for x in ex):
        sh = [a for x in ex for a in x['flex_shift_ms']]
        da = [a for x in ex for a in x['flex_due_after_accept_ms']]
        fd = [a for x in ex for a in x['flex_final_due_after_accept_ms']]
        fi = [a for x in ex for a in x['flex_iterations']]
        out.update(flex_admitted=sum(x['flex_admitted'] for x in ex),
                   flex_beyond_old_due=sum(x['flex_beyond_old_due'] for x in ex),
                   flex_due_later=sum(x['flex_due_later'] for x in ex),
                   flex_due_earlier=sum(x['flex_due_earlier'] for x in ex),
                   flex_due_same=sum(x['flex_due_same'] for x in ex),
                   flex_shift_median_ms=statistics.median(sh) if sh else None,
                   flex_due_after_accept_median_ms=statistics.median(da) if da else None,
                   flex_final_due_after_accept_median_ms=statistics.median(fd) if fd else None,
                   flex_iterations_max=max(fi) if fi else None,
                   flex_refusal_causes=_sumdict(x['flex_refusal_causes'] for x in ex),
                   flex_refused_where_mr_rule_would_admit=sum(x['flex_refused_where_mr_rule_would_admit'] for x in ex))
    if all('opp' in r for r in runs):
        out['opportunity'] = _sumdict(r['opp'] for r in runs)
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
    return [{m: int(r['summary'][m]) for m in PER_SEED} | dict(seed=r['summary']['seed'], tasks_failed=r['extra']['tasks_failed'],
                                                               accepted_consumed=r['accepted_consumed'])
            for r in runs]
