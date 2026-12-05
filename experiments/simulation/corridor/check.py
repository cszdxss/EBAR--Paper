#!/usr/bin/env python3
"""Re-run four corridor cells and compare every aggregated value with results/A.json.gz and results/B.json.gz.

  python3 -B check.py     # Linux, gcc; under a minute

Cells: phase A at N 24, S 5 s, T0 11.3 s, K 4, D 15 s with q 1 and 0.5 (all six policies, rule (a)); phase B N 48
(rule (a)) and the centre cell with rule (b) for WC and TC.  One line per cell and policy; exit status 0 if all equal.
"""
import gzip, json, sys
import common as CM
import corridor as CO


def stored(phase):
    with gzip.open(CM.RESULTS / f"{phase}.json.gz", "rt") as f:
        d = json.load(f)
    return d["res"], d["trained"]


def main():
    jobs = [("A", dict(CO.CENTRE, q=1.0), CO.POLICIES, ("a",)),
            ("A", dict(CO.CENTRE, q=0.5), CO.POLICIES, ("a",)),
            ("B", dict(CO.CENTRE, N=48), CO.POLICIES, ("a",)),
            ("B", dict(CO.CENTRE), ["WC", "TC"], ("b",))]
    bad = 0
    for phase, c, pols, rules in jobs:
        res_s, tr_s = stored(phase)
        res, trained = {}, {}
        CO.run_cell(c, pols, rules, res, trained)
        for k, v in res.items():
            key = "|".join(map(str, k))
            want = res_s[key]
            got = json.loads(json.dumps(v))
            eq = got == want
            if k[2] == "b":
                eq &= json.loads(json.dumps(trained[(k[0], k[1])])) == tr_s[f"{k[0]}|{k[1]}"]
            bad += not eq
            a = got["agg"]
            print(f"{'OK  ' if eq else 'DIFF'} {phase} {key}: due {got['due']}, confirmed {a['confirmed']}, dedicated "
                  f"{a['dedicated']}, refused at o {a['known_at_o']}, targets {a['targets']}", flush=True)
    print("all values equal to the stored results" if not bad else f"{bad} cells differ from the stored results")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
