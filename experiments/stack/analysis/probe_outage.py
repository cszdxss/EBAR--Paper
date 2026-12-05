#!/usr/bin/env python3
"""User-plane outage of UE2 in the 20 ms probe rounds, counted over the whole interval [o, o + 5 s].

    python -B probe_outage.py [RESULTS_DIR]    reads <results>/runs.jsonl and runs/<tag>/result.json of the four-mode runs
                                               with an echo probe every 20 ms (option --probe-interval-ms 20)
Writes <results>/PROBE_OUTAGE.md.  The experiment directory is .. (or EBAR_CAMPAIGN_ROOT).

Unlike the summary, which counts a lost request or a gap only after o, this script counts every request sent in
[o, o + 5 s]. That includes the outage of the UE arriving by Xn around o and, inside it, ED's synchronization about
40 ms after o. The send time of an unanswered request is interpolated between its answered neighbours (as in the
summary); requests before the first answered one are extrapolated back from it with the median send interval of the
next answered requests. A stretch without replies in progress at o counts from o. "Time without replies" and "first
reply after o" use the reply times only.
"""
import json
import math
import os
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or HERE.parent).resolve()
sys.path.insert(0, str(HERE))
import campaign_runs as VV
S = F / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
T975 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365, 9: 2.306, 10: 2.262}
rows = [json.loads(x) for x in (S / "runs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
probe20 = lambda r: " --probe-interval-ms 20 " in " " + " ".join(str(r.get("options") or "").split()) + " "
rows = [r for r in rows if probe20(r) and r.get("scenario") in ("ED_Q", "WD_Q", "MR_Q", "WC_Q") and VV.counted(r)]
# the round of a run: the label of its plan line
rnd = lambda r: r["label"]
if not rows:
    (S / "PROBE_OUTAGE.md").write_text("# User-plane outage of the refreshed UE in the 20 ms probe rounds\n\nNo run with `--probe-interval-ms 20`.\n",
                                       encoding="utf-8", newline="\n")
    sys.exit(0)
per = {}
for r in rows:
    res = json.loads((F / "runs" / r["tag"] / "result.json").read_text(encoding="utf-8"))
    reps = ((res.get("endpoints") or {}).get("E3_probe") or {}).get("replies") or []
    iv = (res.get("probe") or {}).get("interval_s", 0.02) * 1000.0
    bys = sorted(reps, key=lambda x: x["seq"])
    steps = [(b["send_ms"] - a["send_ms"]) / (b["seq"] - a["seq"]) for a, b in zip(bys[:40], bys[1:41])]
    slope = statistics.median(steps)
    est = {x["seq"]: x["send_ms"] for x in bys}                                   # answered: measured send time
    for k in range(1, bys[0]["seq"]):                                             # before the first answered request
        est[k] = bys[0]["send_ms"] - (bys[0]["seq"] - k) * slope
    for a, b in zip(bys, bys[1:]):                                                # between two answered requests
        for k in range(a["seq"] + 1, b["seq"]):
            est[k] = a["send_ms"] + (k - a["seq"]) * (b["send_ms"] - a["send_ms"]) / (b["seq"] - a["seq"])
    answered = {x["seq"] for x in reps}
    sent = [k for k, t in est.items() if 0 <= t <= 5000]
    unanswered = [k for k in sent if k not in answered]
    byr = sorted(x["reply_ms"] for x in reps)
    pts = [t for t in byr if 0 <= t <= 5000]
    before = [t for t in byr if t < 0]
    edges = [0.0] + pts + [5000.0]
    # time without a reply in stretches longer than 100 ms inside [0, 5000]; the first stretch starts at o
    first_gap = (pts[0] - (before[-1] if before else -1e9)) if pts else 5000.0
    silent = 0.0
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        true_len = first_gap if i == 0 else b - a
        if true_len > 100:
            silent += b - a
    per.setdefault(rnd(r), {})[r["scenario"][:2]] = dict(
        tag=r["tag"], sent=len(sent), unanswered=len(unanswered), unanswered_ms=round(len(unanswered) * iv, 1),
        first_reply_after_o=round(pts[0], 1) if pts else None, silent_ms=round(silent, 1), slope=round(slope, 3),
        sum_I_UL_ms=r.get("sum_I_UL_ms"), summary_lost=r.get("probe_lost_0_5s"))


def contrast(a, b, key):
    d = [per[k][a][key] - per[k][b][key] for k in sorted(per) if a in per[k] and b in per[k] and per[k][a][key] is not None and per[k][b][key] is not None]
    n = len(d); m = statistics.mean(d); sd = statistics.stdev(d) if n > 1 else 0.0
    h = T975.get(n, 1.96) * sd / math.sqrt(n) if n > 1 else 0.0
    pos = sum(x > 0 for x in d)
    return f"{m:.1f} ({m - h:.1f} … {m + h:.1f}); range {min(d):.1f} … {max(d):.1f}; positive in {pos} of {n}"


md = ["# User-plane outage of the refreshed UE in the 20 ms probe rounds", "",
      "Rounds of the four modes with the option `--probe-interval-ms 20`: echo request every 20 ms from the UPF to UE2. Times in ms from $o$.", "",
      "Counted over all requests sent in $[o, o+5\\,\\mathrm{s}]$ (send time of an unanswered request interpolated between its answered neighbours; before the first answered request, extrapolated with the local send interval). "
      "\"Time without replies\" is the total length, inside the interval, of the stretches longer than 100 ms without an echo reply; "
      "a stretch in progress at $o$ is counted from $o$.", "",
      "| Round | Mode | Requests sent in the interval | Without reply | × 20 ms | First reply after $o$ | Time without replies | Sum of $I_{UL}$ | Lost in the summary's count |",
      "|---|---|---|---|---|---|---|---|---|"]
for k in sorted(per):
    for m in ("ED", "WD", "MR", "WC"):
        v = per[k].get(m)
        if v:
            md.append(f"| {k} | {m} | {v['sent']} | {v['unanswered']} | {v['unanswered_ms']} | {v['first_reply_after_o']} | {v['silent_ms']} | {v['sum_I_UL_ms']:.1f} | {v['summary_lost']} |")
md += ["", "Means per mode over these rounds:", "", "| Mode | Without reply × 20 ms | First reply after $o$ | Time without replies | Sum of $I_{UL}$ |", "|---|---|---|---|---|"]
for m in ("ED", "WD", "MR", "WC"):
    vs = [per[k][m] for k in sorted(per) if m in per[k]]
    g = lambda key: statistics.mean(v[key] for v in vs)
    md.append(f"| {m} | {g('unanswered_ms'):.1f} | {g('first_reply_after_o'):.1f} | {g('silent_ms'):.1f} | {g('sum_I_UL_ms'):.1f} |")
md += ["", "Differences within a round, mean (95% paired $t$ interval):", "", "| Difference | Requests without reply × 20 ms | Time without replies | First reply after $o$ | Sum of $I_{UL}$ |", "|---|---|---|---|---|"]
for a in ("WD", "ED", "MR"):
    md.append(f"| {a} − WC | {contrast(a, 'WC', 'unanswered_ms')} | {contrast(a, 'WC', 'silent_ms')} | {contrast(a, 'WC', 'first_reply_after_o')} | {contrast(a, 'WC', 'sum_I_UL_ms')} |")
(S / "PROBE_OUTAGE.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print("\n".join(md))
