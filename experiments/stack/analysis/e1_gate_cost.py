#!/usr/bin/env python3
"""What the E1 completion rule (called the gate in the scripts) costs in runs without an injected E1 fault.

    python -B analysis/e1_gate_cost.py [RESULTS_DIR]     reads <results>/runs.jsonl and the target CU-CP log of each run

For every run with a confirmed key outside the E1F_* scenarios, from the target CU-CP log: the key-changing E1
request of the refresh (EBAR_E1X4 UP_PENDING), the attribution of its answer (UP_EVIDENCED, t_e1), the verified
Complete handed to the E1 bookkeeping (UP_COMPLETED, or CP_WAITING_UP when the answer is not there yet, t_cp) and
EBAR_DL KEY_CONFIRMED (t_done).  Writes <results>/E1_GATE_COST.md.
"""
import gzip
import json
import os
import re
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or HERE.parent).resolve()
sys.path.insert(0, str(HERE))
import campaign_runs as VV  # noqa: E402

S = F / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
E14 = re.compile(r"EBAR_E1X4 event=(UP_PENDING|UP_EVIDENCED|UP_COMPLETED|CP_WAITING_UP) t_ns=(\d+) ue=(\d+) .*?operation=(\d+) generation=(\d+)")
KC = re.compile(r"EBAR_DL event=KEY_CONFIRMED t_ns=(\d+) .*? ue=(\d+) .*?operation=(\d+) .*?code=0 ")


def read(tag):
    d = F / "runs" / tag
    ue2 = str(json.loads((d / "result.json").read_text(encoding="utf-8"))["ue_ids"]["UE2_target"])
    ev = {}
    kc = None
    with gzip.open(d / "ebarxn-target-cucp.log.gz", "rt", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if "EBAR_E1X4 event=" in raw:
                m = E14.search(raw)
                if m and m[3] == ue2 and int(m[5]) >= 1:
                    ev.setdefault((m[1], m[4]), int(m[2]))
            elif kc is None and "KEY_CONFIRMED" in raw:
                m = KC.search(raw)
                if m and m[2] == ue2:
                    kc = (int(m[1]), m[3])
    if not kc:
        return None
    g = lambda k: ev.get((k, kc[1]))
    ms = lambda a, b: (b - a) / 1e6 if a is not None and b is not None else None
    return dict(answer_after_request=ms(g("UP_PENDING"), g("UP_EVIDENCED")), complete_after_answer=ms(g("UP_EVIDENCED"), g("UP_COMPLETED")),
                done_after_complete=ms(g("UP_COMPLETED"), kc[0]), waited=g("CP_WAITING_UP") is not None)


def cell(v):
    v = sorted(x for x in v if x is not None)
    return f"{st.median(v):.2f} ({v[0]:.2f}–{v[-1]:.2f})" if v else "–"


rows = [json.loads(x) for x in (S / "runs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
rows = [r for r in rows if VV.counted(r) and r.get("t_done_ms") is not None and not str(r["scenario"]).startswith("E1F")]
by = {}
for r in rows:
    x = read(r["tag"])
    if x:
        by.setdefault(r.get("executor") or "?", []).append(x)
md = ["# The E1 completion rule in runs without an injected E1 fault", "",
      "Runs with a confirmed key outside the `E1F_*` scenarios. Times in ms, median (range), from the target CU-CP's log: "
      "request = `UP_PENDING` (the key-changing E1 request is issued), answer = `UP_EVIDENCED`, Complete = `UP_COMPLETED`, "
      "confirmation = `KEY_CONFIRMED`.", "",
      "| Executor | Runs | Answer attributed after the request | Complete verified after the answer | Confirmation after the Complete | Runs in which the Complete waited for the answer |",
      "|---|---|---|---|---|---|"]
tot = []
for ex in sorted(by):
    xs = by[ex]
    tot += xs
    md.append(f"| {ex} | {len(xs)} | {cell([x['answer_after_request'] for x in xs])} | {cell([x['complete_after_answer'] for x in xs])} | "
              f"{cell([x['done_after_complete'] for x in xs])} | {sum(x['waited'] for x in xs)} |")
md.append(f"| all | {len(tot)} | {cell([x['answer_after_request'] for x in tot])} | {cell([x['complete_after_answer'] for x in tot])} | "
          f"{cell([x['done_after_complete'] for x in tot])} | {sum(x['waited'] for x in tot)} |")
(S / "E1_GATE_COST.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print("\n".join(md))
