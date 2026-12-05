#!/usr/bin/env python3
"""Flatten {A,B}.json.gz into corridor_cells.csv (one row per phase, cell, policy, start rule), in DIR (default
results/).  Post-processing only, any OS:  python -B analyze.py [DIR]"""
import csv, gzip, json, sys
from pathlib import Path

OUTD = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent / "results"
COLS = ["phase", "N", "S", "T0", "q", "K", "D", "policy", "rule", "due", "offered", "accepted", "confirmed", "not_refreshed_at_d",
        "known_at_o", "accepted_not_confirmed", "dedicated", "carried", "ordinary", "procedures", "requests", "targets",
        "req_delayed", "req_never", "req_delay_mean", "req_delay_p95", "req_delay_max", "req_q_n", "req_q_delayed", "req_q_never",
        "req_nq_n", "req_nq_delayed", "req_nq_never", "key_delay_mean", "key_delay_p95", "grp_span_mean", "grp_span_max",
        "grp_sat_mean", "grp_sat_max", "ms_above_K", "peak", "slots_over_C", "ue_overlap", "stop", "misses", "accept_rc"]


def parse_cell(ck):
    f = dict(x[0:1] and (x[0], x[1:]) for x in ck.split("|"))
    return dict(N=int(f["N"]), S=int(f["S"]), T0=int(f["T"]), q=float(f["q"]), K=int(f["K"]), D=int(f["D"]))


def load():
    rows = []
    for ph in ("A", "B"):
        p = OUTD / f"{ph}.json.gz"
        if not p.exists():
            continue
        with gzip.open(p, "rt") as f:
            d = json.load(f)
        for k, v in d["res"].items():
            parts = k.split("|"); ck = "|".join(parts[:6]); pol, rule = parts[6], parts[7]
            a = v["agg"]; r = dict(phase=ph, **parse_cell(ck), policy=pol, rule=rule, due=v["due"])
            for c in COLS[10:]:
                x = a.get(c)
                r[c] = json.dumps(x, sort_keys=True) if isinstance(x, dict) else x
            rows.append(r)
    return rows


def main():
    rows = load()
    with open(OUTD / "corridor_cells.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} rows -> corridor_cells.csv")


if __name__ == "__main__":
    main()
