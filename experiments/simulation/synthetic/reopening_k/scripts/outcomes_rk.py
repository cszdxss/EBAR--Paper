"""Per-key outcome classification with the causes this study reports (exact, new runs only).

Every offered key falls in exactly one of four categories -- the same four as the
sensitivity study's outcomes.classify() (asserted per run in rk.compact_rk):

  timely                      accepted and confirmed at q <= o + d
  refused_at_installation     not accepted
  refused_at_authorization    accepted, but no procedure was ever authorized for it
                              (outcomes.py: 'refused_at_authorization_or_other')
  accepted_then_not_timely    accepted AND authorized, not confirmed by o + d
                              (outcomes.py: 'accepted_then_failed')

Causes (exact, from the executor's own diagnostics):
  refused_at_installation
    per_ue_rule                  the executor's per-UE rule (UE busy with a procedure or a pending task)
    core_capacity                core DL_CAPACITY (5): the complete account would exceed K or C_start
    ue_blocked_by_failed_record  core DL_BUSY (8) while an installed task of the same UE is FAILED
                                 (a record that failed after its authorization is never collected; reopening does not change that)
    core_busy_other              core DL_BUSY (8) without a FAILED task of the UE
    account_stop                 core DL_BROKEN (10): the account was stopped at the install
    core_other_rc<N>             any other core code
  refused_at_authorization
    account_stop                 the fallback authorization was refused DL_BROKEN (10)
    core_capacity                the fallback authorization was refused DL_CAPACITY (5) or DL_BUSY (8,
                                 physical holders >= K)
    pending_relocation           the fallback was blocked because the task's relocation was still pending
    other_rc<N> / never_issued   anything else
  accepted_then_not_timely
    confirmation_after_d         the confirmation was observed after o + d
    holding_bound_failure        the procedure's confirmation came at or after a + 800, so the core
                                 failed the task at its holding bound before the confirmation
    other_confirm_rc<N>          anything else
"""
import collections

CATS_RK = ['timely', 'refused_at_installation', 'refused_at_authorization', 'accepted_then_not_timely']
BIG = 10 ** 20
L_HOLD = 800


def classify_rk(keys, d_ms, processes, install_source, key_failures, core_rc8_failed_on_ue):
    keyproc = {p['key']: p for p in processes if p['key'] is not None}
    fails = {}
    for f in key_failures:
        fails.setdefault(f['id'], []).append(f['rc'])
    cat, sub = collections.Counter(), collections.Counter()
    for k in keys:
        if not k['accepted']:
            c = 'refused_at_installation'
            s = install_source[k['id']]
            if s.startswith('executor_'):
                s = 'per_ue_rule'
            elif s == 'core_rc5':
                s = 'core_capacity'
            elif s == 'core_rc8':
                s = 'ue_blocked_by_failed_record' if core_rc8_failed_on_ue.get(k['id']) else 'core_busy_other'
            elif s == 'core_rc10':
                s = 'account_stop'
            else:
                s = 'core_other_' + s[len('core_'):]
        elif k.get('confirmed', BIG) <= k['t'] + d_ms:
            c, s = 'timely', 'timely'
        elif 'authorized' not in k:
            c = 'refused_at_authorization'
            if k['id'] in fails:
                rc = fails[k['id']][-1]
                s = {10: 'account_stop', 5: 'core_capacity', 8: 'core_capacity'}.get(rc, f'other_rc{rc}')
            elif k.get('mr_fallback_blocked'):
                s = 'pending_relocation'
            else:
                s = 'never_issued'
        else:
            c = 'accepted_then_not_timely'
            p = keyproc.get(k['id'])
            if k.get('q_observed', -1) > k['t'] + d_ms:
                s = 'confirmation_after_d'
            elif p is not None and p['q'] - p['start'] >= L_HOLD:
                s = 'holding_bound_failure'
            else:
                s = 'other_confirm_rc' + str(k.get('confirm_rc', 'none'))
        cat[c] += 1
        sub[c + '/' + s] += 1
    out = {c: cat.get(c, 0) for c in CATS_RK}
    out['offered'] = len(keys)
    out['sub'] = dict(sorted(sub.items()))
    assert sum(out[c] for c in CATS_RK) == out['offered']
    return out


def add_rk(a, b):
    if a is None:
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in b.items()}
    out = {k: a[k] + b[k] for k in CATS_RK + ['offered']}
    sub = collections.Counter(a['sub'])
    sub.update(b['sub'])
    out['sub'] = dict(sorted(sub.items()))
    return out


# Causes grouped as the report columns.
CAUSE_GROUPS = {
    'core_capacity': ['refused_at_installation/core_capacity', 'refused_at_authorization/core_capacity'],
    'per_ue_rule': ['refused_at_installation/per_ue_rule'],
    'account_stop': ['refused_at_installation/account_stop', 'refused_at_authorization/account_stop'],
    'ue_blocked_by_failed_record': ['refused_at_installation/ue_blocked_by_failed_record'],
    'pending_relocation': ['refused_at_authorization/pending_relocation'],
    'holding_bound_failure': ['accepted_then_not_timely/holding_bound_failure'],
    'confirmation_after_d': ['accepted_then_not_timely/confirmation_after_d'],
}


def cause_groups(sub):
    out = {g: sum(sub.get(s, 0) for s in ss) for g, ss in CAUSE_GROUPS.items()}
    named = {s for ss in CAUSE_GROUPS.values() for s in ss}
    out['other'] = sum(v for s, v in sub.items() if s not in named and not s.startswith('timely/'))
    return out
