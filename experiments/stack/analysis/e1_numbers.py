#!/usr/bin/env python3
"""Counts of the E1 completion rule over the series, from <results>/e1_summary.jsonl, <results>/runs.jsonl and
<results>/checks.json.

    python -B e1_numbers.py [RESULTS_DIR]                writes <results>/E1_NUMBERS.md and prints it
                                                         (EBAR_CAMPAIGN_ROOT: the experiment directory, default ..)
Groups by label prefix: f, d, t, b = E1 fault runs; every other label = the runs of the other scenarios ("g" below).
"""
import collections
import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or Path(__file__).resolve().parent.parent).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign_runs as VV
S = ROOT / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)


def jl(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


e1 = [r for r in jl(S / "e1_summary.jsonl") if r.get("analyzed") and r.get("status") == "OK"]
runs = jl(S / "runs.jsonl")
cnt = [r for r in runs if VV.counted(r)]
lab = {r["tag"]: str(r.get("label") or "") for r in runs}
grp = lambda r: (lambda c: c if c in ("f", "d", "t", "b") else "g")(lab.get(r["tag"], "")[:1])
md = ["# E1 completion rule: counts over the campaign", ""]

# ---- confirmations and failures
conf = [r for r in e1 if r["end"]["ended_by"] == "confirmed"]
md += ["## 1. Confirmations and failures", "",
       f"- Runs: {len(cnt)} (other scenarios g: {sum(grp(r) == 'g' for r in cnt)}, faults f: {sum(grp(r) == 'f' for r in cnt)}, dense d: {sum(grp(r) == 'd' for r in cnt)}, "
       f"timer t: {sum(grp(r) == 't' for r in cnt)}, bound b: {sum(grp(r) == 'b' for r in cnt)}).",
       f"- Confirmed refreshes: {len(conf)}; confirmed on E1 evidence (UP_EVIDENCED, then UP_COMPLETED, not later than KEY_CONFIRMED): "
       f"{sum(bool(r['end']['confirmed_on_e1_evidence']) for r in conf)} of {len(conf)}; of them with the Complete before the E1 answer: "
       f"{sum(bool(r['end'].get('complete_before_e1_answer')) for r in conf)}."]
by_exec = collections.Counter()
for r in conf:
    row = next((x for x in runs if x["tag"] == r["tag"]), {})
    by_exec[row.get("executor")] += 1
md.append("- Confirmed refreshes by executor: " + ", ".join(f"{k} {v}" for k, v in sorted(by_exec.items(), key=str)) + ".")
xl = [r.get("cross_lifecycle") or {} for r in e1]
md.append(f"- UE2's number was used by a second UE object (a new lifecycle) in {sum(len(x.get('objects_seen_for_number') or []) > 1 for x in xl)} runs.")
fails = [r for r in e1 if (r["end"].get("e1_failure") or {}).get("reason")]
byr = collections.defaultdict(list)
for r in fails:
    ef = r["end"]["e1_failure"]
    try:
        byr[ef["reason"]].append(float(ef["since_request_ms"]))
    except (TypeError, ValueError):
        pass
md.append("- E1 failures by reason (runs; time after the request was issued, `PROC_SENT`, min–max ms): " + "; ".join(f"{k} {len(v)} ({min(v):.1f}–{max(v):.1f})" for k, v in sorted(byr.items())) + ".")

# ---- the old key after d
appl = [r for r in e1 if not str(r["c_hard"]).startswith("not applicable")]
md += ["", "## 2. The earlier key after the boundary and after d", "",
       f"- No earlier-key user data at the CU-UP after the boundary (completion, or d) unless the CU-UP stopped first: holds in "
       f"{sum(r['c_hard'] == 'holds' for r in appl)} of {len(appl)} runs in which a key change was requested on E1; "
       f"does not hold in {sum(r['c_hard'] == 'VIOLATED' for r in appl)}"
       + (f"; not decidable in {nd}" if (nd := sum(str(r['c_hard']).startswith('not decidable') for r in appl)) else "") + "."]
for g, name in (("f", "faults, timer 500 ms"), ("d", "faults, timer 500 ms, 2 ms probe"), ("t", "timer comparison"), ("b", "timer 2000 ms (ends after d), 2 ms probe"), ("g", "other scenarios, gate on")):
    rs = [r for r in appl if grp(r) == g]
    if not rs:
        continue
    viol = [r for r in rs if r["c_hard"] == "VIOLATED"]
    npdu = sum(((r.get("old_dl_at_cuup_pdcp") or {}).get("after_d_before_stop") or {}).get("n") or 0 for r in rs)
    late = [((r.get("old_dl_at_cuup_pdcp") or {}).get("after_d_before_stop") or {}).get("latest_minus_d_ms") for r in rs]
    late = [x for x in late if x is not None]
    win = [(r.get("inferred_old_key_window_after_d") or {}).get("cuup_old_key_after_d_ms") for r in rs]
    win = [x for x in win if x is not None]
    md.append(f"- {name}: {len(rs)} runs; earlier-key user data after the boundary in {len(viol)}; old-key DL PDUs at the CU-UP after d and before its stop: {npdu}"
              + (f", latest d+{max(late):.1f} ms" if late else "")
              + (f"; the CU-UP held the old key after d for {min(win):.1f}–{max(win):.1f} ms in {len(win)} runs" if win else "") + ".")
healthy = [r for r in e1 if r.get("healthy_refresh_retired")]
hb = collections.Counter(next((x.get("scenario") for x in runs if x["tag"] == r["tag"]), "?") + " " + (next((x.get("options") for x in runs if x["tag"] == r["tag"]), "") or "") for r in healthy)
md.append(f"- Healthy refresh retired (failed although the Complete was verified and the CU-UP had applied the new key): {len(healthy)} runs: "
          + "; ".join(f"{k.strip()} ×{v}" for k, v in sorted(hb.items())) + ".")

# ---- checks and outcomes
names = collections.OrderedDict()
tally = collections.OrderedDict()
checks = json.loads((S / "checks.json").read_text(encoding="utf-8"))
tags = {r["tag"] for r in cnt}
for c in checks:
    if c["tag"] in tags:
        t = tally.setdefault(c["check"], [0, 0]); t[1] += 1; t[0] += bool(c.get("ok"))
md += ["", "## 3. Automatic checks and outcomes", "", "- Automatic checks over the runs: " + "; ".join(f"{k}: {a}/{b}" for k, (a, b) in tally.items() if a != b) +
       (" (all other checks pass in every run)." if any(a != b for a, b in tally.values()) else f"all {len(tally)} checks pass in every run ({len(cnt)} runs).")]
sc = collections.Counter(r["scenario"] for r in cnt if grp(r) == "g")
md.append("- Other scenarios (runs): " + ", ".join(f"{k} {v}" for k, v in sorted(sc.items())) + ".")
QS = (("t_key_confirmed_ms", "key delay q − o (ms)"), ("sum_I_UL_ms", "UE2 interruption (ms)"), ("procedures_0_5s", "procedures of both UEs"),
      ("refreshed_context_bytes", "UE2 context bytes"), ("syncs_after_o", "UE2 synchronizations"), ("q_minus_a_ms", "authorization to confirmation (ms)"),
      ("t_settled_ms", "holding settled at (ms)"))
oad = [r for r in cnt if grp(r) == "g"]
md.append(f"Outcome as designed in the runs of the other scenarios: {sum(bool(r.get('outcome_as_designed')) for r in oad)} of {len(oad)}; in all runs: "
          f"{sum(bool(r.get('outcome_as_designed')) for r in cnt)} of {len(cnt)}.")
(S / "E1_NUMBERS.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print("\n".join(md))
