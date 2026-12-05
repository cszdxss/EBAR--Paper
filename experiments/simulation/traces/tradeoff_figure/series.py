#!/usr/bin/env python3
"""Series of the trade-off figure, computed from ../comparison/results/comparison.json (standard library only).

For the base regime (R0) and the regime with 11% qualifying requests (P10), and for TC (key S2), WC, WC-SB (WCSB) and
RC (S3s), one point per preferred due time: mean confirmation delay of the confirmed keys, dedicated synchronizations
per confirmed key, keys confirmed by d in % of offered keys, satisfied targets and delayed requests in % of requests;
ED-S (S0) at its own setting as a single point.

  python -B series.py [OUT.json]     (default: prints whether the result equals the stored series.json)
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = json.loads((HERE.parent / "comparison" / "results" / "comparison.json").read_text(encoding="utf-8"))


def series():
    ser = {}
    for rg in ("R0", "P10"):
        ser[rg] = {}
        for k in ("S2", "WC", "WCSB", "S3s"):
            ser[rg][k] = [dict(due=int(g), delay=x[k]["mean_delay"], ded_per_key=x[k]["dedicated"] / x[k]["confirmed"],
                               served=100 * x[k]["confirmed"] / x[k]["offered"], targets=100 * x[k]["targets"] / x[k]["requests"],
                               delayed=100 * x[k]["requests_delayed"] / x[k]["requests"]) for g, x in C[rg]["fixed"].items()]
        s0 = C[rg]["tuned"]["S0"]
        ser[rg]["S0"] = [dict(due=None, delay=s0["mean_delay"], ded_per_key=s0["dedicated"] / s0["confirmed"], served=100 * s0["confirmed"] / s0["offered"],
                              targets=100 * s0["targets"] / s0["requests"], delayed=100 * s0["requests_delayed"] / s0["requests"])]
    return ser


if __name__ == "__main__":
    S = series()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(S, indent=1) + "\n", encoding="utf-8", newline="\n")
    else:
        print("equal to series.json:", S == json.loads((HERE / "series.json").read_text(encoding="utf-8")))
