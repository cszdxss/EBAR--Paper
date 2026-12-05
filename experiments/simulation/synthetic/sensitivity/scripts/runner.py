"""Worker side of the seeded runs (self-check, dry run and study): one forked pool per bridge
build.  A job is (set, law, seed, mode, due, detail); the setting's d and B_req are fixed per
pool, B_svc is compiled into the pool's bridge.  `input_map` (dry run only) maps a logical set
name to the input directory it reads."""
import json
from common import LAWS, K, RUNNER, load, load_run_class, roundtrip, input_path
from sens import compact_sens

RUN = None
PARAMS = None


def init(so, d_ms, breq_ms, input_map=None):
    global RUN, PARAMS
    RUN = load_run_class(RUNNER, load(so))['Run']
    PARAMS = (d_ms, breq_ms, dict(input_map or {}))


def job(a):
    setname, law, seed, mode, due, detail = a
    d_ms, breq_ms, imap = PARAMS
    ip = input_path(imap.get(setname, setname), LAWS[law], seed)
    x = RUN(json.loads(ip.read_text()), mode, due, K, d_ms=d_ms, breq_ms=breq_ms).execute()
    x.summary.update(set=imap.get(setname, setname), law=law, seed=seed)
    rec = compact_sens(x, d_ms)
    if detail:
        rec['detail'] = roundtrip(dict(keys=list(x.keys.values()), requests=list(x.reqs.values()), processes=x.proc,
                                       watchdog=x.watchdog_results, key_failures=x.key_failures,
                                       install_source=x.install_source, core_rc8_failed_on_ue=x.core_rc8_failed_on_ue))
    return tuple(a[:5]), rec


def run_all(pool, jobs):
    out = {}
    for k, rec in pool.imap_unordered(job, jobs, chunksize=4):
        out[k] = rec
    return out


def strip(rec):
    return {k: v for k, v in rec.items() if k != 'detail'}


MRF_COMPACT_KEYS = ['summary', 'extra', 'qd', 'td', 'accepted_dedicated', 'accepted_consumed', 'refusal_reasons', 'opp']


def compare_to_mrflex(results, saved, set_map=None):
    """results: {(set, law, seed, mode, due): rec}; saved: {(set, law, seed, mode, due): MR-flex ALL_RUNS record}.
    Every stored compact field must be identical; the only difference allowed is this study's added 'sens'.
    set_map (dry run only) maps a logical set name to the saved set name."""
    set_map = set_map or {}
    bad = []
    for k, rec in results.items():
        ref = saved.get((set_map.get(k[0], k[0]),) + tuple(k[1:]))
        mine = roundtrip({f: rec[f] for f in MRF_COMPACT_KEYS})
        if ref is None or any(mine[f] != ref[f] for f in MRF_COMPACT_KEYS):
            bad.append(list(k))
    return dict(compared_runs=len(results), mismatching_runs=len(bad), mismatches=bad[:200], identical=not bad)


def load_mrflex_all_runs(path):
    import gzip
    saved = {}
    with gzip.open(path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            s, arm, p, law, seed, mode, due = r['key']
            if s == 'sweep':
                continue
            saved[(s, law, seed, mode, due)] = r
    return saved
