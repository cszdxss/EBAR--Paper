#!/usr/bin/env python3
"""Summary of the series, computed from the stored run directories only.

    python -B e2e_summarize.py [--plans plan.tsv] [--out results] [--only] [--root DIR] [--records-only]

Reads   ../plan.tsv and ../runs/<tag>/{result.json, *.log.gz, probe_raw.txt}
        (--root DIR or EBAR_CAMPAIGN_ROOT: read these from DIR instead of ..; --out is relative to that root unless absolute)
Writes  <out>/runs.jsonl          one record per run
        <out>/RUNS.csv            the same, flat
        <out>/checks.json         every automatic check of every run
        <out>/four_modes.json     the four-mode sets: counts, per-round values, means and differences
        <out>/TABLE_TRACE.csv     one line per run and table cell
        <out>/SUMMARY.md          the tables
        (--records-only: runs.jsonl, RUNS.csv and checks.json only)

Times are ms from o, the instant the CU records for sending UE2's Path Switch Request (all containers share one
monotonic clock). ../README.md describes the rules, including t_cp_ms, t_e1_ms and t_done_ms (= t_key_confirmed_ms);
t_cuup_applied_ms comes from e1_summary.cuup_applied. The expected outcome of the E1F_* scenarios is e1f_outcome.
RETIRE_REQUESTED is read from the account's families only, because the E1 bookkeeping logs an event of the same name.
"""
import csv, gzip, json, math, os, re, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import interruption as IU
import e1_summary as E1S
import campaign_runs as VV

ROOT = Path(os.environ.get("EBAR_CAMPAIGN_ROOT") or HERE.parent)   # the experiment directory (data); --root overrides
RAW = ROOT / "runs"
OUT = ROOT / VV.SUMMARY


T_NS = re.compile(r"\bt_ns=(\d+)")
EVT = re.compile(r"(EBAR_[A-Z0-9_]+) event=([A-Za-z0-9_]+)")
KV = re.compile(r"(\w+)=([-\w.]+)")
TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
RIDE = re.compile(r"EBAR_RIDE_CHECK ue=(\d+) operation=(\d+) stage=(\w+) passed=(\d)(?: code=(\d+))?(?: reason=(\S+))?")
SWITCHES = ("OAI_EBAR_E1_SINGLE", "OAI_EBAR_R_RELEASE_STATE", "OAI_EBAR_R_RS_AGE_FLOOR", "OAI_EBAR_R_SC_INSTANCE", "OAI_EBAR_R_T7_FIX")
ACCOUNT = ("OAI_EBAR_DEADLINE_CAP_K", "OAI_EBAR_DEADLINE_CAP_C", "OAI_EBAR_DEADLINE_CARRIER", "OAI_EBAR_DL_ISOLATE_TASK_FAILURE",
           "OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN", "OAI_EBAR_DL_RESUME_AFTER_RELEASE", "OAI_EBAR_R_RETIRE", "OAI_EBAR_R_RETIRE_ORDINARY",
           "OAI_EBAR_R_RETIRE_ORDINARY_RETURN", "OAI_EBAR_R_TRET_MS", "OAI_EBAR_R_MODE", "OAI_EBAR_R_SUPPRESS_RELEASE", "OAI_EBAR_V8_DROP_CONFIRM")
CODE = {"0": "OK", "1": "DUPLICATE", "2": "BAD_ID", "3": "BAD_TIME", "4": "BAD_VERSION", "5": "CAPACITY", "6": "BAD_PLAN",
        "7": "FROZEN", "8": "BUSY", "9": "NOT_DUE", "10": "BROKEN"}
MODES = ("ED", "WD", "MR", "WC")
MAIN_MODES = {"ED_Q": "ED", "WD_Q": "WD", "MR_Q": "MR", "WC_Q": "WC"}       # the four modes of the main design (K = 2, UE1 moving, queries)
CELL_B, CELL_C = 11111111, 22222222
CONTEXT_MSGS = {"UEContextSetupRequest", "UEContextSetupResponse", "UEContextSetupFailure", "UEContextReleaseCommand",
                "UEContextReleaseComplete", "UEContextReleaseRequest", "UEContextModificationRequest", "UEContextModificationResponse",
                "UEContextModificationFailure", "UEContextModificationRequired", "UEContextModificationConfirm", "UEContextModificationRefuse"}
F1_FILES = ("ebarxn-target-cucp", "ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3")
_CACHE = {}
T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
        2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def read_log(d, name):
    key = (str(d), name)
    if key in _CACHE:
        return _CACHE[key]
    if len(_CACHE) > 16:
        _CACHE.clear()
    p = d / (name + ".log.gz")
    if p.exists():
        out = gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines()
    else:
        p = d / (name + ".log")
        out = p.read_text(encoding="utf-8", errors="replace").splitlines() if p.exists() else []
    _CACHE[key] = out
    return out


def line_ns(ln):
    m = T_NS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, "0")[:9]) if m else None


def events(lines):
    out = []
    for i, ln in enumerate(lines):
        m = EVT.search(ln)
        if not m:
            continue
        f = dict(KV.findall(ln)); f["_fam"] = m.group(1); f["_ev"] = m.group(2); f["_t"] = line_ns(ln); f["_line"] = i + 1
        out.append(f)
    return out


def ms(t, t0):
    return None if t is None else round((t - t0) / 1e6, 1)


def first(evs, name, **flt):
    for e in evs:
        if e["_ev"] == name and all(e.get(k) == str(v) for k, v in flt.items()):
            return e
    return None


def allof(evs, name, **flt):
    return [e for e in evs if e["_ev"] == name and all(e.get(k) == str(v) for k, v in flt.items())]


def probe_gaps(h2, lo=0.0, hi=4100.0):
    p = (h2 or {}).get("E3_probe") or {}
    rep = sorted(p.get("replies") or [], key=lambda r: r["reply_ms"])
    # gaps that begin after o (the gap of the Xn handover itself lies before o and is not counted)
    gaps = [(b["reply_ms"] - a["reply_ms"], a["reply_ms"]) for a, b in zip(rep, rep[1:]) if lo <= a["reply_ms"] <= hi]
    g = max(gaps) if gaps else None
    return {"transmitted": p.get("transmitted"), "received": p.get("received"),
            "replies_0_to_4100_ms": sum(lo <= r["reply_ms"] <= hi for r in rep),
            "largest_gap_ms": round(g[0], 1) if g else None, "largest_gap_from_ms": round(g[1], 1) if g else None,
            "last_reply_ms": round(rep[-1]["reply_ms"], 1) if rep else None}


# ---- expected outcome of the E1 fault scenarios E1F_<T> (dedicated refresh, as FALLBACK) and E1F_WC_<T> (refresh
# carried by UE2's handover, as WC), E1 completion rule on; the faults are described in testbed/oai/SCENARIOS.md.
# T_e1 comes from the CU-CP's "EBAR_E1X4 event=POLICY" line, the CU-UP's delay of T2A/T2B from the run's E1X_DELAY_MS
# (1500 ms unless --e1-delay-ms).
#   T0   no fault: the refresh is confirmed on E1 evidence (UP_EVIDENCED, then UP_COMPLETED, before or at
#        KEY_CONFIRMED code 0), no UP_FAILED; otherwise as FALLBACK / WC (executor, synchronization, settlement,
#        admission probe booked)
#   T1   the CU-UP refuses: UP_FAILED reason=failure_answer
#   T5   the requested DRB is reported failed to modify and not updated: UP_FAILED reason=drb_failed at the answer
#   T6   the requested DRB is in no list and not updated: UP_FAILED reason=drb_not_modified at the answer
#   T7   the DRB's PDCP entity is removed before the request is applied, then reported failed to modify: as T5
#   T3   the request is lost; T4 the answer is lost; T2A the CU-UP applies and answers late; T2B it applies at once and
#        answers late: with T_e1 < delay each is UP_FAILED reason=timeout, T_e1..T_e1+50 ms after the request (5 ms
#        tick), and a late answer changes nothing; T2A/T2B with delay < T_e1 and the answer before d: the verified
#        Complete waits for the answer, then the refresh is confirmed; T2A..T4 with the timer ending after d: the record
#        fails at d..d+50 ms and no timeout is logged
#   T1, T3..T7 (failing) also: no confirmation, an E1 Bearer Context Release Command for UE2 with cause
#        e1x4_connection_end after UP_FAILED and before d, the record fails once within 50 ms after d (retirement is
#        deferred to d while the refresh runs: RETIRE_AT_DEADLINE), one command for the refresh, the executor of the path
E1F_REASON = {"T1": "failure_answer", "T2A": "timeout", "T2B": "timeout", "T3": "timeout", "T4": "timeout",
              "T5": "drb_failed", "T6": "drb_not_modified", "T7": "drb_failed"}
E1F_AT_ANSWER = ("T1", "T5", "T6", "T7")       # failures decided by the CU-UP's answer, not by the timer


def e1f_outcome(scen, r, cu, aft, dl, ue2, t0, end_ns, executor, kinds, sr, rr, row):
    fault = scen.split("_")[-1]; wc = scen.startswith("E1F_WC_")
    pol = first([e for e in cu if e["_fam"] == "EBAR_E1X4"], "POLICY")
    t_e1 = int(pol["t_e1_ms"]) if pol and str(pol.get("t_e1_ms", "")).isdigit() else None
    delay = int(((r.get("cfg") or {}).get("env") or {}).get("E1X_DELAY_MS") or 1500)
    e1 = [e for e in aft if e["_fam"] == "EBAR_E1X4" and e.get("ue") == ue2]
    op = str((r.get("obligation") or {}).get("operation"))
    conf0 = [e for e in allof(dl, "KEY_CONFIRMED") if e.get("code", "0") == "0"]
    evd = [e for e in allof(e1, "UP_EVIDENCED") if e.get("operation") == op]
    made = [e for e in allof(e1, "UP_COMPLETED") if e.get("operation") == op and evd and evd[0]["_t"] <= e["_t"]]
    upf = allof(e1, "UP_FAILED")
    gate = (r.get("target_cucp_env") or {}).get("OAI_EBAR_E1X_REQUIRE_UP") == "1" and pol is not None
    path = ("handover" if wc else "dedicated")
    row.update(e1_t_e1_ms=t_e1, e1_events=";".join(f"{e['_ev']}({e.get('reason')})@{ms(e['_t'], t0)}" for e in e1)[:600],
               e1_designed=("confirmed" if fault == "T0" else f"failed: {E1F_REASON.get(fault)}"))
    if not gate:
        return False, "E1 completion switch or E1X4 bookkeeping not on"
    if fault == "T0":
        comp = allof(e1, "UP_COMPLETED")
        ok = (bool(conf0) and executor == path and kinds == ("handover" if wc else "refresh_intracell")
              and (rr if wc else sr) is not None and bool(comp) and bool(made) and made[0]["_t"] <= conf0[0]["_t"] and not upf
              and row["admission_probe"].startswith("ORDINARY_BOOKED"))
        return ok, "" if ok else f"E1: {row['e1_events'][:160]}; admission probe: {row['admission_probe']}"
    if fault not in E1F_REASON:
        return False, "unknown E1 fault " + fault
    if fault not in E1F_AT_ANSWER and t_e1 is None:
        return False, "T_e1 not read from the POLICY line"
    d_ms_ = (int((r.get("obligation") or {}).get("endpoint_deadline_ns")) - t0) / 1e6
    pend_ = first(e1, "UP_PENDING")
    req_ms_ = ms(pend_["_t"], t0) if pend_ else None
    if fault in ("T2A", "T2B") and delay < t_e1 and req_ms_ is not None and req_ms_ + delay < d_ms_:
        # the delayed answer comes inside the timer and before d: the verified Complete waits for it, then the refresh
        # is confirmed on the answer
        waited = allof(e1, "CP_WAITING_UP")
        ok = bool(conf0) and bool(made) and bool(waited) and not upf and executor == path and made[0]["_t"] <= conf0[0]["_t"]
        row["e1_designed"] = "confirmed after the delayed answer"
        return ok, "" if ok else f"want confirmation after the delayed answer; got E1 {row['e1_events'][:200]}"
    if fault not in E1F_AT_ANSWER and req_ms_ is not None and req_ms_ + t_e1 >= d_ms_:
        # the timer would end after d: the refresh fails at d and the existing retirement releases the bearer
        nfail = len(allof(dl, "OBLIGATION_FAILED")); fad = row.get("failed_after_deadline_ms")
        tmo = [e for e in upf if e.get("reason") == "timeout"]
        ok = not conf0 and not made and not tmo and nfail == 1 and fad is not None and 0 <= fad <= 50 and executor == path
        row["e1_designed"] = "failed at d (the timer ends after d)"
        return ok, "" if ok else f"want one failure at d..d+50 and no timeout; got failures {nfail} at d+{fad}, E1 {row['e1_events'][:160]}"
    want = E1F_REASON[fault]
    fl = next((e for e in upf if e.get("reason") == want), None)
    rel = None
    if fl:
        rel = next((e for e in aft if e["_fam"] == "EBAR_R5_CU" and e["_ev"] == "E1_BEARER_RELEASE_CMD_SENT" and e.get("ue") == ue2
                    and e.get("cause") == "e1x4_connection_end" and e["_t"] >= fl["_t"]), None)
    timer_ok = True
    if fl and want == "timeout":
        try:
            timer_ok = t_e1 <= float(fl.get("ms")) <= t_e1 + 50
        except (TypeError, ValueError):
            timer_ok = False
    if fl and fault in ("T5", "T6", "T7"):
        # decided at the CU-UP's answer: a few ms after the request (bound 100 ms, far below T_e1)
        try:
            timer_ok = 0 <= float(fl.get("ms")) <= 100
        except (TypeError, ValueError):
            timer_ok = False
    nfail = len(allof(dl, "OBLIGATION_FAILED"))
    fad = row.get("failed_after_deadline_ms")
    ok = (not conf0 and not made and executor == path and row["n_rrc_sent"] == 1 and fl is not None and fl["_t"] <= end_ns and timer_ok
          and rel is not None and rel["_t"] <= end_ns and nfail == 1 and fad is not None and 0 <= fad <= 50)
    why = "" if ok else (f"want UP_FAILED({want}) before d, release e1x4_connection_end, one failure at d..d+50; got E1 {row['e1_events'][:140]}, "
                         f"release {ms(rel['_t'], t0) if rel else None}, failures {nfail} at d+{fad}, confirmed {len(conf0)}, executor {executor}")
    return ok, why


def summarize(tag, man):
    d = RAW / tag
    label = str(man.get("label") or "")
    row = {"tag": tag, "scenario": man.get("scenario"), "label": label, "options": " ".join(str(man.get("options") or "").split()),
           "plan": man.get("plan"), "plan_line": man.get("plan_line"),
           "start_utc": man.get("start_utc"), "end_utc": man.get("end_utc"),
           "loadavg_start": man.get("loadavg_start"), "loadavg_end": man.get("loadavg_end")}
    checks = []

    def chk(name, ok, detail=""):
        checks.append({"tag": tag, "check": name, "ok": bool(ok), "detail": str(detail)[:240]})
        return bool(ok)

    rp = d / "result.json"
    if not rp.exists():
        row["counted"] = False; row["not_counted_reason"] = "no result.json"
        return row, checks
    r = json.loads(rp.read_text(encoding="utf-8"))
    env = r.get("target_cucp_env") or {}
    row.update(error=r.get("error"),
               switches_on=sum(env.get(k) == "1" for k in SWITCHES),
               account=";".join(f"{k.replace('OAI_EBAR_', '')}={env.get(k)}" for k in ACCOUNT),
               ue1_ignore_ho=r.get("ue1_env_ignore_ho"), env_changed=json.dumps(r.get("env_changed_by_this_condition") or {}))
    ob = r.get("obligation") or {}
    if "exposure_ns_t_h" not in ob:
        row["counted"] = False; row["not_counted_reason"] = "the refresh was never offered: " + str(r.get("error"))[:160]
        return row, checks
    scen = r["scenario"]
    t0 = int(ob["exposure_ns_t_h"]); op = str(ob["operation"]); ids = r.get("ue_ids") or {}
    ue2 = str(ids.get("UE2_target")); ue1 = str(ids.get("UE1_target"))
    culines = read_log(d, "ebarxn-target-cucp")
    cu = events(culines)
    aft = [e for e in cu if (e["_t"] or 0) >= t0]
    dl = [e for e in aft if e["_fam"] == "EBAR_DL" and e.get("operation") == op]
    t = lambda name: ms((first(dl, name) or {}).get("_t"), t0)

    res = r.get("reservation") or {}
    kc = first(dl, "KEY_CONFIRMED"); armed = first(dl, "ARMED")
    rej = first([e for e in aft if e.get("ue") == ue2], "INSTALL_REJECTED")
    ride = first(dl, "ORDINARY_HO_RIDE"); fb = first(dl, "FALLBACK_AUTHORIZED"); failed = first(dl, "OBLIGATION_FAILED")
    executor = "handover" if ride else ("dedicated" if fb else "none")
    due_ns = int(ob.get("due_ns") or 0); end_ns = int(ob["endpoint_deadline_ns"])
    row.update(t_prepared_ms=t("PREPARED"),
               reservation=("ARMED" if armed else ("INSTALL_REJECTED " + CODE.get(rej.get("code"), str(rej.get("code"))) if rej else "none")),
               install_ms=ms(armed["_t"], t0) if armed else None, late_install=res.get("late_install"),
               mode_echo_matches=res.get("mode_echo_matches"), due_ms=ms(due_ns, t0) if armed else None, deadline_ms=ms(end_ns, t0),
               executor=executor, t_authorized_ms=t("OPPORTUNITY_AUTHORIZED") if ride else t("FALLBACK_AUTHORIZED"),
               t_rrc_sent_ms=t("RRC_SENT_BOUND"), t_key_confirmed_ms=ms(kc["_t"], t0) if kc else None,
               margin_to_deadline_ms=round((end_ns - kc["_t"]) / 1e6, 1) if kc else None,
               key_generation=(kc or {}).get("generation"), ncc_confirmed=(kc or {}).get("ncc"),
               material_generation=(r.get("material") or {}).get("generation"), material_ncc=(r.get("material") or {}).get("ncc"),
               t_failed_ms=ms(failed["_t"], t0) if failed else None,
               n_authorizations=len(allof(dl, "OPPORTUNITY_AUTHORIZED")) + len(allof(dl, "FALLBACK_AUTHORIZED")),
               n_rrc_sent=len(allof(dl, "RRC_SENT_BOUND")), n_key_confirmed=len(allof(dl, "KEY_CONFIRMED")))
    # settlement of the refresh's own holding
    rr = first(dl, "RESOURCE_RELEASED"); sr = first(dl, "SAMECELL_RESOURCES_RETIRED")
    hs = [e for e in aft if e["_ev"] == "HOLDING_SETTLED" and e.get("ue") == ue2 and e.get("operation") == op]
    if rr:
        settled = ("Release Complete of the source DU context", ms(rr["_t"], t0))
    elif sr:
        settled = ("end of the intra-cell exchange", ms(sr["_t"], t0))
    elif hs:
        settled = ({"crel": "certificate: Release Complete", "reset_ack": "certificate: Reset Acknowledge"}.get(hs[0].get("certificate"), "certificate: " + str(hs[0].get("certificate"))), ms(hs[0]["_t"], t0))
    else:
        settled = ("not settled", None)
    row.update(settled_by=settled[0], t_settled_ms=settled[1])
    hs_f = [e for e in hs if failed and e["_t"] >= failed["_t"]]
    row.update(certificate_after_failure=(hs_f[0].get("certificate") if hs_f else None), t_certificate_after_failure_ms=ms(hs_f[0]["_t"], t0) if hs_f else None)
    # the movement request of UE2 and what the CU did with it
    mv = r.get("movement") or {}
    sched = r.get("schedule") or []
    late = [abs(s["sent_ms"] - s["scheduled_ms"]) for s in sched]
    # a request of UE2 that neither takes the refresh over nor moves first: ORDINARY_HO_REFUSED_SOURCE_LOCK, or with local=7
    # ORDINARY_REFUSED (UE2, within o + 5 s)
    refl = [e for e in dl if e["_ev"] == "ORDINARY_HO_REFUSED_SOURCE_LOCK"] + \
           [e for e in aft if e["_fam"] == "EBAR_DL" and e["_ev"] == "ORDINARY_REFUSED" and e.get("ue") == ue2 and (e["_t"] or 0) <= t0 + 5000 * 1_000_000]
    rc = [m for m in (RIDE.search(ln) for ln in culines) if m and m.group(1) == ue2 and m.group(2) == op]
    rc_res = [m for m in rc if m.group(3) == "resource"]
    up = first(dl, "ORDINARY_HO_RIDE") or first(dl, "RELOCATION_ADMITTED")
    ob2 = first([e for e in aft if e["_fam"] == "EBAR_DL" and e.get("ue") == ue2], "ORDINARY_BOOKED")
    row.update(movement_requests_sent=mv.get("requests_sent"), movement_taken_up_ms=mv.get("taken_up_ms"),
               movement_taken_up_as=("carrying the refresh" if ride else "relocation (move first)" if first(dl, "RELOCATION_ADMITTED")
                                     else "ordinary handover" if ob2 else "not taken up" if mv else "no request"),
               requests_refused_while_reserved=len(refl),
               replacement_checks_refused=";".join(f"{CODE.get(m.group(5), m.group(5))}" for m in rc_res if m.group(4) == "0"),
               replacement_checks_passed=sum(m.group(4) == "1" for m in rc_res),
               schedule_max_lateness_ms=round(max(late), 1) if late else None,
               relocation=";".join(f"{e['_ev'].replace('RELOCATION_', '')}@{ms(e['_t'], t0)}" for e in dl if e["_ev"].startswith("RELOCATION_")))
    # UE1's ordinary bookings (the other user of the single permit)
    # (the CU may give UE2 the number that UE1 had before it was released, so events are told apart by the operation:
    #  an ORDINARY_HO_* event and anything with the refresh's operation number belongs to the refreshed UE)
    ord1 = [e for e in cu if e["_fam"] == "EBAR_DL" and e["_ev"].startswith("ORDINARY_") and not e["_ev"].startswith("ORDINARY_HO_")
            and e.get("ue") == ue1 and not (ue1 == ue2 and (e["_t"] or 0) >= t0 and e.get("operation") == op)]
    obs_end = t0 + 5000 * 1_000_000            # UE1's bookings up to the end of the observation; the admission probe comes later
    row["ue1_ordinary_events"] = ";".join(f"{e['_ev'].replace('ORDINARY_', '')}({e.get('reason')})@{ms(e['_t'], t0)}"
                                          for e in ord1 if (e["_t"] or 0) <= obs_end)
    # release bookkeeping for UE2's contexts
    # (counted up to the admission probe that follows the observation: that probe is another handover with its own release)
    adm0 = r.get("admission") or {}
    pt = [line_ns(x) for v in adm0.values() for x in ([v.get("first")] + list(v.get("event_lines") or [])) if x]
    probe_ns = min([x for x in pt if x], default=None)
    row["admission_probe_ms"] = ms(probe_ns, t0)
    relc = [e for e in aft if e["_fam"] == "EBAR_R5_CU" and e.get("cu_ue") == ue2 and (probe_ns is None or e["_t"] < probe_ns)]
    sup = allof(relc, "REL_CMD_SUPPRESSED")
    row.update(rel_cmd_recorded=len(allof(relc, "REL_CMD_RECORDED")), rel_cmd_suppressed=len(sup),
               rel_cmd_suppressed_already_commanded=sum(e.get("reason") == "already_commanded" for e in sup),
               rel_cmd_suppressed_already_released=sum(e.get("reason") == "already_released" for e in sup),
               rel_complete_matched=len(allof(relc, "REL_COMPLETE_MATCHED")),
               rel_senders=",".join(sorted({e.get("sender", "?") for e in allof(relc, "REL_CMD_RECORDED")})),
               rel_cmd_orphaned=len(allof(aft, "REL_CMD_ORPHANED")),
               t_retire_requested_ms=ms((first([e for e in aft if e.get("ue") == ue2 and e["_fam"] != "EBAR_E1X4"], "RETIRE_REQUESTED") or {}).get("_t"), t0),
               reset_ack_settled=len(allof(aft, "RESET_ACK_SETTLED")), record_collected=len(allof(aft, "RECORD_COLLECTED")),
               ue2_removed=r.get("ue2_removed"))
    snaps = r.get("snapshots") or {}
    recline = next((x for x in (snaps.get("final") or []) if "EBAR_V76_RECORD" in x and f"operation={op} " in x), None)
    f = dict(KV.findall(recline or ""))
    fs = next((x[x.find("EBAR_V76_SNAPSHOT"):][:120] for x in (snaps.get("final") or []) if "EBAR_V76_SNAPSHOT" in x), None)
    row.update(final_record=("holding=%s released=%s confirmed=%s" % (f.get("holding"), f.get("released"), f.get("confirmed"))) if recline else "no record",
               final_snapshot=fs)
    adm = r.get("admission") or {}
    row["admission_probe"] = ";".join(f"{(EVT.search(v.get('first') or '') or [None, None, 'no answer'])[2]}"
                                      f"{'+RELEASED' if v.get('released') else ''}" for k, v in adm.items()) or "none"
    # the UE's own view: synchronizations after o and their interruption
    try:
        # synchronizations of the refreshed UE between o and the end of the observation (o + 5 s); the handover of
        # the admission probe, where that probe uses this UE, comes later and is not part of the scenario
        syn = [s for s in IU.run_syncs(d, ue2, t0) if s["kind"] != "xn_reference" and (s["start_ms"] is None or s["start_ms"] <= 5000)]
    except Exception as ex:
        syn = []; row["interruption_error"] = str(ex)[:120]
    iul = [s["I_UL_ms"] for s in syn]
    row.update(syncs_after_o=len(syn), sync_kinds=">".join(s["kind"] for s in syn), sync_start_ms=";".join(str(s["start_ms"]) for s in syn),
               sync_I_UL_ms=";".join(str(x) for x in iul), sync_I_CPL_ms=";".join(str(s["I_CPL_ms"]) for s in syn),
               sum_I_UL_ms=round(sum(iul), 3) if syn and None not in iul else None,
               handover_I_UL_ms=next((s["I_UL_ms"] for s in syn if s["kind"] == "handover"), None),
               refresh_I_UL_ms=next((s["I_UL_ms"] for s in syn if s["kind"] == "refresh_intracell"), None),
               key_change_syncs=sum(s["master_key_update_ncc"] is not None for s in syn),
               vertical_derivations=sum((s["derivation"] or "").startswith("vertical") for s in syn))
    # ---- quantities of the four-mode tables ----
    tm = r.get("timing_ms") or {}
    row.update(mode=MAIN_MODES.get(scen) or (scen if scen in MODES else None),
               design=("four modes, K=2" if scen in MAIN_MODES else "one UE moving, K=1" if scen in MODES else None),
               query_interval_ms=tm.get("query_interval"), query_phase_ms=tm.get("query_phase"),
               q_minus_a_ms=round(row["t_key_confirmed_ms"] - row["t_authorized_ms"], 1) if kc and row["t_authorized_ms"] is not None else None,
               failed_after_deadline_ms=round((failed["_t"] - end_ns) / 1e6, 1) if failed else None,
               failed_after_service_bound_ms=(round(row["t_failed_ms"] - row["t_authorized_ms"] - 800, 1)
                                              if failed and row["t_authorized_ms"] is not None else None))
    win_end = t0 + 5000 * 1_000_000

    def target_delay(ue, cell, what):
        """request (first scheduled request of this kind) -> the CU's receipt of RRCReconfigurationComplete at the target cell"""
        req = next((x["scheduled_ms"] for x in sched if x["what"] == what), None)
        if req is None:
            return None, None, None
        key = f"Handover triggered for UE {ue}/"; cellkey = f"towards cell {cell}/"
        i0 = next((i for i, ln in enumerate(culines) if key in ln and cellkey in ln and (line_ns(ln) or 0) >= t0), None)
        if i0 is None:
            return req, None, None
        pat = f"(cellID {cell:x}, UE ID {ue} RNTI "
        cpl = next((ln for ln in culines[i0:] if "Received RRCReconfigurationComplete" in ln and pat in ln), None)
        return req, ms(line_ns(culines[i0]), t0), (round((line_ns(cpl) - t0) / 1e6 - req, 1) if cpl else None)

    rq, st, dl_ms = target_delay(ue2, CELL_C, "ue2_movement_request")
    row.update(refreshed_request_ms=rq, refreshed_handover_start_ms=st, refreshed_target_delay_ms=dl_ms)
    rq, st, dl_ms = target_delay(ue1, CELL_B, "ue1_ordinary_request") if scen in MAIN_MODES else (None, None, None)
    row.update(second_request_ms=rq, second_handover_start_ms=st, second_target_delay_ms=dl_ms)
    ho_lines = [ln for ln in culines if "Handover triggered for UE " in ln and t0 <= (line_ns(ln) or 0) <= win_end]
    row["handovers_started_0_5s"] = len(ho_lines)
    row["procedures_0_5s"] = len(ho_lines) + int(bool(fb))
    tot = [0, 0]; ctx = [0, 0]; ctx2 = [0, 0]; nometa = 0; seen = set()
    for n in F1_FILES:
        for ln in (culines if n == "ebarxn-target-cucp" else read_log(d, n)):
            if "EBAR_F1_COST event=SCTP_ENQUEUE" not in ln:
                continue
            f1c = dict(KV.findall(ln))
            if f1c.get("rc") != "0" or not t0 <= int(f1c.get("t_ns", 0)) <= win_end:
                continue
            assert (n, f1c.get("seq")) not in seen, (tag, n, f1c.get("seq")); seen.add((n, f1c.get("seq")))
            b = int(f1c["bytes"]); tot[0] += b; tot[1] += 1
            if f1c.get("meta") != "1":
                nometa += 1
            elif f1c.get("message") in CONTEXT_MSGS and f1c.get("cu") == ue2:
                ctx[0] += b; ctx[1] += 1
            elif f1c.get("message") in CONTEXT_MSGS and f1c.get("cu") == ue1:
                ctx2[0] += b; ctx2[1] += 1
    row.update(f1_bytes_0_5s=tot[0], f1_pdus_0_5s=tot[1], refreshed_context_bytes=ctx[0], refreshed_context_pdus=ctx[1],
               second_context_bytes=ctx2[0], second_context_pdus=ctx2[1], f1_pdus_without_metadata=nometa)
    if scen in MAIN_MODES:
        qo = [ln for ln in culines if "V728 event=QUERY_OFFER" in ln and t0 <= (line_ns(ln) or 0) <= win_end]
        qd = []
        for ln in culines:
            if "V730_QUERY event=COMPLETE" in ln:
                qf = dict(KV.findall(ln))
                if t0 <= int(qf["t_ns"]) <= win_end:
                    qd.append((int(qf["t_ns"]) - int(qf["offered_ns"])) / 1e6)      # offer of the query to its completion at the CU
        row.update(queries_sent=mv.get("queries_sent"), queries_accepted=sum(" accepted=1" in ln for ln in qo),
                   queries_completed=len(qd), query_median_ms=round(statistics.median(qd), 1) if qd else None,
                   query_max_ms=round(max(qd), 1) if qd else None,
                   second_ue_deferrals_before_start=sum("V732_MOBILITY event=DEFER" in ln and f" ue={ue1} " in ln and " outcome=0 " not in ln
                                                        and t0 <= (line_ns(ln) or 0) <= win_end for ln in culines))
    # ---- the configuration the run actually had, read from the CU log and the record of what the driver sent;
    #      the tables group runs by these values, not by the label or the scenario name ----
    capk = next((e.get("cap_k") for e in aft if e["_fam"] == "EBAR_DL" and e.get("cap_k") is not None), None)
    qs = sorted(x["scheduled_ms"] for x in sched if x["what"] == "query")
    qstep = sorted({b - a for a, b in zip(qs, qs[1:])})
    q_sent = f"{qstep[0]}/{qs[0] - 100}" if len(qstep) == 1 else ("none" if not qs else "irregular")
    offs = sorted(int(dict(KV.findall(ln)).get("enqueued_ns", 0)) for ln in culines if "V728 event=QUERY_OFFER" in ln and t0 <= (line_ns(ln) or 0) <= win_end)
    q_cu_step = round(statistics.median(b - a for a, b in zip(offs, offs[1:])) / 1e6, 1) if len(offs) > 2 else None
    u1req = sorted(x["scheduled_ms"] for x in sched if x["what"] == "ue1_ordinary_request")
    if r.get("UE1_pin"):
        other = "handover before o"
    elif u1req:
        other = f"handover request at o+{u1req[0]} ms"
    else:
        other = "static"
    opt = dict(zip(row["options"].split()[::2], row["options"].split()[1::2]))
    q_asked = (f"{opt.get('--query-interval-ms', 50)}/{opt.get('--query-phase-ms', 0)}" if scen in MAIN_MODES else "none")
    q_rec = f"{tm.get('query_interval')}/{tm.get('query_phase')}" if tm.get("query_interval") is not None else "none"
    row.update(K=int(capk) if capk is not None else None, K_env=env.get("OAI_EBAR_DEADLINE_CAP_K"), other_ue=other,
               query_sent=q_sent, query_asked=q_asked, query_recorded=q_rec, query_offers_at_cu=len(offs), query_step_at_cu_ms=q_cu_step,
               config=f"K={capk}; other UE: {other}; query: {q_sent}")
    k_exp = "2" if (scen in MAIN_MODES or scen in ("HELD2", "R1K2", "RESERVED2")) else "1"
    other_exp = ("handover request at o+800 ms" if scen in MAIN_MODES else "handover before o" if scen in ("COMPLETING", "NONCOMPLETE", "HELD", "HELD2")
                 else "handover request at o+780 ms" if scen in ("R1REFUSE", "R1RETRY", "R1K2")
                 else "handover request at o+1200 ms" if scen in ("RESERVED", "RESERVED2") else "static")
    cfg_ok = (str(capk) == k_exp == str(env.get("OAI_EBAR_DEADLINE_CAP_K")) and other == other_exp and q_sent == q_asked == q_rec
              and (q_sent == "none" or (q_cu_step is not None and abs(q_cu_step - qstep[0]) <= 0.2 * qstep[0])))
    row["config_as_scenario"] = bool(cfg_ok)
    # ---- the other UE (UE1), from its own log and from the CU's bookings for it ----
    try:
        bsyn = [x for x in IU.run_syncs(d, ue1, t0, "ebarxn-ue") if x["start_ms"] is not None and 0 <= x["start_ms"] <= 5000]
    except Exception as ex:
        bsyn = []; row["other_ue_error"] = str(ex)[:120]
    bho = next((x for x in bsyn if x["kind"] == "handover"), None)
    o1 = [e for e in ord1 if t0 <= (e["_t"] or 0) <= win_end]
    o1ref = [e for e in o1 if e["_ev"] in ("ORDINARY_REFUSED", "ORDINARY_DEFERRED")]
    row.update(other_requests_not_admitted=len(o1ref),
               other_requests_not_admitted_as=";".join(sorted({f"{e['_ev'].replace('ORDINARY_', '')}({CODE.get(e.get('code'), e.get('code'))})" for e in o1ref})),
               other_first_not_admitted_ms=ms(o1ref[0]["_t"], t0) if o1ref else None, other_last_not_admitted_ms=ms(o1ref[-1]["_t"], t0) if o1ref else None)
    row.update(other_syncs_after_o=len(bsyn), other_sync_kinds=">".join(x["kind"] for x in bsyn), other_target_pci=(bho or {}).get("target_pci"),
               other_handover_I_UL_ms=(bho or {}).get("I_UL_ms"), other_handover_I_CPL_ms=(bho or {}).get("I_CPL_ms"),
               other_key_change_syncs=sum(x["master_key_update_ncc"] is not None for x in bsyn),
               other_booked_ms=ms((first(o1, "ORDINARY_BOOKED") or {}).get("_t"), t0), other_released_ms=ms((first(o1, "ORDINARY_RELEASED") or {}).get("_t"), t0),
               refreshed_target_pci=next((x["target_pci"] for x in syn if x["kind"] == "handover"), None))
    # pace of the radio emulator: each DU prints "Frame.Slot N.0" every 128 frames (1280 simulated ms); the rate is the
    # simulated time per wall-clock time between two such lines, for the intervals that overlap [o, o + 5 s]
    rates = []
    for n in F1_FILES[1:]:
        fr = [(line_ns(ln), int(ln.split("Frame.Slot")[1].split(".")[0])) for ln in read_log(d, n) if "] I Frame.Slot " in ln]
        for (ta, fa), (tb, fb2) in zip(fr, fr[1:]):
            if tb > t0 and ta < win_end and tb > ta and (fb2 - fa) % 1024 == 128:     # consecutive lines of one DU process
                rates.append(1280.0 / ((tb - ta) / 1e6))
    row.update(emulator_rate_min=round(min(rates), 3) if rates else None, emulator_rate_max=round(max(rates), 3) if rates else None,
               emulator_rate_median=round(statistics.median(rates), 3) if rates else None, emulator_rate_intervals=len(rates))
    h2 = r.get("endpoints") or {}
    row.update({"probe_" + k: v for k, v in probe_gaps(h2).items()})
    pr_iv = ((r.get("probe") or {}).get("interval_s") or 0.2) * 1000.0
    reps = sorted((h2.get("E3_probe") or {}).get("replies") or [], key=lambda x: x["seq"])
    lost = 0
    for a_, b_ in zip(reps, reps[1:]):
        for k_ in range(a_["seq"] + 1, b_["seq"]):                 # missing sequence numbers between two replies
            est = a_["send_ms"] + (k_ - a_["seq"]) * (b_["send_ms"] - a_["send_ms"]) / (b_["seq"] - a_["seq"])
            lost += 0 <= est <= 5000
    if len(reps) > 1 and reps[0]["seq"] > 1:
        # requests before the first answered one (a UE arriving by Xn has an outage around o): sent at the local send
        # interval before it.  Without them an outage that is in progress at o is not counted.
        st_ = statistics.median([(b_["send_ms"] - a_["send_ms"]) / (b_["seq"] - a_["seq"]) for a_, b_ in zip(reps[:40], reps[1:41])])
        lost += sum(0 <= reps[0]["send_ms"] - (reps[0]["seq"] - k_) * st_ <= 5000 for k_ in range(1, reps[0]["seq"]))
    # time without replies inside [o, o + 5 s]: stretches longer than five probe intervals; a stretch in progress at o
    # is counted from o
    rt_ = sorted(x["reply_ms"] for x in reps)
    inw_ = [t for t in rt_ if 0 <= t <= 5000]; bef_ = [t for t in rt_ if t < 0]
    edges_ = [0.0] + inw_ + [5000.0]; silent = 0.0
    for i_, (a_, b_) in enumerate(zip(edges_, edges_[1:])):
        whole = ((inw_[0] - bef_[-1]) if bef_ else float("inf")) if (i_ == 0 and inw_) else b_ - a_
        silent += (b_ - a_) if whole > 5 * pr_iv else 0.0
    row.update(probe_interval_ms=round(pr_iv, 1), probe_lost_0_5s=lost if reps else None,
               probe_lost_ms=round(lost * pr_iv, 1) if reps else None,
               probe_silent_ms=round(silent, 1) if reps else None, probe_first_reply_ms=round(inw_[0], 1) if inw_ else None)
    row["cuup_security_updates_after_o"] = sum(row["admission_probe_ms"] is None or x < row["admission_probe_ms"]
                                               for x in ((h2.get("E4_cuup") or {}).get("security_updates_after_t_h_ms") or []))
    # the conclusion about the deadline is read at the run's own deadline (the reservation's deadline, o + 3.1 s here);
    # 2.5 s and 3.0 s after o are observation instants and are reported apart
    sd = h2.get("state_at_deadline") or {}; st = h2.get("state_at_ms") or {}
    row.update(state_at_deadline=sd.get("state"), state_deadline_ms=h2.get("deadline_ms"),
               pairs_after_deadline=(sd.get("pairs") or {}).get("in_window"), pairs_after_deadline_pre_refresh=(sd.get("pairs") or {}).get("pre_refresh_at_reply"),
               state_at_2500_ms=(st.get("2500") or {}).get("state"), state_at_3000_ms=(st.get("3000") or {}).get("state"),
               confirmed_by_deadline=(kc is not None and kc["_t"] <= end_ns))
    # RESERVED with one permit: UE1 can be booked only when the refresh's holding has been settled
    row["other_booked_minus_settled_ms"] = (round(row["other_booked_ms"] - row["t_settled_ms"], 1)
                                            if row.get("other_booked_ms") is not None and row.get("t_settled_ms") is not None else None)

    # ---- the E1 completion gate: EBAR_E1X4 events of UE2 and the refresh's operation, and the times of the refresh ----
    e14 = [e for e in aft if e["_fam"] == "EBAR_E1X4" and e.get("ue") == ue2 and e.get("operation") == op]
    cpw = first(e14, "CP_WAITING_UP"); evd1 = first(e14, "UP_EVIDENCED"); upc1 = first(e14, "UP_COMPLETED")
    cpr = first([e for e in aft if e["_fam"] == "EBAR_E1X4" and e.get("ue") == ue2], "CP_REFUSED")
    # e1ev_cp_confirmed() logs, when the verified Complete is handed to it, UP_COMPLETED (answer already evidenced) or
    # CP_WAITING_UP (answer not yet there); in the second case the later UP_COMPLETED comes from the answer
    tcp_ev = cpw or upc1
    upc_after = next((e for e in allof(e14, "UP_COMPLETED") if evd1 and e["_t"] >= evd1["_t"]), None)
    kc0s = [e for e in allof(dl, "KEY_CONFIRMED") if e.get("code", "0") == "0"]
    try:
        ca = E1S.cuup_applied(d, ue2, t0)
    except Exception as ex:                                   # noqa: BLE001
        ca = None; row["cuup_applied_error"] = str(ex)[:120]
    row.update(t_cp_ms=ms(tcp_ev["_t"], t0) if tcp_ev else None, t_cp_event=tcp_ev["_ev"] if tcp_ev else None,
               t_cp_refused_ms=ms(cpr["_t"], t0) if cpr else None,
               t_e1_ms=ms(evd1["_t"], t0) if evd1 else None, t_up_completed_ms=ms(upc_after["_t"], t0) if upc_after else None,
               t_done_ms=row["t_key_confirmed_ms"], t_cuup_applied_ms=ca,
               complete_before_e1_answer=bool(cpw and evd1 and cpw["_t"] <= evd1["_t"]), complete_waited_for_e1=bool(cpw))
    # what the target CU-CP and CU-UP ran with: read back from the containers (result.json e1_readback); in runs
    # without that field, from target_cucp_env / target_cuup_env (docker inspect of the containers, recorded by the
    # driver); in runs without those either, the values the driver requested
    rb = r.get("e1_readback") or {}
    req_env = dict((r.get("e1x_env") or {}), **((r.get("cfg") or {}).get("env") or {}))
    fixed = r.get("fixed_env") or {}

    def readback(side, key, requested):
        if key in (rb.get(side) or {}):
            return rb[side][key], "read back"
        tab = r.get("target_cucp_env" if side == "target_cucp" else "target_cuup_env")
        if tab and key in tab:
            return tab[key], "read back (docker inspect, recorded in " + ("target_cucp_env" if side == "target_cucp" else "target_cuup_env") + ")"
        return requested, "requested (no read-back recorded)"
    gate_v, gate_src = readback("target_cucp", "OAI_EBAR_E1X_REQUIRE_UP", req_env.get("E1X_REQUIRE_UP"))
    pol4 = first([e for e in cu if e["_fam"] == "EBAR_E1X4"], "POLICY")
    row.update(e1_gate_value=gate_v, e1_gate_source=gate_src, e1x4_policy_enabled=(pol4 or {}).get("enabled"),
               e1_t_e1_policy_ms=(pol4 or {}).get("t_e1_ms"))
    ret = {k: readback("target_cucp", k, q) for k, q in (("OAI_EBAR_R_RETIRE", fixed.get("R6_RETIRE")), ("OAI_EBAR_DEADLINE_ENABLE", None),
                                                          ("OAI_EBAR_DL_ISOLATE_TASK_FAILURE", fixed.get("R6_ISOLATE")))}
    rpol = ((r.get("policy") or {}).get("RETIRE_POLICY") or ""); tpol = ((r.get("policy") or {}).get("TASK_ISOLATION_POLICY") or "")
    mode_v, mode_src = readback("target_cuup", "OAI_EBAR_E1X_MODE", req_env.get("E1X_MODE"))
    dly_v, _ = readback("target_cuup", "OAI_EBAR_E1X_DELAY_MS", req_env.get("E1X_DELAY_MS"))
    row.update(e1_fault_mode_cuup=mode_v, e1_fault_delay_cuup=dly_v, e1_fault_source=mode_src)

    # ---- checks that apply to every run ----
    chk("the run's record names the scenario and label of its plan line",
        r.get("scenario") == man.get("scenario") and r.get("tag") == tag
        and (tag.startswith(f"{man.get('scenario')}_{label}_") or tag.startswith(f"{man.get('scenario')}_{label}r_")),
        f"record {r.get('scenario')} {r.get('tag')}; plan.tsv {man.get('scenario')} {label} {tag}")
    chk("the five settlement options are on (" + ", ".join(f"`{k}`" for k in SWITCHES) + ")", row["switches_on"] == 5, {k: env.get(k) for k in SWITCHES})
    chk("no key confirmed after the deadline", kc is None or kc["_t"] <= end_ns, row["t_key_confirmed_ms"])
    if scen == "RESERVED":
        d_ = row["other_booked_minus_settled_ms"]
        chk("with one permit, UE1 is booked no earlier than the settlement of the refresh's holding", d_ is not None and d_ >= 0,
            f"holding settled at {row.get('t_settled_ms')} ms, UE1 booked at {row.get('other_booked_ms')} ms"
            + ("" if d_ is not None else " (one of the two is missing)"))
    rearm = first(dl, "XN_REARMED")
    if rearm is None:
        chk("at most one authorization and one command for the refresh", row["n_authorizations"] <= 1 and row["n_rrc_sent"] <= 1,
            (row["n_authorizations"], row["n_rrc_sent"]))
    else:
        # a refused Xn preparation re-arms the task: the Xn authorization before XN_REARMED, then at most one
        # authorization of the dedicated refresh after it, and at most one command
        xa = [e for e in allof(dl, "OPPORTUNITY_AUTHORIZED") if e["_t"] <= rearm["_t"]]
        fa = [e for e in allof(dl, "FALLBACK_AUTHORIZED") if e["_t"] >= rearm["_t"]]
        chk("after a refused Xn preparation, one authorization for the Xn handover, at most one for the dedicated refresh, "
            "at most one command", len(xa) == 1 and len(fa) <= 1 and row["n_authorizations"] == len(xa) + len(fa)
            and row["n_rrc_sent"] <= 1, (len(xa), len(fa), row["n_authorizations"], row["n_rrc_sent"]))
    chk("at most one key change at the UE after o, and it is the vertical one", row["key_change_syncs"] <= 1 and row["vertical_derivations"] == row["key_change_syncs"],
        (row["key_change_syncs"], row["vertical_derivations"]))
    chk("a confirmed key has the generation and NCC of the accepted material",
        kc is None or (kc.get("generation") == row["material_generation"] and kc.get("ncc") == row["material_ncc"]),
        (row["key_generation"], row["ncc_confirmed"], row["material_generation"], row["material_ncc"]))
    chk("the CU echoed the requested mode and did not move the due time", (not armed) or (res.get("mode_echo_matches") and res.get("due_not_reset_by_install")),
        (res.get("mode_echo_matches"), res.get("due_not_reset_by_install")))
    bad = [e["_ev"] for e in aft if e["_ev"] in ("REL_COMPLETE_UNSOLICITED", "REL_COMPLETE_NOT_APPLIED", "REL_RECORD_DROPPED")]
    chk("no release evidence without a recorded command", not bad, bad[:5])
    echo = sum("REL_UNKNOWN_UE_ECHO" in ln for n in ("ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3") for ln in read_log(d, n))
    if scen == "DUREL":         # the DU removed UE1's context on its own: it answers the CU's command for it once
        chk("the DU answered the release command for the context it no longer held, once", echo == 1, echo)
    else:
        chk("no DU answered a release command for an unknown context", echo == 0, echo)
    certs = [e.get("certificate") for e in aft if e["_ev"] == "HOLDING_SETTLED"]
    chk("every settled holding names its certificate", all(c not in (None, "", "none") for c in certs), certs)
    crash = [n for n in ("ebarxn-target-cucp", "ebarxn-target-cuup", "ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3")
             if any(re.search(r"Assertion .* failed|Segmentation fault", ln) for ln in (culines if n == "ebarxn-target-cucp" else read_log(d, n)))]
    chk("no assertion or crash in the target CU and DUs", not crash, crash)
    chk("the account is not broken at the end", fs is not None and "broken=0" in fs, fs)
    chk("the movement schedule was kept within 20 ms", not late or max(late) <= 20, row["schedule_max_lateness_ms"])
    chk("the configuration read from the logs is the scenario's (K, other UE, query grid)", cfg_ok,
        f"{row['config']}; asked {q_asked}, recorded {q_rec}, step seen at the CU {q_cu_step} ms, K in the environment {env.get('OAI_EBAR_DEADLINE_CAP_K')}")
    chk("the E1 completion rule is on", gate_v == "1" and pol4 is not None and pol4.get("enabled") == "1",
        f"OAI_EBAR_E1X_REQUIRE_UP={gate_v} ({gate_src}); EBAR_E1X4 POLICY line: {'enabled=' + str(pol4.get('enabled')) if pol4 else 'absent'}")
    xcmd = first(dl, "XN_COMMAND_DISPATCHED")
    if first(dl, "XN_HO_RIDE") and xcmd:
        # the outgoing Xn handover executes the refresh: its evidence is the other gNB's XnAP UE Context Release and
        # the local CU-UP's release of the bearer context (TAKEOVER_EVIDENCED)
        xrel = next((line_ns(ln) for ln in culines if '"event":"ue-context-release","direction":"rx"' in ln
                     and (line_ns(ln) or 0) >= xcmd["_t"]), None)
        tev = first(e14, "TAKEOVER_EVIDENCED")
        bad_kc = [k_ for k_ in kc0s if not (xrel and tev and xrel <= tev["_t"] <= k_["_t"])]
        chk("a key confirmed after an Xn handover follows the other gNB's UE Context Release and the local CU-UP's release",
            not bad_kc, "no key confirmed" if not kc0s else
            f"KEY_CONFIRMED at {', '.join(str(ms(k_['_t'], t0)) for k_ in kc0s)}; XnAP UE Context Release rx at {ms(xrel, t0)}; "
            f"TAKEOVER_EVIDENCED at {ms(tev['_t'], t0) if tev else None}")
    else:
        bad_kc = [k_ for k_ in kc0s if not (evd1 and upc_after and evd1["_t"] <= upc_after["_t"] <= k_["_t"])]
        chk("a confirmed key follows the attributed E1 answer", not bad_kc,
            "no key confirmed" if not kc0s else
            f"KEY_CONFIRMED at {', '.join(str(ms(k_['_t'], t0)) for k_ in kc0s)}; UP_EVIDENCED at {row['t_e1_ms']}; UP_COMPLETED after it at {row['t_up_completed_ms']}"
            + (f"; CP_WAITING_UP at {ms(cpw['_t'], t0)}" if cpw else ""))
    chk("retirement and task isolation are on",
        all(v == "1" for v, _ in ret.values()) and "enabled=1" in rpol and "enabled=1" in tpol,
        "; ".join(f"{k.replace('OAI_EBAR_', '')}={v} ({s})" for k, (v, s) in ret.items())
        + f"; RETIRE_POLICY {'enabled=1' if 'enabled=1' in rpol else 'not enabled=1'}; TASK_ISOLATION_POLICY {'enabled=1' if 'enabled=1' in tpol else 'not enabled=1'}")
    want_mode = ((r.get("cfg") or {}).get("env") or {}).get("E1X_MODE", "")
    chk("the target CU-UP runs the scenario's E1 fault setting", (mode_v or "") == want_mode
        and (not scen.startswith("E1F_") or (dly_v or "") == str(((r.get("cfg") or {}).get("env") or {}).get("E1X_DELAY_MS", ""))),
        f"OAI_EBAR_E1X_MODE={mode_v!r} (wanted {want_mode!r}), OAI_EBAR_E1X_DELAY_MS={dly_v} ({mode_src})")

    # ---- the outcome the scenario is meant to produce ----
    kinds = row["sync_kinds"]; ok = False; why = ""
    conf = kc is not None
    base = MAIN_MODES.get(scen, scen)
    if base in ("ED", "WD"):
        ok = conf and executor == "dedicated" and kinds == "refresh_intracell>handover" and settled[1] is not None
    elif base == "MR":
        rel = [e["_ev"] for e in dl if e["_ev"].startswith("RELOCATION_")]
        ok = (conf and executor == "dedicated" and kinds == "handover>refresh_intracell"
              and [x for x in rel if x in ("RELOCATION_ADMITTED", "RELOCATION_SOURCE_RETIRED", "RELOCATION_REQUALIFIED")] ==
              ["RELOCATION_ADMITTED", "RELOCATION_SOURCE_RETIRED", "RELOCATION_REQUALIFIED"])
    elif base in ("WC", "COMPLETING", "NONCOMPLETE"):
        ok = conf and executor == "handover" and kinds == "handover" and rr is not None
    elif scen == "HELD2":
        # one of the two permits stays with UE1's handover that never completed; the refresh is reserved and carried all the same
        ok = (conf and row["reservation"] == "ARMED" and executor == "handover" and kinds == "handover" and rr is not None
              and "TIMEOUT" in row["ue1_ordinary_events"] and "RELEASED" not in row["ue1_ordinary_events"]
              and any("EBAR_V76_ORDINARY" in x and " released=0 " in x + " " for x in (snaps.get("final") or [])))
    elif scen == "DROPCONF_WC":
        ok = ((not conf) and executor == "handover" and row["n_rrc_sent"] == 1 and failed is not None
              and 0 <= row["failed_after_deadline_ms"] <= 50 and len(allof(dl, "OBLIGATION_FAILED")) == 1)
    elif scen == "DROPCONF_FB":
        ok = ((not conf) and executor == "dedicated" and row["n_rrc_sent"] == 1 and failed is not None
              and 0 <= row["failed_after_deadline_ms"] <= 50 and len(allof(dl, "OBLIGATION_FAILED")) == 1)
    elif scen == "FALLBACK":
        ok = conf and executor == "dedicated" and kinds == "refresh_intracell" and sr is not None
    elif scen == "R1REFUSE":
        ok = (conf and executor == "dedicated" and kinds == "refresh_intracell" and "BUSY" in row["replacement_checks_refused"].split(";")
              and row["replacement_checks_passed"] == 0)
    elif scen == "R1K2":
        # two permits: the takeover is admitted while UE1's handover holds the other permit
        ok = (conf and executor == "handover" and kinds == "handover" and rr is not None and row["replacement_checks_refused"] == ""
              and row["replacement_checks_passed"] >= 1 and row.get("other_booked_ms") is not None and row["other_booked_ms"] < row["t_authorized_ms"])
    elif scen == "RESERVED":
        # one permit: UE1's request inside the reserved interval is not admitted; the refresh starts at its due time; UE1 is
        # booked no earlier than the settlement of the refresh's holding
        ok = (conf and executor == "dedicated" and kinds == "refresh_intracell" and sr is not None and row["other_requests_not_admitted"] >= 1
              and row["due_ms"] <= row["t_authorized_ms"] <= row["due_ms"] + 20
              and row["other_booked_minus_settled_ms"] is not None and row["other_booked_minus_settled_ms"] >= 0)
    elif scen == "RESERVED2":
        ok = (conf and executor == "dedicated" and kinds == "refresh_intracell" and sr is not None and row["other_requests_not_admitted"] == 0
              and row["due_ms"] <= row["t_authorized_ms"] <= row["due_ms"] + 20
              and row.get("other_booked_ms") is not None and row["other_booked_ms"] < row["due_ms"])
    elif scen == "R1RETRY":
        ok = conf and executor == "handover" and kinds == "handover" and row["replacement_checks_refused"] != "" and row["replacement_checks_passed"] >= 1
    elif scen == "HELD":
        ok = (not conf) and row["reservation"].startswith("INSTALL_REJECTED CAPACITY") and row["syncs_after_o"] == 0
    elif scen == "FAILSETTLE":
        ok = ((not conf) and failed is not None and settled[0] == "certificate: Release Complete" and row["rel_cmd_recorded"] == 1
              and row["rel_cmd_suppressed_already_commanded"] >= 1 and row["rel_complete_matched"] == 1 and bool(r.get("ue2_removed")))
    elif scen == "RESET":
        ok = (not conf) and failed is not None and settled[0] == "certificate: Reset Acknowledge" and row["reset_ack_settled"] >= 1
    elif scen.startswith("E1F_"):
        ok, why = e1f_outcome(scen, r, cu, aft, dl, ue2, t0, end_ns, executor, kinds, sr, rr, row)
    if scen in MAIN_MODES:
        # both UEs reach their targets (cell C and cell B); the three direct modes run three procedures, WC two
        ok = (ok and row["refreshed_target_delay_ms"] is not None and row["second_target_delay_ms"] is not None
              and row["procedures_0_5s"] == (2 if base == "WC" else 3))
    if scen in ("COMPLETING",):
        ok = ok and "RELEASED(release_complete)" in row["ue1_ordinary_events"]
    if scen in ("NONCOMPLETE",):
        ok = ok and "TIMEOUT" in row["ue1_ordinary_events"] and "RELEASED" in row["ue1_ordinary_events"]
    if scen in ("ED", "WD", "MR", "WC", "FALLBACK", "R1REFUSE", "R1RETRY", "R1K2", "RESERVED", "RESERVED2", "COMPLETING", "NONCOMPLETE", "FAILSETTLE"):
        adm_ok = row["admission_probe"].startswith("ORDINARY_BOOKED")
        why = "" if adm_ok else "admission probe: " + row["admission_probe"]
        ok = ok and adm_ok
    row["outcome_as_designed"] = bool(ok)
    chk("the run shows the outcome its scenario is designed to produce", ok, f"{scen}: {executor}, {kinds}, {row['reservation']}, {settled[0]}, {row['admission_probe']} {why}")
    row["checks_failed"] = ";".join(c["check"] for c in checks if not c["ok"])
    row["counted"] = man.get("status") == "OK"
    row["not_counted_reason"] = "" if row["counted"] else "status " + str(man.get("status")) + ": " + str(r.get("error"))[:140]
    return row, checks


def med(v):
    v = [x for x in v if x is not None]
    return (round(statistics.median(v), 1), round(min(v), 1), round(max(v), 1), len(v)) if v else None


def fmt(m):
    """median (range); the value alone when the range is one value; 'to' between the ends when one is negative."""
    if not m:
        return "–"
    if m[1] == m[2]:
        return f"{m[0]}"
    return f"{m[0]} ({m[1]}{' to ' if m[1] < 0 or m[2] < 0 else '–'}{m[2]})"


def tint(v):
    n = len(v)
    if n < 2:
        return None
    m = statistics.mean(v); s = statistics.stdev(v); h = T975[min(n - 2, len(T975) - 1)] * s / math.sqrt(n)
    return dict(n=n, mean=round(m, 1), lo=round(m - h, 1), hi=round(m + h, 1), sd=round(s, 1), min=round(min(v), 1), max=round(max(v), 1),
                positive=sum(x > 0 for x in v))


def counts(rs, k):
    vals = {}
    for r in rs:
        vals[str(r.get(k))] = vals.get(str(r.get(k)), 0) + 1
    return ", ".join(f"{v} ×{n}" if len(vals) > 1 or n != len(rs) else f"{v}" for v, n in sorted(vals.items(), key=lambda x: -x[1]))


def mean(v):
    v = [x for x in v if x is not None]
    return round(statistics.mean(v), 1) if v else None


def iqr(v):
    v = sorted(x for x in v if x is not None)
    if len(v) < 2:
        return None
    q = statistics.quantiles(v, n=4, method="inclusive")
    return dict(n=len(v), median=round(statistics.median(v), 1), q1=round(q[0], 1), q3=round(q[2], 1), min=round(v[0], 1), max=round(v[-1], 1))


def mode_of(r):
    return MAIN_MODES.get(r["scenario"], r["scenario"])


def base_label(r):
    """The round of a run: the label of its plan line."""
    return str(r.get("label") or "")


# quantity -> (field, title, unit); the trace file names every run behind every mean and difference
QUANT = {"key": ("t_key_confirmed_ms", "Key delay $q-o$ ($t_{done}$: KEY_CONFIRMED)", "ms"), "iul": ("sum_I_UL_ms", "UE2 interruption (sum of $I_{UL}$)", "ms"),
         "sync": ("syncs_after_o", "UE2 synchronizations after $o$", ""), "proc": ("procedures_0_5s", "Procedures of both UEs", ""),
         "tgt2": ("refreshed_target_delay_ms", "UE2 target delay", "ms"), "ctx": ("refreshed_context_bytes", "UE2 context bytes", "bytes"),
         "tgt1": ("second_target_delay_ms", "UE1 target delay", "ms"), "qry": ("query_median_ms", "Median query delay of a run", "ms"),
         "upl": ("probe_lost_ms", "UE2 echo requests sent in $[o, o+5\\,\\mathrm{s}]$ without a reply, times the probe interval", "ms"),
         "sil": ("probe_silent_ms", "UE2 time without echo replies in $[o, o+5\\,\\mathrm{s}]$ (stretches above five probe intervals)", "ms"),
         "rsm": ("probe_first_reply_ms", "UE2 first echo reply after $o$", "ms"),
         "gap": ("probe_largest_gap_ms", "UE2 longest gap between echo replies that begins after $o$", "ms"),
         "tcp": ("t_cp_ms", "Complete verified at the CU-CP ($t_{cp}$)", "ms"),
         "te1": ("t_e1_ms", "E1 answer attributed ($t_{e1}$: UP_EVIDENCED)", "ms"),
         "tup": ("t_cuup_applied_ms", "New key applied at the CU-UP", "ms")}
# the differences that are read: one accepted refresh, executed in four ways
STORY = [("WD − WC", "WD", "WC", ("iul", "upl", "sil", "rsm", "gap", "sync", "proc", "ctx", "tgt2", "key", "tcp", "tgt1", "qry")),
         ("WC − ED", "WC", "ED", ("key", "tcp")),
         ("ED − WC", "ED", "WC", ("iul", "upl", "sil", "rsm", "gap", "sync", "proc", "ctx", "tgt2", "tgt1", "qry")),
         ("MR − WC", "MR", "WC", ("iul", "upl", "sil", "rsm", "gap", "sync", "proc", "ctx", "tgt2", "key", "tcp", "tgt1", "qry"))]


def four_mode_block(md, rs, title, stratified, trace, table, design=None, planned=(), probe=False):
    """Tables for one set of four-mode rounds.

    rs       the runs of the set's plan lines, whatever they show and whatever their configuration
    design   design(r) is true when the run's logs show the configuration of this set
    planned  the plan lines of the set: (scenario, label, options)

    A round enters the tables when each of its four modes has a run for which design(r) holds, whatever the run's
    outcome, and the four runs share one configuration and one accepted refresh.  A run with another configuration
    is named.  Returns the dictionary for four_modes.json."""
    design = design or (lambda r: bool(r.get("counted")))
    rounds = sorted({base_label(r) for r in rs})
    per = {}; notes = []
    for r in rs:
        if r.get("counted") and not design(r):
            notes.append((f"run `{r['tag']}` has another configuration than this set's ({r.get('config')}): it is in no cell"))
    for L in rounds:
        per[L] = {}
        for m in MODES:
            c = sorted((r for r in rs if base_label(r) == L and mode_of(r) == m), key=lambda r: r["tag"])
            ok = [r for r in c if design(r)]
            if len(c) > 1:
                notes.append(f"round {L}: more than one run of {m} ({', '.join(r['tag'] for r in c)})")
            if ok:
                per[L][m] = ok[0]
    complete = [L for L in rounds if all(m in per[L] for m in MODES)]
    # one configuration and the same accepted refresh (deadline, generation and NCC of the material)
    cfg = {L: sorted({(per[L][m].get("config"), per[L][m].get("deadline_ms"),
                       per[L][m].get("material_generation"), per[L][m].get("material_ncc")) for m in MODES}, key=str) for L in complete}
    mixed = [L for L in complete if len(cfg[L]) != 1 or not all(per[L][m].get("config_as_scenario") for m in MODES)]
    for L in mixed:
        notes.append(f"round {L}: its four runs do not share one configuration, or a run's configuration is not its scenario's: {cfg[L]}")
    full = [L for L in complete if L not in mixed]
    planned = list(planned)
    led = {"plan_lines": len(planned), "rounds_planned": len({l for _, l, _ in planned}), "runs": sum(bool(r.get("counted")) for r in rs),
           "runs_with_this_configuration": sum(bool(design(r)) for r in rs), "rounds": len(rounds),
           "rounds_with_four_runs": len(complete), "rounds_used": len(full), "runs_in_rounds_used": 4 * len(full)}
    out = {"counts": led, "rounds": len(rounds), "rounds_complete": len(full), "rounds_mixed_configuration": mixed, "runs": led["runs"],
           "per_round": {}, "contrast": {}, "notes": notes}
    md += ["", title, ""]
    if not rs:
        md += [f"Plan lines: {led['plan_lines']}. " + ("No run.")]
        return out
    md += [f"{led['runs']} runs, {len(full)} rounds"
           + (f"; rounds whose runs differ in configuration: {', '.join(mixed)}" if mixed else "") + ".", ""]
    md += ["| Mode | " + ("Runs") + " | Key confirmed | Outcome as designed | Refresh executed by | UE2 synchronizations after $o$ | UE2 reached cell C | UE1: handover started at | UE1 reached cell B | UE1's booking released at |",
           "|---|" + ("---|") + "---|---|---|---|---|---|---|---|"]
    for m in MODES:
        x = [r for r in rs if mode_of(r) == m]; c = [r for r in x if design(r)]
        if x:
            md.append(f"| {m} | " + (f"{len(c)}") + f" | {sum(r.get('t_key_confirmed_ms') is not None for r in c)} of {len(c)} | {sum(bool(r.get('outcome_as_designed')) for r in c)} of {len(c)} | "
                      f"{counts(c, 'executor')} | {counts(c, 'sync_kinds')} | {sum(r.get('refreshed_target_pci') == 3 for r in c)} of {len(c)} | "
                      f"{fmt(med([r.get('second_handover_start_ms') for r in c]))} | {sum(r.get('other_target_pci') == 2 for r in c)} of {len(c)} | {fmt(med([r.get('other_released_ms') for r in c]))} |")
    keep = ("tag", "config", "K", "query_sent", "outcome_as_designed", "executor", "sync_kinds", "sum_I_UL_ms", "handover_I_UL_ms",
            "refresh_I_UL_ms", "sync_I_CPL_ms", "t_key_confirmed_ms", "t_authorized_ms", "syncs_after_o", "procedures_0_5s", "refreshed_target_delay_ms",
            "refreshed_context_bytes", "second_target_delay_ms", "second_handover_start_ms", "other_handover_I_UL_ms", "other_sync_kinds",
            "deadline_ms", "due_ms", "material_generation", "material_ncc", "ncc_confirmed", "refreshed_target_pci", "other_target_pci", "loadavg_start",
            "f1_bytes_0_5s", "query_interval_ms", "query_phase_ms", "query_median_ms", "query_max_ms", "queries_sent", "queries_accepted", "queries_completed",
            "probe_interval_ms", "probe_lost_0_5s", "probe_lost_ms", "probe_largest_gap_ms", "probe_silent_ms", "probe_first_reply_ms",
            "t_cp_ms", "t_e1_ms", "t_done_ms", "t_cuup_applied_ms", "complete_before_e1_answer")
    for L in full:
        out["per_round"][L] = {m: {k: per[L][m].get(k) for k in keep} for m in MODES}
    if not full:
        md += ["", *[f"- {n}" for n in notes]]
        return out
    groups = sorted({per[L]["WC"].get("query_sent") for L in full}, key=lambda q: (-int(q.split("/")[0]), int(q.split("/")[1])) if "/" in str(q) else (0, 0))
    strata = sorted({str(q).split("/")[0] for q in groups}, key=lambda s: -int(s) if s.isdigit() else 0) if stratified else ["none"]
    in_stratum = lambda L, s: (str(per[L]["WC"].get("query_sent")).split("/")[0] == s) if stratified else True
    qlist = (("key", "tcp", "te1", "tup", "iul", "sync", "proc", "tgt2", "ctx", "tgt1") if stratified
             else ("key", "tcp", "te1", "tup", "iul", "sync", "proc", "tgt2", "ctx"))
    if probe:
        qlist = ("key", "tcp", "te1", "tup", "iul", "upl", "sil", "rsm", "gap", "sync", "tgt2", "tgt1")
    md += ["", "Means per mode over the complete rounds; times in ms. $K$ = " + ", ".join(sorted({str(per[L][m].get('K')) for L in full for m in MODES})) + ".", "",
           "| " + ("Query interval | " if stratified else "") + "Mode | Rounds | " + " | ".join(QUANT[q][1] for q in qlist) + " |",
           "|" + "---|" * (len(qlist) + (3 if stratified else 2))]
    out["means"] = {}
    for s in strata:
        Ls = [L for L in full if in_stratum(L, s)]
        for m in MODES:
            cells = {}
            for q in qlist:
                f = QUANT[q][0]; vals = [(L, per[L][m].get(f)) for L in Ls]
                cells[q] = dict(mean=mean([v for _, v in vals]), n=sum(v is not None for _, v in vals), rounds=len(Ls))
                for L, v in vals:
                    trace.append(dict(table=table, row=f"{s}/{m}" if stratified else m, quantity=f, round=L, mode=m, config=per[L][m].get("config"),
                                      tag=per[L][m]["tag"], value=v))
            out["means"][f"{s}/{m}" if stratified else m] = cells
            md.append("| " + (f"{s} | " if stratified else "") + f"{m} | {len(Ls)} | " + " | ".join(
                (f"{cells[q]['mean']}" + (f" (n={cells[q]['n']})" if cells[q]["n"] != len(Ls) else "")) for q in qlist) + " |")
        if stratified:
            ph = {}
            for L in Ls:
                ph.setdefault(per[L]["WC"].get("query_sent"), []).append(L)
            md.append("")
            md.append(f"Rounds at {s} ms: " + "; ".join(f"interval/phase {q}: {', '.join(v)}" for q, v in sorted(ph.items())) + ".")
            md.append("")
            md += ["| " + "Query interval | Mode | Rounds | " + " | ".join(QUANT[q][1] for q in qlist) + " |", "|" + "---|" * (len(qlist) + 3)] if s != strata[-1] else []
    md += ["", "Differences within a round:", "",
           "| Difference | Quantity | Rounds | Mean | 95% interval | Range | Rounds with the sign of the mean |", "|---|---|---|---|---|---|---|"]
    for name, a, b, qs in STORY:
        for q in qs:
            if q not in qlist and not (stratified and q == "qry" and not probe):
                continue
            f = QUANT[q][0]
            pairs = [(L, per[L][a].get(f), per[L][b].get(f)) for L in full]
            v = [(L, x - y) for L, x, y in pairs if x is not None and y is not None]
            for L, x, y in pairs:
                trace.append(dict(table=table, row=f"{a}-{b}", quantity=f, round=L, mode=f"{a}-{b}", config=per[L][a].get("config"),
                                  tag=per[L][a]["tag"] + " ; " + per[L][b]["tag"], value=None if x is None or y is None else round(x - y, 3)))
            if len(v) < 2:
                ti = dict(n=len(v), mean=round(v[0][1], 1) if v else None)
                md.append(f"| {name} | {QUANT[q][1]} | {len(v)} of {len(full)} | {ti['mean']} | – | – | – |")
            else:
                d = [x for _, x in v]; ti = tint(d); same = sum((x > 0) == (ti["mean"] > 0) and x != 0 for x in d)
                ti.update(same_sign=same, rounds=[L for L, _ in v], values=[round(x, 1) for x in d])
                md.append(f"| {name} | {QUANT[q][1]} | {ti['n']} of {len(full)} | {ti['mean']} | {ti['lo']} … {ti['hi']} | {ti['min']} … {ti['max']} | {same} of {ti['n']} |")
            out["contrast"][f"{a}-{b} {f}"] = ti
            name = ""
    ref = iqr([per[L][m].get("refresh_I_UL_ms") for L in full for m in ("ED", "WD", "MR")])
    hoq = {m: iqr([per[L][m].get("handover_I_UL_ms") for L in full]) for m in MODES}
    out["refresh_I_UL"] = ref; out["handover_I_UL"] = hoq
    if ref and all(hoq.values()):
        md += ["", f"$I_{{UL}}$ of the refresh's intra-cell synchronization (ED, WD, MR): median {ref['median']} ms (IQR {ref['q1']}–{ref['q3']}, n = {ref['n']}). "
               + "$I_{UL}$ of UE2's handover to cell C, median (IQR): " + "; ".join(f"{m} {hoq[m]['median']} ({hoq[m]['q1']}–{hoq[m]['q3']})" for m in MODES) + " ms."]
    if stratified:
        md += ["", "Query workload on UE1 per run, median (range): sent " + "; ".join(
            f"{m} {fmt(med([per[L][m].get('queries_sent') for L in full]))}, accepted {fmt(med([per[L][m].get('queries_accepted') for L in full]))}, "
            f"completed {fmt(med([per[L][m].get('queries_completed') for L in full]))}" for m in MODES) + "."]
    if notes:
        md += ["", *[f"- {n}" for n in notes]]
    return out


def attach_plans(rows, plans):
    """Give every run its plan line: from plan.tsv, or found by the run's identity (scenario, label, options) in the
    plan files."""
    ident = {}
    for name in plans:
        p = ROOT / name
        if not p.exists():
            continue
        for n, (s, l, o) in enumerate(VV.plan_lines(p), 1):
            ident.setdefault((s, l, o), (name, n))
    for r in rows:
        if r.get("plan"):
            continue
        hit = ident.get((r["scenario"], str(r.get("label") or ""), r.get("options") or ""))
        if hit:
            r["plan"], r["plan_line"] = hit[0], hit[1]
    return ident


def main():
    global ROOT, RAW
    arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    ROOT = Path(arg("--root", str(ROOT))).resolve(); RAW = ROOT / "runs"
    plans = tuple(arg("--plans", VV.PLAN).split(","))
    out_dir = ROOT / arg("--out", VV.SUMMARY)
    man = VV.manifest(ROOT / VV.PLAN)
    out_dir.mkdir(parents=True, exist_ok=True)
    for m in man:
        m["options"] = " ".join(str(m.get("options") or "").split())
    ident = attach_plans(man, plans)
    only = "--only" in sys.argv                    # read only the runs of these plans (the other runs are then not in runs.jsonl)
    try:
        import s2_summary as S2                    # the runs on the second RAN implementation have their own reader
    except ImportError:
        S2 = None
    rows = []; allchecks = []
    for m in man:
        if only and m.get("plan") not in plans:
            continue
        if str(m["scenario"]).startswith("S2_"):
            if S2:
                rows.append(S2.summarize(RAW / m["tag"], m))
            continue
        row, checks = summarize(m["tag"], m)
        rows.append(row); allchecks.extend(checks)
    rows = [r for r in rows if r.get("counted")]
    allchecks = [c for c in allchecks if c["tag"] in {r["tag"] for r in rows}]
    pub = [VV.public(r) for r in rows]
    (out_dir / "runs.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in pub) + "\n", encoding="utf-8")
    keys = []
    for r in pub:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(out_dir / "RUNS.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(pub)
    (out_dir / "checks.json").write_text(json.dumps(allchecks, indent=1), encoding="utf-8")
    if "--records-only" in sys.argv:
        return

    use = [r for r in rows if r.get("plan") in plans]                       # the runs of these plans
    cnt = [r for r in use if r.get("counted")]
    done = {(r["scenario"], base_label(r), r.get("options") or "") for r in use}
    notrun = sum(k not in done for k in ident)
    md = ["# Runs on the OpenAirInterface test bed: summary", "",
          (f"Plans: {', '.join(plans)}. Plan lines: {len(ident)}. Runs: {len(cnt)}" + (f"; plan lines without a run: {notrun}" if notrun else ", one per plan line" if len(cnt) == len(ident) else "")
                  + ". Every run is listed in `runs.jsonl`."), ""]
    if cnt:
        oai = [r for r in cnt if "switches_on" in r]
        md += [f"The five settlement options ({', '.join(f'`{k}`' for k in SWITCHES)}) are on in {sum(r.get('switches_on') == 5 for r in oai)} of {len(oai)} runs.", ""]
    md += ["Times are medians (range) in ms from $o$ unless a table says otherwise. UE2 is the refreshed UE; UE1 is the other UE. "
           "Differences within a round are the value of the first mode minus that of the second mode in the same round "
           "(mean, 95% paired $t$ interval, range, rounds with the sign of the mean).", ""]

    # the sets are defined by the configuration read from each run's logs
    is_main = lambda r: r["scenario"] in MAIN_MODES and r.get("K") == 2 and str(r.get("other_ue", "")).startswith("handover request at o+800") and "/" in str(r.get("query_sent"))
    is_static = lambda r: r["scenario"] in MODES and r.get("K") == 1 and r.get("other_ue") == "static" and r.get("query_sent") == "none"
    ctl = lambda r: "--pause-before-s" in (r.get("options") or "") or "--probe-interval-ms" in (r.get("options") or "")
    fm_all = [r for r in use if r["scenario"] in MAIN_MODES or r["scenario"] in MODES]
    unreadable = [r for r in fm_all if "K" not in r]                         # no record or no accepted refresh: counted nowhere, listed below
    named = lambda r: all(c["ok"] for c in allchecks if c["tag"] == r["tag"] and c["check"].startswith("the run's record names"))
    is_main_ = is_main; is_static_ = is_static
    is_main = lambda r: is_main_(r) and named(r)
    is_static = lambda r: is_static_(r) and named(r)
    stray = [r for r in fm_all if "K" in r and not (is_main(r) or is_static(r))]
    trace = []; four = {}
    kind = lambda options: "control" if "--pause-before-s" in (options or "") else "probe" if "--probe-interval-ms" in (options or "") else "main"
    block = lambda scen_ok, which: dict(rs=[r for r in use if scen_ok(r["scenario"]) and kind(r.get("options")) == which],
                                         planned=[k for k in ident if scen_ok(k[0]) and kind(k[2]) == which])
    bm = block(lambda x: x in MAIN_MODES, "main")
    four["main_design"] = four_mode_block(md, bm["rs"],
                                          "## 1. The four modes in the main design ($K=C_{start}=2$; UE1: handover request at $o+800$ ms and a query every 50 or 25 ms; UE2: request for cell C at $o+850$ ms)",
                                          True, trace, "four modes, K=2", lambda r: bool(r.get("counted")) and is_main(r), bm["planned"])

    # ---- further scenarios
    md += ["", "## 2. Further scenarios", "",
           "Per run in `RUNS.csv`, with UE1's booking events (`ue1_ordinary_events`), the replacement checks of UE2's handover "
           "requests (`replacement_checks_refused`, `replacement_checks_passed`), $t_{cp}$, $t_{e1}$, UE2's synchronizations "
           "(`sync_kinds`), the record at the end (`final_record`), the admission probe and the states at $o+2.5$ s and $o+3.0$ s.", "",
           "| Scenario | $K$ | Runs | UE2's reservation | Executor | Key confirmed ($t_{done}$) | Margin to $d$ | Failure after $d$ | Holding settled by | Settled at | Confirmed by $d$ | State at $d$ | Outcome as designed |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    e1f = tuple(f"E1F_{p}{t}" for p in ("", "WC_") for t in ("T0", "T1", "T2A", "T2B", "T3", "T4", "T5", "T6", "T7"))
    variant = lambda o: " ".join(w for w in str(o or "").split())         # one row per scenario and option set
    for s in ("FALLBACK", "RESERVED", "RESERVED2", "R1REFUSE", "R1K2", "R1RETRY", "COMPLETING", "NONCOMPLETE", "HELD", "HELD2", "DROPCONF_WC", "DROPCONF_FB", "FAILSETTLE", "RESET") + e1f:
        for vo in sorted({variant(r.get("options")) for r in use if r["scenario"] == s}, key=lambda x: (len(x), x)):
            al = [r for r in use if r["scenario"] == s and variant(r.get("options")) == vo]
            rs = [r for r in al if r.get("counted")]
            if not al:
                continue
            long = "--obs-ms 65000" in vo; rest = vo.replace("--obs-ms 65000", "").strip()
            md.append(f"| {s}{' (observed for 65 s)' if long else ''}{' (' + rest + ')' if rest else ''} | {counts(rs, 'K')} | {len(rs)} | {counts(rs, 'reservation')} | "
                      f"{counts(rs, 'executor')} | {fmt(med([r['t_key_confirmed_ms'] for r in rs]))} | "
                      f"{fmt(med([r['margin_to_deadline_ms'] for r in rs]))} | {fmt(med([r['failed_after_deadline_ms'] for r in rs]))} | "
                      f"{counts(rs, 'settled_by')} | {fmt(med([r['t_settled_ms'] for r in rs]))} | "
                      f"{sum(bool(r.get('confirmed_by_deadline')) for r in rs)} of {len(rs)} | {counts(rs, 'state_at_deadline')} | "
                      f"{sum(bool(r['outcome_as_designed']) for r in rs)} of {len(rs)} |")
    rv = [r for r in use if r["scenario"] == "RESERVED" and r.get("counted")]
    if rv:
        inorder = [r for r in rv if r.get("other_booked_minus_settled_ms") is not None and r["other_booked_minus_settled_ms"] >= 0]
        md += ["", f"`RESERVED` (one permit), per run: settlement of the refresh's holding and booking of UE1's handover (ms from $o$). In order in {len(inorder)} of {len(rv)} runs.", "",
               "| Run | UE1's requests not admitted (first–last) | Refresh authorized | Holding settled | UE1 booked | Booked − settled | Order |", "|---|---|---|---|---|---|---|"]
        for r in rv:
            d_ = r.get("other_booked_minus_settled_ms")
            md.append(f"| `{r['tag']}` | {r.get('other_requests_not_admitted')} as {r.get('other_requests_not_admitted_as')} ({r.get('other_first_not_admitted_ms')}–{r.get('other_last_not_admitted_ms')}) | "
                      f"{r.get('t_authorized_ms')} | {r.get('t_settled_ms')} | {r.get('other_booked_ms')} | {d_} | "
                      f"{'missing' if d_ is None else 'in order' if d_ >= 0 else 'REVERSED'} |")
    qa = [(r["q_minus_a_ms"], r["tag"]) for r in cnt if r.get("q_minus_a_ms") is not None]
    if qa:
        md += ["", f"Authorization to confirmation ($q-a$) over the {len(qa)} confirming runs of this summary: median {round(statistics.median([x[0] for x in qa]), 1)} ms, "
               f"largest {max(qa)[0]} ms (`{max(qa)[1]}`); {sum(x[0] > 500 for x in qa)} of them exceed the service budget $B_{{svc}}$ = 500 ms (the service bound $L$ is 800 ms)."]
        four["q_minus_a_all"] = dict(n=len(qa), median=round(statistics.median([x[0] for x in qa]), 1), max=max(qa)[0], max_tag=max(qa)[1], above_500=sum(x[0] > 500 for x in qa))

    bs = block(lambda x: x in MODES, "main")
    s2rows = [r for r in use if str(r["scenario"]).startswith("S2_")]
    if S2 and s2rows:
        md += ["", "## 2a. The carried refresh on the second RAN implementation", ""] + S2.section(s2rows)
    four["one_ue_k1"] = four_mode_block(md, bs["rs"],
                                        "## 3. Four modes, one moving UE ($K=1$, UE1 static, no query)",
                                        False, trace, "four modes, K=1, UE1 static", lambda r: bool(r.get("counted")) and is_static(r), bs["planned"])
    bc = block(lambda x: x in MAIN_MODES, "control")
    if bc["rs"]:
        four["control_with_pause"] = four_mode_block(md, bc["rs"], "## 4. Four modes with a 45 s pause before each run", True, trace,
                                                     "control with pause", lambda r: bool(r.get("counted")) and is_main(r), bc["planned"])
    bp = block(lambda x: x in MAIN_MODES, "probe")
    if bp["rs"]:
        four["user_plane_probe"] = four_mode_block(md, bp["rs"], "## 4a. Four modes with an echo probe every 20 ms from the UPF to UE2", True, trace,
                                                   "four modes, 20 ms probe", lambda r: bool(r.get("counted")) and is_main(r), bp["planned"], probe=True)
    (out_dir / "four_modes.json").write_text(json.dumps(four, indent=1), encoding="utf-8")
    with open(out_dir / "TABLE_TRACE.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["table", "row", "quantity", "round", "mode", "config", "tag", "value"]); w.writeheader(); w.writerows(trace)

    md += ["", "## 5. Automatic checks", "", "| Check | Runs passed / checked |", "|---|---|"]
    tags = {r["tag"] for r in cnt}
    names = []
    for c in allchecks:
        if c["check"] not in names:
            names.append(c["check"])
    for n in names:
        cs = [c for c in allchecks if c["check"] == n and c["tag"] in tags]
        md.append(f"| {n} | {sum(c['ok'] for c in cs)} / {len(cs)} |")
    sec = 6
    fc = [c for c in allchecks if not c["ok"] and c["tag"] in tags]
    if fc:
        md += ["", f"## {sec}. Failed checks of the runs", ""] + [f"- `{c['tag']}`: {c['check']} ({c['detail']})" for c in fc]
    else:
        sec -= 1
    rest = [r for r in rows if r.get("plan") not in plans]
    if only:
        md += ["", f"## {sec + 1}. Runs outside these plans", "", "Not read (option `--only`)."]
    elif rest:
        md += ["", f"## {sec + 1}. Runs outside these plans", "", f"{len(rest)} runs by hand or from other plans: " + ", ".join(sorted({str(r.get('label')) for r in rest}))
               + ". They are in `runs.jsonl` and `RUNS.csv` and in no table above."]
    (out_dir / "SUMMARY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
