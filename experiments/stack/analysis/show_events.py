#!/usr/bin/env python3
"""The account's events of one run in time order (ms from o), with the driver's requests.

    python -B show_events.py <tag or part of a tag> [...]
"""
import gzip
import json
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent.parent / "runs"
KEEP = ("ARMED", "INSTALL_REJECTED", "ORDINARY_", "OPPORTUNITY_AUTHORIZED", "FALLBACK_AUTHORIZED", "RRC_SENT_BOUND", "KEY_CONFIRMED",
        "RESOURCE_RELEASED", "SAMECELL_RESOURCES_RETIRED", "OBLIGATION_FAILED", "RELOCATION_")
for part in sys.argv[1:]:
    for d in sorted(x for x in RUNS.iterdir() if part in x.name):
        r = json.loads((d / "result.json").read_text(encoding="utf-8"))
        print(f"== {d.name}  status {r.get('status')}  {r.get('error') or ''}")
        if "obligation" not in r:
            continue
        o = r["obligation"]["exposure_ns_t_h"]
        ev = [(s["sent_ms"], f"driver: {s['what']} (scheduled {s['scheduled_ms']})") for s in r.get("schedule", []) if s["what"] != "query"]
        for ln in gzip.open(d / "ebarxn-target-cucp.log.gz", "rt", errors="replace"):
            if "EBAR_DL event=" not in ln or not any(k in ln for k in KEEP):
                continue
            f = dict(x.split("=", 1) for x in ln.split() if "=" in x)
            t = int(f.get("t_ns", 0))
            if t < o:
                continue
            nf = f.get("next_free_ns", "0")
            ev.append(((t - o) / 1e6, f"CU: {f.get('event')} ue={f.get('ue')} code={f.get('code')}" + (f" reason={f['reason']}" if "reason" in f else "")
                       + (f" next_free={round((int(nf) - o) / 1e6, 1)}" if nf not in ("0", None) else "")))
        for t, x in sorted(ev):
            if t <= 5200:
                print(f"  {t:8.1f}  {x}")
        adm = r.get("admission") or {}
        for k, v in adm.items():
            first = (v.get("first") or "")
            print("  admission probe:", k, first[first.find("event="):][:60])
