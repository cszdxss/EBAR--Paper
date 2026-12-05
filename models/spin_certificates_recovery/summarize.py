#!/usr/bin/env python3
"""Print RESULTS.json as compact tables (result per configuration x property)."""
import json
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "RESULTS.json").read_text(encoding="utf-8"))
pat = sys.argv[1] if len(sys.argv) > 1 else ""
cfg = OrderedDict()
for r in d["runs"]:
    if pat and not r["config"].startswith(pat):
        continue
    v = r.get("result", "?")
    s = "ok" if v == "pass" else ("VIOL(%s)" % r.get("trail_steps") if v == "violation" else v)
    if v == "pass" and not r.get("exhaustive"):
        s += "*nonexh"
    cfg.setdefault(r["config"], {})[r["property"]] = (s, r.get("states_stored"), r.get("depth"), r.get("seconds"))
props = ["SOUND", "SOUND_INV", "COUNT", "GEN", "LIVE", "BOUNDARY_A", "UNREACH"]
for c, pr in cfg.items():
    cells = [f"{p}={pr[p][0]}" for p in props if p in pr]
    mx = max((x[1] or 0) for x in pr.values())
    print(f"{c:40} " + "  ".join(cells) + f"   maxstates={mx}")
