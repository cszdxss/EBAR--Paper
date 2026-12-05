#!/usr/bin/env python3
"""Counts over every stored run of the seven first-stack directories (experiments/stack, stack_directed,
stack_variants, stack_reest, stack_du_release, stack_xn, stack_reoffer; one run per line of testbed/oai/plans/plan.tsv).

    python -B analysis/counts_all_runs.py [--out results]     (from experiments/stack/; Python 3.10 or later)
        -> <out>/PROCEDURES.md, <out>/counts_all_runs.json, <out>/CHECKS_ALL_RUNS.md, <out>/checks_all_runs.json

Read from the logs of each run (target and source CU-CP, target CU-UP, the DUs, UE2) and its result.json.  Times are
the monotonic clock of the host (t_ns of the EBAR records, the log prefix otherwise).

 1  completed procedures: start (ORDINARY_BOOKED | OPPORTUNITY_AUTHORIZED | FALLBACK_AUTHORIZED) -> settlement of the
    same operation and UE context (`context=`), in either CU-CP log; no ORDINARY_TIMEOUT / OBLIGATION_FAILED of that
    operation and context before the settlement.  Kinds:
      ordinary F1 handover   BOOKED -> 'handover for UE <n>/RNTI .. complete!' -> ORDINARY_RELEASED code 0 reason=release_complete
      F1 takeover            AUTHORIZED (no XN_HO_RIDE of the operation) -> 'handover ... complete!' -> RESOURCE_RELEASED code 0
      Xn takeover            AUTHORIZED + XN_HO_RIDE -> the other gNB's XnAP UE Context Release (rx) -> RESOURCE_RELEASED
                             code 0 (the source DU's Release Complete; XN_SETTLED)
      dedicated refresh      FALLBACK_AUTHORIZED -> 'EBAR_SC event=MATCHED_COMPLETE' -> SAMECELL_RESOURCES_RETIRED code 0
 2  re-establishment after the end of a holding interval: an RRCReestablishmentRequest at the target CU-CP whose
    C-RNTI is that of a CU UE whose ORDINARY_TIMEOUT came before it; the CU-CP's answer; RRCSetupComplete of the new
    RNTI; the new CU UE's 'PDU Session Setup: ID=' line
 3  confirmed refreshes: every EBAR_DL KEY_CONFIRMED code 0 of the target CU-CP; executor from the last authorization of
    its operation and context (Xn when XN_HO_RIDE follows it); deadline = endpoint_deadline_ns - exposure_ns; evidence
    before KEY_CONFIRMED: dedicated / F1 handover: the UE's Complete (MATCHED_COMPLETE / 'handover ... complete!') and
    EBAR_E1X4 UP_EVIDENCED and UP_COMPLETED of the UE; Xn handover: the XnAP UE Context Release (rx) and EBAR_E1X4
    TAKEOVER_EVIDENCED of the operation.  Answer delay: UP_PENDING -> UP_EVIDENCED, confirming runs outside the E1F_*
    scenarios.  Executors also counted on the evaluated build and its 15 s deadline (EVAL, DEADLINE_15S) only.
 4  failure records: every EBAR_DL OBLIGATION_FAILED of the target CU-CP; "at d" = within [d - 1 ms, d + 50 ms] with a
    condition_at_report starting with 'endpoint'; the others by condition, authorization and dispatch.
 5  Release Commands: per DU log, REL_CMD_RECEIVED per (gnb_du_id, du_setup_gen, du_ue, cu_ue); at the CU-CPs,
    F1_REL_CMD_TRANSMITTED per (assoc, assoc_epoch, du_ue); REL_UNKNOWN_UE_ECHO lines per run.
 6  key-changing E1 request = target CU-CP 'EBAR_E1X event=E1_REQ_SENT ... ue=<UE2> ... key_change=1' after o (its
    up_ckey_tag is the new key's tag, cu_up_ue the CU-UP's UE); its timer T_E1 = 500 ms, 1200 / 2000 with --e1-t-ms;
    "ends before d" = request + T_E1 < d.  Old-key downlink PDU after d = target CU-UP 'EBAR_E1X event=UP_PDU
    ue=<cu_up_ue> side=tx dir=DL' with a ckey_tag other than the request's new tag and t > d, before the CU-CP's
    E1_BEARER_RELEASE_COMPLETE_RECEIVED for UE2 and before the CU-UP number is given to another UE.  Counted per run
    over the first key-changing request after o; on EVAL and DEADLINE_15S and on all builds.
 7  non-completing UE1 = an EBAR_DL ORDINARY_TIMEOUT of UE1's CU UE number; UE2 took UE1's former number = UE2_target ==
    UE1_target; accepted Complete = REL_COMPLETE_MATCHED, its command = the REL_CMD_RECORDED with the same serial; their
    object= values compared.
 8  PDCP re-establishments per procedure of UE2: the procedures are every FALLBACK_AUTHORIZED of UE2 (a refresh offered
    again is its own), every 'Handover triggered for UE <UE2>/' (F1 handovers, ordinary or takeover) and every
    XN_COMMAND_DISPATCHED of UE2 (an executed Xn takeover; a refused Xn preparation dispatches no command and is none);
    a procedure's window is [start, next start), the last to the end of the log.  A PDCP re-establishment is a target
    CU-UP block '[E1AP] UE <cu_up_ue>: updating PDU session' followed (before the next [E1AP] line) by '[PDCP] DRB n
    re-established'; UE2's CU-UP number from 'adding UE with CU-CP UE ID <UE2> and CU-UP UE ID <n>' (the last at or
    before o + 100 ms; a later add for the same CU-CP number ends it).  A block within 400 ms after a 'Reestablishment
    RNTI' request of the target CU-CP belongs to that RRC re-establishment and to no procedure.
 9  a dispatch that waited for a pending setup: target CU-CP 'event=DISPATCH_DEFERRED' (also DISPATCH_REFUSED and
    ORDINARY_REFUSED reason=target_setup_pending / target_table_full)
10  confirming runs of EVAL and DEADLINE_15S outside E1F_* whose executor is not an Xn handover: answer = the last
    EBAR_E1X4 UP_EVIDENCED of UE2 before the confirmation; Complete = the first CU-CP 'UE ID <UE2> ... Received
    RRCReconfigurationComplete' after the last authorization; waited = an EBAR_E1X4 CP_WAITING_UP of UE2 after it.
11  the per-run checks of e2e_summarize.summarize() on every run: passed / checked per check (CHECKS_ALL_RUNS.md).
"""
import gzip, json, os, re, statistics as st, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
DIRS = ("stack", "stack_directed", "stack_variants", "stack_reest", "stack_du_release", "stack_xn", "stack_reoffer")
PLAN = EXP.parent / "testbed" / "oai" / "plans" / "plan.tsv"
TS = re.compile(r"^\s*(\d+)\.(\d{6})\s"); TNS = re.compile(r"\bt_ns=(\d+)"); KV = re.compile(r"(\w+)=([-\w.]+)")
EV = re.compile(r"EBAR_DL event=(\w+) t_ns=(\d+) session=\d+ ue=(\d+) context=(\d+) handle=\d+ operation=(\d+) version=\d+ code=(-?\d+)")
HO = re.compile(r"handover for UE (\d+)/RNTI \w+ complete!")
SC = re.compile(r"EBAR_SC event=MATCHED_COMPLETE ue=(\d+)")


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def t_of(x):
    m = TNS.search(x)
    if m:
        return int(m.group(1))
    m = TS.match(x)
    return int(m.group(1)) * 10**9 + int(m.group(2)) * 1000 if m else None


def lg(rd, n):
    p = rd / f"{n}.log.gz"
    return gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines() if p.exists() else []


def norm(o):
    return " ".join(str(o or "").split())


def image(opts):
    w = opts.split()
    return w[w.index("--ran-image") + 1] if "--ran-image" in w else "EVAL"


def stored_runs():
    """Every stored run of the seven directories, in the order of the plan's lines."""
    line = {}
    for i, x in enumerate(PLAN.read_text(encoding="utf-8").splitlines(), 1):
        w = x.split("\t")
        line[(w[0], w[1], norm(w[2] if len(w) > 2 else ""))] = i
    out = []
    for dn in DIRS:
        rows = [x for x in (EXP / dn / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
        head = rows[0].split("\t")
        for x in rows[1:]:
            r = dict(zip(head, x.split("\t")))
            opts = norm(r.get("options"))
            out.append({"tag": r["run_id"], "scenario": r["scenario"], "label": r["label"], "options": opts,
                        "plan_line": line[(r["scenario"], r["label"], opts)], "directory": dn,
                        "run_dir": EXP / dn / "runs" / r["run_id"], "start_utc": r.get("start_utc"), "end_utc": r.get("end_utc"),
                        "loadavg_start": r.get("loadavg_start"), "loadavg_end": r.get("loadavg_end")})
    out.sort(key=lambda m: m["plan_line"])
    return out


def parse(L):
    evs = []
    for x in L:
        e = EV.search(x)
        if e:
            evs.append(dict(k=e.group(1), t=int(e.group(2)), ue=int(e.group(3)), ctx=int(e.group(4)), op=int(e.group(5)),
                            code=int(e.group(6)), kv=dict(KV.findall(x)), x=x)); continue
        h = HO.search(x)
        if h:
            evs.append(dict(k="HO", t=t_of(x), ue=int(h.group(1)))); continue
        s = SC.search(x)
        if s:
            evs.append(dict(k="SC", t=t_of(x), ue=int(s.group(1)))); continue
        if '"event":"ue-context-release","direction":"rx"' in x:
            evs.append(dict(k="XNREL", t=t_of(x), ue=None)); continue
        if "EBAR_E1X4 event=" in x:
            kv = dict(KV.findall(x))
            evs.append(dict(k="E1X4_" + kv.get("event", ""), t=t_of(x), ue=int(kv.get("ue", -1)), op=int(kv.get("operation", -1))))
    return evs


def procedures(evs):
    xnride = {(e["op"], e["ctx"]) for e in evs if e["k"] == "XN_HO_RIDE"}
    out = []
    for i, e in enumerate(evs):
        if e["k"] not in ("ORDINARY_BOOKED", "OPPORTUNITY_AUTHORIZED", "FALLBACK_AUTHORIZED"):
            continue
        if e["k"] == "ORDINARY_BOOKED":
            kind, comp_k, sett_k = "ordinary F1 handover", "HO", "ORDINARY_RELEASED"
        elif e["k"] == "FALLBACK_AUTHORIZED":
            kind, comp_k, sett_k = "dedicated refresh", "SC", "SAMECELL_RESOURCES_RETIRED"
        elif (e["op"], e["ctx"]) in xnride:
            kind, comp_k, sett_k = "Xn handover that took the refresh over", "XNREL", "RESOURCE_RELEASED"
        else:
            kind, comp_k, sett_k = "F1 handover that took the refresh over", "HO", "RESOURCE_RELEASED"
        comp = sett = None; bad = False
        for f in evs[i + 1:]:
            if f["k"] in ("ORDINARY_TIMEOUT", "OBLIGATION_FAILED") and f.get("op") == e["op"] and f.get("ctx") == e["ctx"]:
                bad = True; break
            if f["k"] == comp_k and comp is None and (comp_k == "XNREL" or f["ue"] == e["ue"]):
                comp = f["t"]
            if f["k"] == sett_k and f.get("op") == e["op"] and f.get("ctx") == e["ctx"]:
                ok = f["code"] == 0 and (sett_k != "ORDINARY_RELEASED" or f["kv"].get("reason") == "release_complete")
                sett = f["t"] if ok else None; bad = bad or not ok; break
        if not bad and comp is not None and sett is not None and e["t"] <= comp <= sett:
            out.append((kind, (sett - e["t"]) / 1e6))
    return out


def blocks(up, cuup_id, t_lo=None, t_hi=None):
    out = []
    i = 0
    while i < len(up):
        x = up[i]
        if re.search(r"\[E1AP\].*\bUE %s: updating PDU session" % re.escape(cuup_id), x):
            t = t_of(x); j = i + 1; re_ = False
            while j < len(up) and "[E1AP]" not in up[j]:
                if re.search(r"\[PDCP\].*DRB \d+ re-established", up[j]):
                    re_ = True
                j += 1
            if re_ and (t_hi is None or t < t_hi) and (t_lo is None or t >= t_lo):
                out.append(t)
            i = j; continue
        i += 1
    return out


def one_run(m, D):
    rd = m["run_dir"]; scen = m["scenario"]; img = image(m["options"]); ev_img = img in ("EVAL", "DEADLINE_15S")
    cu = lg(rd, "ebarxn-target-cucp"); src = lg(rd, "ebarxn-source-cucp")
    E = parse(cu)
    # ---- 1
    for k, v in procedures(E) + procedures(parse(src)):
        D[("proc", k)].append((v, m["tag"]))
    # ---- 2
    rnti_ue = {}; to_ue = {}
    for x in cu:
        mm = re.search(r"Create UE context: CU UE ID (\d+) DU UE ID \d+ \(rnti: (\w+),", x)
        if mm:
            rnti_ue[mm.group(2).lower().lstrip("0x") or "0"] = (int(mm.group(1)), t_of(x))
    for e in E:
        if e["k"] == "ORDINARY_TIMEOUT":
            to_ue.setdefault(e["ue"], e["t"])
    for i, x in enumerate(cu):
        mm = re.search(r"Reestablishment RNTI (\w+) req C-RNTI (\w+)", x)
        if not mm:
            continue
        t0 = t_of(x); key = mm.group(2).lower().lstrip("0x") or "0"
        ue = rnti_ue.get(key, (None, None))[0]
        released = ue is not None and ue in to_ue and to_ue[ue] < t0
        ans = "fallback to RRC setup" if any("fallback to RRC setup" in y for y in cu[i:i + 8]) else "other"
        setup = uid = pdu = None
        for y in cu[i:]:
            if setup is None:
                s = re.search(r"UE ID (\d+) RNTI %s\) Received RRCSetupComplete" % mm.group(1), y)
                if s:
                    setup, uid = t_of(y), s.group(1)
                continue
            if f"UE {uid}: received PDU Session Resource Setup Request" in y:
                uid = uid + "#"
            if uid.endswith("#") and "PDU Session Setup: ID=" in y:
                pdu = t_of(y); break
        D[("reest", "after holding interval" if released else "other")].append(
            (m["tag"], scen, ans, round((pdu - t0) / 1e6, 1) if pdu else None))
    # ---- 3
    xnride = {(e["op"], e["ctx"]) for e in E if e["k"] == "XN_HO_RIDE"}
    auths = [(j, e) for j, e in enumerate(E) if e["k"] in ("FALLBACK_AUTHORIZED", "OPPORTUNITY_AUTHORIZED")]
    auth = {}
    for j, e in auths:
        auth.setdefault((e["op"], e["ctx"]), e)

    def last_auth(i, e):
        c = [(j, a) for j, a in auths if j < i and a["op"] == e["op"] and a["ctx"] == e["ctx"]]
        if not c:
            return None, False
        j, a = c[-1]
        xn = a["k"] == "OPPORTUNITY_AUTHORIZED" and any(f["k"] == "XN_HO_RIDE" and f["op"] == e["op"] for f in E[j:i])
        return a, xn
    for i, e in enumerate(E):
        if e["k"] != "KEY_CONFIRMED" or e["code"] != 0:
            continue
        a, xn = last_auth(i, e)
        ex = "none" if a is None else ("dedicated refresh" if a["k"] == "FALLBACK_AUTHORIZED" else
                                       ("Xn handover" if xn else "F1 handover inside the CU"))
        dl = round((int(e["kv"]["endpoint_deadline_ns"]) - int(e["kv"]["exposure_ns"])) / 1e9, 1)
        before = [f for f in E[:i] if a is None or f["t"] >= a["t"]]
        if ex == "Xn handover":
            evid = any(f["k"] == "XNREL" for f in before) and any(f["k"] == "E1X4_TAKEOVER_EVIDENCED" and f["op"] == e["op"] for f in before)
        else:
            # the CU prints "handover ... complete!" right after KEY_CONFIRMED (same instant); UP_COMPLETED records the verified Complete
            near = [f for f in E[:i + 4] if a is None or f["t"] >= a["t"]]
            ue_ok = any(f["k"] == ("SC" if ex == "dedicated refresh" else "HO") and f["ue"] == e["ue"] and f["t"] <= e["t"] + 10**6 for f in near)
            # EBAR_E1X4 numbers the operation of the executing procedure, not the refresh: matched by the CU UE number
            evid = ue_ok and any(f["k"] == "E1X4_UP_EVIDENCED" and f["ue"] == e["ue"] for f in before) and \
                any(f["k"] == "E1X4_UP_COMPLETED" and f["ue"] == e["ue"] for f in before)
        after_d = e["t"] > int(e["kv"]["endpoint_deadline_ns"])
        D[("key", ex, dl)].append((m["tag"], evid, after_d))
        if ev_img:
            D[("key_eval", ex)].append(m["tag"])
        if not scen.startswith("E1F"):
            pend = [f["t"] for f in before if f["k"] == "E1X4_UP_PENDING" and f["ue"] == e["ue"]]
            evd = [f["t"] for f in before if f["k"] == "E1X4_UP_EVIDENCED" and f["ue"] == e["ue"]]
            if pend and evd and any(p <= evd[-1] for p in pend):
                v = ((evd[-1] - max(p for p in pend if p <= evd[-1])) / 1e6, m["tag"])
                D[("answer_delay", "all builds")].append(v)
                if ev_img:
                    D[("answer_delay", "EVAL and DEADLINE_15S")].append(v)
    # ---- 4
    for i, e in enumerate(E):
        if e["k"] != "OBLIGATION_FAILED":
            continue
        kv = e["kv"]; dl = int(kv["endpoint_deadline_ns"]); due = int(kv["due_ns"])
        cond = kv.get("condition_at_report", "")
        a = auth.get((e["op"], e["ctx"]))
        dispatched = a is not None and not any(f["k"] == "ISSUE_FAILED_NEVER_DISPATCHED" and f.get("op") == e["op"] for f in E[:i + 3])
        at_d = cond.startswith("endpoint") and -1e6 <= e["t"] - dl <= 50e6
        D[("fail", "at d" if at_d else cond, "authorized" if a else "not authorized",
           "dispatched" if dispatched else ("never dispatched" if a else "-"))].append(
            (m["tag"], scen, round((e["t"] - dl) / 1e6, 1), round((e["t"] - due) / 1e6, 1)))
    # ---- 5
    per = Counter(); cut = Counter(); echo = 0
    for n in ("ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3", "ebarxn-source-du"):
        for x in lg(rd, n):
            if "event=REL_CMD_RECEIVED" in x:
                kv = dict(KV.findall(x)); per[(n, kv.get("gnb_du_id"), kv.get("du_setup_gen"), kv.get("du_ue"), kv.get("cu_ue"))] += 1
            if "REL_UNKNOWN_UE_ECHO" in x:
                echo += 1
    for x in cu + src:
        if "event=F1_REL_CMD_TRANSMITTED" in x:
            kv = dict(KV.findall(x)); cut[(kv.get("assoc"), kv.get("assoc_epoch"), kv.get("du_ue"))] += 1
    D[("relcmd",)].append((m["tag"], scen, max(per.values(), default=0), max(cut.values(), default=0), echo))
    # ---- 6-10 (UE2 and UE1 of the run's record)
    r = json.loads((rd / "result.json").read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}; ids = r.get("ue_ids") or {}
    if "exposure_ns_t_h" not in ob:
        D[("no obligation",)].append(m["tag"]); return
    o = int(ob["exposure_ns_t_h"]); d = int(ob["endpoint_deadline_ns"])
    u2 = str(ids.get("UE2_target")); u1 = str(ids.get("UE1_target"))
    up = lg(rd, "ebarxn-target-cuup")
    opts = m["options"]
    te1 = 2000 if "--e1-t-ms 2000" in opts else (1200 if "--e1-t-ms 1200" in opts else 500)
    req = next((x for x in cu if "EBAR_E1X event=E1_REQ_SENT " in x and f" ue={u2} " in x and " key_change=1 " in x and t_of(x) > o), None)
    xn = any("EBAR_DL event=XN_COMMAND_DISPATCHED " in x and f" ue={u2} " in x for x in cu)
    if req:
        kv = dict(KV.findall(req)); tr = t_of(req)
        stop = next((t_of(x) for x in cu if "E1_BEARER_RELEASE_COMPLETE_RECEIVED" in x and f" ue={u2} " in x and t_of(x) > tr), None)
        old = [t_of(x) for x in up if "EBAR_E1X event=UP_PDU " in x and f" ue={kv.get('cu_up_ue')} " in x and " side=tx " in x
               and " dir=DL " in x and dict(KV.findall(x)).get("ckey_tag") != kv.get("up_ckey_tag") and t_of(x) > d]
        reuse = min((t_of(x) for x in up if re.search(r"adding UE with CU-CP UE ID \d+ and CU-UP UE ID %s\b" % re.escape(kv.get("cu_up_ue", "-")), x) and t_of(x) > tr), default=None)
        old = [t for t in old if reuse is None or t < reuse]
        oldb = [t for t in old if stop is None or t < stop]
        D[("e1req",)].append(dict(run=m["tag"], scen=scen, ev=ev_img, before_d=tr + te1 * 10**6 < d,
                                  old_before_stop=len(oldb), latest=round((max(old) - d) / 1e6, 1) if old else None, xn=xn))
    else:
        D[("no key-changing request",)].append(dict(run=m["tag"], scen=scen, xn=xn, ev=ev_img))
    if any("EBAR_DL event=ORDINARY_TIMEOUT " in x and f" ue={u1} " in x for x in cu):
        cmds = {}
        for x in cu:
            if "EBAR_R5_CU event=REL_CMD_RECORDED " in x:
                kv = dict(KV.findall(x)); cmds[kv.get("serial")] = kv
        acc = []; diff = []
        for x in cu:
            if "EBAR_R5_CU event=REL_COMPLETE_MATCHED " in x:
                kv = dict(KV.findall(x)); c = cmds.get(kv.get("serial"))
                acc.append((kv.get("cu_ue"), kv.get("object"), kv.get("sender")))
                if c is None or c.get("object") != kv.get("object"):
                    diff.append(m["tag"])
        D[("noncompleting",)].append(dict(run=m["tag"], scen=scen, ue2_has_ue1=u1 == u2, accepted=len(acc), diff=diff))
    adds = [(t_of(x), mm.group(2)) for x in up for mm in [re.search(r"adding UE with CU-CP UE ID (\d+) and CU-UP UE ID (\d+)", x)] if mm and mm.group(1) == u2]
    mine = [a for a in adds if a[0] <= o + 100_000_000]
    if mine:
        t0, cid = mine[-1]
        reuse = min([a[0] for a in adds if a[0] > t0], default=None)
        bl = blocks(up, cid, t0, reuse)
        starts = sorted([(t_of(x), "dedicated refresh") for x in cu if "EBAR_DL event=FALLBACK_AUTHORIZED " in x and f" ue={u2} " in x and t_of(x) > o] +
                        [(t_of(x), "F1 handover") for x in cu if re.search(r"Handover triggered for UE %s/" % u2, x) and t_of(x) > o] +
                        [(t_of(x), "Xn handover") for x in cu if "EBAR_DL event=XN_COMMAND_DISPATCHED " in x and f" ue={u2} " in x and t_of(x) > o])
        reest = [t_of(x) for x in cu if "Reestablishment RNTI" in x]
        counts = [0] * len(starts); outside = []
        for b in bl:
            if b <= o:
                continue
            if any(rt <= b <= rt + 400_000_000 for rt in reest):
                outside.append("RRC re-establishment"); continue
            k = max((i for i, (s, _) in enumerate(starts) if s <= b), default=None)
            if k is None:
                outside.append("before any procedure"); continue
            counts[k] += 1
        D[("pdcp",)].append(dict(run=m["tag"], scen=scen, procs=[(k, c) for (s, k), c in zip(starts, counts)], outside=outside))
    else:
        D[("pdcp no cuup id",)].append(m["tag"])
    c12 = Counter()
    for x in cu:
        for k in ("DISPATCH_DEFERRED", "DISPATCH_REFUSED"):
            if f"event={k} " in x:
                c12[k] += 1
        if "event=ORDINARY_REFUSED " in x and ("reason=target_setup_pending" in x or "reason=target_table_full" in x):
            c12["ORDINARY_REFUSED target_*"] += 1
    D[("dispatch",)].append(dict(run=m["tag"], scen=scen, **c12))
    if ev_img and not scen.startswith("E1F") and not xn:
        kc = next((x for x in cu if "EBAR_DL event=KEY_CONFIRMED " in x and f" ue={u2} " in x and dict(KV.findall(x)).get("code", "0") == "0"), None)
        if kc:
            tk = t_of(kc)
            au = [t_of(x) for x in cu if re.search(r"EBAR_DL event=(FALLBACK|OPPORTUNITY)_AUTHORIZED ", x) and f" ue={u2} " in x and t_of(x) <= tk]
            ta = au[-1]
            evd = [t_of(x) for x in cu if "EBAR_E1X4 event=UP_EVIDENCED " in x and f" ue={u2} " in x and ta <= t_of(x) <= tk]
            cpl = next((t_of(x) for x in cu if f"UE ID {u2} " in x and "Received RRCReconfigurationComplete" in x and t_of(x) >= ta), None)
            wait = any("EBAR_E1X4 event=CP_WAITING_UP " in x and f" ue={u2} " in x and t_of(x) >= ta for x in cu)
            D[("answer_vs_complete",)].append(dict(run=m["tag"], before=bool(evd and cpl and evd[-1] < cpl), waited=wait))


def summary(runs, D):
    s = {"runs": len(runs)}
    s["procedures"] = {k[1]: {"n": len(v), "max_ms": round(max(x[0] for x in v), 1), "max_run": max(v)[1]}
                       for k, v in D.items() if k[0] == "proc"}
    s["procedures_total"] = sum(x["n"] for x in s["procedures"].values())
    for k in (("reest", "after holding interval"), ("reest", "other")):
        v = D.get(k, [])
        s[" ".join(k)] = {"requests": len(v), "runs": len({x[0] for x in v}), "answers": dict(Counter(x[2] for x in v)),
                          "with_pdu_session": sum(1 for x in v if x[3] is not None),
                          "to_pdu_max_ms": max((x[3] for x in v if x[3] is not None), default=None),
                          "to_pdu_min_ms": min((x[3] for x in v if x[3] is not None), default=None),
                          "above_1050_ms": [(x[0], x[3]) for x in v if x[3] is not None and x[3] > 1050],
                          "without_pdu": [x[0] for x in v if x[3] is None],
                          "scenarios": dict(Counter(x[1] for x in v))}
    keys = {k: v for k, v in D.items() if k[0] == "key"}
    s["keys"] = {f"{k[1]} d={k[2]}s": {"n": len(v), "on_evidence": sum(1 for x in v if x[1]), "after_d": sum(1 for x in v if x[2]),
                                       "not_on_evidence": [x[0] for x in v if not x[1]][:20]} for k, v in keys.items()}
    s["keys_total"] = sum(len(v) for v in keys.values())
    s["keys_on_EVAL_and_DEADLINE_15S"] = {k[1]: len(v) for k, v in D.items() if k[0] == "key_eval"}
    for g in ("all builds", "EVAL and DEADLINE_15S"):
        ad = [x[0] for x in D.get(("answer_delay", g), [])]
        s["answer_delay " + g] = {"n": len(ad), "median": round(st.median(ad), 2), "min": round(min(ad), 2), "max": round(max(ad), 2)} if ad else None
    s["failures"] = {" | ".join(k[1:]): {"n": len(v), "minus_d_ms": [min(x[2] for x in v), max(x[2] for x in v)],
                                         "minus_due_ms": [min(x[3] for x in v), max(x[3] for x in v)],
                                         "scenarios": dict(Counter(x[1] for x in v))} for k, v in D.items() if k[0] == "fail"}
    rc = D.get(("relcmd",), [])
    s["release"] = {"runs": len(rc), "runs_with_a_second_command_at_a_DU": [x[0] for x in rc if x[2] > 1],
                    "runs_with_a_second_transmitted_command_at_the_CU": [x[0] for x in rc if x[3] > 1],
                    "runs_with_REL_UNKNOWN_UE_ECHO": dict(Counter(x[1] for x in rc if x[4] > 0))}
    e1 = D[("e1req",)]
    for lab, sel in (("EVAL and DEADLINE_15S", lambda x: x["ev"] and x["before_d"]), ("all builds", lambda x: x["before_d"])):
        v = [x for x in e1 if sel(x)]
        s["e1 request timer before d, " + lab] = {"runs": len(v), "old_DL_after_d": [(x["run"], x["old_before_stop"], x["latest"]) for x in v if x["old_before_stop"]]}
    late = [x for x in e1 if not x["before_d"]]
    s["e1 request timer after d"] = {"runs": len(late), "old_DL_after_d": [(x["run"], x["old_before_stop"], x["latest"]) for x in late if x["old_before_stop"]]}
    s["runs without a key-changing request"] = dict(Counter(x["scen"] for x in D[("no key-changing request",)]))
    nc = D[("noncompleting",)]
    s["non-completing UE1"] = {"runs": len(nc), "scenarios": dict(Counter(x["scen"] for x in nc)), "ue2_has_ue1": sum(x["ue2_has_ue1"] for x in nc),
                               "ue2_has_ue1_by_scenario": dict(Counter(x["scen"] for x in nc if x["ue2_has_ue1"])),
                               "accepted_completes": sum(x["accepted"] for x in nc), "object_differs": [x["run"] for x in nc if x["diff"]]}
    pd = D[("pdcp",)]
    allp = [c for x in pd for _, c in x["procs"]]
    s["pdcp per procedure"] = {"runs": len(pd), "procedures": len(allp), "per_procedure": dict(Counter(allp)), "max": max(allp) if allp else None,
                               "by_kind": {k: dict(Counter(c for x in pd for kk, c in x["procs"] if kk == k)) for k in ("dedicated refresh", "F1 handover", "Xn handover")},
                               "zero_by_scenario": dict(Counter(x["scen"] for x in pd for _, c in x["procs"] if c == 0)),
                               "above_one": [(x["run"], x["procs"]) for x in pd if any(c > 1 for _, c in x["procs"])],
                               "outside": dict(Counter(k for x in pd for k in x["outside"])),
                               "outside_by_scenario": dict(Counter(f"{x['scen']}:{k}" for x in pd for k in x["outside"])),
                               "runs_without_cuup_id": D.get(("pdcp no cuup id",), [])}
    dp = D[("dispatch",)]
    s["dispatch waited for a pending setup"] = {"runs": len(dp), "runs_with_DISPATCH_DEFERRED": dict(Counter(x["scen"] for x in dp if x.get("DISPATCH_DEFERRED"))),
                                                "runs_with_DISPATCH_REFUSED": dict(Counter(x["scen"] for x in dp if x.get("DISPATCH_REFUSED"))),
                                                "runs_with_ORDINARY_REFUSED_target": dict(Counter(x["scen"] for x in dp if x.get("ORDINARY_REFUSED target_*")))}
    av = D[("answer_vs_complete",)]
    s["answer before the Complete"] = {"confirming_runs": len(av), "answer_before_complete": sum(x["before"] for x in av),
                                       "waited": [x["run"] for x in av if x["waited"]]}
    s["no obligation"] = D.get(("no obligation",), [])
    return s


def checks(runs):
    os.environ["EBAR_CAMPAIGN_ROOT"] = str(EXP / "stack")
    sys.path.insert(0, str(HERE))
    import e2e_summarize as S                                   # noqa: E402
    res = defaultdict(lambda: {"passed": 0, "checked": 0, "failed": [], "failed_by_scenario": Counter()})
    errors = []
    for m in runs:
        S.RAW = m["run_dir"].parent
        try:
            _, cks = S.summarize(m["tag"], m)
        except Exception as e:                                  # noqa: BLE001
            errors.append((m["plan_line"], m["tag"], repr(e)[:200])); continue
        for c in cks:
            r = res[c["check"]]; r["checked"] += 1
            if c["ok"]:
                r["passed"] += 1
            else:
                r["failed"].append(f"{m['plan_line']} {m['tag']} :: {c['detail'][:160]}")
                r["failed_by_scenario"][m["scenario"]] += 1
    return {"runs": len(runs), "errors": errors, "checks": dict(res)}


def md_procedures(s):
    P = s["procedures"]; L = []
    a = lambda n: f"{n:,}"
    L += ["# Procedures, refreshes and failure records over all runs", "",
          f"{s['runs']} runs: every stored run of experiments/stack, stack_directed, stack_variants, stack_reest, "
          "stack_du_release, stack_xn and stack_reoffer. Written by `analysis/counts_all_runs.py`; its header defines "
          "each count. Times in ms.", "",
          "## Completed procedures (start to the settlement of the holding)", "",
          "| Kind | Completed | Largest start to settlement | Run |", "|---|---|---|---|"]
    for k in ("ordinary F1 handover", "F1 handover that took the refresh over", "Xn handover that took the refresh over", "dedicated refresh"):
        if k in P:
            L.append(f"| {k} | {a(P[k]['n'])} | {P[k]['max_ms']} | `{P[k]['max_run']}` |")
    L += [f"| all | {a(s['procedures_total'])} | | |", ""]
    r = s["reest after holding interval"]; o = s["reest other"]
    L += ["## Re-establishment of a UE released at the end of its holding interval", "",
          f"Runs with such a request: {r['runs']} (requests: {r['requests']}; by scenario: "
          + ", ".join(f"{k} {v}" for k, v in r["scenarios"].items()) + "). "
          f"Answer of the CU-CP: " + ", ".join(f"{k} {v}" for k, v in r["answers"].items()) + f". New PDU session: {r['with_pdu_session']} of "
          f"{r['requests']}, {r['to_pdu_min_ms']}–{r['to_pdu_max_ms']} ms after the request.", "",
          f"Other re-establishment requests: {o['requests']} in {o['runs']} runs (" + ", ".join(f"{k} {v}" for k, v in o["scenarios"].items())
          + "); answers: " + ", ".join(f"{k} {v}" for k, v in o["answers"].items()) + ".", ""]
    L += ["## Confirmed refreshes", "", "| Executor, deadline | Confirmed | On the evidence | After d |", "|---|---|---|---|"]
    for k, v in sorted(s["keys"].items()):
        L.append(f"| {k} | {v['n']} | {v['on_evidence']} | {v['after_d']} |")
    L += [f"| all | {s['keys_total']} | {sum(v['on_evidence'] for v in s['keys'].values())} | {sum(v['after_d'] for v in s['keys'].values())} |", "",
          "On EVAL and DEADLINE_15S: " + ", ".join(f"{k} {v}" for k, v in sorted(s["keys_on_EVAL_and_DEADLINE_15S"].items()))
          + f" ({sum(s['keys_on_EVAL_and_DEADLINE_15S'].values())}).", ""]
    for g in ("EVAL and DEADLINE_15S", "all builds"):
        x = s["answer_delay " + g]
        L.append(f"E1 answer delay (UP_PENDING to UP_EVIDENCED) of the confirming runs outside E1F_*, {g}: n = {x['n']}, "
                 f"median {x['median']} ms ({x['min']}–{x['max']}).")
    x = s["answer before the Complete"]
    L += ["", f"Confirming runs of EVAL and DEADLINE_15S outside E1F_*, not executed by an Xn handover: {x['confirming_runs']}; "
          f"the attributed answer came before the UE's Complete in {x['answer_before_complete']}; a confirmation waited for the "
          f"answer in {len(x['waited'])}.", ""]
    for lab in ("EVAL and DEADLINE_15S", "all builds"):
        x = s["e1 request timer before d, " + lab]
        L.append(f"Runs with a key-changing E1 request whose timer ends before d, {lab}: {x['runs']}; with a downlink PDU under "
                 f"the old key after d: {len(x['old_DL_after_d'])}.")
    x = s["e1 request timer after d"]
    L += [f"Runs whose request's timer ends after d: {x['runs']}; with a downlink PDU under the old key after d: "
          + (", ".join(f"`{a_}` ({n} PDU, d + {t} ms)" for a_, n, t in x["old_DL_after_d"]) or "0") + ".", ""]
    L += ["## Failure records", "", "| Class (condition, authorization, dispatch) | Records | After d (ms) | After the planned start (ms) | Scenarios |",
          "|---|---|---|---|---|"]
    for k, v in s["failures"].items():
        L.append(f"| {k.replace(' | ', ', ')} | {v['n']} | {v['minus_d_ms'][0]} to {v['minus_d_ms'][1]} | {v['minus_due_ms'][0]} to {v['minus_due_ms'][1]} | "
                 + ", ".join(f"{a_} {n}" for a_, n in v["scenarios"].items()) + " |")
    L += [f"| all | {sum(v['n'] for v in s['failures'].values())} | | | |", ""]
    p = s["pdcp per procedure"]
    L += ["## PDCP re-establishments per procedure of UE2", "",
          f"{p['procedures']} procedures in {p['runs']} runs (" + ", ".join(f"{k} {sum(v.values())}" for k, v in p["by_kind"].items())
          + "); per procedure: " + ", ".join(f"{k}: {v}" for k, v in sorted(p["per_procedure"].items())) + f"; largest {p['max']}. "
          "Procedures with none, by scenario: " + ", ".join(f"{k} {v}" for k, v in p["zero_by_scenario"].items()) + ". "
          "Outside any procedure: " + (", ".join(f"{k} {v}" for k, v in p["outside_by_scenario"].items()) or "none") + ".", ""]
    n = s["non-completing UE1"]; rl = s["release"]; dw = s["dispatch waited for a pending setup"]
    L += ["## Release commands and identifiers", "",
          f"Runs with a non-completing UE1 (an ORDINARY_TIMEOUT of UE1): {n['runs']} (" + ", ".join(f"{k} {v}" for k, v in n["scenarios"].items())
          + f"); UE2 received UE1's former CU UE number in {n['ue2_has_ue1']}; Release Completes accepted in these runs: "
          f"{n['accepted_completes']}, for a context object other than that of their command: {len(n['object_differs'])}.",
          f"DU contexts that received a second UE Context Release Command: {len(rl['runs_with_a_second_command_at_a_DU'])} runs; "
          f"commands transmitted twice for one DU context at a CU-CP: {len(rl['runs_with_a_second_transmitted_command_at_the_CU'])} runs; "
          "runs with a DU's answer for a context it no longer held: "
          + (", ".join(f"{k} {v}" for k, v in rl["runs_with_REL_UNKNOWN_UE_ECHO"].items()) or "none") + ".",
          f"Runs in which a dispatch waited for a pending setup (DISPATCH_DEFERRED): {sum(dw['runs_with_DISPATCH_DEFERRED'].values())}; "
          f"DISPATCH_REFUSED: {sum(dw['runs_with_DISPATCH_REFUSED'].values())}; ORDINARY_REFUSED for a pending setup or a full table: "
          f"{sum(dw['runs_with_ORDINARY_REFUSED_target'].values())}.", ""]
    return "\n".join(L)


def md_checks(c):
    L = ["# Per-run checks over all runs", "",
         f"{c['runs']} runs; the checks of `analysis/e2e_summarize.py` on every run (`checks_all_runs.json` lists the runs "
         "that do not pass a check). A check that only one group can fail is stated for the group it is defined for. "
         "\"The configuration read from the logs is the scenario's\" and \"the run shows the outcome its scenario is designed "
         "to produce\" are coded for the main series of experiments/stack on the evaluated build; the outcomes of the other "
         "runs are judged by the summaries of their own series and directories and by `results/OUTCOMES.md`. `RESUBMIT` "
         "moves the planned start of its refresh by design, which the check of the mode echo and the due time reports.", "",
         "| Check | Passed | Checked | Runs not passing, by scenario |", "|---|---|---|---|"]
    for k, v in c["checks"].items():
        sc = v["failed_by_scenario"]
        L.append(f"| {k} | {v['passed']} | {v['checked']} | " + (", ".join(f"{a} {n}" for a, n in sorted(sc.items())) or "–") + " |")
    if c["errors"]:
        L += ["", "Runs that could not be read: " + ", ".join(e[1] for e in c["errors"])]
    return "\n".join(L) + "\n"


def main():
    out = EXP / "stack" / arg("--out", "results"); out.mkdir(parents=True, exist_ok=True)
    runs = stored_runs()
    D = defaultdict(list)
    for m in runs:
        one_run(m, D)
    s = summary(runs, D)
    (out / "counts_all_runs.json").write_text(json.dumps(s, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    (out / "PROCEDURES.md").write_text(md_procedures(s) + "\n", encoding="utf-8", newline="\n")
    c = checks(runs)
    (out / "checks_all_runs.json").write_text(json.dumps(c, indent=1) + "\n", encoding="utf-8", newline="\n")
    (out / "CHECKS_ALL_RUNS.md").write_text(md_checks(c), encoding="utf-8", newline="\n")
    print(f"{len(runs)} runs; procedures {s['procedures_total']}; keys {s['keys_total']}; checks: "
          + "; ".join(f"{v['passed']}/{v['checked']}" for v in c["checks"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
