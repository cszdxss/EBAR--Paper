#!/usr/bin/env python3
"""Lifecycle quantities of the series (release settlement, admission while a permit is held, failure scenarios),
from the stored run directories.

    python -B lifecycle_extract.py [--labels PREFIX[,PREFIX...]] [--tags SUBSTRING] [--out-dir DIR]
        --labels   label prefixes of the runs to read (default: s,l = the scenario runs sNN and the 65 s HELD runs lNN;
                   a run id whose label has the suffix r, e.g. s02r, is selected with its prefix)
        --tags     only runs whose tag contains this substring
        --out-dir  where lifecycle.jsonl and LIFECYCLE.md are written (default: ../results)

Reads   ../plan.tsv, ../runs/<tag>/{result.json, *.log.gz}, and ../results/runs.jsonl (the fields both scripts
        compute are compared per run: `differs_from_runs_jsonl` in lifecycle.jsonl)
Writes  <out-dir>/lifecycle.jsonl   one record per selected run; every quantity carries the file and line it came from
                                    (`target-cucp:15339` = line 15339 of ebarxn-target-cucp.log.gz; the prefix ebarxn-
                                    is dropped), or the result.json field it was read from
        <out-dir>/LIFECYCLE.md      per-scenario tables

Times are ms from o (obligation.exposure_ns_t_h). The scenario window is [o, end], end = the account snapshot the driver takes after the
observation (`snapshots.after_refresh`); everything later belongs to the admission probe.  UE1's booking before o
(COMPLETING, NONCOMPLETE, HELD, HELD2) is followed from the booking line on.

Naming: UE2 = the refreshed UE, which arrives by Xn (container ebarxn-ue2, CU id ue_ids.UE2_target); UE1 = the other
UE (container ebarxn-ue, CU id ue_ids.UE1_target).  The DU logs name a DU UE identifier in hex (du_ue=532b), the CU in
decimal (du_ue=21291); they are compared as integers.
"""
import argparse, json, re, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from e2e_summarize import read_log, events, line_ns, ms, first, allof, KV, RIDE      # read-only use
import campaign_runs as VV

ROOT = HERE.parent
RAW = ROOT / "runs"
FILES = {"cu": "ebarxn-target-cucp", "du": "ebarxn-target-du", "du2": "ebarxn-target-du2", "du3": "ebarxn-target-du3",
         "cuup": "ebarxn-target-cuup", "ue1": "ebarxn-ue", "ue2": "ebarxn-ue2"}
SHORT = {v: v.replace("ebarxn-", "") for v in FILES.values()}
DEFAULT_DU = {"1234": "du", "1235": "du2", "1236": "du3"}
T_NS = re.compile(r"\bt_ns=(\d+)")
F1COST = re.compile(r"EBAR_F1_COST event=SCTP_ENQUEUE")
CODE = {"0": "OK", "1": "DUPLICATE", "2": "BAD_ID", "3": "BAD_TIME", "4": "BAD_VERSION", "5": "CAPACITY", "6": "BAD_PLAN",
        "7": "FROZEN", "8": "BUSY", "9": "NOT_DUE", "10": "BROKEN"}
LIFE_SCEN = ("COMPLETING", "NONCOMPLETE", "HELD", "HELD2")
FAIL_SCEN = ("FAILSETTLE", "RESET", "DROPCONF_WC", "DROPCONF_FB")
CONTEND_SCEN = ("FALLBACK", "R1REFUSE", "R1K2", "R1RETRY", "RESERVED", "RESERVED2")
L_MS = 800.0                       # service bound L of the account
XN_WINDOW_MS = 400.0               # a lost probe request counts as "at a synchronization" within this distance of it
MISATTR = ("REL_COMPLETE_NOT_APPLIED", "REL_COMPLETE_UNSOLICITED", "REL_RECORD_DROPPED", "REL_REQ_IGNORED")


# ------------------------------------------------------------------ small helpers
def src(f, e_or_line):
    """'file:line' of an event dict (from events()) or of a 1-based line number."""
    n = e_or_line["_line"] if isinstance(e_or_line, dict) else e_or_line
    return f"{SHORT.get(FILES.get(f, f), f)}:{n}"


def same_du_ue(field, dec):
    """DU log hex identifier == CU decimal identifier."""
    try:
        return int(str(field), 16) == int(str(dec))
    except (TypeError, ValueError):
        return False


def rel(t, o):
    return ms(t, o)


def evt_at(e, o, f):
    return None if e is None else {"ms": rel(e["_t"], o), "src": src(f, e)}


def nxt(evs, name, t0, t1=None, **flt):
    for e in evs:
        if e["_ev"] == name and (e["_t"] or 0) >= t0 and (t1 is None or (e["_t"] or 0) <= t1) and all(e.get(k) == str(v) for k, v in flt.items()):
            return e
    return None


def snap_fields(lines):
    out = {}
    for x in lines or []:
        if "EBAR_V76_SNAPSHOT" in x:
            out.update({k: v for k, v in KV.findall(x[x.find("EBAR_V76_SNAPSHOT"):]) if k != "t_ns"})
        elif "EBAR_V76_RECORD" in x:
            out.setdefault("records_lines", []).append({k: v for k, v in KV.findall(x[x.find("EBAR_V76_RECORD"):]) if k != "t_ns"})
        elif "EBAR_V76_ORDINARY" in x:
            # one line per ordinary booking record (released ones too: `ordinary=` of the snapshot counts records,
            # not holdings); a booking still holding its permit has released=0
            out.setdefault("ordinary_lines", []).append({k: v for k, v in KV.findall(x[x.find("EBAR_V76_ORDINARY"):])
                                                         if k in ("operation", "state", "released", "late", "carried")})
    return out


def booking_in_snapshot(snap, op):
    x = next((y for y in (snap or {}).get("ordinary_lines", []) if y.get("operation") == op), None)
    return None if x is None else ("held (state=%s, released=0)" % x.get("state") if x.get("released") == "0" else "released (state=%s)" % x.get("state"))


class Run:
    def __init__(self, d):
        self.d = d
        self.L = {k: read_log(d, v) for k, v in FILES.items()}
        self.E = {k: events(v) for k, v in self.L.items() if k in ("cu", "du", "du2", "du3", "cuup")}
        # gnb_du_id -> DU file, from the DU's own EBAR lines (fallback: the fixture's order)
        self.du_of = dict(DEFAULT_DU); self.du_map_from_logs = {}
        for k in ("du", "du2", "du3"):
            g = next((e.get("gnb_du_id") for e in self.E[k] if e.get("gnb_du_id")), None)
            if g:
                self.du_of[g] = k; self.du_map_from_logs[g] = k
        # assoc -> gnb_du_id, from the CU's F1 Setup lines and its EBAR lines
        self.gid_of_assoc = {}
        for ln in self.L["cu"]:
            m = re.search(r"F1 Setup Request from gNB_DU (\d+) \S+ on assoc_id (\d+)", ln)
            if m:
                self.gid_of_assoc[m.group(2)] = m.group(1)
        for e in self.E["cu"]:
            g = e.get("gnb_du_id") or e.get("gnb_du_id_registry")
            if g and e.get("assoc"):
                self.gid_of_assoc.setdefault(e["assoc"], g)
        self.f1cost = {}
        for k in ("cu", "du", "du2", "du3"):
            rows = []
            for i, ln in enumerate(self.L[k]):
                if F1COST.search(ln):
                    f = dict(KV.findall(ln)); f["_line"] = i + 1; f["_t"] = int(f.get("t_ns", 0)) or line_ns(ln)
                    rows.append(f)
            self.f1cost[k] = rows

    def lines(self, k, pat, t0=None, t1=None):
        """(time_ns, line_no, line) of lines matching a regex, optionally inside [t0, t1]."""
        rx = re.compile(pat); out = []
        for i, ln in enumerate(self.L[k]):
            if rx.search(ln):
                t = line_ns(ln)
                if (t0 is None or (t or 0) >= t0) and (t1 is None or (t or 0) <= t1):
                    out.append((t, i + 1, ln))
        return out


# ------------------------------------------------------------------ one DU context's release
def context_release(R, o, cu_ues, du_dec, gid, t_from, t_end, label):
    """Release Command(s) of the CU for one DU context and what the DU did with it."""
    cu = R.E["cu"]; duk = R.du_of.get(str(gid)) if gid else None
    du_dec = str(du_dec)
    c = {"label": label, "du_ue_cu": du_dec, "du_ue_du": "%04x" % int(du_dec), "gnb_du_id": gid, "du_file": FILES.get(duk) if duk else None}
    cmds = []
    for e in cu:
        if e["_ev"] == "REL_CMD_RECORDED" and e.get("du_ue") == du_dec and e.get("cu_ue") in cu_ues and t_from <= (e["_t"] or 0) <= t_end:
            k = {"serial": e.get("serial"), "sender": e.get("sender"), "object": e.get("object"), "assoc": e.get("assoc"),
                 "recorded": evt_at(e, o, "cu")}
            un = nxt(cu, "REL_CMD_UNSENT", e["_t"], t_end, serial=e.get("serial"))
            k["unsent_reason"] = un.get("reason") if un else None; k["unsent_src"] = src("cu", un) if un else None
            # the F1 fate of this command: the first DROPPED/TRANSMITTED line for this context before the next command for it
            nx = nxt(cu, "REL_CMD_RECORDED", e["_t"] + 1, t_end, du_ue=du_dec)
            t_lim = nx["_t"] - 1 if nx else t_end
            dr = nxt(cu, "F1_REL_CMD_DROPPED", e["_t"], t_lim, du_ue=du_dec)
            tx = nxt(cu, "F1_REL_CMD_TRANSMITTED", e["_t"], t_lim, du_ue=du_dec)
            k["f1_dropped"] = evt_at(dr, o, "cu")
            k["transmitted"] = evt_at(tx, o, "cu")
            tr = nxt(cu, "ORDINARY_RELEASE_COMMAND_TRACKED", e["_t"], e["_t"] + 50_000_000, du_ue=du_dec)
            od = nxt(cu, "ORDINARY_RELEASE_COMMAND_DROPPED", e["_t"], e["_t"] + 50_000_000, du_ue=du_dec)
            k["tied_to_booking"] = evt_at(tr, o, "cu"); k["booking_command_dropped"] = evt_at(od, o, "cu")
            mt = nxt(cu, "REL_COMPLETE_MATCHED", e["_t"], t_end, serial=e.get("serial"))
            k["complete_matched"] = evt_at(mt, o, "cu")
            k["matched_object"] = mt.get("object") if mt else None
            k["complete_latency_ms"] = round((mt["_t"] - e["_t"]) / 1e6, 1) if mt else None
            ro = nxt(cu, "REL_EVIDENCE_ROUTED", mt["_t"], t_end, du_ue=du_dec) if mt else None
            k["evidence_branch"] = ro.get("branch") if ro else None
            k["claim_certified"] = ro.get("claim_certified") if ro else None
            cmds.append(k)
    c["commands"] = cmds
    if duk:
        dev = R.E[duk]
        rx = next((e for e in dev if e["_ev"] == "REL_CMD_RECEIVED" and same_du_ue(e.get("du_ue"), du_dec) and t_from <= (e["_t"] or 0) <= t_end), None)
        c["du_received"] = evt_at(rx, o, duk)
        tb = rx["_t"] if rx else t_from
        for name in ("REL_DEFERRED_ARMED", "CLEANUP_START", "RLC_MAC_REMOVED", "CLEANUP_COMPLETE"):
            x = next((e for e in dev if e["_ev"] == name and same_du_ue(e.get("du_ue"), du_dec) and tb <= (e["_t"] or 0) <= t_end), None)
            c["du_" + name.lower()] = evt_at(x, o, duk)
        cc = c["du_cleanup_complete"]; rm = c["du_rlc_mac_removed"]
        c["du_removal_latency_ms"] = round(cc["ms"] - c["du_received"]["ms"], 1) if cc and rx else None
        c["du_rlc_mac_latency_ms"] = round(rm["ms"] - c["du_received"]["ms"], 1) if rm and rx else None
        tx0 = next((k["transmitted"] for k in cmds if k["transmitted"]), None)
        c["cu_transmit_to_du_removal_ms"] = round(cc["ms"] - tx0["ms"], 1) if cc and tx0 else None
        hx = c["du_ue_du"]
        ulf = [(t, i) for t, i, _ in R.lines(duk, r"UE %s UL failure after transmission timeout" % hx, t_from, t_end)]
        c["du_ul_failure_started"] = {"ms": rel(ulf[0][0], o), "src": src(duk, ulf[0][1])} if ulf else None
        req = [f for f in R.f1cost[duk] if ("RELEASE_REQUEST" in f.get("caller", "") or f.get("message") == "UEContextReleaseRequest")
               and f.get("du") == du_dec and f.get("rc") == "0" and t_from <= (f["_t"] or 0) <= t_end]
        c["du_release_requests"] = [{"ms": rel(f["_t"], o), "src": src(duk, f["_line"]), "cu": f.get("cu")} for f in req]
        c["removed_before_o"] = bool(cc and cc["ms"] < 0)
    return c


# ------------------------------------------------------------------ one run
def extract(tag, man, runs_ref):
    d = RAW / tag
    out = {"tag": tag, "scenario": man.get("scenario"), "label": man.get("label"), "manifest_status": man.get("status"),
           "plan_line": man.get("plan_line")}
    # counted as in e2e_summarize.summarize(): not without result.json or when the refresh was never offered,
    # otherwise counted (every run of plan.tsv)
    rp = d / "result.json"
    if not rp.exists():
        out.update(counted=False, not_counted_reason="no result.json"); return out
    r = json.loads(rp.read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}
    if "exposure_ns_t_h" not in ob:
        out.update(counted=False, not_counted_reason="the refresh was never offered: " + str(r.get("error"))[:160]); return out
    out["counted"] = man.get("status") == "OK"
    out["not_counted_reason"] = "" if out["counted"] else "status " + str(man.get("status")) + ": " + str(r.get("error"))[:140]
    o = int(ob["exposure_ns_t_h"]); op = str(ob["operation"]); dl_end = int(ob["endpoint_deadline_ns"])
    obs = int((r.get("timing_ms") or {}).get("observation") or 5000)
    out["observation_ms"] = obs
    out["group"] = out["scenario"] + ("-%ds" % (obs // 1000) if obs > 5000 else "")
    ids = r.get("ue_ids") or {}
    ue1 = str(ids.get("UE1_target")); ue2 = str(ids.get("UE2_target"))
    out["ue1_cu"] = ue1; out["ue2_cu"] = ue2; out["ue2_took_ue1_number"] = ue1 == ue2
    sa = (r.get("snapshots") or {}).get("after_refresh") or []
    m = T_NS.search(sa[0]) if sa else None
    end = int(m.group(1)) if m else o + (obs + 500) * 1_000_000
    out["window_end_ms"] = rel(end, o); out["window_end_src"] = "result.json:snapshots.after_refresh" if m else "o + observation + 500 ms"
    R = Run(d)
    out["du_map"] = {g: FILES[k] for g, k in R.du_of.items()}; out["du_map_from_logs"] = sorted(R.du_map_from_logs)
    cu = R.E["cu"]
    dl = [e for e in cu if e["_fam"] == "EBAR_DL" and e.get("operation") == op and (e["_t"] or 0) >= o]
    dlw = [e for e in dl if e["_t"] <= end]

    # ---------------- UE2's refresh -------------------------------------------------------------
    rf = {}
    armed = first(dlw, "ARMED"); rej = first(dlw, "INSTALL_REJECTED")
    rf["reservation"] = "ARMED" if armed else ("INSTALL_REJECTED " + CODE.get(rej.get("code"), str(rej.get("code"))) if rej else "none")
    rf["reservation_src"] = src("cu", armed or rej) if (armed or rej) else None
    rf["reservation_ms"] = rel((armed or rej or {}).get("_t"), o)
    ride = first(dlw, "ORDINARY_HO_RIDE"); fb = first(dlw, "FALLBACK_AUTHORIZED"); oa = first(dlw, "OPPORTUNITY_AUTHORIZED")
    rf["executor"] = "handover" if ride else ("dedicated" if fb else "none")
    au = oa if ride else fb
    rf["authorized"] = evt_at(au, o, "cu")
    rf["rrc_sent"] = evt_at(first(dlw, "RRC_SENT_BOUND"), o, "cu")
    kc = first(dlw, "KEY_CONFIRMED")
    rf["key_confirmed"] = evt_at(kc, o, "cu")
    if kc:
        rf["key_confirmed"].update(generation=kc.get("generation"), ncc=kc.get("ncc"))
        rf["ms_before_3000"] = round(3000 - rf["key_confirmed"]["ms"], 1)
    # UE2's own log: key updates
    mku = R.lines("ue2", r"Received masterKeyUpdate")
    ups = [(t, i, re.search(r"nextHopChainingCount (\d+)", ln)) for t, i, ln in mku]
    xn = [u for u in ups if u[0] is not None and u[0] <= o]
    aft = [u for u in ups if u[0] is not None and o < u[0] <= end]
    rf["ue_key_update_xn"] = {"ms": rel(xn[-1][0], o), "ncc": xn[-1][2].group(1) if xn[-1][2] else None, "src": src("ue2", xn[-1][1])} if xn else None
    rf["ue_key_update"] = {"ms": rel(aft[0][0], o), "ncc": aft[0][2].group(1) if aft[0][2] else None, "src": src("ue2", aft[0][1])} if aft else None
    rf["ue_key_updates_in_window"] = len(aft)
    rel_ue2 = R.lines("ue2", r"Received RRCRelease", o, end)
    rf["ue2_rrc_release"] = [{"ms": rel(t, o), "src": src("ue2", i)} for t, i, _ in rel_ue2]
    # CU-UP: UE2's bearer updates and PDCP re-establishments (same reading as the driver's endpoints.py, with line numbers)
    up = R.L["cuup"]; adds = []
    for i, ln in enumerate(up):
        m2 = re.search(r"adding UE with CU-CP UE ID (\d+) and CU-UP UE ID (\d+)", ln)
        if m2 and line_ns(ln) is not None:
            adds.append((i, line_ns(ln), m2.group(1), m2.group(2)))
    mine = [a for a in adds if a[2] == ue2 and a[1] <= o + 100_000_000]
    bu = []
    if mine:
        i0, t0, _, cuup_id = mine[-1]
        reuse_t = min([a[1] for a in adds if a[2] == ue2 and a[1] > t0], default=None)
        i = i0 + 1
        while i < len(up):
            ln = up[i]; t = line_ns(ln)
            if reuse_t is not None and t is not None and t >= reuse_t:
                break
            if re.search(r"\[E1AP\].*\bUE %s: updating PDU session" % re.escape(cuup_id), ln):
                re_est = False; j = i + 1
                while j < len(up) and "[E1AP]" not in up[j]:
                    if re.search(r"\[PDCP\].*DRB \d+ re-established", up[j]):
                        re_est = True
                    j += 1
                bu.append({"t": t, "ms": rel(t, o), "pdcp_reestablished": re_est, "src": src("cuup", i + 1)})
                i = j; continue
            i += 1
        rf["cuup_ue"] = cuup_id; rf["cuup_mapping_src"] = src("cuup", i0 + 1)
    rf["cuup_reestablishments_in_window"] = [{"ms": b["ms"], "src": b["src"]} for b in bu if b["pdcp_reestablished"] and o < b["t"] <= end]
    rf["cuup_reestablishments_after_o_any_time"] = sum(1 for b in bu if b["pdcp_reestablished"] and b["t"] > o)
    # endpoint table of the driver (states at o+2.5 s and o+3.0 s, echo pairs)
    ep = r.get("endpoints") or {}
    st = ep.get("state_at_ms") or {}
    for dkey in ("2500", "3000"):
        s = st.get(dkey) or st.get(dkey + ".0") or {}
        p = s.get("pairs") or {}
        rf["state_%s" % dkey] = s.get("state")
        rf["pairs_%s" % dkey] = {"in_window": p.get("in_window"), "pre_refresh_at_reply": p.get("pre_refresh_at_reply"),
                                 "spanning": p.get("spanning_a_security_update"), "after_update": p.get("after_a_security_update")} if p else None
    rf["state_src"] = "result.json:endpoints.state_at_ms (window %s ms)" % ep.get("window_ms")
    # takeover check of a handover request of UE2 (EBAR_RIDE_CHECK stage=resource) and refusals for UE1's live holding
    rc_ = [(t, i, RIDE.search(ln)) for t, i, ln in R.lines("cu", r"EBAR_RIDE_CHECK ue=%s operation=%s stage=resource" % (re.escape(ue2), re.escape(op)), o, end)]
    rf["ride_checks"] = [{"passed": m.group(4) == "1", "code": CODE.get(m.group(5), m.group(5)) if m.group(5) else None,
                          "ms": rel(t, o), "src": src("cu", i)} for t, i, m in rc_ if m]
    # with local=7 the same refusal is logged as ORDINARY_REFUSED (UE2, inside the window)
    rf["source_lock_refusals"] = [{"ms": rel(e["_t"], o), "src": src("cu", e)} for e in dlw if e["_ev"] == "ORDINARY_HO_REFUSED_SOURCE_LOCK"] + \
        [{"ms": rel(e["_t"], o), "src": src("cu", e), "line": "ORDINARY_REFUSED"} for e in cu
         if e.get("_ev") == "ORDINARY_REFUSED" and e.get("ue") == ue2 and o <= (e.get("_t") or 0) <= end]
    # settlement of the refresh's own holding, by the same order of evidence as e2e_summarize (settled_by / t_settled_ms)
    rr0 = first(dl, "RESOURCE_RELEASED"); sr0 = first(dl, "SAMECELL_RESOURCES_RETIRED")
    hs0 = nxt(cu, "HOLDING_SETTLED", o, None, ue=ue2, operation=op)
    st_ = (("source DU context released (`RESOURCE_RELEASED`)", rr0) if rr0 else ("intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`)", sr0) if sr0
           else ("certificate %s (`HOLDING_SETTLED`)" % hs0.get("certificate"), hs0) if hs0
           else ("not settled", None) if armed else ("no holding (reservation not installed)", None))
    rf["holding_settled_by"] = st_[0]; rf["holding_settled"] = evt_at(st_[1], o, "cu")
    out["refresh"] = rf

    # ---------------- probe loss and its location ------------------------------------------------
    pr = ep.get("E3_probe") or {}
    pb = {"transmitted": pr.get("transmitted"), "received": pr.get("received"), "src": "result.json:endpoints.E3_probe + probe_raw.txt"}
    reps = sorted(pr.get("replies") or [], key=lambda x: x["seq"])
    if pr.get("transmitted") and reps:
        got = {x["seq"]: x["send_ms"] for x in reps}
        lost = [k for k in range(1, int(pr["transmitted"]) + 1) if k not in got]
        known = sorted(got)
        syncs = []
        if rf.get("ue_key_update_xn"):
            syncs.append(("Xn handover", rf["ue_key_update_xn"]["ms"]))
        for t, i, _ in [(t, i, None) for t, i, _m in aft]:
            syncs.append(("refresh/handover after o", rel(t, o)))
        stop_ms = None
        rr = first(dl, "OBLIGATION_FAILED")
        if rr:
            stop_ms = rel(rr["_t"], o)
        fault = r.get("du_pause") or r.get("du_kill")          # FAILSETTLE / RESET: UE2's DU is paused after the due time
        pause_ms = rel(fault["mono_ns"], o) if fault and fault.get("mono_ns") else None
        items = []
        for k in lost:
            lo = max([s for s in known if s < k], default=None); hi = min([s for s in known if s > k], default=None)
            if lo is not None and hi is not None:
                est = got[lo] + (got[hi] - got[lo]) * (k - lo) / (hi - lo)
            elif lo is not None:
                est = got[lo] + 200.0 * (k - lo)
            else:
                est = got[hi] - 200.0 * (hi - k)
            where = "elsewhere"
            # (one probe interval of tolerance: the send time of a lost request is interpolated)
            if pause_ms is not None and est >= pause_ms - 200.0:
                where = "after UE2's DU was paused (result.json:du_pause; then failure and retirement)"
            elif stop_ms is not None and est >= stop_ms - 200.0:
                where = "at or after the refresh's failure (UE retired)"
            elif est > rel(end, o):
                where = "after the observation window (admission probe)"
            elif hi is None:
                where = "after the last reply (end of the probe)"
            else:
                near = [(abs(est - t), n) for n, t in syncs if t is not None and abs(est - t) <= XN_WINDOW_MS]
                if near:
                    where = min(near)[1]
            items.append({"seq": k, "est_send_ms": round(est, 1), "where": where})
        pb["lost"] = len(lost); pb["lost_requests"] = items
    out["probe"] = pb

    # ---------------- UE1's booking before o (COMPLETING, NONCOMPLETE, HELD, HELD2) ----------------
    pin = r.get("UE1_pin")
    if pin:
        b = {"verified_completed_released": pin.get("verified_completed_released"),
             "verified_booked_not_completed_timed_out": pin.get("verified_booked_not_completed_timed_out"),
             "ue1_completed_at_cu": pin.get("ue1_completed_at_cu"), "pin_src": "result.json:UE1_pin"}
        tb = T_NS.search(pin.get("booked_line") or "")
        bk = next((e for e in cu if e["_ev"] == "ORDINARY_BOOKED" and e.get("ue") == ue1 and tb and e.get("t_ns") == tb.group(1)), None)
        if bk:
            bop, bctx = bk.get("operation"), bk.get("context")
            ordv = [e for e in cu if e["_fam"] == "EBAR_DL" and e["_ev"].startswith("ORDINARY_") and e.get("context") == bctx
                    and e.get("operation") == bop and e.get("ue") == ue1 and bk["_t"] <= (e["_t"] or 0) <= end]
            b["booking_operation"] = bop
            for name in ("BOOKED", "TIMEOUT", "QUARANTINED", "RELEASED", "CONTEXT_CLEARED"):
                x = first(ordv, "ORDINARY_" + name)
                b[name.lower()] = evt_at(x, o, "cu")
                if x is not None:
                    b[name.lower()]["reason"] = x.get("reason")
            B = b["booked"]["ms"]
            b["timeout_after_booking_ms"] = round(b["timeout"]["ms"] - B, 1) if b["timeout"] else None
            b["permit_returned"] = b["released"] is not None
            b["permit_return_after_timeout_ms"] = round(b["released"]["ms"] - b["timeout"]["ms"], 1) if b["released"] and b["timeout"] else None
            b["permit_return_after_booking_ms"] = round(b["released"]["ms"] - B, 1) if b["released"] else None
            hs = nxt(cu, "HOLDING_SETTLED", bk["_t"], end, ue=ue1, operation=bop)
            b["holding_settled"] = evt_at(hs, o, "cu")
            if hs:
                b["holding_settled"]["certificate"] = hs.get("certificate")
            # the booking's DU contexts: source (the one it refers to) and the context prepared at the target DU
            ir = nxt(cu, "F1_IDENTITY_RESERVED", bk["_t"], bk["_t"] + 50_000_000, ue=ue1, operation=bop)
            scopes = [e for e in cu if e["_ev"] == "STOP_SCOPE" and e.get("ue") == ue1 and bk["_t"] <= (e["_t"] or 0) <= end]
            srcscope = next((e for e in scopes if e.get("role") == "ho_source"), None)
            tgtscope = next((e for e in scopes if e.get("role") == "ho_target"), None)
            hot = R.lines("cu", r"Handover triggered for UE %s/RNTI ([0-9a-f]+) towards cell" % re.escape(ue1), bk["_t"] - 5_000_000, bk["_t"] + 50_000_000)
            b["handover_trigger_src"] = src("cu", hot[0][1]) if hot else None
            if ir:
                sdu = ir.get("du"); sas = ir.get("assoc")
                gid = (srcscope or {}).get("gnb_du_id") or R.gid_of_assoc.get(sas)
                b["source_context"] = context_release(R, o, {ue1}, sdu, gid, bk["_t"], end, "booking source")
                b["source_context"]["identified_by"] = src("cu", ir)
            if tgtscope:
                b["target_context"] = context_release(R, o, {ue1}, tgtscope.get("du_ue"), tgtscope.get("gnb_du_id"), bk["_t"], end, "prepared target")
                b["target_context"]["identified_by"] = src("cu", tgtscope)
            # is each context present at o and at UE2's reservation?
            t_res = rf["reservation_ms"]
            for key in ("source_context", "target_context"):
                c = b.get(key)
                if c and c.get("du_file"):
                    cc = c.get("du_cleanup_complete")
                    c["present_at_o"] = not (cc and cc["ms"] <= 0)
                    c["present_at_reservation"] = None if t_res is None else not (cc and cc["ms"] <= t_res)
                    c["removed_by_window_end"] = bool(cc)
            rm = R.lines("cu", r"removed UE CU UE ID %s/" % re.escape(ue1), bk["_t"], o)
            b["ue1_cu_context_removed_before_o"] = {"ms": rel(rm[0][0], o), "src": src("cu", rm[0][1])} if rm else None
            sd = [e for e in cu if e["_ev"] == "STOP_DECISION" and e.get("ue") == ue1 and bk["_t"] <= (e["_t"] or 0) <= end]
            b["ue1_stop_decisions"] = [{"cause": e.get("cause"), "ms": rel(e["_t"], o), "src": src("cu", e)} for e in sd]
        out["ue1_booking"] = b

    # ---------------- UE1's ordinary handover requests inside the window (R1*, RESERVED*) -------------
    # each request of UE1 is booked, deferred or refused under its own operation number; an event with the refresh's
    # operation belongs to UE2 when UE2 holds UE1's former CU number (same rule as e2e_summarize)
    o1 = [e for e in cu if e["_fam"] == "EBAR_DL" and e["_ev"].startswith("ORDINARY_") and not e["_ev"].startswith("ORDINARY_HO_")
          and e.get("ue") == ue1 and o <= (e["_t"] or 0) <= end and not (ue1 == ue2 and e.get("operation") == op)]
    if o1:
        na = [e for e in o1 if e["_ev"] in ("ORDINARY_DEFERRED", "ORDINARY_REFUSED")]
        u = {"not_admitted": [{"event": e["_ev"], "code": CODE.get(e.get("code"), e.get("code")), "reason": e.get("reason"),
                               "ms": rel(e["_t"], o), "src": src("cu", e)} for e in na]}
        bk1 = first(o1, "ORDINARY_BOOKED")
        u["booked"] = evt_at(bk1, o, "cu")
        if bk1:
            u["booked"]["operation"] = bk1.get("operation")
            rl1 = first([e for e in o1 if e.get("operation") == bk1.get("operation")], "ORDINARY_RELEASED")
            u["released"] = evt_at(rl1, o, "cu")
            if rl1:
                u["released"]["reason"] = rl1.get("reason")
                u["booked_to_released_ms"] = round((rl1["_t"] - bk1["_t"]) / 1e6, 1)
            hs1 = rf["holding_settled"]
            u["booked_minus_refresh_settled_ms"] = round(u["booked"]["ms"] - hs1["ms"], 1) if hs1 else None
        out["ue1_requests"] = u

    # ---------------- release commands for UE2's DU contexts (scenario window) --------------------
    cmds = [e for e in cu if e["_ev"] == "REL_CMD_RECORDED" and e.get("cu_ue") == ue2 and o <= (e["_t"] or 0) <= end]
    seen = set(); rc = []
    for e in cmds:
        key = (e.get("du_ue"), e.get("assoc"))
        if key in seen:
            continue
        seen.add(key)
        gid = R.gid_of_assoc.get(e.get("assoc"))
        rc.append(context_release(R, o, {ue2}, e.get("du_ue"), gid, o, end, "UE2 context"))
    out["ue2_release"] = {"contexts": rc, "commands": sum(len(c["commands"]) for c in rc),
                          "senders": [k["sender"] for c in rc for k in c["commands"]],
                          "suppressed": [{"sender": e.get("sender"), "reason": e.get("reason"), "du_ue": e.get("du_ue"), "ms": rel(e["_t"], o), "src": src("cu", e)}
                                         for e in cu if e["_ev"] == "REL_CMD_SUPPRESSED" and e.get("cu_ue") == ue2 and o <= (e["_t"] or 0) <= end],
                          "orphaned": [{"n": e.get("n"), "reason": e.get("reason"), "ms": rel(e["_t"], o), "src": src("cu", e)}
                                       for e in cu if e["_ev"] == "REL_CMD_ORPHANED" and o <= (e["_t"] or 0) <= end]}
    # one Release Command per DU context, over every UE, from UE1's booking (or o) to the end of the window
    t_first = min([o] + [x["_t"] for x in cu if x["_ev"] == "ORDINARY_BOOKED" and x.get("ue") == ue1 and pin and (x["_t"] or 0) < o])
    per = {}
    for e in cu:
        if e["_ev"] == "REL_CMD_RECORDED" and t_first <= (e["_t"] or 0) <= end:
            per.setdefault((e.get("cu_ue"), e.get("du_ue"), e.get("assoc"), e.get("assoc_epoch")), []).append(e.get("_line"))
    out["max_commands_per_du_context"] = max((len(v) for v in per.values()), default=0)
    out["du_contexts_commanded"] = len(per)

    # ---------------- failure, retirement and settlement of the refresh ---------------------------
    fl = allof(dl, "OBLIGATION_FAILED")
    fa = {"failure_records": len(fl), "failure_srcs": [src("cu", e) for e in fl]}
    if fl:
        f0 = fl[0]; tf = rel(f0["_t"], o)
        fa["failed"] = {"ms": tf, "src": src("cu", f0), "code": f0.get("code"), "phase": f0.get("phase")}
        fa["after_a_plus_L_ms"] = round(tf - rf["authorized"]["ms"] - L_MS, 1) if rf.get("authorized") else None
        fa["after_deadline_ms"] = round((f0["_t"] - dl_end) / 1e6, 1)
        rt = nxt(cu, "RETIRE_REQUESTED", o, None, ue=ue2, operation=op)
        fa["retire_requested"] = evt_at(rt, o, "cu")
        if rt:
            fa["retire_requested"]["claim_instances"] = rt.get("claim_instances")
        fa["retire_claim_instances"] = [{"du_ue": e.get("du_ue"), "src": src("cu", e)} for e in cu if e["_ev"] == "RETIRE_CLAIM_INSTANCE" and e.get("ue") == ue2 and (e["_t"] or 0) >= o]
        fa["core_release_requested"] = evt_at(nxt(cu, "CORE_RELEASE_REQUESTED", f0["_t"], None, ue=ue2), o, "cu")
        fa["ngap_release_command"] = evt_at(nxt(cu, "NGAP_RELEASE_COMMAND_RECEIVED", f0["_t"], None, ue=ue2), o, "cu")
        rmv = R.lines("cu", r"removed UE CU UE ID %s/" % re.escape(ue2), f0["_t"])
        fa["ue2_cu_context_removed"] = {"ms": rel(rmv[0][0], o), "src": src("cu", rmv[0][1])} if rmv else None
        fa["retire_local_bound"] = evt_at(nxt(cu, "RETIRE_LOCAL_BOUND", f0["_t"], None, ue=ue2), o, "cu")
        fa["release_already_recorded"] = evt_at(nxt(cu, "RELEASE_ALREADY_RECORDED", f0["_t"], None, ue=ue2), o, "cu")
    hs = nxt(cu, "HOLDING_SETTLED", o, None, ue=ue2, operation=op)
    fa["holding_settled"] = evt_at(hs, o, "cu")
    if hs:
        fa["holding_settled"]["certificate"] = hs.get("certificate")
    rr = first(dl, "RESOURCE_RELEASED"); sr = first(dl, "SAMECELL_RESOURCES_RETIRED")
    fa["resource_released"] = evt_at(rr, o, "cu"); fa["samecell_resources_retired"] = evt_at(sr, o, "cu")
    fa["context_cleared"] = evt_at(first(dl, "CONTEXT_CLEARED"), o, "cu")
    for k in ("du_pause", "du_unpause", "du_kill", "du_start"):          # FAILSETTLE / RESET: what the driver did to UE2's DU
        x = r.get(k)
        if isinstance(x, dict) and x.get("mono_ns"):
            fa[k.replace("pause", "paused").replace("kill", "killed").replace("start", "started")] = {
                "ms": rel(int(x["mono_ns"]), o), "src": "result.json:%s.mono_ns" % k}
    rcol = [e for e in cu if e["_ev"] == "RECORD_COLLECTED" and (e["_t"] or 0) >= o]
    fa["record_collected"] = len(rcol); fa["record_collected_srcs"] = [src("cu", e) for e in rcol]
    out["failure"] = fa

    # ---------------- Reset path -------------------------------------------------------------------
    rs = next((e for e in cu if e["_ev"] == "RESET_SENT" and (e["_t"] or 0) >= o), None)
    if rs:
        ra = nxt(cu, "RESET_ACK_SETTLED", rs["_t"], None, assoc=rs.get("assoc"))
        ri = nxt(cu, "RESET_ACK_IGNORED", rs["_t"], None)
        sresp = [x for x in R.lines("cu", r"DU %s \S+: sending F1 Setup Response" % re.escape(rs.get("gnb_du_id", "")), rs["_t"] - 1_000_000_000, rs["_t"])]
        rp_ = {"reset_sent": evt_at(rs, o, "cu"), "gate_at_reset": rs.get("gate"), "reset_ack_settled": evt_at(ra, o, "cu"),
               "reset_ack_ignored": evt_at(ri, o, "cu"), "assoc": rs.get("assoc"), "assoc_epoch": rs.get("assoc_epoch")}
        if ra:
            rp_["gate_after_ack"] = ra.get("gate"); rp_["claims_certified"] = ra.get("claim_instances_certified")
            rp_["hold_back_ms"] = round((ra["_t"] - rs["_t"]) / 1e6, 3)
        if sresp:
            ts, li, _ = sresp[-1]
            rp_["setup_response"] = {"ms": rel(ts, o), "src": src("cu", li)}
            if ra:
                rp_["setup_response_to_ack_ms"] = round((ra["_t"] - ts) / 1e6, 3)
        if ra:
            t0 = sresp[-1][0] if sresp else rs["_t"]
            duk = R.du_of.get(rs.get("gnb_du_id"))
            msgs = [("CU", f.get("caller"), src("cu", f["_line"])) for f in R.f1cost["cu"] if f.get("assoc") == rs.get("assoc") and t0 < (f["_t"] or 0) <= ra["_t"] and f.get("rc") == "0"]
            if duk:
                msgs += [("DU", f.get("caller"), src(duk, f["_line"])) for f in R.f1cost[duk] if rs["_t"] <= (f["_t"] or 0) <= ra["_t"] and f.get("rc") == "0"]
            rp_["messages_setup_response_to_ack"] = [{"side": a, "caller": c, "src": s} for a, c, s in msgs]
            rp_["messages_added_by_reset"] = [m for m in rp_["messages_setup_response_to_ack"] if "RESET" in (m["caller"] or "")]
        rp_["ue2_commands_on_new_association"] = sum(1 for e in cu if e["_ev"] == "REL_CMD_RECORDED" and e.get("cu_ue") == ue2 and e.get("assoc") == rs.get("assoc"))
        out["reset"] = rp_
    sn = r.get("snapshots") or {}
    out["snapshots"] = {k: snap_fields(v) for k, v in sn.items()}
    out["snapshots_src"] = "result.json:snapshots"

    # ---------------- CU UE number reuse without misattribution ----------------------------------
    t_lo = t_first
    mis = {n: [src("cu", e) for e in cu if e["_ev"] == n and (e["_t"] or 0) >= t_lo] for n in MISATTR}
    rec_obj = {e.get("serial"): e.get("object") for e in cu if e["_ev"] == "REL_CMD_RECORDED"}
    mt = [e for e in cu if e["_ev"] == "REL_COMPLETE_MATCHED" and (e["_t"] or 0) >= t_lo]
    bad_obj = [src("cu", e) for e in mt if rec_obj.get(e.get("serial")) != e.get("object")]
    echo = {k: [src(k, e) for e in R.E[k] if e["_ev"] == "REL_UNKNOWN_UE_ECHO"] for k in ("du", "du2", "du3")}
    lu = r.get("later_ue") or {}
    # a command for UE2's number that carries UE1's context object (it would act on UE2 for UE1's state)
    ue1_obj = next((e.get("object") for e in cu if e["_ev"] == "REL_CMD_RECORDED" and e.get("cu_ue") == ue1 and (e["_t"] or 0) < o and pin), None)
    cross = [src("cu", e) for e in cu if e["_ev"] == "REL_CMD_RECORDED" and e.get("cu_ue") == ue2 and (e["_t"] or 0) >= o and ue1 == ue2 and ue1_obj and e.get("object") == ue1_obj]
    out["reuse"] = {"ue2_took_ue1_number": ue1 == ue2, "later_ue_cu": lu.get("cu_ue_id"), "later_ue_reuses_ue2_number": lu.get("reuses_ue2_number"),
                    "later_ue_reuses_ue1_number": (str(lu.get("cu_ue_id")) == ue1) if lu else None,
                    "misattribution_lines": mis, "matched_completes": len(mt), "matched_object_differs_from_command": bad_obj,
                    "ue1_object": ue1_obj, "ue2_commands_with_ue1_object": cross, "du_unknown_ue_echo": echo,
                    "f1_request_refusals": [{"ue": e.get("ue"), "reason": e.get("reason"), "ms": rel(e["_t"], o), "src": src("cu", e)}
                                            for e in cu if e["_ev"] == "F1_REQUEST_REFUSED" and (e["_t"] or 0) >= t_lo],
                    "ue2_reservation_code": rf["reservation"]}

    # ---------------- account stop / reopen ------------------------------------------------------
    sd = [e for e in cu if e["_ev"] == "STOP_DECISION" and t_lo <= (e["_t"] or 0) <= end]
    capn = {}
    for e in cu:
        if ("CAPACITY" in e["_ev"] or "RESUM" in e["_ev"]) and not e["_ev"].endswith("_POLICY") and (e["_t"] or 0) >= t_lo:
            capn.setdefault(e["_ev"], []).append(src("cu", e))
    out["account"] = {"stop_decisions": [{"ue": e.get("ue"), "cause": e.get("cause"), "ms": rel(e["_t"], o), "src": src("cu", e)} for e in sd],
                      "stop_scopes": sum(1 for e in cu if e["_ev"] == "STOP_SCOPE" and t_lo <= (e["_t"] or 0) <= end),
                      "capacity_or_resume_events": capn,
                      "broken_after_refresh": (out["snapshots"].get("after_refresh") or {}).get("broken"),
                      "broken_final": (out["snapshots"].get("final") or {}).get("broken"),
                      "ordinary_records_after_refresh": (out["snapshots"].get("after_refresh") or {}).get("ordinary"),
                      "ordinary_records_final": (out["snapshots"].get("final") or {}).get("ordinary")}
    if out.get("ue1_booking", {}).get("booking_operation"):
        bop = out["ue1_booking"]["booking_operation"]
        out["ue1_booking"]["booking_in_snapshot_after_refresh"] = booking_in_snapshot(out["snapshots"].get("after_refresh"), bop)
        out["ue1_booking"]["booking_in_snapshot_final"] = booking_in_snapshot(out["snapshots"].get("final"), bop)

    # ---------------- E1 requests and PDCP re-establishments per procedure of UE2 -----------------
    procs = [(t, "handover", src("cu", i)) for t, i, _ in R.lines("cu", r"Handover triggered for UE %s/" % re.escape(ue2), o, end)]
    if fb and fb["_t"] <= end:
        procs.append((fb["_t"], "dedicated refresh", src("cu", fb)))
    procs.sort()
    e1 = [(e["_t"], e) for e in cu if e["_fam"] == "EBAR_E1" and e["_ev"] == "HO_E1_REQUEST" and e.get("ue") == ue2 and o <= (e["_t"] or 0) <= end]
    pl = []
    for j, (t, kind, s) in enumerate(procs):
        t1 = procs[j + 1][0] if j + 1 < len(procs) else end
        rq = [e for tt, e in e1 if t <= tt < t1]
        ups_ = [b for b in bu if t <= b["t"] < t1]
        pl.append({"kind": kind, "ms": rel(t, o), "src": s, "e1_request_lines": len(rq),
                   "e1_requests": sum(int(e.get("requests") or 0) for e in rq), "key_change": [e.get("key_change") for e in rq],
                   "e1_srcs": [src("cu", e) for e in rq], "cuup_updates": len(ups_),
                   "pdcp_reestablishments": sum(b["pdcp_reestablished"] for b in ups_), "cuup_srcs": [b["src"] for b in ups_]})
    out["procedures"] = pl

    # ---------------- DU release requests anywhere (UL-failure timer), and what the CU did ---------
    reqs = []
    for k in ("du", "du2", "du3"):
        for f in R.f1cost[k]:
            if ("RELEASE_REQUEST" in f.get("caller", "") or f.get("message") == "UEContextReleaseRequest") and f.get("rc") == "0":
                t = f["_t"]
                react = [{"event": e["_ev"], "ms": rel(e["_t"], o), "src": src("cu", e)} for e in cu
                         if t <= (e["_t"] or 0) <= t + 5_000_000_000 and ("REL_REQ" in e["_ev"] or (e["_ev"] == "REL_CMD_RECORDED" and e.get("cu_ue") == f.get("cu")))]
                gone = R.lines("cu", r"removed UE CU UE ID %s/" % re.escape(str(f.get("cu"))), t, t + 5_000_000_000)
                ue2rel = R.lines("ue2", r"Received RRCRelease", t, t + 5_000_000_000) if str(f.get("cu")) == ue2 else []
                reqs.append({"du_file": FILES[k], "ms": rel(t, o), "src": src(k, f["_line"]), "cu": f.get("cu"), "du": f.get("du"),
                             "cu_reaction_5s": react, "cu_removed_holder_5s": [src("cu", i) for _, i, _ in gone],
                             "ue2_rrc_release_5s": [src("ue2", i) for _, i, _ in ue2rel],
                             "number_held_by_ue2": str(f.get("cu")) == ue2})
    out["du_release_requests"] = reqs

    # ---------------- comparison with results/runs.jsonl (overlapping fields) ------------------------
    ref = runs_ref.get(tag)
    cmp_ = []
    if ref:
        def c(name, mine, theirs, tol=0.05):
            ok = (mine == theirs) if not (isinstance(mine, (int, float)) and isinstance(theirs, (int, float))) else abs(mine - theirs) <= tol
            if not ok:
                cmp_.append({"field": name, "lifecycle": mine, "runs_jsonl": theirs})
        c("reservation", rf["reservation"], ref.get("reservation"))
        c("t_key_confirmed_ms", (rf.get("key_confirmed") or {}).get("ms"), ref.get("t_key_confirmed_ms"))
        c("t_authorized_ms", (rf.get("authorized") or {}).get("ms"), ref.get("t_authorized_ms"))
        c("executor", rf["executor"], ref.get("executor"))
        c("t_failed_ms", (fa.get("failed") or {}).get("ms"), ref.get("t_failed_ms"))
        c("state_at_3000_ms", rf.get("state_3000"), ref.get("state_at_3000_ms"))
        c("rel_cmd_suppressed", len(out["ue2_release"]["suppressed"]), ref.get("rel_cmd_suppressed"))
        c("rel_cmd_recorded", out["ue2_release"]["commands"], ref.get("rel_cmd_recorded"))
        c("record_collected", fa["record_collected"], ref.get("record_collected"))
        c("cuup_security_updates (window vs after o)", len(rf["cuup_reestablishments_in_window"]), ref.get("cuup_security_updates_after_o"))
        c("probe_received", pb.get("received"), ref.get("probe_received"))
        if pin and out.get("ue1_booking", {}).get("released"):
            mm = re.search(r"RELEASED\([^)]*\)@(-?[\d.]+)", ref.get("ue1_ordinary_events") or "")
            c("ue1 RELEASED@", out["ue1_booking"]["released"]["ms"], float(mm.group(1)) if mm else None)
        c("t_settled_ms", (rf.get("holding_settled") or {}).get("ms"), ref.get("t_settled_ms"))
        if out.get("ue1_requests"):
            c("other_booked_ms", g(out, "ue1_requests.booked.ms"), ref.get("other_booked_ms"))
            c("other_requests_not_admitted", len(out["ue1_requests"]["not_admitted"]), ref.get("other_requests_not_admitted"))
    out["differs_from_runs_jsonl"] = cmp_ if ref else "no row in runs.jsonl"
    return out


# ------------------------------------------------------------------ aggregation helpers
def g(rec, path, default=None):
    cur = rec
    for p in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(p)
        else:
            return default
        if cur is None:
            return default
    return cur


def mr(vals, unit=""):
    """median (range), n; the value alone when the range is one value; 'to' between the ends when one is negative."""
    v = [x for x in vals if isinstance(x, (int, float))]
    if not v:
        return "–"
    md = statistics.median(v)
    if len(v) == 1:
        return f"{round(md, 1)}{unit} (n=1)"
    lo, hi = round(min(v), 1), round(max(v), 1)
    if lo == hi:
        return f"{round(md, 1)}{unit}, n={len(v)}"
    return f"{round(md, 1)} ({lo}{' to ' if lo < 0 or hi < 0 else '–'}{hi}){unit}, n={len(v)}"


def nof(rs, pred):
    return f"{sum(1 for r in rs if pred(r))} of {len(rs)}"


def dist(vals):
    c = {}
    for v in vals:
        k = "–" if v is None or v == [] or v == "" else str(v)
        c[k] = c.get(k, 0) + 1
    return "; ".join(f"{k} ×{n}" for k, n in sorted(c.items(), key=lambda x: -x[1])) or "–"


def table(md, cols, groups, rows):
    md.append("| | " + " | ".join(cols) + " |")
    md.append("|---|" + "---|" * len(cols))
    for name, fn in rows:
        md.append(f"| {name} | " + " | ".join(fn(groups.get(c, [])) if groups.get(c) else "–" for c in cols) + " |")
    md.append("")


def src_ctx(r, key):
    return g(r, "ue1_booking." + key) or {}


def first_cmd(c):
    return (c or {}).get("commands", [{}])[0] if (c or {}).get("commands") else {}


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="s,l")
    ap.add_argument("--tags", default=None)
    ap.add_argument("--out-dir", default=str(ROOT / VV.SUMMARY))
    a = ap.parse_args()
    labels = tuple(x for x in a.labels.split(",") if x)
    man = VV.manifest(ROOT / VV.PLAN)
    sel = [m for m in man if str(m.get("label", "")).startswith(labels) and (a.tags is None or a.tags in m["tag"])]
    rj = ROOT / VV.SUMMARY / "runs.jsonl"
    runs_ref = {}
    if rj.exists():
        for x in rj.read_text(encoding="utf-8").splitlines():
            if x.strip():
                y = json.loads(x); runs_ref[y["tag"]] = y
    recs = []
    for m in sel:
        try:
            recs.append(extract(m["tag"], m, runs_ref))
        except Exception as ex:                       # a run that cannot be read is listed, not dropped silently
            recs.append({"tag": m["tag"], "scenario": m.get("scenario"), "label": m.get("label"), "counted": False,
                         "not_counted_reason": "extraction error: %s: %s" % (type(ex).__name__, str(ex)[:160])})
    recs = [r for r in recs if r.get("counted")]
    od = Path(a.out_dir); od.mkdir(parents=True, exist_ok=True)
    (od / "lifecycle.jsonl").write_text("\n".join(json.dumps(VV.public(r), ensure_ascii=False) for r in recs) + "\n", encoding="utf-8")
    md = report(recs, labels, a.tags)
    (od / "LIFECYCLE.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(recs)} runs read, {sum(1 for r in recs if r.get('counted'))} counted -> {od / 'lifecycle.jsonl'}, {od / 'LIFECYCLE.md'}")


def report(recs, labels, tags):
    cnt = [r for r in recs if r.get("counted")]
    G = {}
    for r in cnt:
        G.setdefault(r["group"], []).append(r)
    md = ["# Lifecycle quantities of the campaign", "",
          f"Label prefixes {', '.join(labels)}{' (tags containing ' + tags + ')' if tags else ''}: "
          + (f"{len(cnt)} runs.") + " Per group: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(G.items())) + ".", "",
          "Times in ms from o (the instant the CU records for sending UE2's Path Switch Request). Cells: median (range), n; counts as 'n of N'. "
          "UE2 = the refreshed UE (arrives by Xn), UE1 = the other UE. HELD-65s = HELD observed for 65 s. "
          "Every value is in `lifecycle.jsonl` with the file:line it came from.", ""]

    # ---------- UE1's booking before o and UE2's refresh
    cols = [c for c in ("COMPLETING", "HELD", "NONCOMPLETE", "HELD2") + tuple(sorted(k for k in G if k.startswith("HELD-"))) if c in G]
    md += ["## 1. UE1's booking before o and UE2's refresh (COMPLETING, NONCOMPLETE, HELD, HELD2)", ""]
    if cols:
        S = lambda r: src_ctx(r, "source_context"); T = lambda r: src_ctx(r, "target_context")
        rows = [
            ("Runs", lambda rs: str(len(rs))),
            ("UE1 completes its handover (`UE1_pin.verified_completed_released`)", lambda rs: nof(rs, lambda r: g(r, "ue1_booking.verified_completed_released"))),
            ("UE1 does not complete, booking times out (`verified_booked_not_completed_timed_out`)", lambda rs: nof(rs, lambda r: g(r, "ue1_booking.verified_booked_not_completed_timed_out"))),
            ("Booking at (ms from o)", lambda rs: mr([g(r, "ue1_booking.booked.ms") for r in rs])),
            ("Timeout − booking (ms)", lambda rs: mr([g(r, "ue1_booking.timeout_after_booking_ms") for r in rs])),
            ("Release Command for the booking's source DU context: recorded at the CU (sender)", lambda rs: dist([first_cmd(S(r)).get("sender") for r in rs])),
            ("  … transmitted on F1 (`F1_REL_CMD_TRANSMITTED`)", lambda rs: nof(rs, lambda r: first_cmd(S(r)).get("transmitted"))),
            ("  … not transmitted (`REL_CMD_UNSENT reason`)", lambda rs: dist([first_cmd(S(r)).get("unsent_reason") for r in rs])),
            ("  … tied to the booking (`ORDINARY_RELEASE_COMMAND_TRACKED`)", lambda rs: nof(rs, lambda r: first_cmd(S(r)).get("tied_to_booking"))),
            ("  … dropped for the booking (`ORDINARY_RELEASE_COMMAND_DROPPED`)", lambda rs: nof(rs, lambda r: first_cmd(S(r)).get("booking_command_dropped"))),
            ("  … received by the source DU (`REL_CMD_RECEIVED`, same du_ue)", lambda rs: nof(rs, lambda r: S(r).get("du_received"))),
            ("DU removal: `REL_CMD_RECEIVED` → `CLEANUP_COMPLETE` (ms)", lambda rs: mr([S(r).get("du_removal_latency_ms") for r in rs])),
            ("DU removal: `REL_CMD_RECEIVED` → `RLC_MAC_REMOVED` (ms)", lambda rs: mr([S(r).get("du_rlc_mac_latency_ms") for r in rs])),
            ("CU transmits → DU `CLEANUP_COMPLETE` (ms)", lambda rs: mr([S(r).get("cu_transmit_to_du_removal_ms") for r in rs])),
            ("CU accepts the Complete for that command (`REL_COMPLETE_MATCHED`)", lambda rs: nof(rs, lambda r: first_cmd(S(r)).get("complete_matched"))),
            ("  … evidence routed as (`REL_EVIDENCE_ROUTED branch`)", lambda rs: dist([first_cmd(S(r)).get("evidence_branch") for r in rs])),
            ("Booking's holding settled (`HOLDING_SETTLED certificate`)", lambda rs: dist([g(r, "ue1_booking.holding_settled.certificate") for r in rs])),
            ("Permit returned (`ORDINARY_RELEASED`, reason)", lambda rs: dist([g(r, "ue1_booking.released.reason") for r in rs])),
            ("Permit return − timeout (ms)", lambda rs: mr([g(r, "ue1_booking.permit_return_after_timeout_ms") for r in rs])),
            ("Permit return − booking (ms)", lambda rs: mr([g(r, "ue1_booking.permit_return_after_booking_ms") for r in rs])),
            ("Permit returned at (ms from o)", lambda rs: mr([g(r, "ue1_booking.released.ms") for r in rs])),
            ("UE1's booking in the account snapshot after the observation (`EBAR_V76_ORDINARY`)", lambda rs: dist([g(r, "ue1_booking.booking_in_snapshot_after_refresh") for r in rs])),
            ("UE1's CU context removed before o (`removed UE CU UE ID`)", lambda rs: nof(rs, lambda r: g(r, "ue1_booking.ue1_cu_context_removed_before_o"))),
            ("UE1 retired on the timeout (`STOP_DECISION cause`)", lambda rs: dist([";".join(x["cause"] for x in g(r, "ue1_booking.ue1_stop_decisions", [])) for r in rs])),
            ("Booking's source DU context: UL failure started at the DU (ms from o)", lambda rs: mr([g(S(r), "du_ul_failure_started.ms") for r in rs])),
            ("Booking's source DU context present at o", lambda rs: nof(rs, lambda r: S(r).get("present_at_o"))),
            ("Booking's source DU context present at UE2's reservation", lambda rs: nof(rs, lambda r: S(r).get("present_at_reservation"))),
            ("Booking's source DU context removed by the end of the window", lambda rs: nof(rs, lambda r: S(r).get("removed_by_window_end"))),
            ("Source DU's own release request (UL-failure timer) for that context, ms from o", lambda rs: mr([x["ms"] for r in rs for x in S(r).get("du_release_requests", [])])),
            ("Prepared target DU context: Release Command (sender)", lambda rs: dist([first_cmd(T(r)).get("sender") for r in rs])),
            ("Prepared target DU context removed before o", lambda rs: nof(rs, lambda r: T(r).get("removed_before_o"))),
            ("Prepared target DU context: `CLEANUP_COMPLETE` at (ms from o)", lambda rs: mr([g(T(r), "du_cleanup_complete.ms") for r in rs])),
            ("Prepared target DU context present at UE2's reservation", lambda rs: nof(rs, lambda r: T(r).get("present_at_reservation"))),
            ("UE2 took UE1's CU UE number", lambda rs: nof(rs, lambda r: r.get("ue2_took_ue1_number"))),
            ("UE2's reservation", lambda rs: dist([g(r, "refresh.reservation") for r in rs])),
            ("  … at (ms from o)", lambda rs: mr([g(r, "refresh.reservation_ms") for r in rs])),
            ("Executor", lambda rs: dist([g(r, "refresh.executor") for r in rs])),
            ("Key update at UE2 (`Received masterKeyUpdate`, first after o)", lambda rs: mr([g(r, "refresh.ue_key_update.ms") for r in rs])),
            ("  … NCC", lambda rs: dist([g(r, "refresh.ue_key_update.ncc") for r in rs])),
            ("Confirmation at the CU (`KEY_CONFIRMED`)", lambda rs: mr([g(r, "refresh.key_confirmed.ms") for r in rs])),
            ("3000 ms − confirmation", lambda rs: mr([g(r, "refresh.ms_before_3000") for r in rs])),
            ("PDCP re-establishment of UE2's bearer at the CU-UP in the window", lambda rs: nof(rs, lambda r: g(r, "refresh.cuup_reestablishments_in_window"))),
            ("Service stopped (state STOPPED at 3.0 s)", lambda rs: nof(rs, lambda r: g(r, "refresh.state_3000") == "STOPPED")),
            ("State at o+3.0 s", lambda rs: dist([g(r, "refresh.state_3000") for r in rs])),
            ("State at o+2.5 s", lambda rs: dist([g(r, "refresh.state_2500") for r in rs])),
            ("Echo pairs after 3.0 s (in window to 4.1 s / on the pre-refresh context)", lambda rs: f"{mr([g(r, 'refresh.pairs_3000.in_window') for r in rs])} / {mr([g(r, 'refresh.pairs_3000.pre_refresh_at_reply') for r in rs])}"),
            ("Echo pairs after 2.5 s (in window / pre-refresh)", lambda rs: f"{mr([g(r, 'refresh.pairs_2500.in_window') for r in rs])} / {mr([g(r, 'refresh.pairs_2500.pre_refresh_at_reply') for r in rs])}"),
            ("Probe requests lost (of transmitted)", lambda rs: f"{mr([g(r, 'probe.lost') for r in rs])} of {dist([g(r, 'probe.transmitted') for r in rs])}"),
            ("  … where", lambda rs: dist([x["where"] for r in rs for x in g(r, "probe.lost_requests", [])])),
        ]
        table(md, cols, G, rows)
        if "COMPLETING" in cols:
            md += ["In COMPLETING UE1 completes its handover; the Release Command for the booking's source DU context is then the "
                   "handover's own source release.", ""]
    else:
        md += ["No run of COMPLETING / HELD / NONCOMPLETE / HELD2 among the runs read.", ""]

    # ---------- failure scenarios
    fcols = [c for c in FAIL_SCEN if c in G]
    md += ["## 2. Failure, retirement and settlement (FAILSETTLE, RESET, DROPCONF_WC, DROPCONF_FB)", "",
           "Where a probe request was lost (rows \"… where\" here and in section 1): its send time is interpolated between its "
           "received neighbours (200 ms spacing), and it is assigned to a synchronization of UE2 when it lies within "
           f"{int(XN_WINDOW_MS)} ms of UE2's `Received masterKeyUpdate` (the Xn handover before o; later key updates after o).", ""]
    if fcols:
        lat = lambda r, snd: [k["complete_latency_ms"] for c in g(r, "ue2_release.contexts", []) for k in c["commands"] if k["sender"] == snd]
        rows = [
            ("Runs", lambda rs: str(len(rs))),
            ("Reservation / executor", lambda rs: dist([f"{g(r, 'refresh.reservation')} / {g(r, 'refresh.executor')}" for r in rs])),
            ("Authorized a (ms)", lambda rs: mr([g(r, "refresh.authorized.ms") for r in rs])),
            ("UE2's DU paused / unpaused / killed (ms, driver's record)", lambda rs: " / ".join(mr([g(r, f"failure.{k}.ms") for r in rs]) for k in ("du_paused", "du_unpaused", "du_killed"))),
            ("Key confirmed", lambda rs: nof(rs, lambda r: g(r, "refresh.key_confirmed"))),
            ("Failure records of the refresh (`OBLIGATION_FAILED` with its operation)", lambda rs: dist([g(r, "failure.failure_records") for r in rs])),
            ("Failure at (ms)", lambda rs: mr([g(r, "failure.failed.ms") for r in rs])),
            ("Failure − (a + L), L = 800 ms", lambda rs: mr([g(r, "failure.after_a_plus_L_ms") for r in rs])),
            ("Failure − d", lambda rs: mr([g(r, "failure.after_deadline_ms") for r in rs])),
            ("Retirement requested − failure (ms)", lambda rs: mr([round(g(r, "failure.retire_requested.ms") - g(r, "failure.failed.ms"), 2) for r in rs if g(r, "failure.retire_requested") and g(r, "failure.failed")])),
            ("Core release requested / NGAP command received − failure (ms)", lambda rs: f"{mr([round(g(r, 'failure.core_release_requested.ms') - g(r, 'failure.failed.ms'), 2) for r in rs if g(r, 'failure.core_release_requested')])} / {mr([round(g(r, 'failure.ngap_release_command.ms') - g(r, 'failure.failed.ms'), 2) for r in rs if g(r, 'failure.ngap_release_command')])}"),
            ("UE2's CU context removed (ms)", lambda rs: mr([g(r, "failure.ue2_cu_context_removed.ms") for r in rs])),
            ("Release Commands recorded for UE2's DU contexts (senders)", lambda rs: dist([",".join(g(r, "ue2_release.senders", [])) for r in rs])),
            ("Commands suppressed (`REL_CMD_SUPPRESSED` sender:reason)", lambda rs: dist([",".join(f"{x['sender']}:{x['reason']}" for x in g(r, "ue2_release.suppressed", [])) for r in rs])),
            ("Largest number of commands for one DU context", lambda rs: dist([r.get("max_commands_per_du_context") for r in rs])),
            ("Release Complete latency, retirement command S4: recorded → matched (ms)", lambda rs: mr([x for r in rs for x in lat(r, "S4")])),
            ("Release Complete latency, core command S6 (ms)", lambda rs: mr([x for r in rs for x in lat(r, "S6")])),
            ("Release Complete latency, refresh's source release S7 (ms)", lambda rs: mr([x for r in rs for x in lat(r, "S7")])),
            ("DU: command received → `CLEANUP_COMPLETE` (ms)", lambda rs: mr([c.get("du_removal_latency_ms") for r in rs for c in g(r, "ue2_release.contexts", [])])),
            ("Outstanding command abandoned (`REL_CMD_ORPHANED`)", lambda rs: dist([len(g(r, "ue2_release.orphaned", [])) for r in rs])),
            ("Refresh's holding settled by", lambda rs: dist([g(r, "refresh.holding_settled_by") for r in rs])),
            ("  … at (ms)", lambda rs: mr([g(r, "refresh.holding_settled.ms") for r in rs])),
            ("Certificate after the failure (`HOLDING_SETTLED certificate`)", lambda rs: dist([g(r, "failure.holding_settled.certificate") for r in rs])),
            ("  … at (ms)", lambda rs: mr([g(r, "failure.holding_settled.ms") for r in rs])),
            ("Holding returned before the failure (`RESOURCE_RELEASED` / `SAMECELL_RESOURCES_RETIRED`) at (ms)", lambda rs: f"{mr([g(r, 'failure.resource_released.ms') for r in rs])} / {mr([g(r, 'failure.samecell_resources_retired.ms') for r in rs])}"),
            ("Record collected (`RECORD_COLLECTED`)", lambda rs: dist([g(r, "failure.record_collected") for r in rs])),
            ("Record at the end (final snapshot: records=)", lambda rs: dist([g(r, "snapshots.final.records") for r in rs])),
            ("Reset: F1 Setup Response → Reset sent (ms)", lambda rs: mr([round(g(r, "reset.reset_sent.ms") - g(r, "reset.setup_response.ms"), 3) for r in rs if g(r, "reset.setup_response")])),
            ("Reset: admission gate closed → open (`RESET_SENT gate=closed` → `RESET_ACK_SETTLED gate=open`, ms)", lambda rs: mr([g(r, "reset.hold_back_ms") for r in rs])),
            ("Reset: claims certified by the Acknowledge", lambda rs: dist([g(r, "reset.claims_certified") for r in rs])),
            ("Reset: messages added (CU Reset, DU Reset Acknowledge)", lambda rs: dist([len(g(r, "reset.messages_added_by_reset", [])) for r in rs if r.get("reset")])),
            ("Reset: F1 messages between Setup Response and the Acknowledge (both sides)", lambda rs: dist([len(g(r, "reset.messages_setup_response_to_ack", [])) for r in rs if r.get("reset")])),
            ("Reset: commands for UE2 on the new association", lambda rs: dist([g(r, "reset.ue2_commands_on_new_association") for r in rs if r.get("reset")])),
            ("Account snapshot after the observation (records / ordinary / broken)", lambda rs: dist([f"{g(r, 'snapshots.after_refresh.records')}/{g(r, 'snapshots.after_refresh.ordinary')}/{g(r, 'snapshots.after_refresh.broken')}" for r in rs])),
            ("State at o+3.0 s / o+2.5 s", lambda rs: dist([f"{g(r, 'refresh.state_3000')}/{g(r, 'refresh.state_2500')}" for r in rs])),
            ("Probe lost (of transmitted)", lambda rs: f"{mr([g(r, 'probe.lost') for r in rs])} of {dist([g(r, 'probe.transmitted') for r in rs])}"),
            ("  … where", lambda rs: dist([x["where"] for r in rs for x in g(r, "probe.lost_requests", [])])),
        ]
        table(md, fcols, G, rows)
    else:
        md += ["No run of these scenarios among the runs read.", ""]

    # ---------- HELD2 and HELD with 65 s
    hcols = [c for c in G if c == "HELD2" or c.startswith("HELD-")]
    md += ["## 3. HELD2 and HELD observed for 65 s", ""]
    if hcols:
        S = lambda r: src_ctx(r, "source_context")
        rows = [
            ("Runs", lambda rs: str(len(rs))),
            ("UE2's reservation", lambda rs: dist([g(r, "refresh.reservation") for r in rs])),
            ("Confirmation at the CU (ms)", lambda rs: mr([g(r, "refresh.key_confirmed.ms") for r in rs])),
            ("UE1's permit returned", lambda rs: nof(rs, lambda r: g(r, "ue1_booking.permit_returned"))),
            ("UE1's booking in the snapshot after the observation / at the end (`EBAR_V76_ORDINARY`)", lambda rs: f"{dist([g(r, 'ue1_booking.booking_in_snapshot_after_refresh') for r in rs])} / {dist([g(r, 'ue1_booking.booking_in_snapshot_final') for r in rs])}"),
            ("Source DU context: UL failure started (ms from o)", lambda rs: mr([g(S(r), "du_ul_failure_started.ms") for r in rs])),
            ("Source DU's release request for the booking's context (ms from o)", lambda rs: mr([x["ms"] for r in rs for x in S(r).get("du_release_requests", [])])),
            ("  … − UL failure start (ms)", lambda rs: mr([x["ms"] - g(S(r), "du_ul_failure_started.ms") for r in rs for x in S(r).get("du_release_requests", []) if g(S(r), "du_ul_failure_started")])),
            ("  … the number it names was held by UE2", lambda rs: nof([x for r in rs for x in r.get("du_release_requests", [])], lambda x: x["number_held_by_ue2"]) if any(r.get("du_release_requests") for r in rs) else "no request"),
            ("  … CU reaction within 5 s (events)", lambda rs: dist([",".join(e["event"] for e in x["cu_reaction_5s"]) for r in rs for x in r.get("du_release_requests", [])])),
            ("  … holder of the number removed at the CU within 5 s", lambda rs: dist([len(x["cu_removed_holder_5s"]) for r in rs for x in r.get("du_release_requests", [])])),
            ("  … UE2 received an RRC Release within 5 s", lambda rs: dist([len(x["ue2_rrc_release_5s"]) for r in rs for x in r.get("du_release_requests", [])])),
            ("Source DU context removed by the end of the window", lambda rs: nof(rs, lambda r: S(r).get("removed_by_window_end"))),
            ("Release Complete for the source context", lambda rs: nof(rs, lambda r: first_cmd(S(r)).get("complete_matched"))),
            ("State at o+3.0 s", lambda rs: dist([g(r, "refresh.state_3000") for r in rs])),
            ("Window end (ms from o)", lambda rs: mr([r.get("window_end_ms") for r in rs])),
        ]
        table(md, hcols, G, rows)
    else:
        md += ["No HELD2 or 65 s HELD run among the runs read (the 65 s runs carry the labels `lNN`).", ""]

    # ---------- contention for a permit
    ccols = [c for c in CONTEND_SCEN if c in G]
    md += ["## 4. Contention for a permit (FALLBACK, R1REFUSE, R1K2, R1RETRY, RESERVED, RESERVED2)", "",
           "R1REFUSE/R1K2 and RESERVED/RESERVED2 differ only in K (1 and 2 permits). The per-run order of the refresh's "
           "settlement and UE1's booking in RESERVED is checked and listed by `e2e_summarize.py` (`SUMMARY.md` section 2, "
           "fields `t_settled_ms`, `other_booked_ms`, `other_booked_minus_settled_ms`).", ""]
    if ccols:
        rows = [
            ("Runs", lambda rs: str(len(rs))),
            ("UE2's reservation", lambda rs: dist([g(r, "refresh.reservation") for r in rs])),
            ("UE2's handover request refused for UE1's live holding (`ORDINARY_HO_REFUSED_SOURCE_LOCK`, or `ORDINARY_REFUSED` with local=7)", lambda rs: dist([len(g(r, "refresh.source_lock_refusals", [])) for r in rs])),
            ("Takeover checks of UE2's request (`EBAR_RIDE_CHECK stage=resource`): refused (code) / passed", lambda rs: f"{dist([';'.join(str(x['code']) for x in g(r, 'refresh.ride_checks', []) if not x['passed']) for r in rs])} / {dist([sum(x['passed'] for x in g(r, 'refresh.ride_checks', [])) for r in rs])}"),
            ("Executor", lambda rs: dist([g(r, "refresh.executor") for r in rs])),
            ("Authorized a (ms)", lambda rs: mr([g(r, "refresh.authorized.ms") for r in rs])),
            ("Confirmation at the CU (`KEY_CONFIRMED`, ms)", lambda rs: mr([g(r, "refresh.key_confirmed.ms") for r in rs])),
            ("Refresh's holding settled by", lambda rs: dist([g(r, "refresh.holding_settled_by") for r in rs])),
            ("  … at (ms)", lambda rs: mr([g(r, "refresh.holding_settled.ms") for r in rs])),
            ("UE1's requests not admitted in the window (`ORDINARY_DEFERRED` / `ORDINARY_REFUSED`, code)", lambda rs: dist([";".join(sorted({f"{x['event'].replace('ORDINARY_', '')}({x['code']})" for x in g(r, "ue1_requests.not_admitted", [])})) for r in rs])),
            ("  … number per run", lambda rs: mr([len(g(r, "ue1_requests.not_admitted", [])) for r in rs])),
            ("  … first / last (ms)", lambda rs: f"{mr([(g(r, 'ue1_requests.not_admitted') or [{}])[0].get('ms') for r in rs])} / {mr([(g(r, 'ue1_requests.not_admitted') or [{}])[-1].get('ms') for r in rs])}"),
            ("UE1 booked (`ORDINARY_BOOKED`, ms)", lambda rs: mr([g(r, "ue1_requests.booked.ms") for r in rs])),
            ("UE1 booked − refresh's holding settled (ms)", lambda rs: mr([g(r, "ue1_requests.booked_minus_refresh_settled_ms") for r in rs])),
            ("UE1's permit returned (`ORDINARY_RELEASED`, reason)", lambda rs: dist([g(r, "ue1_requests.released.reason") for r in rs])),
            ("  … booked → returned (ms)", lambda rs: mr([g(r, "ue1_requests.booked_to_released_ms") for r in rs])),
        ]
        table(md, ccols, G, rows)
    else:
        md += ["No run of these scenarios among the runs read.", ""]

    # ---------- number reuse, one command per context, stop/reopen, E1
    allc = sorted(G)
    md += ["## 5. CU UE number reuse and Release Commands per DU context", ""]
    rows = [
        ("Runs", lambda rs: str(len(rs))),
        ("UE2 took UE1's CU UE number", lambda rs: nof(rs, lambda r: r.get("ue2_took_ue1_number"))),
        ("Later UE (RESET) reuses UE2's / UE1's number", lambda rs: f"{nof([r for r in rs if g(r, 'reuse.later_ue_cu') is not None], lambda r: g(r, 'reuse.later_ue_reuses_ue2_number'))} / {nof([r for r in rs if g(r, 'reuse.later_ue_cu') is not None], lambda r: g(r, 'reuse.later_ue_reuses_ue1_number'))}" if any(g(r, "reuse.later_ue_cu") is not None for r in rs) else "–"),
        ("Accepted Completes whose context object differs from their command's", lambda rs: f"{sum(len(g(r, 'reuse.matched_object_differs_from_command', [])) for r in rs)} of {sum(g(r, 'reuse.matched_completes', 0) for r in rs)}"),
        ("Handover requests refused before dispatch (`F1_REQUEST_REFUSED reason`, whole run incl. admission probe)", lambda rs: dist([x["reason"] for r in rs for x in g(r, "reuse.f1_request_refusals", [])]) if any(g(r, "reuse.f1_request_refusals") for r in rs) else "none"),
        ("Largest number of Release Commands for one DU context", lambda rs: dist([r.get("max_commands_per_du_context") for r in rs])),
        ("`STOP_DECISION` causes", lambda rs: dist([";".join(x["cause"] for x in g(r, "account.stop_decisions", [])) for r in rs])),
    ]
    table(md, allc, G, rows)
    md += ["## 6. E1 requests and PDCP re-establishments per procedure of UE2 (o to the end of the window)", ""]
    rows = [
        ("Procedures of UE2 (kind)", lambda rs: dist([">".join(p["kind"] for p in r.get("procedures", [])) for r in rs])),
        ("E1 requests per handover (`EBAR_E1 HO_E1_REQUEST requests=`)", lambda rs: dist([p["e1_requests"] for r in rs for p in r.get("procedures", []) if p["kind"] == "handover"])),
        ("  … key_change", lambda rs: dist([",".join(p["key_change"]) for r in rs for p in r.get("procedures", []) if p["kind"] == "handover"])),
        ("CU-UP bearer updates / PDCP re-establishments per handover", lambda rs: dist([f"{p['cuup_updates']}/{p['pdcp_reestablishments']}" for r in rs for p in r.get("procedures", []) if p["kind"] == "handover"])),
        ("CU-UP bearer updates / PDCP re-establishments per dedicated refresh", lambda rs: dist([f"{p['cuup_updates']}/{p['pdcp_reestablishments']}" for r in rs for p in r.get("procedures", []) if p["kind"] != "handover"])),
        ("PDCP re-establishments in the window = UE2 procedures", lambda rs: nof(rs, lambda r: len(g(r, "refresh.cuup_reestablishments_in_window", [])) == len(r.get("procedures", [])))),
    ]
    table(md, allc, G, rows)

    if md[-1] == "":
        md.pop()                                      # the last section ends the file
    return md


if __name__ == "__main__":
    main()
