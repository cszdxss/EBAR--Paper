#!/usr/bin/env python3
"""Summary of the runs on the second RAN implementation (scenarios S2_*).

    python -B analysis/make_s2_summary.py [DIR]        DIR: the directory with plan.tsv and runs/ (default: ..)

Reads DIR/plan.tsv (one line per run: run_id, scenario, label, switch, start_utc, end_utc, options) and
DIR/runs/<run_id>/result.json; writes DIR/results/SECOND_STACK.md and DIR/results/runs.jsonl.
A directory written by the launcher (testbed/ocudu/scripts) holds MANIFEST.jsonl instead of plan.tsv; its runs with
status OK are read then, with a trailing r removed from the label.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent
sys.path.insert(0, str(HERE))
import s2_summary as S2  # noqa: E402

if (ROOT / "plan.tsv").exists():
    lines = [x.split("\t") for x in (ROOT / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
    head = lines[0]
    man = []
    for f in lines[1:]:
        r = dict(zip(head, f + [""] * (len(head) - len(f))))
        man.append({"tag": r["run_id"], "scenario": r["scenario"], "label": r["label"], "start_utc": r["start_utc"],
                    "end_utc": r["end_utc"], "options": r["options"]})
else:
    man = [json.loads(x) for x in (ROOT / "MANIFEST.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    man = [dict(m, label=m["label"][:-1] if m["label"].endswith("r") else m["label"]) for m in man if m.get("status") == "OK"]
plan = sorted({(m["scenario"], m["label"]) for m in man})
rows = []
for m in man:
    r = S2.summarize(ROOT / "runs" / m["tag"], m)
    if r.get("counted") and r.get("xn_arrival"):
        rows.append(r)
drop = ("attempt", "counted", "not_counted_reason", "plan", "plan_line", "driver_rc")
rows.sort(key=lambda r: (r["scenario"], r["label"]))
have = {(r["scenario"], r["label"]) for r in rows}
missing = [p for p in plan if p not in have]

head = ["# Runs on the second RAN implementation", "",
        "%d runs, one per plan line%s. Times in ms from the handover trigger at the CU, median (range). The key identifiers"
        " of CU and UE are compared, not copied." % (len(rows), "" if not missing else "; without a run: " + ", ".join("%s %s" % x for x in missing)), ""]
S = ROOT / "results"
S.mkdir(exist_ok=True)
(S / "SECOND_STACK.md").write_text("\n".join(head + S2.table(rows)) + "\n", encoding="utf-8", newline="\n")
with (S / "runs.jsonl").open("w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        keep = {k: v for k, v in r.items() if k not in drop and "key_id" not in k}
        f.write(json.dumps(keep, ensure_ascii=False) + "\n")
print("runs:", len(rows), "plan lines:", len(plan), "missing:", missing)
