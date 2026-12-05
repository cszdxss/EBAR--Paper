#!/usr/bin/env python3
"""The E1 side of each run: earlier-generation user data at the CU-UP after the boundary, the latest such PDU after d,
and how the earlier-generation traffic ended (readings 1-3 of E1_SUMMARY.md).

    python -B e1_summary.py [--plans plan.tsv] [--out results] [--root DIR] [--jsonl-only] [RUN_DIR ...]

Without RUN_DIR it reads every run of <root>/runs whose scenario is in the plan (all runs without a plan). <root> is ..,
or --root DIR / EBAR_CAMPAIGN_ROOT; --out is relative to it unless absolute. Writes <out>/e1_summary.jsonl (one record
per run) and <out>/E1_SUMMARY.md (counts, and the runs that are not all zero); --jsonl-only writes the jsonl only.
e2e_summarize.py imports cuup_applied() for t_cuup_applied_ms.

Times are ms from o (result.json obligation.exposure_ns_t_h); d is the CU's deadline (endpoint_deadline_ns). Key
generations are told apart by the 32-bit tags of the user-plane ciphering key that the CU-UP's diagnostics print (a
truncated keyed hash under a fixed label); no key is read or printed. "new" is the tag carried by the E1 request with
the key change; "old" is the tag of UE2's PDCP entity at the target CU-UP just before the CU-UP received that request.

The CU-UP's receipt of that request is the first CUUP_REQ_RECEIVED at or after the refresh's authorization a
(OPPORTUNITY_AUTHORIZED or FALLBACK_AUTHORIZED of UE2) with the request's CU-UP UE number, key_change=1 and the
carried new tag; without tags, the first CUUP_REQ_RECEIVED with key_change=1 for that CU-UP UE at or after a.
"Applied" is the first PDCP_SECURITY_CHANGE to the new tag at or after the receipt, in the same lifecycle of the
number. The CU-CP writes E1_REQ_SENT after the message has left, so the receipt can be earlier than that line. Without
a receipt the CU-CP's request time is the anchor. The PDU windows have their own bounds (completion, d, stop; "last
old-key DL after the E1 request" starts at the CU-CP's request line).

PDUs are counted at two places, named in every table:
  at the CU-UP's PDCP   "EBAR_E1X event=UP_PDU gnb=1" of the target CU-UP: side=tx a downlink PDU sent (ciphered
                        under the entity's key at that moment), side=rx result=accepted an uplink PDU accepted
  received by the UE    "EBAR_E1X event=UP_PDU gnb=0 side=rx" of UE2: a downlink PDU received by UE2's PDCP, with
                        the UE entity's own key tag at that moment
The diagnostics print at most 4000 PDU lines per second and entity, then one UP_PDU_SUPPRESSED line with the number
left out. A count in a window that overlaps such a second is a lower bound, shown "≥n".

"stop" is the CU-UP's processing of UE2's E1 Bearer Context Release (EBAR_R5_CUUP E1_BEARER_RELEASE_HANDLER_RETURNED;
if absent COMPLETE_SENT, then CMD_RECEIVED; the source is named), given with its own time against d.
"""
import gzip, json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE.parents[2] / "testbed" / "oai" / "driver"))
import endpoints  # noqa: E402  (probe parser of the driver)
sys.path.insert(0, str(HERE))
import campaign_runs as VV  # noqa: E402

TS = re.compile(r"^\s*(\d+)\.(\d+)\s")
TNS = re.compile(r"\bt_ns=(\d+)")
KV = re.compile(r"(\w+)=([-\w.>]+)")
CRASH = re.compile(r"Assertion .* failed|AssertFatal|Segmentation fault|SIGSEGV|core dumped|AddressSanitizer")
CUCP, CUUP, UE2 = "ebarxn-target-cucp", "ebarxn-target-cuup", "ebarxn-ue2"
E1X4_CONFIRMING = ("UP_EVIDENCED", "UP_COMPLETED", "CONFIRMATION_MADE_ON_UP", "CP_WAITING_UP")


def load(rd, name):
    for fn in (name + ".log.gz", name + ".log"):
        p = Path(rd) / fn
        if p.exists():
            op = gzip.open if fn.endswith(".gz") else open
            with op(p, "rt", encoding="utf-8", errors="replace") as f:
                return fn, [x.rstrip("\n") for x in f]
    return name + ".log.gz", []


def tns(ln):
    m = TNS.search(ln)
    if m:
        return int(m.group(1))
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2).ljust(9, "0")[:9]) if m else None


def kv(ln):
    return dict(KV.findall(ln or ""))


class Log:
    """Lines of one container log with their numbers (1-based) and times."""

    def __init__(self, rd, name):
        self.fn, L = load(rd, name)
        self.items = [(i + 1, tns(x), x) for i, x in enumerate(L)]

    def find(self, pred, after=None, before=None):
        return [(n, t, x) for n, t, x in self.items if pred(x) and (after is None or (t is not None and t >= after))
                and (before is None or (t is not None and t <= before))]

    def first(self, pred, after=None, before=None):
        for n, t, x in self.items:
            if (after is None or (t is not None and t >= after)) and (before is None or (t is not None and t <= before)) and pred(x):
                return (n, t, x)
        return None

    def ref(self, hit):
        return f"{self.fn}:{hit[0]}" if hit else None


def has_ev(x, fam, ev):
    return f"{fam} event={ev} " in x or x.rstrip().endswith(f"{fam} event={ev}")


def ue_is(x, ue, key="ue"):
    return f" {key}={ue} " in x + " "


def key_request(cp, ue, o):
    """The E1 request that carried UE2's key change (first E1_REQ_SENT key_change=1 for UE2 after o)."""
    rq = cp.first(lambda x: has_ev(x, "EBAR_E1X", "E1_REQ_SENT") and ue_is(x, ue) and " key_change=1 " in x, after=o)
    return rq, (kv(rq[2]).get("up_ckey_tag") if rq else None), (kv(rq[2]).get("cu_up_ue", ue) if rq else ue), (rq[1] if rq else None)


def authorization(cp, ue, o):
    """The refresh's authorization a of UE2 (first OPPORTUNITY_AUTHORIZED or FALLBACK_AUTHORIZED for UE2 at or after o)."""
    return cp.first(lambda x: (has_ev(x, "EBAR_DL", "OPPORTUNITY_AUTHORIZED") or has_ev(x, "EBAR_DL", "FALLBACK_AUTHORIZED")) and ue_is(x, ue), after=o)


def cuup_receipt(up, ue_up, new_tag, t_a):
    """The CU-UP's receipt of the key-change request (rule in the module docstring): paired by identity (CU-UP UE number,
    key_change=1, the carried new ciphering-key tag) at or after a; without tags, the first key-change receipt for that
    CU-UP UE at or after a."""
    if t_a is None:
        return None
    rx = lambda x: has_ev(x, "EBAR_E1X", "CUUP_REQ_RECEIVED") and ue_is(x, ue_up, "cu_up_ue") and " key_change=1 " in x
    if new_tag:
        hit = up.first(lambda x: rx(x) and kv(x).get("new_ckey_tag") == new_tag, after=t_a)
        if hit:
            return hit
    return up.first(rx, after=t_a)


def cuup_keys(up, ue_up, t_anchor, t_rq, new_tag, ms):
    """UE2's key generations at the target CU-UP's PDCP, its lifecycles, and the application of the new key: the first
    PDCP_SECURITY_CHANGE at or after the anchor (the CU-UP's receipt of the request, see the module docstring) to the
    tag the request carried, inside the same lifecycle of the number.  t_rq only tells whether a key change was
    requested on E1."""
    sec = []
    for n, t, x in up.find(lambda x: has_ev(x, "EBAR_E1X", "PDCP_SECURITY_CHANGE") and ue_is(x, ue_up) and " gnb=1 " in x):
        m = re.search(r"ckey_tag (\w+)(?:->(\w+))?", x)
        sec.append({"ms": ms(t), "_t": t, "gen": kv(x).get("gen"), "reason": kv(x).get("reason"), "from": m.group(1) if m else None,
                    "to": (m.group(2) or m.group(1)) if m else None, "ref": up.ref((n, t, x))})
    # lifecycles of UE2's number at the CU-UP: a PDCP entity created anew starts one
    starts = [s["_t"] for s in sec if s["reason"] == "create"]
    lc0 = max([s for s in starts if s <= t_anchor], default=None)
    lc1 = min([s for s in starts if s > t_anchor], default=None)
    applied = next((s for s in sec if t_rq and s["_t"] >= t_anchor and new_tag and s["to"] == new_tag and (lc1 is None or s["_t"] < lc1)), None)
    return sec, lc0, lc1, applied


def cuup_applied(rd, ue, o):
    """ms from o of the target CU-UP's application of the new key of UE2 (None: not applied, or no key change on E1).
    Used by e2e_summarize.py (t_cuup_applied_ms); the same logic as analyze()'s cuup.applied_ms."""
    cp, up = Log(rd, CUCP), Log(rd, CUUP)
    rq, new_tag, ue_up, t_rq = key_request(cp, str(ue), o)
    if not t_rq:
        return None
    a = authorization(cp, str(ue), o)
    rxu = cuup_receipt(up, ue_up, new_tag, a[1] if a else None)
    t_anchor = rxu[1] if rxu else t_rq
    _, _, _, applied = cuup_keys(up, ue_up, t_anchor, t_rq, new_tag, lambda t: None if t is None else round((t - o) / 1e6, 1))
    return applied["ms"] if applied else None


def analyze(rd):
    rd = Path(rd)
    res = json.loads((rd / "result.json").read_text(encoding="utf-8"))
    ob = res.get("obligation") or {}
    out = {"tag": res.get("tag") or rd.name, "scenario": res.get("scenario"), "status": res.get("status"),
           "error": (res.get("error") or None) and str(res.get("error"))[:200],
           "cfg_env": (res.get("cfg") or {}).get("env") or {}, "e1_gate_option": res.get("e1_gate_option"),
           "e1_t_ms_option": res.get("e1_t_ms_option"), "probe_interval_ms": round(((res.get("probe") or {}).get("interval_s") or 0.2) * 1000, 3),
           "cucp_switches": {k: v for k, v in (res.get("target_cucp_env") or {}).items() if "E1X" in k},
           "cuup_switches": {k: v for k, v in (res.get("target_cuup_env") or {}).items() if "E1X" in k}}
    if "exposure_ns_t_h" not in ob:
        out["analyzed"] = False; out["why_not"] = "no accepted refresh in result.json"
        return out
    o = int(ob["exposure_ns_t_h"]); d = int(ob["endpoint_deadline_ns"]); op = str(ob.get("operation"))
    ue = str((res.get("ue_ids") or {}).get("UE2_target"))
    ms = lambda t: None if t is None else round((t - o) / 1e6, 1)
    rel_d = lambda t: None if t is None else round((t - d) / 1e6, 1)
    out.update(analyzed=True, ue2=ue, operation=op, d_ms=ms(d))
    cp, up, u2 = Log(rd, CUCP), Log(rd, CUUP), Log(rd, UE2)

    # ---- the RRC side of the refresh
    S = cp.first(lambda x: "RRCRECONF_SENT" in x and ue_is(x, ue) and "masterKeyUpdate=1" in x, after=o)
    cv = cp.first(lambda x: "COMPLETE_VERIFIED" in x and ue_is(x, ue), after=S[1]) if S else None
    out["rrc"] = {"reconf_sent_ms": ms(S[1]) if S else None, "reconf_ref": cp.ref(S),
                  "complete_verified_ms": ms(cv[1]) if cv else None, "complete_ref": cp.ref(cv)}

    # ---- the E1 request that carried the key change, and its answer
    rq, new_tag, ue_up, t_rq = key_request(cp, ue, o)
    req = {"ms": ms(t_rq), "ref": cp.ref(rq), "cu_up_ue": ue_up, "new_tag": new_tag}
    if rq:
        f = kv(rq[2]); req.update(kind=f.get("kind"), ncc=f.get("ncc"), generation=f.get("generation"))
    # answers for UE2's number between this request and the next E1 request for it (a later answer belongs to a later request)
    nxt = cp.first(lambda x: has_ev(x, "EBAR_E1X", "E1_REQ_SENT") and ue_is(x, ue), after=t_rq + 1) if t_rq else None
    answers = cp.find(lambda x: (has_ev(x, "EBAR_E1X", "E1_RESP_RECEIVED") or has_ev(x, "EBAR_E1X", "E1_FAIL_RECEIVED")) and ue_is(x, ue),
                      after=t_rq, before=nxt[1] if nxt else None) if t_rq else []
    req["next_request_ms"] = ms(nxt[1]) if nxt else None
    req["answers"] = [{"kind": kv(x).get("event"), "ms": ms(t), "ref": cp.ref((n, t, x)),
                       **({"cause_type": kv(x).get("cause_type"), "cause": kv(x).get("cause")} if "FAIL" in x else {})} for n, t, x in answers[:6]]
    req["first_answer"] = req["answers"][0] if req["answers"] else None
    out["e1_request"] = req

    # ---- the CU-CP's E1 bookkeeping (EBAR_E1X4) for UE2's number
    pol = cp.first(lambda x: has_ev(x, "EBAR_E1X4", "POLICY"))
    out["e1x4_policy"] = {"seen": bool(pol), "t_e1_ms": kv(pol[2]).get("t_e1_ms") if pol else None, "ref": cp.ref(pol)}
    e4 = []
    for n, t, x in cp.find(lambda x: "EBAR_E1X4 event=" in x and ue_is(x, ue), after=o - 5 * 10**9):
        f = kv(x)
        e4.append({"event": f.get("event"), "ms": ms(t), "object": f.get("object"), "operation": f.get("operation"),
                   "reason": f.get("reason"), "proc": f.get("proc"), "path": f.get("path"), "since_request_ms": f.get("ms"),
                   "outstanding": f.get("outstanding"), "ref": cp.ref((n, t, x)), "_t": t})
    pend = next((e for e in e4 if e["event"] in ("UP_PENDING", "UP_DEFERRED") and (e["_t"] or 0) >= o), None)
    obj = pend["object"] if pend else next((e["object"] for e in e4 if e["operation"] == op), None)
    out["refresh_object"] = obj
    out["e1x4_events"] = [{k: v for k, v in e.items() if k != "_t"} for e in e4]
    out["e1x4_counts"] = {}
    for e in e4:
        out["e1x4_counts"][e["event"]] = out["e1x4_counts"].get(e["event"], 0) + 1

    # ---- what ended the refresh
    dl = [(n, t, x) for n, t, x in cp.items if "EBAR_DL event=" in x and f"operation={op} " in x and ue_is(x, ue) and (t or 0) >= o]
    kc = next(((n, t, x) for n, t, x in dl if has_ev(x, "EBAR_DL", "KEY_CONFIRMED") and kv(x).get("code", "0") == "0"), None)
    kc_ref = [(ms(t), kv(x).get("code")) for n, t, x in dl if has_ev(x, "EBAR_DL", "KEY_CONFIRMED") and kv(x).get("code", "0") != "0"]
    fl = next(((n, t, x) for n, t, x in dl if has_ev(x, "EBAR_DL", "OBLIGATION_FAILED")), None)
    evd = next((e for e in e4 if e["event"] == "UP_EVIDENCED" and e["operation"] == op), None)
    made = next((e for e in e4 if e["event"] == "UP_COMPLETED" and e["operation"] == op), None)       # CP verified and UP evidenced
    waited = any(e["event"] == "CP_WAITING_UP" and e["operation"] == op for e in e4)
    upf = next((e for e in e4 if e["event"] == "UP_FAILED" and (e["object"] == obj or obj is None) and (e["_t"] or 0) >= o), None)
    rel_cmd = cp.find(lambda x: has_ev(x, "EBAR_R5_CU", "E1_BEARER_RELEASE_CMD_SENT") and ue_is(x, ue), after=o)
    retire = {"e1x4": [(e["event"], e["ms"], e["ref"]) for e in e4 if e["event"] in ("RETIRE_AT_DEADLINE", "RETIRE_REQUESTED", "RETIRE_SKIPPED")],
              "account_retire_requested_ms": [ms(t) for n, t, x in cp.find(lambda x: has_ev(x, "EBAR_R", "RETIRE_REQUESTED") and ue_is(x, ue), after=o)],
              "core_release_requested_ms": [ms(t) for n, t, x in cp.find(lambda x: has_ev(x, "EBAR_R5_CU", "CORE_RELEASE_REQUESTED") and ue_is(x, ue), after=o)],
              "ue_removed_ms": [ms(t) for n, t, x in cp.find(lambda x: f"removed UE CU UE ID {ue}/" in x, after=o)]}
    if kc:
        ended = "confirmed"
    elif fl:
        ended = "failed" + (f" (E1: {upf['reason']})" if upf else " (no E1 failure recorded)")
    else:
        ended = "not ended in the log"
    out["end"] = {"ended_by": ended, "retired": bool(retire["ue_removed_ms"] or retire["core_release_requested_ms"] or retire["account_retire_requested_ms"]),
                  "confirmed_ms": ms(kc[1]) if kc else None, "confirmed_minus_d_ms": rel_d(kc[1]) if kc else None, "confirmed_ref": cp.ref(kc),
                  "key_confirmed_refused": kc_ref,
                  "confirmation_made_on_up_ms": made["ms"] if made else None, "confirmation_made_on_up_ref": made["ref"] if made else None,
                  "confirmed_on_e1_evidence": (bool(made) and bool(evd) and evd["_t"] <= made["_t"] <= kc[1]) if kc else None,
                  "complete_before_e1_answer": waited,
                  "failed_ms": ms(fl[1]) if fl else None, "failed_minus_d_ms": rel_d(fl[1]) if fl else None, "failed_ref": cp.ref(fl),
                  "e1_failure": ({"reason": upf["reason"], "ms": upf["ms"], "since_request_ms": upf["since_request_ms"], "ref": upf["ref"]} if upf else None),
                  "release_cmd_sent": [{"ms": ms(t), "minus_d_ms": rel_d(t), "cause": kv(x).get("cause"), "ref": cp.ref((n, t, x))} for n, t, x in rel_cmd[:4]],
                  "retirement": retire}

    # ---- the CU-UP: its key generation of UE2 over time, its E1 events, the release
    a_hit = authorization(cp, ue, o)
    rxu = cuup_receipt(up, ue_up, new_tag, a_hit[1] if a_hit else None) if t_rq else None
    t_anchor = (rxu[1] if rxu else t_rq) or (S[1] if S else o)          # the CU-UP's receipt of the request (docstring)
    out["cuup_receipt"] = {"ms": ms(rxu[1]) if rxu else None, "ref": up.ref(rxu), "authorized_ms": ms(a_hit[1]) if a_hit else None,
                           "paired_by": ("identity" if rxu and new_tag and kv(rxu[2]).get("new_ckey_tag") == new_tag else "first after a") if rxu else None}
    sec, lc0, lc1, applied = cuup_keys(up, ue_up, t_anchor, t_rq, new_tag, ms)
    old_tag = None
    for s in sec:
        if s["_t"] is not None and s["_t"] < t_anchor and (lc0 is None or s["_t"] >= lc0):
            old_tag = s["to"]
    # the CU-UP's fault-injection lines (T1..T7: CUUP_FAIL_SENT, CUUP_REQ_DROPPED, ..., CUUP_DRB_FAILED_TO_MODIFY,
    # CUUP_DRB_OMITTED, CUUP_DRB_REMOVED_BEFORE_APPLY, CUUP_DRB_NOT_UPDATED) for UE2's CU-UP number
    cuev = [{"event": kv(x).get("event"), "ms": ms(t), "ref": up.ref((n, t, x)),
             **{k: v for k, v in kv(x).items() if k in ("key_change", "selected", "mode", "applied", "answered", "delayed_ms", "failure_sent", "drb")}}
            for n, t, x in up.find(lambda x: "EBAR_E1X event=CUUP_" in x and (ue_is(x, ue_up, "cu_up_ue") or ue_is(x, ue_up)), after=o)]
    rc = up.first(lambda x: has_ev(x, "EBAR_R5_CUUP", "E1_BEARER_RELEASE_CMD_RECEIVED") and ue_is(x, ue_up, "cu_up_ue"), after=t_rq or o)
    rh = up.first(lambda x: has_ev(x, "EBAR_R5_CUUP", "E1_BEARER_RELEASE_HANDLER_RETURNED") and ue_is(x, ue_up, "cu_up_ue"), after=t_rq or o)
    rs = up.first(lambda x: has_ev(x, "EBAR_R5_CUUP", "E1_BEARER_RELEASE_COMPLETE_SENT") and ue_is(x, ue_up, "cu_up_ue"), after=t_rq or o)
    stop, stop_src = (rh, "handler_returned") if rh else (rs, "complete_sent") if rs else (rc, "cmd_received") if rc else (None, None)
    if stop and lc1 is not None and stop[1] > lc1:
        stop, stop_src = None, None                     # a release in a later lifecycle of the number is not this one's stop
    t_stop = stop[1] if stop else None
    key_at_d = None
    if t_stop is not None and t_stop <= d:
        key_at_d = "released"
    else:
        cur = old_tag
        for s in sec:
            if s["_t"] is not None and t_anchor <= s["_t"] <= d and (lc1 is None or s["_t"] < lc1):
                cur = s["to"]
        key_at_d = "new" if (cur and cur == new_tag) else "old" if (cur and cur == old_tag) else cur
    out["cuup"] = {"ue": ue_up, "old_tag": old_tag, "new_tag": new_tag, "applied_ms": applied["ms"] if applied else None,
                   "applied_ref": applied["ref"] if applied else None, "key_at_d": key_at_d,
                   "key_generation_over_time": [{k: v for k, v in s.items() if k != "_t"} for s in sec if s["_t"] is not None and s["_t"] >= o - 5 * 10**9],
                   "lifecycle_start_ms": ms(lc0), "next_lifecycle_start_ms": ms(lc1), "events": cuev[:20],
                   "release_received_ms": ms(rc[1]) if rc else None, "release_received_ref": up.ref(rc),
                   "stop_ms": ms(t_stop), "stop_minus_d_ms": rel_d(t_stop), "stop_source": stop_src, "stop_ref": up.ref(stop)}

    # ---- PDUs of UE2's bearer: at the CU-UP's PDCP and received by the UE
    def pdus(log, gnb, uid):
        P = []
        for n, t, x in log.find(lambda x: "EBAR_E1X event=UP_PDU " in x and f" gnb={gnb} " in x and ue_is(x, uid)):
            f = kv(x)
            P.append({"_t": t, "n": n, "side": f.get("side"), "dir": f.get("dir"), "tag": f.get("ckey_tag"), "result": f.get("result"), "ipv": f.get("ipv")})
        return P

    def supp(log, uid):
        return [(int(kv(x).get("second", 0)), int(kv(x).get("suppressed", 0)))
                for n, t, x in log.find(lambda x: "EBAR_E1X event=UP_PDU_SUPPRESSED" in x and ue_is(x, uid))]

    P_up = [p for p in pdus(up, 1, ue_up) if (lc0 is None or p["_t"] >= lc0) and (lc1 is None or p["_t"] < lc1)]
    P_up_later = [p for p in pdus(up, 1, ue_up) if lc1 is not None and p["_t"] >= lc1]
    P_ue = pdus(u2, 0, "0")
    S_up, S_ue = supp(up, ue_up), supp(u2, "0")

    def window(P, SUP, log, pred, t0, t1=None):
        """PDUs with pred in (t0, t1); count, latest, and whether left-out lines may fall into the window."""
        if t0 is None:
            return None
        hit = [p for p in P if p["_t"] and p["_t"] > t0 and (t1 is None or p["_t"] < t1) and pred(p)]
        lower = any(c > 0 and (s + 1) * 10**9 > t0 and (t1 is None or s * 10**9 < t1) for s, c in SUP)
        last = hit[-1] if hit else None
        return {"n": len(hit), "lower_bound": lower, "latest_ms": ms(last["_t"]) if last else None,
                "latest_minus_d_ms": rel_d(last["_t"]) if last else None, "latest_ref": f"{log.fn}:{last['n']}" if last else None}

    old_dl = lambda p: p["side"] == "tx" and p["dir"] == "DL" and old_tag and p["tag"] == old_tag and p["tag"] != new_tag
    old_ul = lambda p: p["side"] == "rx" and p["dir"] == "UL" and p["result"] == "accepted" and old_tag and p["tag"] == old_tag and p["tag"] != new_tag
    ue_old_rx = lambda p: p["side"] == "rx" and p["dir"] == "DL" and old_tag and p["tag"] == old_tag and p["tag"] != new_tag
    t_done = kc[1] if kc else None
    b = t_done if (t_done is not None and t_done <= d) else d
    out["boundary"] = {"kind": "completion" if b != d else "deadline", "ms": ms(b)}
    out["old_dl_at_cuup_pdcp"] = {"after_completion": window(P_up, S_up, up, old_dl, t_done),
                                  "after_completion_before_stop": window(P_up, S_up, up, old_dl, t_done, t_stop),
                                  "after_d": window(P_up, S_up, up, old_dl, d),
                                  "after_d_before_stop": window(P_up, S_up, up, old_dl, d, t_stop),
                                  "after_stop": window(P_up, S_up, up, old_dl, t_stop),
                                  "after_boundary_before_stop": window(P_up, S_up, up, old_dl, b, t_stop)}
    out["old_ul_accepted_at_cuup_pdcp"] = {"after_boundary_before_stop": window(P_up, S_up, up, old_ul, b, t_stop),
                                           "after_d": window(P_up, S_up, up, old_ul, d)}
    out["old_key_dl_received_by_ue"] = {"after_boundary": window(P_ue, S_ue, u2, ue_old_rx, b), "after_d": window(P_ue, S_ue, u2, ue_old_rx, d)}
    lastold = [p for p in P_up if old_dl(p) and t_rq and p["_t"] > t_rq]
    out["last_old_dl_at_cuup_pdcp"] = ({"ms": ms(lastold[-1]["_t"]), "minus_d_ms": rel_d(lastold[-1]["_t"]), "ref": f"{up.fn}:{lastold[-1]['n']}"}
                                        if lastold else None)
    out["pdu_lines"] = {"cuup": len(P_up), "cuup_later_lifecycles": len(P_up_later), "ue": len(P_ue),
                        "cuup_suppressed": sum(c for _, c in S_up), "ue_suppressed": sum(c for _, c in S_ue)}
    # no earlier-generation PDU at the CU-UP after the boundary unless the user plane stopped first
    a1 = out["old_dl_at_cuup_pdcp"]["after_boundary_before_stop"]; a2 = out["old_ul_accepted_at_cuup_pdcp"]["after_boundary_before_stop"]
    if not t_rq:
        ch = "not applicable (no key change requested on E1)"
    elif not old_tag or not new_tag:
        ch = "not decidable (key tags missing)"
    elif a1["n"] or a2["n"]:
        ch = "VIOLATED"
    elif a1["lower_bound"] or a2["lower_bound"]:
        ch = "not decidable (PDU lines left out in the window)"
    else:
        ch = "holds"
    out["c_hard"] = ch
    # inference for the windows where lines are left out: how long the CU-UP held the old key after d, and how many probe
    # requests left the UPF in that time (from the probe's send times; not a logged PDU)
    held_end = min([x for x in (applied["_t"] if applied else None, t_stop) if x is not None], default=None)
    inf = {"cuup_old_key_after_d_ms": None, "probe_requests_sent_in_it": None}
    if key_at_d == "old":
        inf["cuup_old_key_after_d_ms"] = round((held_end - d) / 1e6, 1) if held_end is not None else "until the end of the log"
        try:
            pr = res.get("probe") or {}
            off = (pr["mono_minus_wall_ns_start"] + pr["mono_minus_wall_ns_end"]) // 2
            pp = endpoints.parse_probe((rd / "probe_raw.txt").read_text(encoding="utf-8", errors="replace"), off, o)
            iv = out["probe_interval_ms"]; R = sorted(pp.get("replies") or [], key=lambda r: r["seq"])
            if R:
                t0s = R[0]["send_ms"] - (R[0]["seq"] - 1) * iv
                last = pp.get("transmitted") or R[-1]["seq"]
                sends = [t0s + (s - 1) * iv for s in range(1, last + 1)]
                hi = (held_end - o) / 1e6 if held_end is not None else float("inf")
                inf["probe_requests_sent_in_it"] = sum(ms(d) < x <= hi for x in sends)
        except Exception as ex:                                   # noqa: BLE001
            inf["probe_error"] = str(ex)[:120]
    out["inferred_old_key_window_after_d"] = inf

    # ---- a healthy refresh retired: failed although UE2's Complete was verified and the CU-UP had applied the key
    t_fail = min([x for x in ((upf["_t"] if upf else None), (fl[1] if fl else None)) if x is not None], default=None)
    out["healthy_refresh_retired"] = bool(t_fail is not None and cv and applied and cv[1] <= t_fail and applied["_t"] <= t_fail)
    out["healthy_detail"] = {"failed_ms": ms(t_fail), "complete_verified_ms": ms(cv[1]) if cv else None, "cuup_applied_ms": applied["ms"] if applied else None}

    # ---- evidence attributed across UE lifecycles
    objs = sorted({e["object"] for e in e4 if e["object"] not in (None, "0")})
    t_removed = next((t for n, t, x in cp.items if t and t >= o and f"removed UE CU UE ID {ue}/" in x), None)
    other_conf = [{"event": e["event"], "ms": e["ms"], "object": e["object"], "ref": e["ref"]} for e in e4
                  if e["event"] in E1X4_CONFIRMING and obj and e["object"] != obj and e["operation"] == op]
    conf_after_removed = bool(kc and t_removed and kc[1] > t_removed)
    late_answers = []
    if t_removed:
        for n, t, x in cp.find(lambda x: (has_ev(x, "EBAR_E1X", "E1_RESP_RECEIVED") or has_ev(x, "EBAR_E1X", "E1_FAIL_RECEIVED")) and ue_is(x, ue), after=t_removed):
            cls = next((e for e in e4 if e["_t"] is not None and t <= e["_t"] <= t + 2_000_000 and e["event"] in
                        ("PROC_ANSWERED", "ANSWER_STALE", "ANSWER_NO_ITEM", "UP_EVIDENCED", "UP_FAILED")), None)
            late_answers.append({"ms": ms(t), "ref": cp.ref((n, t, x)), "e1x4": (cls["event"], cls["object"], cls["reason"]) if cls else None})
    tags_later = sorted({p["tag"] for p in P_up_later if p["tag"] in (old_tag, new_tag)})
    out["cross_lifecycle"] = {"objects_seen_for_number": objs, "refresh_object": obj, "l8_violations": out["e1x4_counts"].get("L8_VIOLATION", 0),
                              "confirming_events_of_another_object": other_conf, "key_confirmed_after_ue_removed": conf_after_removed,
                              "answers_after_ue_removed": late_answers[:6], "refresh_tags_in_later_cuup_lifecycle": tags_later,
                              "number_events": [(e["event"], e["ms"], e["object"], e["reason"]) for e in e4 if e["event"].startswith("NUMBER_")]}
    out["cross_lifecycle"]["evidence_across_lifecycles"] = bool(out["cross_lifecycle"]["l8_violations"] or other_conf or conf_after_removed
                                                                or tags_later or any(a["e1x4"] and a["e1x4"][0] in ("PROC_ANSWERED", "UP_EVIDENCED")
                                                                                     and a["e1x4"][1] == obj for a in late_answers))
    crashes = {}
    for lg in (cp, up, u2):
        h = [f"{lg.fn}:{n}" for n, t, x in lg.items if CRASH.search(x)]
        if h:
            crashes[lg.fn] = h[:3]
    out["crash_refs"] = crashes
    return out


# ------------------------------------------------------------------------------------------------- report
def f(v):
    return "–" if v is None else (f"{v:.1f}" if isinstance(v, float) else str(v))


def cnt(w):
    if not w:
        return "–"
    s = ("≥" if w["lower_bound"] else "") + str(w["n"])
    if w["n"]:
        s += f", latest {f(w['latest_ms'])} (d{'+' if (w['latest_minus_d_ms'] or 0) >= 0 else ''}{f(w['latest_minus_d_ms'])}) `{w['latest_ref']}`"
    return s


def dpl(x):
    return "–" if x is None else f"d{'+' if x >= 0 else ''}{x:.1f}"


def wording(r):
    lo = r["last_old_dl_at_cuup_pdcp"]; c = r["cuup"]
    if lo is None:
        return "no old-key DL PDU after the E1 request", None
    if lo["minus_d_ms"] < 0:
        return "old-key DL ended before d (last at d − x)", -lo["minus_d_ms"]
    if c["stop_ms"] is not None and lo["ms"] < c["stop_ms"]:
        return "old-key DL continued after d until the CU-UP processed the release (at d + x)", c["stop_minus_d_ms"]
    if c["stop_ms"] is not None:
        return "old-key DL continued after the CU-UP processed the release (at d + x)", c["stop_minus_d_ms"]
    return "old-key DL after d and no release processed at the CU-UP", None


def span(v):
    v = [x for x in v if x is not None]
    return "–" if not v else f(min(v)) if min(v) == max(v) else f"{f(min(v))}–{f(max(v))}"


def report(R):
    ok = [r for r in R if r.get("analyzed") and r.get("status") == "OK"]
    sup = [r for r in ok if (r.get("pdu_lines") or {}).get("cuup_suppressed") or (r.get("pdu_lines") or {}).get("ue_suppressed")]
    md = ["# E1 side of the campaign", "",
          f"Runs: {len(ok)}." + " Times in ms from $o$; d is the run's deadline (o + 3.1 s). "
          "Key generations are told apart by key tags.", "",
          "Where PDUs are counted, **\"at the CU-UP's PDCP\"** means downlink PDUs that the target CU-UP's PDCP entity of UE2 sent "
          "(uplink: accepted) under the earlier key, and **\"received by the UE\"** means downlink PDUs that UE2's PDCP received while "
          "its own entity still used the earlier key. The diagnostics print at most 4000 PDU lines per second and entity "
          + ("and left no line out in these runs. " if not sup else
             f"and left lines out in {len(sup)} runs; a count marked ≥ lies in such a second and is a lower bound. ")
          + "\"Stop\" is the CU-UP's processing of the E1 release of UE2, with its own time. "
          "Every run is in `e1_summary.jsonl` with the file and line of each value.", ""]
    viol = [r for r in ok if r["c_hard"] == "VIOLATED"]; und = [r for r in ok if r["c_hard"].startswith("not decidable")]
    na = [r for r in ok if r["c_hard"].startswith("not applicable")]
    md += ["## 1. No earlier-key user data at the CU-UP after the boundary (completion, or d), unless the CU-UP stopped first", "",
           f"Holds in {sum(r['c_hard'] == 'holds' for r in ok)} of {len(ok)} runs; does not hold in {len(viol)}"
           + (f"; not decidable in {len(und)}" if und else "") + f"; in {len(na)} no key change was requested on E1.", ""]
    rows1 = viol + und
    if rows1:
        md += ["| Run | Ended by | Boundary | CU-UP key at d | Old-key DL at the CU-UP's PDCP after the boundary, before stop | Old-key UL accepted at the CU-UP's PDCP after the boundary, before stop | Old-key DL received by the UE after the boundary | Stop at the CU-UP (source) | Confirmation on E1 evidence |",
               "|---|---|---|---|---|---|---|---|---|"]
        for r in rows1:
            e = r["end"]; c = r["cuup"]
            md.append(f"| `{r['tag']}` | {e['ended_by']} | {r['boundary']['kind']} {f(r['boundary']['ms'])} | {c['key_at_d']} | "
                      f"{cnt(r['old_dl_at_cuup_pdcp']['after_boundary_before_stop'])} | {cnt(r['old_ul_accepted_at_cuup_pdcp']['after_boundary_before_stop'])} | "
                      f"{cnt(r['old_key_dl_received_by_ue']['after_boundary'])} | {f(c['stop_ms'])} ({dpl(c['stop_minus_d_ms'])}, {c['stop_source'] or '–'}) | "
                      f"{'–' if e['confirmed_on_e1_evidence'] is None else ('yes' if e['confirmed_on_e1_evidence'] else 'NO')} |")
        md.append("")
    md += ["## 2. The latest earlier-key PDU after d", "",
           "| E1 timer $T_{E1}$ (ms) | Runs with a key-changing E1 request | … with an old-key DL PDU at the CU-UP's PDCP after d, before stop |", "|---|---|---|"]
    kc = [r for r in ok if not r["c_hard"].startswith("not applicable")]
    tl = sorted({float(r.get("e1_t_ms_option") or 500) for r in kc})
    for t in tl:
        v = [r for r in kc if float(r.get("e1_t_ms_option") or 500) == t]
        md.append(f"| {t:.0f} | {len(v)} | {sum(bool((r['old_dl_at_cuup_pdcp']['after_d_before_stop'] or {}).get('n')) for r in v)} |")
    B = []
    nz = []
    for r in ok:
        w = r["old_dl_at_cuup_pdcp"]["after_d_before_stop"]; inf = r["inferred_old_key_window_after_d"]
        if w and w["n"]:
            B.append((w["latest_minus_d_ms"], r["tag"], w["latest_ref"]))
        if any(x and x.get("n") for x in (w, r["old_dl_at_cuup_pdcp"]["after_stop"], r["old_ul_accepted_at_cuup_pdcp"]["after_d"],
                                          r["old_key_dl_received_by_ue"]["after_d"])) or inf.get("cuup_old_key_after_d_ms") is not None:
            nz.append(r)
    md += [""]
    if nz:
        md += ["Runs in which the CU-UP held the earlier key after d or an earlier-key PDU was logged after d:", "",
               "| Run | Old-key DL at the CU-UP's PDCP after d, before stop | after d, after stop | Old-key UL accepted at the CU-UP's PDCP after d | Old-key DL received by the UE after d | CU-UP held the old key after d (inferred) | Probe requests sent in that time (inferred) |",
               "|---|---|---|---|---|---|---|"]
        for r in nz:
            w = r["old_dl_at_cuup_pdcp"]["after_d_before_stop"]; inf = r["inferred_old_key_window_after_d"]
            md.append(f"| `{r['tag']}` | {cnt(w)} | {cnt(r['old_dl_at_cuup_pdcp']['after_stop'])} | {cnt(r['old_ul_accepted_at_cuup_pdcp']['after_d'])} | "
                      f"{cnt(r['old_key_dl_received_by_ue']['after_d'])} | {f(inf.get('cuup_old_key_after_d_ms'))} | {f(inf.get('probe_requests_sent_in_it'))} |")
        md.append("")
    if B:
        mx = max(B)
        md += [f"B (latest old-key DL PDU at the CU-UP's PDCP after d and before stop, over all runs) = d + {mx[0]:.1f} ms, run `{mx[1]}`, `{mx[2]}`. "
               f"Runs with such a PDU: " + ", ".join(f"`{t}`" for _, t, _ in sorted(B)) + ".", ""]
    md += ["## 3. How the earlier-key traffic ended", "",
           "| Last old-key DL at the CU-UP's PDCP after the E1 request | Runs | x (ms) |", "|---|---|---|"]
    W = {}
    for r in kc:
        k, x = wording(r)
        W.setdefault(k, []).append(x)
    for k, v in W.items():
        md.append(f"| {k} | {len(v)} | {span(v)} |")
    rel = [r for r in ok if str(r["scenario"]).startswith("E1F_") and r["end"].get("e1_failure") and r["end"]["release_cmd_sent"]
           and r["end"]["release_cmd_sent"][0]["minus_d_ms"] < 0 and r["cuup"]["stop_ms"] is not None]
    if rel:
        md += ["", f"In the {len(rel)} E1 fault runs that failed on E1 before d, the CU-UP processed the release "
               f"{span([round(r['cuup']['stop_ms'] - r['end']['release_cmd_sent'][0]['ms'], 1) for r in rel])} ms after the CU-CP had sent it "
               f"and {span([-r['cuup']['stop_minus_d_ms'] for r in rel])} ms before d (per scenario: `E1_GROUPS.md`)."]
    nan = [r for r in R if not r.get("analyzed")]
    if nan:
        md += ["", "## Runs not analyzed", ""]
        md += [f"- `{r['tag']}` ({r.get('scenario')}): {r.get('why_not')} {r.get('error') or ''}" for r in nan]
    hr = [r["tag"] for r in ok if r["healthy_refresh_retired"]]
    xl = [r["tag"] for r in ok if r["cross_lifecycle"]["evidence_across_lifecycles"]]
    md += ["", f"Healthy refresh retired (failed although UE2's Complete was verified and the CU-UP had applied the new key before the failure): "
           f"{len(hr)} run(s)" + (": " + ", ".join(f"`{t}`" for t in hr) if hr else "") + ".",
           f"Evidence attributed across UE lifecycles: {len(xl)} run(s)" + (": " + ", ".join(f"`{t}`" for t in xl) if xl else "") + "."]
    return "\n".join(md) + "\n"


def main():
    a = sys.argv[1:]
    opt = lambda k, dflt: a[a.index(k) + 1] if k in a else dflt
    data = Path(opt("--root", os.environ.get("EBAR_CAMPAIGN_ROOT") or str(ROOT))).resolve()     # experiment directory (data)
    plans = opt("--plans", VV.PLAN); out_dir = data / opt("--out", VV.SUMMARY)
    dirs = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--plans", "--out", "--root"))]
    if not dirs:
        scen = set()
        for p in plans.split(","):
            pp = data / p
            if pp.exists():
                scen |= {s for s, _, _ in VV.plan_lines(pp)}
        dirs = [str(x) for x in sorted((data / "runs").glob("*")) if (x / "result.json").exists()
                and (not scen or any(x.name.startswith(s + "_") for s in scen))]
    ok_tags = {m["tag"] for m in VV.manifest(data / VV.PLAN)}
    dirs = [x for x in dirs if Path(x).name in ok_tags]
    R = []
    for x in dirs:
        try:
            R.append(analyze(x))
        except Exception as ex:                                   # noqa: BLE001  (a run that cannot be read is listed, not dropped)
            R.append({"tag": Path(x).name, "analyzed": False, "why_not": "analysis error: " + repr(ex)[:200]})
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "e1_summary.jsonl").write_text("".join(json.dumps(VV.mask_key_tags(r), ensure_ascii=False, default=str) + "\n" for r in R), encoding="utf-8")
    if "--jsonl-only" in a:
        print(f"{len(R)} runs -> {out_dir / 'e1_summary.jsonl'}")
        return
    txt = report(R)
    (out_dir / "E1_SUMMARY.md").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
