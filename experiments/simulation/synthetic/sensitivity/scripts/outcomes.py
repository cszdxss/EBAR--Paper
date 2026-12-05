"""Per-key outcome classification: the deadline-miss breakdown (Part 1 and Part 2).

Every offered key falls in exactly one of four categories (d = the setting's deadline after
the key origin o = k['t']):

  timely                            accepted and confirmed at q <= o + d
  refused_at_installation           not accepted (the executor's per-UE rule or the core refused
                                    the install)
  refused_at_authorization_or_other accepted, but no procedure was ever authorized for it (its
                                    fallback authorization was refused, e.g. account stopped or
                                    K exhausted, or the fallback was blocked, or never issued)
  accepted_then_failed              accepted AND authorized, but not confirmed by o + d
                                    (confirmation after the deadline, or the task failed before
                                    its confirmation)

'deadline misses after acceptance' = the last two = accepted - timely (the held-out summary field
accepted_without_timely).

Sub-categories are exact when the executor's own diagnostics are given (install_source,
key_failures; new runs only) and reconstructed from the saved key/process records otherwise
(Part 1).  The reconstruction rules are in reconstruct_install_source() and
_never_authorized_reconstructed(); the self-check and the study checks compare them with the
exact diagnostics on the same runs.
"""
import collections

CATS = ['timely', 'refused_at_installation', 'refused_at_authorization_or_other', 'accepted_then_failed']
BIG = 10 ** 20


def reconstruct_install_source(keys, processes):
    """For each refused key install, whether the executor's per-UE rule (busy[u] or pending[u])
    refused it, reconstructed from saved records.  Event order of the executor: at one instant,
    confirm/release (priority 0), timer (1), key (2), request (3), retry (4).
      busy[u] at key time t   : a process of u with start <= t < z, where a process starting AT
                                t counts only if it was started before the key event, i.e. by a
                                timer or by a requalification inside a release (kind 'samecell');
                                rides and ordinary movements start in request/retry events.
      pending[u] at key time t: the last accepted key of u offered before t, if its own procedure
                                has not been released by t (z > t) or it never had one (pending is
                                cleared only by the release of the key's own procedure).
    Refused keys with any code other than 8 are core refusals by construction (the executor's
    rule always answers 8 without calling the core)."""
    procs = collections.defaultdict(list)
    for p in processes:
        procs[p['u']].append(p)
    keyproc = {p['key']: p for p in processes if p['key'] is not None}
    acc = collections.defaultdict(list)
    for k in keys:
        if k['accepted']:
            acc[k['u']].append(k)
    src = {}
    for k in keys:
        if k['accepted']:
            src[k['id']] = 'core_rc0'
            continue
        if k['accept_rc'] != 8:
            src[k['id']] = 'core_rc' + str(k['accept_rc'])
            continue
        t, u = k['t'], k['u']
        busy = any(p['start'] <= t < p['z'] and (p['start'] < t or p['kind'] == 'samecell') for p in procs[u])
        prev = [a for a in acc[u] if a['t'] < t]
        pending = False
        if prev:
            last = max(prev, key=lambda a: a['t'])
            p = keyproc.get(last['id'])
            pending = p is None or p['z'] > t
        if busy or pending:
            src[k['id']] = 'executor_' + ('busy_and_pending' if busy and pending else 'busy' if busy else 'pending')
        else:
            src[k['id']] = 'core_rc8'
    return src


def reconstruct_rc8_failed_on_ue(keys, processes, d_ms, src):
    """For each core DL_BUSY (8) install refusal (per `src`), whether an earlier task of the same
    UE had already FAILED, reconstructed: an earlier accepted key of the UE that was not timely,
    or whose own procedure held the resource for >= 800 ms (the core fails a RUNNING record that
    still holds at its reserved end, authorization + 800) with that end <= the refused offer.
    Exact counterpart in new runs: Run_sens.core_rc8_failed_on_ue (model_phase == DL_FAILED)."""
    keyproc = {p['key']: p for p in processes if p['key'] is not None}
    out = {}
    for k in keys:
        if src.get(k['id']) != 'core_rc8':
            continue
        hit = False
        for a in keys:
            if a['u'] != k['u'] or a['t'] >= k['t'] or not a['accepted']:
                continue
            p = keyproc.get(a['id'])
            if not (a.get('confirmed', BIG) <= a['t'] + d_ms):
                hit = True
            elif p is not None and p['z'] - p['start'] >= 800 and p['start'] + 800 <= k['t']:
                hit = True
        out[k['id']] = hit
    return out


def _never_authorized_reconstructed(k, first_broken):
    if k.get('mr_fallback_blocked'):
        return 'fallback_blocked_by_pending_relocation'
    if first_broken is not None and first_broken <= k['due'] + k['jitter']:
        return 'account_stopped_before_fallback'
    return 'fallback_refused_on_live_account'


def _never_authorized_exact(k, fails):
    if k['id'] in fails:
        rc = fails[k['id']][-1]
        return {10: 'account_stopped_before_fallback'}.get(rc, f'fallback_refused_rc{rc}')
    if k.get('mr_fallback_blocked'):
        return 'fallback_blocked_by_pending_relocation'
    return 'never_issued_other'


def classify(keys, d_ms, first_broken=None, processes=None, install_source=None, key_failures=None):
    """keys: the executed key dicts (x.keys.values() or saved details 'keys').
    Exact sub-categories when install_source AND key_failures are given; reconstructed otherwise
    (then `processes` is required).  Returns counts; every offered key counted once."""
    exact = install_source is not None and key_failures is not None
    src = install_source if exact else reconstruct_install_source(keys, processes)
    fails = {}
    if exact:
        for f in key_failures:
            fails.setdefault(f['id'], []).append(f['rc'])
    cat, sub = collections.Counter(), collections.Counter()
    for k in keys:
        if not k['accepted']:
            c, s = 'refused_at_installation', src[k['id']]
        elif k.get('confirmed', BIG) <= k['t'] + d_ms:
            c, s = 'timely', 'timely'
        elif 'authorized' not in k:
            c = 'refused_at_authorization_or_other'
            s = _never_authorized_exact(k, fails) if exact else _never_authorized_reconstructed(k, first_broken)
        else:
            c = 'accepted_then_failed'
            s = 'confirmation_after_deadline' if k.get('q_observed', -1) > k['t'] + d_ms \
                else 'failed_before_confirmation_confirm_rc' + str(k.get('confirm_rc', 'none'))
        cat[c] += 1
        sub[c + '/' + s] += 1
    out = {c: cat.get(c, 0) for c in CATS}
    out['offered'] = len(keys)
    out['deadline_misses_after_acceptance'] = out['refused_at_authorization_or_other'] + out['accepted_then_failed']
    out['sub'] = dict(sorted(sub.items()))
    out['exact'] = exact
    assert sum(out[c] for c in CATS) == out['offered']
    return out


def add(a, b):
    """Sum two classify() outputs (or None + one output)."""
    if a is None:
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in b.items()}
    out = {}
    for k in CATS + ['offered', 'deadline_misses_after_acceptance']:
        out[k] = a[k] + b[k]
    sub = collections.Counter(a['sub'])
    sub.update(b['sub'])
    out['sub'] = dict(sorted(sub.items()))
    out['exact'] = a['exact'] and b['exact']
    return out
