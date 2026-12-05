"""Trace generator for the availability study (N UEs, 3 cells/DUs A, B, C under one CU).

Arrival process: the held-out trace generator (../synthetic/common/executor/generator.py),
generalised from 6 UEs to N UEs with the SAME per-UE process:
  * refresh keys: 10*N keys; key i arrives at 100 + floor(i*3600/N) + U{0..29} ms and belongs to
    UE i%N+1, i.e. every UE receives one key every 3.6 s; the trace lasts about 36 s.
  * associated handover request: with probability prob=0.7 per key, at t + U{lo..hi} (0..3000 ms),
    same UE, target B or C, expires 2400 ms later, eligible with probability 0.85.
  * background handover request: with probability 0.3 per key slot, at t + U{0..599}, UE uniform
    on 1..N, target A/B/C, always eligible, expires 2400 ms later.
  * service law: 'uniform' (dedicated U{100..300}, F1 handover U{180..400}) or
    'near_boundary_tail' (3% U{900..1100}, 10% U{600..700}); release tail z-q U{20..80};
    timer jitter U{0..10}.
At N = 6 the draws equal those of the held-out trace generator (same RNG streams, same formulas);
gen_selfcheck() compares them with the stored trace files.

Fault draws (read only by the simulated environment, never by a policy): every key and
every request carries a dict 'fz' of pre-drawn uniforms and fault parameters, from its own RNG
stream (seed, item, 'fault').  Whether and which fault a dispatched procedure meets is decided
at dispatch from fz and the run's (p, mix), so all policies and all p values see the same
draws (common random numbers; faults are nested in p).
"""
import hashlib, math, random

def rng(seed, i, purpose):
    return random.Random(int(hashlib.sha256(f'{seed}:{i}:{purpose}'.encode()).hexdigest()[:16], 16))

def service(seed, i, purpose, sc, tail):
    r = rng(seed, i, purpose); p = r.random(); ordinary = r.randrange(100, 301) if sc else r.randrange(180, 401)
    if tail and p < .03: return r.randrange(900, 1101)
    if tail and p < .13: return r.randrange(600, 701)
    return ordinary

# fault-parameter distributions (all times in ms)
OUTAGE_MEDIAN, OUTAGE_SIGMA, OUTAGE_MIN, OUTAGE_MAX = 3000.0, 1.0, 200, 120000   # F-b: lognormal
SLOW_XM, SLOW_ALPHA = 1000.0, 1.2                                                  # F-c: Pareto
CMD_LO, CMD_HI = 5, 50          # DU answers a release command after U[5,50] ms (responsive DU)
REACCESS_LO, REACCESS_HI = 100, 500   # UE back after a failure / reselection, U[100,500] ms
LEASE_RHO, LEASE_DELTA_HI = 1e-4, 20  # P4: DU clock drift bound and DU timer granularity

def fault_draws(seed, item):
    r = rng(seed, item, 'fault')
    uf = r.random(); kind_u = r.random(); drop_frac = r.random()
    z = r.gauss(0.0, 1.0)
    outage = int(min(OUTAGE_MAX, max(OUTAGE_MIN, round(OUTAGE_MEDIAN * math.exp(OUTAGE_SIGMA * z)))))
    u = 1.0 - r.random()              # (0,1]
    slow = int(round(SLOW_XM / u ** (1.0 / SLOW_ALPHA)))
    cmd = r.randrange(CMD_LO, CMD_HI + 1)
    reaccess = r.randrange(REACCESS_LO, REACCESS_HI + 1)
    eps = r.uniform(-LEASE_RHO, LEASE_RHO); delta = r.randrange(0, LEASE_DELTA_HI + 1)
    return dict(uf=uf, kind_u=kind_u, drop_frac=drop_frac, outage=outage, slow=slow, cmd=cmd,
                reaccess=reaccess, lease_eps=eps, lease_delta=delta)

def gen(seed, cfg, N=6, faults=True):
    keys = []; reqs = []
    for i in range(10 * N):
        r = rng(seed, i, 'key'); t = 100 + (i * 3600) // N + r.randrange(30); u = i % N + 1
        keys.append(dict(id=i + 1, t=t, u=u, sc_service=service(seed, i, 'sc_service', True, cfg['tail']),
                         tail=r.randrange(20, 81), jitter=r.randrange(11)))
        r = rng(seed, i, 'associated_request')
        if r.random() < cfg['prob']:
            at = t + r.randrange(cfg['lo'], cfg['hi'] + 1)
            reqs.append(dict(id=i * 2 + 1, t=at, u=u, target=r.choice(['B', 'C']), expires=at + 2400,
                             eligible=r.random() < .85,
                             f1_service=service(seed, i, 'associated_service', False, cfg['tail']),
                             tail=r.randrange(20, 81), origin_key=i + 1))
        r = rng(seed, i, 'background_request')
        if cfg['name'] != 'no_opportunity' and r.random() < .3:
            at = t + r.randrange(600)
            reqs.append(dict(id=i * 2 + 2, t=at, u=r.randrange(1, N + 1), target=r.choice(['A', 'B', 'C']),
                             expires=at + 2400, eligible=True,
                             f1_service=service(seed, i, 'background_service', False, cfg['tail']),
                             tail=r.randrange(20, 81), origin_key=None))
    tr = dict(seed=seed, config=cfg, C_start=cfg['C'], keys=keys, requests=reqs)
    if faults:
        tr['N'] = N
        for k in keys: k['fz'] = fault_draws(seed, f'k{k["id"]}')
        for q in reqs: q['fz'] = fault_draws(seed, f'r{q["id"]}')
    return tr

UNIFORM = dict(name='uniform', prob=0.7, lo=0, hi=3000, K=2, C=2, due=1700, tail=False)   # 'due' is metadata only
TAIL = dict(name='near_boundary_tail', prob=0.7, lo=0, hi=3000, K=2, C=2, due=2580, tail=True)
