#!/usr/bin/env python3
"""The E1 fault runs, from <results>/e1_summary.jsonl: one row per scenario and options, then one row per run by group
(label prefix).

    python -B e1_groups.py [RESULTS_DIR]       writes <results>/E1_GROUPS.md and prints it
                                               (RESULTS_DIR relative to the experiment directory unless absolute;
                                                EBAR_CAMPAIGN_ROOT: the experiment directory, default ..)

Groups: f = each fault once per pass with the default timer (500 ms); d = the same with an echo probe every 2 ms;
t = timer comparison (answer or application delayed by 800 ms; timer 500 or 1200 ms); b = timer 2000 ms, which ends
after the deadline, with the 2 ms probe (the release then follows the failure at the deadline).  Times in ms from o;
d = o + 3100 ms.  The CU-UP's switch events, the release commands, the PDU line counts and the other fields of each run
are in e1_summary.jsonl.
"""
import collections
import json
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign_runs as VV
S = ROOT / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
rows = [json.loads(x) for x in (S / "e1_summary.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
man = {m["tag"]: m for m in VV.manifest(ROOT / VV.PLAN)}
rows = [r for r in rows if r.get("analyzed") and r.get("status") == "OK" and str(r.get("scenario", "")).startswith("E1F_")]
NOT_APPLIED = ("T1", "T5", "T6", "T7")       # faults after which the CU-UP must not apply the new key
GROUPS = ("f", "d", "t", "b", "p", "r")
OPT = {"--probe-interval-ms": "probe {} ms", "--e1-delay-ms": "delay {} ms", "--e1-t-ms": "timer {} ms"}
REASON = {"failure_answer": "failed, failure answer", "timeout": "failed, timer", "refresh_ended": "failed at d"}


def f(x, nd=1):
    return "–" if x is None else f"{x:.{nd}f}" if isinstance(x, (int, float)) else str(x)


def opts_text(o):
    w = str(o or "").split()
    out = [OPT[w[i]].format(w[i + 1]) if w[i] in OPT and i + 1 < len(w) else w[i] for i in range(0, len(w), 2)]
    return ", ".join(out) or "–"


def span(v):
    v = [x for x in v if x is not None]
    return "–" if not v else f(min(v)) if min(v) == max(v) else f"{f(min(v))}–{f(max(v))}"


per = []
for r in rows:
    m = man.get(r["tag"], {})
    lab = str(m.get("label", ""))
    q = r["e1_request"]; e = r["end"]; ef = e.get("e1_failure") or {}
    cu = r.get("cuup") or {}
    od = (r.get("old_dl_at_cuup_pdcp") or {}).get("after_d_before_stop") or {}
    per.append(dict(
        tag=r["tag"], scen=r["scenario"], label=lab, group=lab[:1], opts=m.get("options") or "", req=q.get("ms"),
        ended=e.get("ended_by"), reason=ef.get("reason"), since=ef.get("since_request_ms"),
        conf=e.get("confirmed_ms"), rec_failed=e.get("failed_ms"), rec_failed_d=e.get("failed_minus_d_ms"),
        applied=cu.get("applied_ms"), key_at_d=cu.get("key_at_d"), healthy=r.get("healthy_refresh_retired"),
        old_after_d=od.get("n"), old_latest=od.get("latest_minus_d_ms")))
names = {"f": "f: each fault, default timer 500 ms", "d": "d: default timer, echo probe every 2 ms",
         "t": "t: timer comparison (delay 800 ms; timer 500 or 1200 ms)", "b": "b: timer 2000 ms (ends after d), echo probe every 2 ms"}


def applied_cell(x):
    if x["scen"].split("_")[-1] in NOT_APPLIED:
        return "no (as designed)" if x["applied"] is None else f"YES at {f(x['applied'])} (not designed)"
    return f(x["applied"])


def scen_key(sc):
    t = sc.split("_")[-1]
    return (t, "_WC_" in sc)


out = ["# E1 fault runs", "",
       "Times in ms from $o$; $d = o + 3100$ ms. E1 failure is measured from the issue of the request (`PROC_SENT`). "
       "\"Old-key DL after d\" counts downlink PDUs that the CU-UP's PDCP sent under the earlier key after d and before the "
       "CU-UP processed the E1 release of UE2.", "",
       "## One row per scenario and options", "",
       "| Group | Scenario | Options | Runs | Outcome | E1 failure after the request | Record failed − $d$ | CU-UP had applied the new key | CU-UP key at $d$ | Healthy refresh retired | Old-key DL after $d$ (runs with any / PDUs) |",
       "|---|---|---|---|---|---|---|---|---|---|---|"]
by = collections.defaultdict(list)
for x in per:
    by[(x["group"], x["scen"], x["opts"])].append(x)
for (g, sc, op), v in sorted(by.items(), key=lambda kv: (GROUPS.index(kv[0][0]) if kv[0][0] in GROUPS else 9, kv[0][2], scen_key(kv[0][1]))):
    conf = [x["conf"] for x in v if x["conf"] is not None]
    rs_ = collections.Counter(REASON.get(x["reason"], x["reason"]) for x in v if x["reason"])
    if len(conf) == len(v):
        outcome = "confirmed at " + (", ".join(f(c) for c in conf) if len(conf) <= 2 else span(conf))
    else:
        outcome = "; ".join(k if n == len(v) else f"{k} ×{n}" for k, n in rs_.items()) or "–"
        if conf:
            outcome += f"; confirmed ×{len(conf)}"
    since = [float(x["since"]) for x in v if x["reason"] and x["since"] not in (None, "")]
    rf = [x["rec_failed_d"] for x in v if x["rec_failed_d"] is not None]
    kd = collections.Counter(str(x["key_at_d"]) for x in v)
    out.append(f"| {g} | `{sc}` | {opts_text(op)} | {len(v)} | {outcome} | {span(since)} | {span(rf)} | "
               f"{sum(x['applied'] is not None for x in v)} of {len(v)} | {', '.join(k if n == len(v) else f'{k} ×{n}' for k, n in kd.items())} | "
               f"{sum(bool(x['healthy']) for x in v)} | {sum(bool(x['old_after_d']) for x in v)} / {sum(x['old_after_d'] or 0 for x in v)} |")
out.append("")
for g in GROUPS:
    rs = sorted((x for x in per if x["group"] == g), key=lambda x: (x["scen"], x["opts"], x["label"]))
    if not rs:
        continue
    out += [f"## {names[g]}", "",
            "| Run | Options | E1 request sent | Ended by | E1 failure (reason), ms after the request | Key confirmed | Record failed | CU-UP applied the new key | CU-UP key at d | Old-key DL after d |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for x in rs:
        out.append(f"| `{x['scen']} {x['label']}` | {opts_text(x['opts'])} | {f(x['req'])} | {x['ended']} | {(f(x['since']) + ' (' + x['reason'] + ')') if x['reason'] else '–'} | {f(x['conf'])} | "
                   f"{f(x['rec_failed'])}{'' if x['rec_failed_d'] is None else ' (d%+.1f)' % x['rec_failed_d']} | {applied_cell(x)} | {x['key_at_d']} | "
                   f"{x['old_after_d'] if x['old_after_d'] is not None else '–'}"
                   f"{'' if not x['old_after_d'] else ', latest d+%.1f' % x['old_latest']} |")
    out.append("")
(S / "E1_GROUPS.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
print("\n".join(out))
