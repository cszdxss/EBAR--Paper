#!/usr/bin/env python3
"""Index of the directed runs (the CU-UP does not update the DRB it was asked to re-establish): twelve runs of the
evaluated build and two of the build whose CU-UP builds the Response as in OpenAirInterface.

    python -B analysis/make_index.py            (from experiments/stack_directed/; analysis/run_all.py calls it)

Reads result.json and the container logs of each run, and results/e1_summary.jsonl, which it compares with the values
of the twelve runs. Writes results/DIRECTED_INDEX.md and results/DIRECTED_INDEX.csv. Times are ms from o;
d = o + 3100 ms (result.json endpoint_deadline_ns).
"""
import csv, gzip, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                   # experiments/stack_directed/
OUT = ROOT / "results"


def _plan():
    lines = [x for x in (ROOT / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
    head = lines[0].split("\t")
    return [dict(zip(head, x.split("\t"))) for x in lines[1:]]


# the runs of the evaluated build, then those of the build with the CU-UP's original answer (plan.tsv order)
FINAL_RUNS = [r["run_id"] for r in _plan() if r["image"] == "EVAL"]
BASELINE_RUNS = [r["run_id"] for r in _plan() if r["image"] == "CUUP_ORIGINAL_ANSWER"]

CUCP, CUUP = "ebarxn-target-cucp", "ebarxn-target-cuup"
FAULT = {"T5": "T5: DRB not re-established, reported in the failed-to-modify list",
         "T6": "T6: DRB not re-established, reported in no list",
         "T7": "T7: DRB's PDCP entity removed before the request is applied"}
DRB_EVENTS = ("CUUP_DRB_FAILED_TO_MODIFY", "CUUP_DRB_OMITTED", "CUUP_DRB_REMOVED_BEFORE_APPLY", "CUUP_DRB_NOT_UPDATED")

TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
TNS = re.compile(r"\bt_ns=(\d+)")
KV = re.compile(r"(\w+)=([-\w.>]+)")


# ------------------------------------------------------------------------------------------------ log access
def tns(ln):
    m = TNS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, "0")[:9]) if m else None


def kv(ln):
    return dict(KV.findall(ln or ""))


def ev(x, fam, name):
    return f"{fam} event={name} " in x or x.rstrip().endswith(f"{fam} event={name}")


def has(x, key, val):
    return f" {key}={val} " in x + " "


class Log:
    def __init__(self, rd, name):
        self.fn = name + ".log.gz"
        p = Path(rd) / self.fn
        lines = []
        if p.exists():
            with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
                lines = [x.rstrip("\n") for x in f]
        self.items = [(i + 1, tns(x), x) for i, x in enumerate(lines)]

    def find(self, pred, after=None, before=None):
        return [(n, t, x) for n, t, x in self.items
                if (after is None or (t is not None and t >= after)) and (before is None or (t is not None and t <= before)) and pred(x)]

    def first(self, pred, after=None, before=None):
        h = self.find(pred, after, before)
        return h[0] if h else None

    def ref(self, hit):
        return f"{self.fn}:{hit[0]}" if hit else None


# ------------------------------------------------------------------------------------------------ one run
def read_run(rd, image):
    rd = Path(rd)
    res = json.loads((rd / "result.json").read_text(encoding="utf-8"))
    ob = res["obligation"]
    o, d = int(ob["exposure_ns_t_h"]), int(ob["endpoint_deadline_ns"])
    op = str(ob.get("operation"))
    ue = str(res["ue_ids"]["UE2_target"])
    scen = res.get("scenario") or ""
    ms = lambda t: None if t is None else round((t - o) / 1e6, 1)
    md = lambda t: None if t is None else round((t - d) / 1e6, 1)
    cp, up = Log(rd, CUCP), Log(rd, CUUP)
    R = {"run": rd.name, "response": image, "scenario": scen, "status": res.get("status"), "ue": ue, "operation": op,
         "d_ms": ms(d), "fault_code": scen.split("_")[-1],
         "executor_by_name": "handover" if scen.startswith("E1F_WC_") else "dedicated reconfiguration"}
    R["fault"] = FAULT.get(R["fault_code"], R["fault_code"])

    # the key-changing E1 request and its answer
    rq = cp.first(lambda x: ev(x, "EBAR_E1X", "E1_REQ_SENT") and has(x, "ue", ue) and " key_change=1 " in x, after=o)
    t_rq = rq[1] if rq else None
    f = kv(rq[2]) if rq else {}
    new_tag, ue_up = f.get("up_ckey_tag"), f.get("cu_up_ue", ue)
    R.update(request_ms=ms(t_rq), request_ref=cp.ref(rq), request_kind=f.get("kind"))
    nxt = cp.first(lambda x: ev(x, "EBAR_E1X", "E1_REQ_SENT") and has(x, "ue", ue), after=t_rq + 1) if t_rq else None
    ans = cp.first(lambda x: (ev(x, "EBAR_E1X", "E1_RESP_RECEIVED") or ev(x, "EBAR_E1X", "E1_FAIL_RECEIVED")) and has(x, "ue", ue),
                   after=t_rq, before=nxt[1] if nxt else None) if t_rq else None
    R.update(answer_kind=kv(ans[2]).get("event") if ans else None, answer_ms=ms(ans[1]) if ans else None, answer_ref=cp.ref(ans))
    # the CU-CP's own reading of the Response: "UE n: PDU session ID s modified N bearers, setup M bearers"
    mb = cp.first(lambda x: re.search(rf"UE {ue}: PDU session ID \d+ modified \d+ bearers", x) is not None, after=ans[1]) if ans else None
    R["cucp_modified_bearers"] = int(re.search(r"modified (\d+) bearers", mb[2]).group(1)) if mb else None
    R["cucp_modified_ms"], R["cucp_modified_ref"] = (ms(mb[1]) if mb else None), cp.ref(mb)

    # the E1X4 decision for this request (path tells the executor)
    e4 = cp.find(lambda x: "EBAR_E1X4 event=" in x and has(x, "ue", ue) and has(x, "operation", op), after=t_rq) if t_rq else []
    pend = next(((n, t, x) for n, t, x in cp.find(lambda x: (ev(x, "EBAR_E1X4", "UP_PENDING")) and has(x, "ue", ue)
                                                    and has(x, "operation", op), after=o)), None)
    R["e1x4_path"] = kv(pend[2]).get("path") if pend else None
    R["executor"] = {"dedicated": "dedicated reconfiguration", "f1_ho": "handover"}.get(R["e1x4_path"], R["e1x4_path"])
    get = lambda name: next(((n, t, x) for n, t, x in e4 if ev(x, "EBAR_E1X4", name)), None)
    upf, evd, cpl = get("UP_FAILED"), get("UP_EVIDENCED"), get("UP_COMPLETED")
    R.update(up_failed_reason=kv(upf[2]).get("reason") if upf else None, up_failed_ms=ms(upf[1]) if upf else None, up_failed_ref=cp.ref(upf),
             up_evidenced_ms=ms(evd[1]) if evd else None, up_evidenced_ref=cp.ref(evd),
             up_completed_ms=ms(cpl[1]) if cpl else None, up_completed_ref=cp.ref(cpl))

    # what ended the record (EBAR_DL of this operation)
    dl = cp.find(lambda x: "EBAR_DL event=" in x and has(x, "operation", op) and has(x, "ue", ue), after=o)
    kc = next(((n, t, x) for n, t, x in dl if ev(x, "EBAR_DL", "KEY_CONFIRMED") and kv(x).get("code", "0") == "0"), None)
    kc_any = [(n, t, x) for n, t, x in dl if ev(x, "EBAR_DL", "KEY_CONFIRMED")]
    fl = next(((n, t, x) for n, t, x in dl if ev(x, "EBAR_DL", "OBLIGATION_FAILED")), None)
    R.update(key_confirmed=bool(kc), key_confirmed_lines=len(kc_any), key_confirmed_ms=ms(kc[1]) if kc else None,
             key_confirmed_minus_d_ms=md(kc[1]) if kc else None, key_confirmed_ref=cp.ref(kc),
             record_failed_ms=ms(fl[1]) if fl else None, record_failed_minus_d_ms=md(fl[1]) if fl else None, record_failed_ref=cp.ref(fl))
    cv = cp.first(lambda x: "COMPLETE_VERIFIED" in x and has(x, "ue", ue), after=t_rq) if t_rq else None
    R.update(complete_verified_ms=ms(cv[1]) if cv else None, complete_verified_ref=cp.ref(cv))

    # the E1 release
    rel = cp.first(lambda x: ev(x, "EBAR_R5_CU", "E1_BEARER_RELEASE_CMD_SENT") and has(x, "ue", ue), after=t_rq) if t_rq else None
    R.update(release_cmd_ms=ms(rel[1]) if rel else None, release_cmd_minus_d_ms=md(rel[1]) if rel else None,
             release_cause=kv(rel[2]).get("cause") if rel else None, release_cmd_ref=cp.ref(rel))
    rh = up.first(lambda x: ev(x, "EBAR_R5_CUUP", "E1_BEARER_RELEASE_HANDLER_RETURNED") and has(x, "cu_up_ue", ue_up), after=t_rq) if t_rq else None

    # the CU-UP: its handling of the request
    crq = up.first(lambda x: ev(x, "EBAR_E1X", "CUUP_REQ_RECEIVED") and has(x, "cu_up_ue", ue_up) and " key_change=1 " in x, after=t_rq) if t_rq else None
    crs = up.first(lambda x: ev(x, "EBAR_E1X", "CUUP_RESP_SENT") and has(x, "cu_up_ue", ue_up), after=crq[1]) if crq else None
    cf = kv(crq[2]) if crq else {}
    drb = cf.get("drb")
    R.update(cuup_req_ms=ms(crq[1]) if crq else None, cuup_req_ref=up.ref(crq), cuup_mode=cf.get("mode"), cuup_selected=cf.get("selected"),
             drb=drb, cuup_resp_sent_ms=ms(crs[1]) if crs else None, cuup_resp_sent_ref=up.ref(crs))
    win = [(n, t, x) for n, t, x in up.items if crq and crs and crq[0] <= n <= crs[0]]
    evs = []
    for n, t, x in win:
        k = kv(x)
        if any(ev(x, "EBAR_E1X", e) for e in DRB_EVENTS) and k.get("cu_up_ue") == ue_up:
            extra = " ".join(f"{a}={k[a]}" for a in ("applied", "reason", "in_failed_list") if a in k)
            evs.append({"what": k["event"] + (" " + extra if extra else ""), "ms": ms(t), "ref": up.ref((n, t, x))})
        elif drb and re.search(rf"release DRB {drb} of UE {ue_up}\s*$", x):
            evs.append({"what": f"PDCP: release DRB {drb} of UE {ue_up}", "ms": ms(t), "ref": up.ref((n, t, x))})
        elif drb and re.search(rf"UE 0*{ue_up} cannot re-establish DRB {drb}, RB not found", x):
            evs.append({"what": f"PDCP: cannot re-establish DRB {drb}, RB not found", "ms": ms(t), "ref": up.ref((n, t, x))})
    R["cuup_drb_events"] = evs
    rl = next(((n, t, x) for n, t, x in win if ev(x, "EBAR_E1X", "CUUP_RESP_LISTS") and has(x, "cu_up_ue", ue_up)), None)
    R.update(resp_lists_modified=kv(rl[2]).get("drb_modified") if rl else None,
             resp_lists_failed=kv(rl[2]).get("drb_failed_to_modify") if rl else None, resp_lists_ref=up.ref(rl))
    nf = up.find(lambda x: drb is not None and re.search(rf"\[UE {ue_up}\] DRB {drb} not found", x) is not None, after=t_rq) if t_rq else []
    R.update(drb_not_found_count=len(nf), drb_not_found_first_ms=ms(nf[0][1]) if nf else None, drb_not_found_first_ref=up.ref(nf[0] if nf else None),
             drb_not_found_last_ms=ms(nf[-1][1]) if nf else None, drb_not_found_last_ref=up.ref(nf[-1] if nf else None))

    # the CU-UP's key generations (tags stay internal) and its lifecycles of the number
    sec = []
    for n, t, x in up.find(lambda x: ev(x, "EBAR_E1X", "PDCP_SECURITY_CHANGE") and has(x, "ue", ue_up) and " gnb=1 " in x):
        m = re.search(r"ckey_tag (\w+)(?:->(\w+))?", x)
        sec.append((t, kv(x).get("reason"), (m.group(2) or m.group(1)) if m else None))
    anchor = t_rq if t_rq else o
    starts = [t for t, r, _ in sec if r == "create"]
    lc0 = max([s for s in starts if s <= anchor], default=None)
    lc1 = min([s for s in starts if s > anchor], default=None)
    old_tag = None
    for t, r, to in sec:
        if t < anchor and (lc0 is None or t >= lc0):
            old_tag = to
    applied = next(((t, to) for t, r, to in sec if t_rq and t > t_rq and to == new_tag and (lc1 is None or t < lc1)), None)
    R["cuup_applied_new_key_ms"] = ms(applied[0]) if applied else None
    stop = rh if (rh and (lc1 is None or rh[1] <= lc1)) else None
    R.update(cuup_release_ms=ms(stop[1]) if stop else None, cuup_release_minus_d_ms=md(stop[1]) if stop else None, cuup_release_ref=up.ref(stop))
    removed = next((e for e in evs if e["what"].startswith("CUUP_DRB_REMOVED_BEFORE_APPLY")), None)
    if stop and stop[1] <= d:
        key_at_d = "released"
    elif removed:
        key_at_d = "no PDCP entity"
    else:
        cur = old_tag
        for t, r, to in sec:
            if anchor <= t <= d and (lc1 is None or t < lc1):
                cur = to
        key_at_d = "new" if cur and cur == new_tag else "old" if cur and cur == old_tag else "unknown"
    R["cuup_key_at_d"] = key_at_d

    # downlink PDUs under the old key at the CU-UP's PDCP after d (inside this lifecycle of the number)
    pdus = [(n, t, kv(x)) for n, t, x in up.find(lambda x: "EBAR_E1X event=UP_PDU " in x and " gnb=1 " in x and has(x, "ue", ue_up))
            if (lc0 is None or t >= lc0) and (lc1 is None or t < lc1)]
    old_dl = [(n, t) for n, t, k in pdus if t > d and k.get("side") == "tx" and k.get("dir") == "DL"
              and old_tag and k.get("ckey_tag") == old_tag and k.get("ckey_tag") != new_tag]
    supp = [(int(kv(x).get("second", 0)), int(kv(x).get("suppressed", 0)))
            for n, t, x in up.find(lambda x: "EBAR_E1X event=UP_PDU_SUPPRESSED" in x and has(x, "ue", ue_up))]
    R["old_dl_after_d"] = len(old_dl)
    R["old_dl_after_d_lower_bound"] = any(c > 0 and (s + 1) * 10**9 > d for s, c in supp)
    R["old_dl_after_d_latest_ref"] = up.ref(old_dl[-1]) if old_dl else None
    R["cuup_pdu_lines_after_request"] = len([1 for n, t, k in pdus if t_rq and t > t_rq])
    R["_tags_known"] = bool(old_tag and new_tag)
    return R


# ------------------------------------------------------------------------------------------------ cross-check
def cross_check(R, S):
    """Compare the values read from the logs with results/e1_summary.jsonl; return a list of disagreements."""
    bad, n = [], 0
    def cmp(field, mine, theirs):
        nonlocal n
        n += 1
        if mine != theirs:
            bad.append(f"{R['run']}: {field}: logs {mine!r}, e1_summary.jsonl {theirs!r}")
    q, e, c = S["e1_request"], S["end"], S["cuup"]
    fa = q.get("first_answer") or {}
    ef = e.get("e1_failure") or {}
    rc = (e.get("release_cmd_sent") or [{}])[0]
    cmp("operation", R["operation"], S["operation"])
    cmp("d_ms", R["d_ms"], S["d_ms"])
    cmp("request_ms", R["request_ms"], q["ms"]); cmp("request_ref", R["request_ref"], q["ref"])
    cmp("answer_kind", R["answer_kind"], fa.get("kind")); cmp("answer_ms", R["answer_ms"], fa.get("ms")); cmp("answer_ref", R["answer_ref"], fa.get("ref"))
    cmp("up_failed_reason", R["up_failed_reason"], ef.get("reason")); cmp("up_failed_ms", R["up_failed_ms"], ef.get("ms"))
    cmp("up_failed_ref", R["up_failed_ref"], ef.get("ref"))
    cmp("key_confirmed_ms", R["key_confirmed_ms"], e.get("confirmed_ms"))
    cmp("record_failed_ms", R["record_failed_ms"], e.get("failed_ms")); cmp("record_failed_minus_d_ms", R["record_failed_minus_d_ms"], e.get("failed_minus_d_ms"))
    cmp("record_failed_ref", R["record_failed_ref"], e.get("failed_ref"))
    cmp("release_cmd_ms", R["release_cmd_ms"], rc.get("ms")); cmp("release_cause", R["release_cause"], rc.get("cause"))
    cmp("release_cmd_ref", R["release_cmd_ref"], rc.get("ref"))
    cmp("cuup_release_ms", R["cuup_release_ms"], c.get("stop_ms")); cmp("cuup_release_ref", R["cuup_release_ref"], c.get("stop_ref"))
    cmp("cuup_key_at_d", R["cuup_key_at_d"], c.get("key_at_d"))
    cmp("cuup_applied_new_key_ms", R["cuup_applied_new_key_ms"], c.get("applied_ms"))
    w = (S.get("old_dl_at_cuup_pdcp") or {}).get("after_d") or {}
    cmp("old_dl_after_d", R["old_dl_after_d"], w.get("n")); cmp("old_dl_after_d_lower_bound", R["old_dl_after_d_lower_bound"], w.get("lower_bound"))
    # the CU-UP's events in the summary record (event name and reference)
    sev = {(x["event"], x["ref"]) for x in c.get("events") or []}
    for x in R["cuup_drb_events"]:
        if x["what"].startswith("CUUP_"):
            cmp("cuup event " + x["what"].split()[0], (x["what"].split()[0], x["ref"]) in sev, True)
    if R["resp_lists_ref"]:
        cmp("CUUP_RESP_LISTS ref", ("CUUP_RESP_LISTS", R["resp_lists_ref"]) in sev, True)
    pend = next((x for x in S.get("e1x4_events") or [] if x["event"] == "UP_PENDING" and x["operation"] == R["operation"]), None)
    cmp("e1x4 path", R["e1x4_path"], pend["path"] if pend else None)
    cmp("executor (path vs run name)", R["executor"], R["executor_by_name"])
    return n, bad


# ------------------------------------------------------------------------------------------------ output
def fm(v):
    return "–" if v is None else (f"{v:.1f}" if isinstance(v, float) else str(v))


def dpl(x):
    return "–" if x is None else f"d{'+' if x >= 0 else '−'}{abs(x):.1f}"


def cells(R):
    drb = "<br>".join(f"{x['what']} at {fm(x['ms'])} `{x['ref']}`" for x in R["cuup_drb_events"]) or "none"
    if R["resp_lists_ref"]:
        lists = f"`CUUP_RESP_LISTS drb_modified={R['resp_lists_modified']} drb_failed_to_modify={R['resp_lists_failed']}` `{R['resp_lists_ref']}`"
    else:
        lists = "no `CUUP_RESP_LISTS` line"
    if R["cucp_modified_ref"]:
        lists += f"<br>CU-CP read: modified {R['cucp_modified_bearers']} bearers `{R['cucp_modified_ref']}`"
    if R["up_failed_ref"]:
        decision = f"`UP_FAILED reason={R['up_failed_reason']}` at {fm(R['up_failed_ms'])} `{R['up_failed_ref']}`"
    else:
        decision = "no `UP_FAILED`"
        if R["up_evidenced_ref"]:
            decision += f"; `UP_EVIDENCED` at {fm(R['up_evidenced_ms'])} `{R['up_evidenced_ref']}`"
        if R["up_completed_ref"]:
            decision += f"; `UP_COMPLETED` at {fm(R['up_completed_ms'])} `{R['up_completed_ref']}`"
    kc = (f"yes, at {fm(R['key_confirmed_ms'])} ({dpl(R['key_confirmed_minus_d_ms'])}) `{R['key_confirmed_ref']}`" if R["key_confirmed"]
          else "no" + (f" ({R['key_confirmed_lines']} refused line(s))" if R["key_confirmed_lines"] else ""))
    if R["release_cmd_ref"]:
        rel = f"sent at {fm(R['release_cmd_ms'])}, cause `{R['release_cause']}` `{R['release_cmd_ref']}`"
    else:
        rel = "no E1 release command after the request"
    rel += (f"<br>CU-UP processed at {fm(R['cuup_release_ms'])} `{R['cuup_release_ref']}`" if R["cuup_release_ref"]
            else "<br>no release processed at the CU-UP")
    fl = (f"{dpl(R['record_failed_minus_d_ms'])} `{R['record_failed_ref']}`" if R["record_failed_ref"] else "not failed (no `OBLIGATION_FAILED`)")
    kd = {"released": f"bearer released (at {fm(R['cuup_release_ms'])})", "no PDCP entity": "no PDCP entity for the DRB",
          "old": "old key", "new": "new key"}.get(R["cuup_key_at_d"], R["cuup_key_at_d"])
    od = ("≥" if R["old_dl_after_d_lower_bound"] else "") + str(R["old_dl_after_d"])
    return [f"`{R['run']}`", R["fault"], R["executor"], f"{fm(R['request_ms'])} `{R['request_ref']}`",
            f"{fm(R['answer_ms'])} `{R['answer_ref']}`" if R["answer_ref"] else "no answer", drb, lists, decision, kc, rel, fl, kd, od]


HEAD = ["Run", "Fault", "Executor", "Key-changing E1 request (ms from o)", "Answer received at the CU-CP (ms)",
        "CU-UP log about the DRB", "Response lists", "CU-CP decision", "`KEY_CONFIRMED` for the refresh", "E1 release after the answer",
        "Record failed (relative to d)", "CU-UP key state at d", "Old-key DL PDUs at the CU-UP's PDCP after d"]


def table(rows):
    out = ["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    out += ["| " + " | ".join(cells(R)) + " |" for R in rows]
    return out


def baseline_events(R):
    """Event-by-event account of a baseline run, from the logs only; absent events are named as absent."""
    E = [(R["request_ms"], f"CU-CP sends the key-changing E1 request (`{R['request_kind']}`)", R["request_ref"])]
    if R["cuup_req_ref"]:
        E.append((R["cuup_req_ms"], f"CU-UP receives it, fault switch `mode={R['cuup_mode']}` selected={R['cuup_selected']}", R["cuup_req_ref"]))
    for x in R["cuup_drb_events"]:
        E.append((x["ms"], "CU-UP logs " + x["what"], x["ref"]))
    if R["cuup_resp_sent_ref"]:
        E.append((R["cuup_resp_sent_ms"], "CU-UP sends the Bearer Context Modification Response", R["cuup_resp_sent_ref"]))
    if R["answer_ref"]:
        E.append((R["answer_ms"], f"CU-CP receives the answer (`{R['answer_kind']}`)", R["answer_ref"]))
    if R["cucp_modified_ref"]:
        E.append((R["cucp_modified_ms"], f"CU-CP logs the Response as listing {R['cucp_modified_bearers']} modified bearer(s)", R["cucp_modified_ref"]))
    if R["up_evidenced_ref"]:
        E.append((R["up_evidenced_ms"], "CU-CP records the E1 evidence (`UP_EVIDENCED`)", R["up_evidenced_ref"]))
    if R["drb_not_found_count"]:
        E.append((R["drb_not_found_first_ms"], f"CU-UP PDCP logs `DRB {R['drb']} not found` for downlink data, first of "
                  f"{R['drb_not_found_count']} lines (last at {fm(R['drb_not_found_last_ms'])}, `{R['drb_not_found_last_ref']}`)", R["drb_not_found_first_ref"]))
    if R["complete_verified_ref"]:
        E.append((R["complete_verified_ms"], "CU-CP verifies the UE's RRC Reconfiguration Complete", R["complete_verified_ref"]))
    if R["up_completed_ref"]:
        E.append((R["up_completed_ms"], "CU-CP records `UP_COMPLETED` (RRC verified and E1 evidenced)", R["up_completed_ref"]))
    if R["key_confirmed"]:
        E.append((R["key_confirmed_ms"], f"CU-CP logs `KEY_CONFIRMED` for the refresh ({dpl(R['key_confirmed_minus_d_ms'])})", R["key_confirmed_ref"]))
    E.sort(key=lambda e: (e[0] if e[0] is not None else 1e18))
    out = [f"- {fm(t)} ms: {w} `{r}`" for t, w, r in E]
    absent = []
    if not any(x["what"].startswith("CUUP_DRB_NOT_UPDATED") for x in R["cuup_drb_events"]):
        absent.append("`CUUP_DRB_NOT_UPDATED`")
    if not R["resp_lists_ref"]:
        absent.append("`CUUP_RESP_LISTS` (with the Response built as in OpenAirInterface the CU-UP does not log the lists it sends)")
    if not R["up_failed_ref"]:
        absent.append("`UP_FAILED`")
    if not R["release_cmd_ref"]:
        absent.append("an E1 Bearer Context Release command for the UE")
    if not R["record_failed_ref"]:
        absent.append("`OBLIGATION_FAILED`")
    if R["cuup_applied_new_key_ms"] is None:
        absent.append("a CU-UP PDCP security change to the new key")
    out.append("- Absent from the logs: " + "; ".join(absent) + ".")
    out.append(f"- UP_PDU lines of the UE's DRB at the CU-UP after the request: {R['cuup_pdu_lines_after_request']}.")
    return out


CSV_COLS = ["section", "run", "response", "fault", "executor", "request_ms", "request_ref", "answer_kind", "answer_ms", "answer_ref",
            "cuup_drb_events", "resp_lists_drb_modified", "resp_lists_drb_failed_to_modify", "resp_lists_ref",
            "cucp_modified_bearers", "cucp_modified_ref", "up_failed_reason", "up_failed_ms", "up_failed_ref",
            "up_evidenced_ms", "up_evidenced_ref", "up_completed_ms", "up_completed_ref",
            "key_confirmed", "key_confirmed_ms", "key_confirmed_minus_d_ms", "key_confirmed_ref",
            "release_cmd_ms", "release_cause", "release_cmd_ref", "cuup_release_ms", "cuup_release_ref",
            "record_failed_minus_d_ms", "record_failed_ref", "cuup_key_at_d", "old_dl_after_d", "old_dl_after_d_lower_bound"]


def main():
    S = {}
    p = OUT / "e1_summary.jsonl"
    for x in p.read_text(encoding="utf-8").splitlines():
        if x.strip():
            r = json.loads(x)
            S[r["tag"]] = r
    F = [read_run(ROOT / "runs" / t, "lists checked by the CU-UP") for t in FINAL_RUNS]
    B = [read_run(ROOT / "runs" / t, "as in OpenAirInterface") for t in BASELINE_RUNS]
    n_all, bad_all = 0, []
    for R in F:
        if R["run"] not in S:
            bad_all.append(f"{R['run']}: no record in e1_summary.jsonl")
            continue
        n, bad = cross_check(R, S[R["run"]])
        n_all += n; bad_all += bad
    for R in F + B:
        if R["status"] != "OK":
            bad_all.append(f"{R['run']}: result.json status {R['status']}")
        if not R["_tags_known"]:
            bad_all.append(f"{R['run']}: key tags not found in the logs")
    md = ["# Directed runs: a DRB that the CU-UP did not re-establish", "",
          "Fourteen test-bed runs in which the CU-UP does not update the DRB that a key-changing E1 Bearer Context Modification "
          "Request asked it to re-establish. Twelve ran with the implementation: faults T5, T6 "
          "and T7, each with the refresh executed by a dedicated reconfiguration and by a handover, twice. Two ran with the same "
          "implementation whose CU-UP builds the Response as in OpenAirInterface (every requested DRB listed as modified), with "
          "fault T7. This file and `DIRECTED_INDEX.csv` are written by "
          "`python -B analysis/run_all.py` in `experiments/stack_directed/`; `analysis/make_index.py` reads the run logs and checks the twelve runs of the first "
          "section against `results/e1_summary.jsonl`.", "",
          "Times are ms from o (the instant the target CU-CP records for sending UE2's Path Switch Request); the deadline is d = o + 3100 ms. References are `logfile:line` in the run's "
          "directory (line numbers of the decompressed log). \"Old key\" and \"new key\" are the CU-UP's ciphering key of the UE's "
          "DRB before the request and the one the request carried.", "",
          "## 1. The implementation: twelve runs", ""]
    md += table(F)
    fails = {(R["fault_code"], R["up_failed_reason"]) for R in F}
    md += ["", "In all twelve runs the CU-CP ends the refresh on the Response with `UP_FAILED` ("
           + ", ".join(f"{c}: `{r}`" for c, r in sorted(fails)) + "), sends the E1 release at once, logs no `KEY_CONFIRMED` "
           f"for the refresh and fails the record {min(R['record_failed_minus_d_ms'] for R in F):.1f}–"
           f"{max(R['record_failed_minus_d_ms'] for R in F):.1f} ms after d; the CU-UP has released the bearer before d and "
           "sends no old-key downlink PDU after d." if all(R["up_failed_ref"] and not R["key_confirmed"] and R["release_cmd_ref"] and R["record_failed_ref"]
                                 and R["cuup_key_at_d"] == "released" and R["old_dl_after_d"] == 0 for R in F)
           else "Not every run ended as described for its fault; see the table.", ""]
    md += ["## 2. The Response built as in OpenAirInterface: two runs with fault T7", "",
           "Same columns. In these runs the CU-UP copies the request's DRB list into the modified list of the Response, as the "
           "OpenAirInterface CU-UP does; its log does not print the lists, and the CU-CP's line \"modified N bearers\" is the "
           "logged record of what the Response carried.", ""]
    md += table(B)
    for R in B:
        md += ["", f"`{R['run']}` ({R['executor']}), event by event:", ""]
        md += baseline_events(R)
    md += [""]
    OUT.mkdir(exist_ok=True)
    out_md = OUT / "DIRECTED_INDEX.md"
    out_md.write_text("\n".join(md), encoding="utf-8", newline="\n")

    with open(OUT / "DIRECTED_INDEX.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(CSV_COLS)
        for sec, rows in (("1_implementation", F), ("2_response_as_in_openairinterface", B)):
            for R in rows:
                row = dict(R, section=sec,
                           cuup_drb_events="; ".join(f"{x['what']} @{fm(x['ms'])} {x['ref']}" for x in R["cuup_drb_events"]),
                           resp_lists_drb_modified=R["resp_lists_modified"], resp_lists_drb_failed_to_modify=R["resp_lists_failed"])
                w.writerow(["" if row.get(c) is None else row.get(c) for c in CSV_COLS])

    print(f"wrote {out_md.name} and DIRECTED_INDEX.csv ({len(F)} + {len(B)} runs)")
    print(f"cross-check against results/e1_summary.jsonl: {n_all} values compared, {len(bad_all)} disagreement(s)")
    for b in bad_all:
        print("  " + b)
    return 1 if bad_all else 0


if __name__ == "__main__":
    sys.exit(main())
