"""Worker side of the seeded runs (self-check, dry run and study): one forked pool per arm
library.  A job is (set, law, seed, mode, due, detail); the arm's K = C_start and the
diagnostics switch are fixed per pool, the core and the reopening flag are compiled into the
pool's library.  C_start is applied by overriding the loaded trace's C_start field (the trace
file is not changed); at K = C_start = 2 the override equals the file value.
`input_map` (dry run only) maps a logical set name to the input directory it reads."""
import json, gzip
from common import LAWS, RUNNER, D_MS, B_REQ, load, load_run_class, roundtrip, input_path
from rk import compact_rk

RUN = None
PARAMS = None


def init(so, k, rk_diag=True, input_map=None):
    global RUN, PARAMS
    RUN = load_run_class(RUNNER, load(so, rk=rk_diag))['Run']
    PARAMS = (int(k), bool(rk_diag), dict(input_map or {}))


def job(a):
    setname, law, seed, mode, due, detail = a
    k, rk_diag, imap = PARAMS
    ip = input_path(imap.get(setname, setname), LAWS[law], seed)
    tr = json.loads(ip.read_text())
    tr['C_start'] = k                      # K = C_start (the file value is 2)
    x = RUN(tr, mode, due, k, d_ms=D_MS, breq_ms=B_REQ, rk_diag=rk_diag).execute()
    x.summary.update(set=imap.get(setname, setname), law=law, seed=seed)
    rec = compact_rk(x, D_MS, rk_diag)
    if detail:
        d = dict(keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                 watchdog=x.watchdog_results, key_failures=x.key_failures,
                 install_source=x.install_source, core_rc8_failed_on_ue=x.core_rc8_failed_on_ue)
        if rk_diag:
            d.update(release_diag=x.release_diag, stop_intervals=x.stop_intervals)
        rec['detail'] = roundtrip(d)
    return tuple(a[:5]), rec


def run_all(pool, jobs):
    out = {}
    for k, rec in pool.imap_unordered(job, jobs, chunksize=4):
        out[k] = rec
    return out


def strip(rec):
    return {k: v for k, v in rec.items() if k != 'detail'}


MRF_COMPACT_KEYS = ['summary', 'extra', 'qd', 'td', 'accepted_dedicated', 'accepted_consumed', 'refusal_reasons', 'opp']


def compare(results, saved, fields, set_map=None):
    """results: {(set, law, seed, mode, due): rec}; saved: {(set, law, seed, mode, due): saved record}.
    Every listed field must be identical.  set_map (dry run only) maps a logical set name to the
    saved set name."""
    set_map = set_map or {}
    bad, missing = [], 0
    for k, rec in results.items():
        ref = saved.get((set_map.get(k[0], k[0]),) + tuple(k[1:]))
        if ref is None:
            missing += 1
            bad.append(list(k))
            continue
        mine = roundtrip({f: rec[f] for f in fields})
        if any(mine[f] != ref[f] for f in fields):
            bad.append(list(k))
    return dict(compared_runs=len(results), missing_in_saved=missing, mismatching_runs=len(bad), mismatches=bad[:200],
                identical=not bad, fields=fields)


def load_mrflex_all_runs(path):
    saved = {}
    with gzip.open(path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            s, arm, p, law, seed, mode, due = r['key']
            if s == 'sweep':
                continue
            saved[(s, law, seed, mode, due)] = r
    return saved


def load_sens_all_runs(path, setting='d3100_b500'):
    saved = {}
    with gzip.open(path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            if r['setting'] != setting:
                continue
            s, law, seed, mode, due = r['key']
            saved[(s, law, seed, mode, due)] = r
    return saved
