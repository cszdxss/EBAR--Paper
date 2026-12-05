#!/usr/bin/env python3
"""Where the lost echo requests of the 20 ms probe rounds fall, relative to UE2's synchronizations.

    python -B probe_loss_location.py [RESULTS_DIR]   reads <results>/runs.jsonl and runs/<tag>/result.json of the
                                                     four-mode runs with the option --probe-interval-ms 20
Writes <results>/PROBE_LOSS_LOCATION.md.  The experiment directory is .. (or EBAR_CAMPAIGN_ROOT).

For every such run: the synchronizations of UE2 after o (kind, start, I_UL), the estimated send time of every echo
request without a reply (interpolated between the neighbouring replies, as in e2e_summarize.py), and for each lost request the
synchronization it falls into: sent between the start of a synchronization and start + I_UL + 100 ms.  Gaps between replies
longer than 100 ms are listed with their start.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or HERE.parent).resolve()
sys.path.insert(0, str(HERE))
import campaign_runs as VV
S = F / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
rows = [json.loads(x) for x in (S / "runs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
probe20 = lambda r: " --probe-interval-ms 20 " in " " + " ".join(str(r.get("options") or "").split()) + " "
rows = [r for r in rows if probe20(r) and r.get("scenario") in ("ED_Q", "WD_Q", "MR_Q", "WC_Q") and VV.counted(r)]
# the round of a run: the label of its plan line
rnd = lambda r: r["label"]
out = ["# Lost echo requests of the 20 ms probe rounds and UE2's synchronizations", "",
       "Times in ms from $o$. A lost request is attributed to a synchronization when its estimated send time lies between the "
       "synchronization's start (the UE's receipt of the command) and its start + $I_{UL}$ + 100 ms.", "",
       "| Round | Mode | Synchronizations (kind @ start, $I_{UL}$) | Gap between the two starts | Lost requests | Lost in the refresh's synchronization | Lost in the handover | Lost elsewhere | Gaps between replies above 100 ms (start: length) |",
       "|---|---|---|---|---|---|---|---|---|"]
agg = {}
for r in sorted(rows, key=lambda r: (rnd(r), ["ED_Q", "WD_Q", "MR_Q", "WC_Q"].index(r["scenario"]))):
    res = json.loads((F / "runs" / r["tag"] / "result.json").read_text(encoding="utf-8"))
    reps = sorted(((res.get("endpoints") or {}).get("E3_probe") or {}).get("replies") or [], key=lambda x: x["seq"])
    kinds = str(r.get("sync_kinds") or "").split(">")
    starts = [float(x) for x in str(r.get("sync_start_ms") or "").split(";") if x]
    iul = [float(x) for x in str(r.get("sync_I_UL_ms") or "").split(";") if x]
    syn = list(zip(kinds, starts, iul))
    lost = []
    for a, b in zip(reps, reps[1:]):
        for k in range(a["seq"] + 1, b["seq"]):
            est = a["send_ms"] + (k - a["seq"]) * (b["send_ms"] - a["send_ms"]) / (b["seq"] - a["seq"])
            if 0 <= est <= 5000:
                lost.append(est)
    where = {"refresh_intracell": 0, "handover": 0, "elsewhere": 0}
    for t in lost:
        hit = next((k for k, s, i in syn if s <= t <= s + i + 100), "elsewhere")
        where[hit] = where.get(hit, 0) + 1
    byr = sorted(reps, key=lambda x: x["reply_ms"])
    gaps = [(a["reply_ms"], b["reply_ms"] - a["reply_ms"]) for a, b in zip(byr, byr[1:]) if 0 <= a["reply_ms"] <= 4100 and b["reply_ms"] - a["reply_ms"] > 100]
    sep = round(starts[1] - starts[0], 1) if len(starts) > 1 else None
    mode = r["scenario"][:2]
    out.append(f"| {rnd(r)} | {mode} | {'; '.join(f'{k} @ {s:.0f}, {i:.0f}' for k, s, i in syn)} | {sep if sep is not None else '–'} | {len(lost)} | "
               f"{where['refresh_intracell']} | {where['handover']} | {where['elsewhere']} | {'; '.join(f'{a:.0f}: {g:.0f}' for a, g in gaps) or '–'} |")
    g = agg.setdefault(mode, dict(runs=0, lost=0, refresh=0, handover=0, elsewhere=0, sep=[], maxgap=[]))
    g["runs"] += 1; g["lost"] += len(lost); g["refresh"] += where["refresh_intracell"]; g["handover"] += where["handover"]; g["elsewhere"] += where["elsewhere"]
    if sep is not None:
        g["sep"].append(sep)
    g["maxgap"].append(max((x[1] for x in gaps), default=0.0))
out += ["", "| Mode | Runs | Lost requests (all runs) | in the refresh's synchronization | in the handover | elsewhere | Start-to-start distance of the two synchronizations (min–max) | Longest gap between replies (min–max) |",
        "|---|---|---|---|---|---|---|---|"]
for m in ("ED", "WD", "MR", "WC"):
    g = agg.get(m)
    if g:
        out.append(f"| {m} | {g['runs']} | {g['lost']} | {g['refresh']} | {g['handover']} | {g['elsewhere']} | "
                   f"{(str(min(g['sep'])) + '–' + str(max(g['sep']))) if g['sep'] else '–'} | {min(g['maxgap']):.0f}–{max(g['maxgap']):.0f} |")
(S / "PROBE_LOSS_LOCATION.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print("\n".join(out))
