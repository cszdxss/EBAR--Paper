#!/usr/bin/env python3
"""The re-establishment group: one row per run and the tables per cell (RE_DED, RE_RIDE, RE_NEAR on EVAL and
NO_REQUALIFY).

    python -B analysis/reest_summary.py          (from experiments/stack_reest/; Python 3.10 or later, standard library)

Reads plan.tsv and runs/<run id>/ (result.json, probe_raw.txt, the target CU-CP, target CU-UP, target DU and UE2
logs); UE2's interruption (sum of I_UL after o) comes from ../stack/analysis/e2e_summarize.py. Writes
results/REEST_GROUP.md, results/reest_runs.jsonl and results/reest_runs.csv. Times are ms from o; medians with the
range; counts are runs out of the 10 of a cell. Outcome classes:
  re-establishment  accepted with the UE context kept (RRCReestablishment sent and RRCReestablishmentComplete
                    received for UE2's CU UE id, no fallback to RRC setup, the refresh's lines keep the context of its
                    ARMED line) / not completed by the UE (RRCReestablishment sent, no Complete) / answered with RRC
                    setup / no answer
  processes         every RAN process running at the end of the observation, or which exited
  refresh           key confirmed (by the dedicated refresh or by a handover) / failed (with the cause the record
                    reports) / neither by the end of the observation
"""
import csv, gzip, json, os, re, statistics, sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXP = ROOT.parent
os.environ["EBAR_CAMPAIGN_ROOT"] = str(ROOT)
sys.path.insert(0, str(EXP / "stack" / "analysis"))
import e2e_summarize as S                                             # noqa: E402

TS = re.compile(r"^\s*(\d+)\.(\d+)\s"); KV = re.compile(r"(\w+)=([-\w.]+)"); TNS = re.compile(r"\bt_ns=(\d+)")
CELLS =("RE_DED evaluated", "RE_DED control", "RE_RIDE evaluated", "RE_RIDE control", "RE_NEAR evaluated", "RE_NEAR control")
STEPS = OrderedDict([("REESTABLISH_REQUALIFY_PENDING", "requalification started at the re-establishment"),
                     ("REESTABLISH_REQUALIFIED", "refresh requalified for the new DU context"),
                     ("REESTABLISH_QUALIFICATION_FAILED", "requalification failed"),
                     ("REESTABLISHED_NOT_REQUALIFIED", "re-establishment of a UE whose refresh is not ARMED"),
                     ("UNAUTHORIZED_FAILURE_COLLECTED", "record that failed before authorization removed"),
                     ("SOURCE_RELEASE_DEFERRED", "release toward the previous Xn source held back"),
                     ("SOURCE_RELEASE_OWED_CLOSED", "held-back release taken over by a new offer"),
                     ("SOURCE_RELEASE_OWED_SENT", "held-back release sent")])
ANSWER = {"ORDINARY_REFUSED": "refused: the record failed, its material locked",
          "ORDINARY_HO_REFUSED_SOURCE_LOCK": "refused: the request cannot take the refresh over while it is reserved",
          "ORDINARY_BOOKED": "admitted as an ordinary handover",
          "ORDINARY_HO_RIDE": "admitted; the handover takes the refresh over",
          "PREPARE_BUSY": "refused: a reconfiguration of UE2 is still open",
          "HO_DISPATCH_REFUSED": "refused: UE2's release was commanded"}


def t_of(ln):
    m = TNS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 1_000_000_000 + int((m.group(2) + "000000000")[:9]) if m else None


def lines(p):
    return gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines() if p.exists() else []


def plan():
    L = [x for x in (ROOT / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
    head = L[0].split("\t")
    return [dict(zip(head, x.split("\t"))) for x in L[1:]]


def row(p):
    d = ROOT / "runs" / p["run_id"]
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}
    o = int(ob["exposure_ns_t_h"]); dl = int(ob["endpoint_deadline_ns"])
    ue = str((r.get("ue_ids") or {}).get("UE2_target"))
    ms = lambda t: round((t - o) / 1e6, 1) if t is not None else None
    cu = lines(d / "ebarxn-target-cucp.log.gz"); up = lines(d / "ebarxn-target-cuup.log.gz")
    ev = lambda name: [x for x in cu if f"event={name} " in x and f" ue={ue} " in x]
    first = lambda L: L[0] if L else None
    armed = first(ev("ARMED")); a = dict(KV.findall(armed)) if armed else {}
    due = int(a["due_ns"]) if a.get("due_ns") else None
    req = first([x for x in cu if "Reestablishment RNTI" in x])
    t_req = t_of(req) if req else None
    nxt = next((x for x in cu if req and "Reestablishment RNTI" in x and t_of(x) > t_req), None)
    sent = first([x for x in cu if req and "Send RRCReestablishment" in x and t_of(x) >= t_req])
    comp = first([x for x in cu if req and f"UE ID {ue} " in x and "Received RRCReestablishmentComplete" in x and t_of(x) >= t_req])
    fb = any("fallback to RRC setup" in x for x in cu if req and t_of(x) and t_of(x) >= t_req and (not nxt or t_of(x) < t_of(nxt)))
    after = [x for x in cu if req and "EBAR_DL event=" in x and f" ue={ue} " in x and (t_of(x) or 0) >= t_req
             and dict(KV.findall(x)).get("operation") == a.get("operation") and " context=" in x]
    same_ctx = all(dict(KV.findall(x)).get("context") == a.get("context") for x in after) if after else None
    if not req:
        reest = None
    elif sent and comp and not fb and same_ctx is not False:
        reest = "accepted with the UE context kept"
    elif sent and not comp:
        reest = "not completed by the UE"
    elif fb:
        reest = "answered with RRC setup"
    else:
        reest = "no answer"
    rq = first(ev("REESTABLISH_REQUALIFIED"))
    keeps = None
    if rq and armed:
        b = dict(KV.findall(rq))
        keeps = all(a.get(k) == b.get(k) for k in ("handle", "operation", "due_ns", "endpoint_deadline_ns", "exposure_ns"))
    auth = first(ev("FALLBACK_AUTHORIZED") + ev("OPPORTUNITY_AUTHORIZED"))
    executor = ("dedicated refresh" if "FALLBACK" in auth else "handover") if auth else None
    fails = ev("OBLIGATION_FAILED")
    kc = first([x for x in ev("KEY_CONFIRMED") if dict(KV.findall(x)).get("code", "0") == "0"])
    if kc:
        refresh = f"key confirmed by the {executor}"
    elif fails:
        refresh = "failed: " + ", ".join(str(dict(KV.findall(x)).get("condition_at_report")).replace("_", " ") for x in fails)
    else:
        refresh = "neither"
    kd = [x for x in lines(d / "ebarxn-ue2.log.gz") if "EBAR-H1-UE KEYDERIV" in x]
    ue_key_update = any("branch=vertical" in x for x in kd if auth and (t_of(x) or 0) >= t_of(auth))
    drbmod = any("event=CUUP_RESP_LISTS" in x and "drb_modified=1" in x for x in up if auth and (t_of(x) or 0) >= t_of(auth))
    reqs = [s for s in (r.get("schedule") or []) if s.get("what") == "ue2_request"]
    answer = reached = None
    if reqs:
        t0 = o + int(reqs[0]["sent_ms"] * 1e6)
        ans = [x for x in cu if (t_of(x) or 0) >= t0 and f" ue={ue} " in x and any(f"event={k} " in x or f"event={k}" in x.split()[-1] for k in ANSWER)]
        if ans:
            k = re.search(r"event=(\w+)", ans[0]).group(1)
            answer = ANSWER.get(k, k)
        hc = first([x for x in cu if (t_of(x) or 0) >= t0 and re.search(rf"handover for UE {ue}/RNTI \w+ complete!", x)])
        reached = ms(t_of(hc)) if hc else None
    end = r.get("ran_processes_at_end") or {}
    procs = "every RAN process running to the end" if end.get("all_running") else \
        "exited: " + ", ".join(sorted((end.get("not_running") or {}).keys()))
    pr = r.get("probe") or {}
    off = ((pr.get("mono_minus_wall_ns_start") or 0) + (pr.get("mono_minus_wall_ns_end") or 0)) // 2
    rep = sorted(int(float(x[1:x.index("]")]) * 1e9) + off for x in (d / "probe_raw.txt").read_text(encoding="utf-8").splitlines()
                 if x.startswith("[") and "bytes from" in x) if (d / "probe_raw.txt").exists() else []
    rep_ms = [ms(x) for x in rep]
    end_refresh = t_of(kc) if kc else (t_of(fails[0]) if fails else None)
    try:
        i_ul = S.summarize(p["run_id"], {"scenario": p["scenario"], "label": p["label"], "options": p["options"]})[0].get("sum_I_UL_ms")
    except Exception:                                   # noqa: BLE001
        i_ul = None
    return OrderedDict(
        run_id=p["run_id"], cell=p["cell"], scenario=p["scenario"], build=p["image"],
        re_establishment=reest, reest_request_ms=ms(t_req) if req else None,
        reestablishment_sent_ms=ms(t_of(sent)) if sent else None, reest_complete_ms=ms(t_of(comp)) if comp else None,
        reest_duration_ms=round((t_of(comp) - t_req) / 1e6, 1) if (comp and req) else None,
        request_minus_planned_start_ms=round((t_req - due) / 1e6, 1) if (req and due) else None,
        requalified_after_request_ms=round(ms(t_of(rq)) - ms(t_req), 1) if (rq and req) else None,   # instants as listed (0.1 ms)
        requalified_keeps_material_deadline_start=keeps,
        authorized_ms=ms(t_of(auth)) if auth else None, executor=executor, refresh=refresh,
        key_confirmed_ms=ms(t_of(kc)) if kc else None, key_before_d=(t_of(kc) <= dl) if kc else None,
        ue_key_update_seen=ue_key_update, cuup_bearer_modified=drbmod,
        failure_records=len(fails),
        failure_after_planned_start_ms=round((t_of(fails[0]) - due) / 1e6, 1) if (fails and due) else None,
        failure_before_d_ms=round((dl - t_of(fails[0])) / 1e6, 1) if fails else None,
        later_request_answer=answer, ue2_reaches_target_ms=reached,
        processes=procs, ue2_interruption_ms=i_ul,
        echo_replies=len(rep), echo_longest_gap_ms=max((b - a_ for a_, b in zip(rep_ms, rep_ms[1:])), default=None),
        echo_last_reply_ms=rep_ms[-1] if rep_ms else None,
        echo_after_reest_complete=sum(1 for x in rep if comp and x > t_of(comp)) if req else None,
        echo_after_refresh_end=sum(1 for x in rep if end_refresh and x > end_refresh),
        steps=[s for s in STEPS if any(f"event={s} " in x for x in cu)],
    )


def stat(v, n=None):
    v = [x for x in v if isinstance(x, (int, float))]
    return f"{statistics.median(v):.1f} ({min(v):.1f}–{max(v):.1f})" if v else "–"


def counts(rs, key):
    c = OrderedDict()
    for r in rs:
        if r.get(key) is not None:
            c[r[key]] = c.get(r[key], 0) + 1
    return "; ".join(f"{k}: {n}" for k, n in c.items()) or "–"


rows = [row(p) for p in plan()]
C = OrderedDict((c, [r for r in rows if r["cell"] == c]) for c in CELLS)
out = ROOT / "results"; out.mkdir(exist_ok=True)
(out / "reest_runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
with open(out / "reest_runs.csv", "w", encoding="utf-8", newline="\n") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(list(rows[0].keys()))
    for r in rows:
        w.writerow([";".join(v) if isinstance(v, list) else ("" if v is None else v) for v in r.values()])

head = "| | " + " | ".join(C) + " |"; rule = "|---|" + "---|" * len(C)
line = lambda name, f: f"| {name} | " + " | ".join(f(rs) for rs in C.values()) + " |"
md = ["# Re-establishment while the refresh waits", "",
      f"{len(rows)} runs, 10 per cell: RE_DED, RE_RIDE and RE_NEAR on the evaluated build (evaluated) and on the build "
      "without the requalification after a re-establishment (control). Times in ms after o; median (range) over the runs "
      "of a cell. UE2's radio link failure is forced at o + 400 ms (RE_DED, RE_RIDE) or o + 1550 ms (RE_NEAR) while its "
      "refresh is ARMED for o + 1700 ms.", "",
      "## Outcomes", "", head, rule,
      line("Runs", lambda rs: str(len(rs))),
      line("Re-establishment", lambda rs: counts(rs, "re_establishment")),
      line("RAN processes", lambda rs: counts(rs, "processes")),
      line("Refresh", lambda rs: counts(rs, "refresh")),
      line("Failure records per run", lambda rs: counts(rs, "failure_records")),
      line("Later request of UE2", lambda rs: counts(rs, "later_request_answer")),
      "", "## Times", "", head, rule,
      line("Key confirmation", lambda rs: stat([r["key_confirmed_ms"] for r in rs])),
      line("Key confirmed before d", lambda rs: f"{sum(1 for r in rs if r['key_before_d'])} of {len(rs)}"),
      line("UE's key update seen after the authorization", lambda rs: f"{sum(1 for r in rs if r['ue_key_update_seen'])} of {len(rs)}"),
      line("CU-UP reports the bearer modified after the authorization", lambda rs: f"{sum(1 for r in rs if r['cuup_bearer_modified'])} of {len(rs)}"),
      line("Re-establishment request", lambda rs: stat([r["reest_request_ms"] for r in rs])),
      line("Re-establishment, request to Complete", lambda rs: stat([r["reest_duration_ms"] for r in rs])),
      line("Requalified, after the request", lambda rs: stat([r["requalified_after_request_ms"] for r in rs])),
      line("Requalified with the same material, deadline and planned start", lambda rs: (f"{sum(1 for r in rs if r['requalified_keeps_material_deadline_start'])} of {len(rs)}"
                                                                                          if any(r["requalified_keeps_material_deadline_start"] is not None for r in rs) else "–")),
      line("Authorization", lambda rs: stat([r["authorized_ms"] for r in rs])),
      line("Failure record, after the planned start", lambda rs: stat([r["failure_after_planned_start_ms"] for r in rs])),
      line("UE2 reaches the target of the later request", lambda rs: stat([r["ue2_reaches_target_ms"] for r in rs])),
      line("UE2 interruption, sum of I_UL", lambda rs: stat([r["ue2_interruption_ms"] for r in rs])),
      "", "## Echo replies of UE2 (probe every 200 ms)", "", head, rule,
      line("Replies", lambda rs: stat([r["echo_replies"] for r in rs])),
      line("Longest gap between two replies", lambda rs: stat([r["echo_longest_gap_ms"] for r in rs])),
      line("Replies after the re-establishment's Complete", lambda rs: stat([r["echo_after_reest_complete"] for r in rs])),
      line("Replies after the end of the refresh", lambda rs: stat([r["echo_after_refresh_end"] for r in rs])),
      line("Last reply", lambda rs: stat([r["echo_last_reply_ms"] for r in rs]))]
re_early = [r for r in rows if r["scenario"] in ("RE_DED", "RE_RIDE")]
re_near = [r for r in rows if r["scenario"] == "RE_NEAR"]
rng = lambda v: f"{min(v):.1f}–{max(v):.1f}" if v else "–"
kept = [r for r in re_early if r["re_establishment"] == "accepted with the UE context kept"]
rq_e = [r["requalified_after_request_ms"] for r in re_early if r["build"] == "EVAL" and r["requalified_after_request_ms"] is not None]
same_e = sum(1 for r in re_early if r["build"] == "EVAL" and r["requalified_keeps_material_deadline_start"])
ctl_f = [r["failure_after_planned_start_ms"] for r in re_early if r["build"] != "EVAL" and r["failure_after_planned_start_ms"] is not None]
near_e = [r for r in re_near if r["build"] == "EVAL"]
near_before = [r["request_minus_planned_start_ms"] for r in near_e if r["request_minus_planned_start_ms"] is not None and r["request_minus_planned_start_ms"] < 0]
md += ["", f"RE_DED and RE_RIDE ({len(re_early)} runs, failure forced at o + 400 ms): re-establishment request "
       f"{rng([r['reest_request_ms'] for r in re_early])} ms after o; request to Complete {stat([r['reest_duration_ms'] for r in kept])} "
       f"over the {len(kept)} runs that kept the UE context; on the evaluated build the refresh is requalified {rng(rq_e)} ms after "
       f"the request, with the same material, deadline and planned start in {same_e} of {sum(1 for r in re_early if r['build'] == 'EVAL')}; "
       f"on the control the failure records come {len([x for x in ctl_f if x >= 0])} at the planned start ({rng([x for x in ctl_f if x >= 0])} ms "
       f"after it) and {len([x for x in ctl_f if x < 0])} before it ({', '.join(f'{x:.1f}' for x in ctl_f if x < 0) or '–'} ms).",
       "", f"RE_NEAR ({len(re_near)} runs, failure forced at o + 1550 ms): re-establishment request {rng([r['reest_request_ms'] for r in re_near])} "
       f"ms after o; on the evaluated build {len(near_before)} of {len(near_e)} requests came before the planned start "
       f"({rng([-x for x in near_before])} ms before it)."]
md += ["", "## Steps of the requalification and of the collection", "",
       "Runs in which the step's log line appears, per build (30 runs each).", "",
       "| Step | Log event | Evaluated build | Control |", "|---|---|---|---|"]
ev_runs = [r for r in rows if r["build"] == "EVAL"]; ctl_runs = [r for r in rows if r["build"] != "EVAL"]
md += [f"| {txt} | `{ev_}` | {sum(1 for r in ev_runs if ev_ in r['steps'])} of {len(ev_runs)} | "
       f"{sum(1 for r in ctl_runs if ev_ in r['steps'])} of {len(ctl_runs)} |" for ev_, txt in STEPS.items()]
(out / "REEST_GROUP.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print("\n".join(md))
