#!/usr/bin/env python3
"""Writes <results>/CAMPAIGN_MACHINE_SUMMARY.json from plan.tsv and the result files.

    python -B make_machine_summary.py [RESULTS_DIR]     (after analysis/e2e_summarize.py)
The experiment directory is .. (or EBAR_CAMPAIGN_ROOT); RESULTS_DIR is relative to it unless absolute (default results).
"""
import collections
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or HERE.parent).resolve()
sys.path.insert(0, str(HERE))
import campaign_runs as VV
S = F / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)


def jl(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


plans = {}
for name in (VV.PLAN,):
    p = F / name
    if p.exists():
        plans[name] = [list(x) for x in VV.plan_lines(p)]
ended = VV.manifest(F / VV.PLAN)
runs = jl(S / "runs.jsonl")
checks = json.loads((S / "checks.json").read_text(encoding="utf-8"))
four = json.loads((S / "four_modes.json").read_text(encoding="utf-8"))

out = {
    "plans": {name: {"plan_lines": len(lines), "runs": sum(r.get("plan") == name for r in runs),
                     "first_start_utc": min((e.get("start_utc") or "" for e in ended if e.get("plan") == name), default=None),
                     "last_end_utc": max((e.get("end_utc") or "" for e in ended if e.get("plan") == name), default=None)}
              for name, lines in plans.items()},
    "per_scenario": collections.OrderedDict(),
    "automatic_checks": collections.OrderedDict(),
    "runs_with_failed_checks": [r.get("tag") for r in runs if r.get("checks_failed")],
    "four_modes": four,
    "e1": {"runs_complete_before_e1_answer": [r.get("tag") for r in runs if r.get("complete_before_e1_answer")],
           "times_ms": {r.get("tag"): {k: r.get(k) for k in ("t_cp_ms", "t_e1_ms", "t_done_ms", "t_cuup_applied_ms")} for r in runs}},
    "files": {"per_run_table": f"{VV.SUMMARY}/RUNS.csv", "per_run_records": f"{VV.SUMMARY}/runs.jsonl",
              "table_trace": f"{VV.SUMMARY}/TABLE_TRACE.csv", "summary": f"{VV.SUMMARY}/SUMMARY.md", "raw_logs": "runs/<run>/"},
}
for lines in plans.values():
    for ln in lines:
        out["per_scenario"].setdefault(ln[0], {"planned": 0, "runs": 0, "outcome_as_designed": 0})["planned"] += 1
for r in runs:
    d = out["per_scenario"].setdefault(r.get("scenario"), {"planned": 0, "runs": 0, "outcome_as_designed": 0})
    d["runs"] += 1; d["outcome_as_designed"] += bool(r.get("outcome_as_designed"))
for c in checks:
    t = out["automatic_checks"].setdefault(c["check"], {"passed": 0, "checked": 0, "failed_runs": []})
    t["checked"] += 1; t["passed"] += bool(c.get("ok"))
    if not c.get("ok"):
        t["failed_runs"].append({"run": c["tag"], "detail": c.get("detail")})
(S / "CAMPAIGN_MACHINE_SUMMARY.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
print(json.dumps(out["plans"], indent=1))
print("scenarios:", len(out["per_scenario"]), "checks:", len(out["automatic_checks"]), "runs:", len(runs))
