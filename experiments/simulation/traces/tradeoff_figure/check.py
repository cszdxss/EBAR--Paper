#!/usr/bin/env python3
"""Check of the trade-off figure against the stored data (standard library only; under 1 s).

Recomputes the plotted series from ../comparison/results/comparison.json (series.py), compares them with the stored
series.json, and checks the statements of the caption: two rows (base regime, 11% qualifying), one marker per
preferred due time (14), and RC coinciding with WC-SB in the three plotted quantities.  The picture itself is
re-drawn by fig_tradeoff.py (needs matplotlib); the check does not compare images.
"""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import series as SR  # noqa: E402

S = SR.series()
FAIL = []


def say(ok, item, exp=None, got=None):
    if ok:
        print(f"OK {item}")
    else:
        FAIL.append(item)
        print(f"DIFF {item} expected {exp} got {got}")


same = all(abs(a["ded_per_key"] - b["ded_per_key"]) < 1e-12 and a["served"] == b["served"] and a["targets"] == b["targets"]
           for rg in S for a, b in zip(S[rg]["WCSB"], S[rg]["S3s"]))
G = {"tradeoff|rows": list(S), "tradeoff|markers_per_series": sorted({len(S[rg][k]) for rg in S for k in ("S2", "WC", "WCSB")})[0]
     if len({len(S[rg][k]) for rg in S for k in ("S2", "WC", "WCSB")}) == 1 else "unequal",
     "tradeoff|rc_coincides_with_wcsb": same, "tradeoff|series_equal_stored": S == json.loads((HERE / "series.json").read_text(encoding="utf-8"))}
for e in json.loads((HERE / "table_values.json").read_text(encoding="utf-8")):
    say(G.get(e["id"]) == e["expected"], e["id"], e["expected"], G.get(e["id"]))
print(f"{len(G)} expected values, {len(FAIL)} differences")
sys.exit(1 if FAIL else 0)
