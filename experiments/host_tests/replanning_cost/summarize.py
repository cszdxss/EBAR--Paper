#!/usr/bin/env python3
"""Reported values of the timing runs of the re-planning cost (timing_session.sh).

    python3 summarize.py DIR        # DIR holds rep1/, rep2/, ... (runs of one or more sessions) -> DIR/REPORTED.json

For each case of replanning_module.jsonl, adapter_with_rule.jsonl and adapter_without_rule.jsonl: the median over
the runs of their medians and of their 99th percentiles, the per-run values, and the spread of the medians
((largest - smallest) / reported value).  Prints the table."""
import json
import statistics
import sys
from pathlib import Path

D = Path(sys.argv[1])
reps = sorted((p for p in D.glob("rep[0-9]*") if p.is_dir()), key=lambda p: int(p.name[3:]))
FILES = ("replanning_module", "adapter_with_rule", "adapter_without_rule")
out = {"runs": [p.name for p in reps], "cases": [],
       "run_sources": (D / "SOURCE.txt").read_text().splitlines() if (D / "SOURCE.txt").exists() else None}
for f in FILES:
    rows = [{d["case"]: d for d in map(json.loads, (p / f"{f}.jsonl").read_text().splitlines()) if "case" in d} for p in reps]
    for case, d0 in rows[0].items():
        rr = [(p.name, r[case]) for p, r in zip(reps, rows) if case in r]
        meds = sorted(r["median_us"] for _, r in rr)
        p99 = sorted(r["p99_us"] for _, r in rr)
        mid = statistics.median(meds)
        item = {"file": f, "case": case, "median_us": round(mid, 4), "p99_us": round(statistics.median(p99), 4),
                "spread_of_medians": round((meds[-1] - meds[0]) / mid, 4) if mid > 0 else 0.0, "runs": len(rr),
                "per_run": [dict({k: r[k] for k in ("reps", "median_us", "p99_us", "max_us", "min_us")}, run=n) for n, r in rr]}
        for k in ("outcome", "tries", "moves", "records", "bookings_live", "bookings"):
            if k in d0:
                item[k] = d0[k]
        out["cases"].append(item)
(D / "REPORTED.json").write_text(json.dumps(out, indent=1) + "\n")
for c in out["cases"]:
    print(f"{c['file']:22s} {c['case']:36s} median {c['median_us']:9.3f}  p99 {c['p99_us']:9.3f}  spread {c['spread_of_medians']:.3f}")
