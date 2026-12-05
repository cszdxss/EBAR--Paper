"""Policies, fault mixes and the study grid (all fixed here; the runner reads nothing else)."""

BASE = dict(per_du=False, retire=False, timer=None, assoc_release=False, epoch=False, lease=None, oracle=False)
POLICIES = {
    # P0: baseline quarantine.  No cleanup command; a claim comes back only on the procedure's own
    # release evidence.  Core option retire_failed off.
    'P0': dict(BASE),
    # P0d: P0 with one account per DU (3 accounts of K each), to separate that effect
    # from the give-back rule of P3d.
    'P0d': dict(BASE, per_du=True),
    # P1(T): cleanup command at the failure; give back on the command's answer or T ms after the
    # failure, whichever is first (timer release regardless of evidence).
    'P1_500': dict(BASE, retire=True, timer=500),
    'P1_1000': dict(BASE, retire=True, timer=1000),
    'P1_2000': dict(BASE, retire=True, timer=2000),
    'P1_5000': dict(BASE, retire=True, timer=5000),
    # P2: cleanup command at the failure; give back on its answer, and give back every claim toward a
    # DU when that DU's F1 association drops (Atlas-style bulk release).
    'P2': dict(BASE, retire=True, assoc_release=True),
    # P3: certificate-based: give back only on the matching answer to the cleanup command (C-REL) or
    # when the same DU completes F1 Setup on a new association (C-EPOCH).
    'P3': dict(BASE, retire=True, epoch=True),
    # P3d: P3 with one account per DU (keys charged to the serving DU at installation, handovers
    # to the target DU); each account has K and C_start.
    'P3d': dict(BASE, per_du=True, retire=True, epoch=True),
    # P4(T_lease): DU-enforced lease (needs a DU change): the simulated DU drops any context still
    # live T_lease*(1+eps)+delta after dispatch; the CU gives the claim back at T_lease + margin.
    # Cleanup command and C-REL as in P3; no C-EPOCH.
    'P4_1000': dict(BASE, retire=True, lease=1000),
    'P4_5000': dict(BASE, retire=True, lease=5000),
    # ORACLE (reference, reads the ground-truth ledger): cleanup command as in P3; the claim of a failed
    # or faulted procedure is given back at the instant the ledger records the DU's release.
    'ORACLE': dict(BASE, retire=True, oracle=True),
    # hybrids: P3 certificates plus the DU-enforced lease of P4_1000, whichever comes first
    'P3_P4': dict(BASE, retire=True, epoch=True, lease=1000),
    'P3d_P4': dict(BASE, per_du=True, retire=True, epoch=True, lease=1000),
}
POLICY_ORDER = list(POLICIES)
MIXES = {
    'mix': [('a', 0.40), ('b', 0.25), ('c', 0.25), ('d', 0.10)],
    'a': [('a', 1.0)], 'b': [('b', 1.0)], 'c': [('c', 1.0)], 'd': [('d', 1.0)],
}
NS = [4, 8, 16, 32]
KS = [2, 4]
PS = [0.0, 0.01, 0.05, 0.1, 0.2]
SEEDS = list(range(9300001, 9300041))      # 40 traces, fixed
T_END = 42000          # ms; events after it are not simulated, open claims are censored there
LEASE_MARGIN = 50      # ms, CU-side margin over T_lease (drift bound 1e-4 * T_lease + DU timer 20 ms < 50)
MODE, DUE = 'ED', 40   # immediate dedicated refresh (the ED setting of the held-out studies)


def av_cfg(policy, p, mix):
    return dict(POLICIES[policy], p=p, mix=MIXES.get(mix, MIXES['mix']), t_end=T_END, lease_margin=LEASE_MARGIN)


def grid():
    """(N, K, p, mix) cells; p = 0 is run once (the mix is irrelevant there)."""
    out = []
    for N in NS:
        for K in KS:
            out.append((N, K, 0.0, 'none'))
            for p in PS[1:]:
                for mix in MIXES:
                    out.append((N, K, p, mix))
    return out
