#!/usr/bin/env python3
"""Stack facts that the run logs contain and that the other analysis scripts do not output: failure records per
refresh, E1 requests per handover, UE2's key derivations, Xn handover requests at the target CU, the time of UE2's key
update and the interface protection settings; per run also the F1AP message sequence of UE2's contexts and the instant
at which UE2's DU stopped in the scenarios that pause it (stack_facts.jsonl).

    python -B stack_facts.py [--tags SUBSTRING] [--out-dir DIR]
        --tags     only runs whose tag contains this substring
        --out-dir  where stack_facts.jsonl and STACK_FACTS.md are written (default: ../results)

Reads   ../plan.tsv, ../runs/<tag>/{result.json, staged_fixture.json, *.log.gz}
Writes  <out-dir>/stack_facts.jsonl  one record per run; every value carries the file and line it came from
                                     (`target-cucp:15339` = line 15339 of ebarxn-target-cucp.log.gz; the prefix ebarxn-
                                     is dropped), or the result.json field it was read from
        <out-dir>/STACK_FACTS.md     per fact: scenarios, runs with the expected value / runs checked, exceptions

Times are ms from o (result.json obligation.exposure_ns_t_h, the instant the CU records for sending UE2's Path Switch
Request); all containers share one monotonic clock.  UE2 = the refreshed UE, which arrives by Xn (container ebarxn-ue2,
CU id ue_ids.UE2_target); UE1 = the other UE (container ebarxn-ue, CU id ue_ids.UE1_target).
"""
import argparse, json, re, statistics, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from e2e_summarize import read_log, events, line_ns, ms, first, allof, KV      # read-only use
import campaign_runs as VV

ROOT = HERE.parent
RAW = ROOT / "runs"
CU, CUS, UE1F, UE2F = "ebarxn-target-cucp", "ebarxn-source-cucp", "ebarxn-ue", "ebarxn-ue2"
DUS = ("ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3")
DEFAULT_DU = {"1234": "ebarxn-target-du", "1235": "ebarxn-target-du2", "1236": "ebarxn-target-du3"}
FAIL_SCEN = ("FAILSETTLE", "RESET", "DROPCONF_WC", "DROPCONF_FB")
PAUSE_SCEN = ("FAILSETTLE", "RESET")
MODE_SCEN = ("ED_Q", "WD_Q", "MR_Q", "WC_Q", "ED", "WD", "MR", "WC")
WIN_MS = 5000.0                       # F1AP sequence and key update: [o, o + 5 s]
RRC_TRANSFER = ("ULRRCMessageTransfer", "DLRRCMessageTransfer")
XN_EV = re.compile(r'XNAP_EVENT \{"event":"handover-request","direction":"(\w+)"')
HO_TRIG = re.compile(r"Handover triggered for UE (\d+)/RNTI (\w+) towards cell (\w+)/assoc_id (\d+)")
MKU = re.compile(r"Received masterKeyUpdate \(nextHopChainingCount (\d+)\)")
KDV = re.compile(r"EBAR-H1-UE KEYDERIV .*?received_ncc=(\d+) branch=(\S+)")
SEL = re.compile(r"UE ID (\d+) RNTI \w+\) Selected security algorithms: ciphering (\d+), integrity (\d+)")
CFG = re.compile(r"^\s*(ciphering_algorithms|integrity_algorithms|drb_ciphering|drb_integrity)\s*=\s*(.+?);?\s*$")
UE_SEC = re.compile(r"(Security algorithm|Integrity protection algorithm) is set to (\w+)")
F1_SETUP = re.compile(r"F1 Setup Request from gNB_DU (\d+) \S+ on assoc_id (\d+)")
H1_RECONF = re.compile(r"EBAR-H1 seq=\d+ ue=(\d+) path=(\S+) RRCRECONF_SENT xid=\d+ bytes=(\d+) masterKeyUpdate=(\d) ncc=(\d+) sync=(\S+)")
SC_QUERY = re.compile(r"EBAR_SC event=QUERY_SENT ue=(\d+)")
TS = re.compile(r"^\s*(\d+)\.(\d+)\s")


def short(name):
    return name.replace("ebarxn-", "")


def src(name, line):
    return f"{short(name)}:{line}"


def stamped(lines):
    """(time_ns, line_no, line) of the lines that carry their own time."""
    out = []
    for i, ln in enumerate(lines):
        t = line_ns(ln)
        if t is not None:
            out.append((t, i + 1, ln))
    return out


def rel(t, o):
    return ms(t, o)


# ------------------------------------------------------------------ one run
def extract(tag, man):
    d = RAW / tag
    out = {"tag": tag, "scenario": man.get("scenario"), "label": man.get("label"), "manifest_status": man.get("status"),
           "plan_line": man.get("plan_line")}
    rp = d / "result.json"
    if not rp.exists():
        out.update(counted=False, not_counted_reason="no result.json"); return out
    r = json.loads(rp.read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}
    if "exposure_ns_t_h" not in ob:
        out.update(counted=False, not_counted_reason="the refresh was never offered: " + str(r.get("error"))[:160]); return out
    out["counted"] = man.get("status") == "OK"
    out["not_counted_reason"] = "" if out["counted"] else "status " + str(man.get("status")) + ": " + str(r.get("error"))[:140]
    scen = out["scenario"]
    o = int(ob["exposure_ns_t_h"]); op = str(ob["operation"])
    due = int(ob.get("due_ns") or 0) or None
    ids = r.get("ue_ids") or {}
    ue1 = str(ids.get("UE1_target")); ue2 = str(ids.get("UE2_target")); ue2_src = str(ids.get("UE2_source"))
    obs = float((r.get("timing_ms") or {}).get("observation") or WIN_MS)
    out.update(ue1_cu=ue1, ue2_cu=ue2, ue2_took_ue1_number=(ue1 == ue2), operation=op, observation_ms=obs,
               o_src="result.json:obligation.exposure_ns_t_h", due_ms=rel(due, o) if due else None)
    cul = read_log(d, CU)
    cu = events(cul)
    aft = [e for e in cu if (e["_t"] or 0) >= o]
    dl = [e for e in aft if e["_fam"] == "EBAR_DL" and e.get("operation") == op]
    rrc_sent = first(dl, "RRC_SENT_BOUND"); kc = first(dl, "KEY_CONFIRMED")
    armed = first(dl, "ARMED")
    out["refresh"] = {"reserved": bool(armed), "command_sent": rrc_sent is not None, "key_confirmed": kc is not None,
                      "command_sent_src": src(CU, rrc_sent["_line"]) if rrc_sent else None,
                      "key_confirmed_src": src(CU, kc["_line"]) if kc else None}
    win_end = o + int(WIN_MS * 1e6)
    obs_end = o + int(obs * 1e6)

    # ---------------- failure records per refresh operation --------------------------------------
    fl = [e for e in aft if e["_ev"] == "OBLIGATION_FAILED"]
    mine = [e for e in fl if e.get("operation") == op]
    per_op = Counter(e.get("operation") for e in fl if e.get("operation") != op)
    if scen in FAIL_SCEN:
        expect, cls = 1, "fails by design"
    elif kc is not None:
        expect, cls = 0, "confirmed"
    elif not armed:
        expect, cls = None, "refresh not reserved"
    else:
        expect, cls = None, "reserved, neither confirmed nor failing by design"
    out["failure_records"] = {"class": cls, "refresh_operation": len(mine), "srcs": [src(CU, e["_line"]) for e in mine],
                              "other_operations": dict(per_op), "expected": expect,
                              "as_expected": None if expect is None else len(mine) == expect}

    # ---------------- handovers at the target CU and their E1 requests ----------------------------
    xn_lines = [(line_ns(ln), i + 1, XN_EV.search(ln).group(1)) for i, ln in enumerate(cul) if XN_EV.search(ln)]
    out["xn_handover_requests_target_cu"] = {
        "received": sum(1 for x in xn_lines if x[2] == "rx"), "transmitted": sum(1 for x in xn_lines if x[2] == "tx"),
        "received_srcs": [src(CU, x[1]) for x in xn_lines if x[2] == "rx"],
        "transmitted_srcs": [src(CU, x[1]) for x in xn_lines if x[2] == "tx"],
        "received_ms": [rel(x[0], o) for x in xn_lines if x[2] == "rx"]}
    trig = []
    for i, ln in enumerate(cul):
        m = HO_TRIG.search(ln)
        if m:
            trig.append({"t": line_ns(ln), "line": i + 1, "cu_ue": m.group(1), "rnti": m.group(2), "cell": m.group(3), "assoc": m.group(4)})
    xn_rx = [x[0] for x in xn_lines if x[2] == "rx" and x[0] is not None]
    xn_arrival = None
    for tx in xn_rx:
        h = next((h for h in trig if h["t"] is not None and tx <= h["t"] <= tx + 100_000_000), None)
        if h is not None and h["t"] <= o:
            xn_arrival = h                              # the last incoming Xn handover before o brings UE2
    t_arr = xn_arrival["t"] if xn_arrival else None
    rides = [e for e in dl if e["_ev"] == "ORDINARY_HO_RIDE"]
    e1 = [e for e in cu if e["_fam"] == "EBAR_E1" and e["_ev"] == "HO_E1_REQUEST"]
    hos = []
    for j, h in enumerate(trig):
        t = h["t"]
        if xn_arrival is not None and h is xn_arrival:
            who, kind = "UE2", "Xn handover into the target CU"
        elif h["cu_ue"] == ue2 and t_arr is not None and t >= t_arr:
            who = "UE2"
            carry = any(t <= e["_t"] <= t + 20_000_000 for e in rides)
            kind = "UE2 handover carrying the refresh" if carry else "UE2 handover without the refresh"
        elif h["cu_ue"] == ue1 and not (ue1 == ue2 and t_arr is not None and t >= t_arr):
            who, kind = "UE1", "UE1 handover"
        else:
            who, kind = "other", f"handover of CU UE {h['cu_ue']}"
        phase = "before o" if t < o else ("observation" if t <= obs_end else "after the observation (admission probe)")
        if who != "UE2" and phase.startswith("after"):
            kind = "admission probe handover"
        nxt_t = next((x["t"] for x in trig[j + 1:] if x["cu_ue"] == h["cu_ue"]), None)
        lim = min(x for x in (nxt_t, t + 2_000_000_000) if x is not None)
        rq = [e for e in e1 if e.get("ue") == h["cu_ue"] and t <= (e["_t"] or 0) < lim]
        hos.append({"who": who, "kind": kind, "phase": phase, "ms": rel(t, o), "cu_ue": h["cu_ue"], "target_cell": h["cell"],
                    "src": src(CU, h["line"]), "e1_request_lines": len(rq), "requests": sum(int(e.get("requests") or 0) for e in rq),
                    "key_change": [e.get("key_change") for e in rq], "e1_srcs": [src(CU, e["_line"]) for e in rq]})
    out["handovers"] = hos

    # ---------------- UE2's key updates and derivations ------------------------------------------
    u2 = read_log(d, UE2F)
    ku = []
    for i, ln in enumerate(u2):
        m = MKU.search(ln)
        if m:
            # the KEYDERIV line follows within a few lines (other threads' lines can come in between); the next
            # masterKeyUpdate ends the search
            kd = None
            for k in range(i + 1, min(i + 40, len(u2))):
                if MKU.search(u2[k]):
                    break
                mm = KDV.search(u2[k])
                if mm:
                    kd = (k + 1, mm.group(1), mm.group(2)); break
            ku.append({"t": line_ns(ln), "ms": rel(line_ns(ln), o), "ncc": m.group(1), "src": src(UE2F, i + 1),
                       "derivation": kd[2] if kd else None, "received_ncc": kd[1] if kd else None,
                       "derivation_src": src(UE2F, kd[0]) if kd else None})
    before = [k for k in ku if k["t"] is not None and k["t"] <= o]
    after = [k for k in ku if k["t"] is not None and o < k["t"] <= win_end]
    strip = lambda k: {x: k[x] for x in k if x != "t"}
    out["ue2_key_derivation"] = {"xn_handover": strip(before[-1]) if before else None, "updates_before_o": len(before),
                                 "after_o": [strip(k) for k in after]}
    ncc2 = next((k for k in after if k["ncc"] == "2"), None)
    rj = [x for x in ((r.get("endpoints") or {}).get("E1_ue_key_updates") or []) if x.get("ncc") == "2" and (x.get("ms") or 0) > 0]
    out["ue2_key_update"] = {"ms": ncc2["ms"] if ncc2 else None, "src": ncc2["src"] if ncc2 else None,
                             "result_json_ms": rj[0]["ms"] if rj else None,
                             "result_json_src": "result.json:endpoints.E1_ue_key_updates" if rj else None}

    # ---------------- interface protection ------------------------------------------------------
    sec = {"target_cu_config": {}, "source_cu_config": {}}
    for name, key in ((CU, "target_cu_config"), (CUS, "source_cu_config")):
        for i, ln in enumerate(read_log(d, name)):
            m = CFG.match(ln)
            if m and m.group(1) not in sec[key]:
                sec[key][m.group(1)] = {"value": m.group(2).strip().rstrip(";").strip(), "src": src(name, i + 1)}
    sel_t = [(line_ns(ln), i + 1, SEL.search(ln)) for i, ln in enumerate(cul) if SEL.search(ln)]
    sel_t = [x for x in sel_t if x[2].group(1) == ue2 and t_arr is not None and x[0] is not None and x[0] <= t_arr]
    sec["target_cu_selected_for_ue2"] = ({"ciphering": "NEA" + sel_t[-1][2].group(2), "integrity": "NIA" + sel_t[-1][2].group(3),
                                          "src": src(CU, sel_t[-1][1])} if sel_t else None)
    cs = read_log(d, CUS)
    sel_s = [(i + 1, SEL.search(ln)) for i, ln in enumerate(cs) if SEL.search(ln) and SEL.search(ln).group(1) == ue2_src]
    sec["source_cu_selected_for_ue2"] = ({"ciphering": "NEA" + sel_s[-1][1].group(2), "integrity": "NIA" + sel_s[-1][1].group(3),
                                          "src": src(CUS, sel_s[-1][0])} if sel_s else None)
    us = {}
    for i, ln in enumerate(u2):
        m = UE_SEC.search(ln)
        if m:
            us["ciphering" if m.group(1).startswith("Security") else "integrity"] = {"value": m.group(2), "src": src(UE2F, i + 1)}
    sec["ue2_security_mode"] = us or None
    di = sec["target_cu_config"].get("drb_integrity")
    sec["user_plane_integrity"] = None if not di else ("off" if di["value"].strip('"').lower() == "no" else "on")
    fx = d / "staged_fixture.json"
    sec["staged_fixture_files"] = sorted(json.loads(fx.read_text(encoding="utf-8")).keys()) if fx.exists() else None
    out["security"] = sec

    # ---------------- F1AP message sequence of UE2's contexts (modes) ------------------------------
    if scen in MODE_SCEN:
        out["f1_sequence"] = f1_sequence(d, cul, o, ue1, ue2, win_end)

    # ---------------- the instant at which UE2's DU stopped (FAILSETTLE, RESET) -------------------
    if scen in PAUSE_SCEN:
        out["du_stop"] = du_stop(d, r, o, due)
    return out


def f1_sequence(d, cul, o, ue1, ue2, win_end):
    """UE2's F1AP messages in [o, o + 5 s], from the senders' EBAR_F1_COST event=SCTP_ENQUEUE lines (rc=0)."""
    gid_assoc = []                                  # (time, assoc, gnb_du_id) from the CU's F1 Setup lines
    for i, ln in enumerate(cul):
        m = F1_SETUP.search(ln)
        if m:
            gid_assoc.append((line_ns(ln) or 0, m.group(2), m.group(1)))
    du_file = dict(DEFAULT_DU)
    for n in DUS:
        g = next((f.get("gnb_du_id") for f in events(read_log(d, n)) if f.get("gnb_du_id")), None)
        if g:
            du_file[g] = n

    def file_of_assoc(assoc, t):
        g = [x for x in gid_assoc if x[1] == assoc and x[0] <= t]
        return du_file.get(g[-1][2]) if g else None

    rows = []; rc_bad = 0
    for n in (CU,) + DUS:
        for i, ln in enumerate(cul if n == CU else read_log(d, n)):
            if "EBAR_F1_COST event=SCTP_ENQUEUE" not in ln:
                continue
            f = dict(KV.findall(ln))
            if f.get("cu") != ue2:
                continue
            t = int(f.get("t_ns") or 0) or line_ns(ln)
            if f.get("rc") != "0":
                rc_bad += o <= t <= win_end; continue
            side = "CU→DU" if n == CU else "DU→CU"
            dfile = file_of_assoc(f.get("assoc"), t) if n == CU else n
            rows.append({"t": t, "side": side, "message": f.get("message"), "caller": f.get("caller"), "du_file": dfile,
                         "du_ue": f.get("du"), "bytes": int(f.get("bytes") or 0), "src": src(n, i + 1), "_line": i})
    rows.sort(key=lambda x: x["t"])
    pre = [x for x in rows if x["t"] < o]
    serving = None
    if pre:
        last = [x for x in pre if x["du_ue"] not in (None, "-1")]
        if last:
            serving = (last[-1]["du_file"], last[-1]["du_ue"])
    # RRC content where the CU names it: RRCReconfiguration sent (EBAR-H1 RRCRECONF_SENT), DU configuration query
    # (EBAR_SC QUERY_SENT), RRCReconfigurationComplete received
    h1 = [(line_ns(ln), i + 1, m) for i, ln in enumerate(cul) for m in [H1_RECONF.search(ln)] if m and m.group(1) == ue2]
    qs = [(line_ns(ln), i + 1) for i, ln in enumerate(cul) for m in [SC_QUERY.search(ln)] if m and m.group(1) == ue2]
    cpl = [(line_ns(ln), i + 1) for i, ln in enumerate(cul) if "Received RRCReconfigurationComplete" in ln and f"UE ID {ue2} RNTI" in ln]
    used = set()
    items = []
    for x in rows:
        if not (o <= x["t"] <= win_end):
            continue
        ctx = ("context at o" if serving and (x["du_file"], x["du_ue"]) == serving else "new context")
        rrc = None
        if x["side"] == "CU→DU":
            # (the CU writes RRCRECONF_SENT just before or just after queuing the message: up to 5 ms before, 1 ms after)
            h = next((h for h in h1 if h[0] is not None and x["t"] - 5_000_000 <= h[0] <= x["t"] + 1_000_000 and ("h1", h[1]) not in used), None)
            q = next((q for q in qs if q[0] is not None and x["t"] - 5_000_000 <= q[0] <= x["t"] and ("q", q[1]) not in used), None)
            if h:
                used.add(("h1", h[1]))
                rrc = {"content": f"RRCReconfiguration ({h[2].group(3)} bytes, masterKeyUpdate={h[2].group(4)}, ncc={h[2].group(5)}, "
                                  f"sync={h[2].group(6)}, path={h[2].group(2)})", "src": src(CU, h[1])}
            elif q:
                used.add(("q", q[1]))
                rrc = {"content": "DU configuration query (EBAR_SC QUERY_SENT)", "src": src(CU, q[1])}
        elif x["message"] == "ULRRCMessageTransfer":
            c = next((c for c in cpl if c[0] is not None and x["t"] <= c[0] <= x["t"] + 20_000_000 and ("c", c[1]) not in used), None)
            if c:
                used.add(("c", c[1]))
                rrc = {"content": "RRCReconfigurationComplete", "src": src(CU, c[1])}
        items.append({"ms": rel(x["t"], o), "side": x["side"], "message": x["message"], "caller": x["caller"],
                      "du": short(x["du_file"]) if x["du_file"] else None, "context": ctx, "du_ue": x["du_ue"],
                      "bytes": x["bytes"], "src": x["src"], "rrc": rrc})
    return {"window_ms": [0, WIN_MS], "serving_context_at_o": {"du": short(serving[0]) if serving and serving[0] else None,
                                                               "du_ue": serving[1] if serving else None},
            "items": items, "rc_nonzero_in_window": rc_bad,
            "before_o_last_50ms": [{"ms": rel(x["t"], o), "side": x["side"], "message": x["message"], "bytes": x["bytes"], "src": x["src"]}
                                   for x in pre if x["t"] >= o - 50_000_000],
            "ue_number_shared_with_ue1": ue1 == ue2}


def du_stop(d, r, o, due):
    """Last log line of the paused DU before the driver's pause command returned, and the first line after it."""
    p = r.get("du_pause") or {}
    res = {"driver_target_in_ms_after_due": 40.0, "driver_target_src": "driver/e2e_driver.py (sleep_until(due + 40 ms))"}
    if not p.get("mono_ns"):
        res["note"] = "no du_pause in result.json"; return res
    tp = int(p["mono_ns"])
    name = (p.get("argv") or [None])[-1] or "ebarxn-target-du"
    res.update(du=short(name), pause_returned={"ms": rel(tp, o), "after_due_ms": rel(tp, due), "src": "result.json:du_pause.mono_ns"},
               pause_recorded_ms_after_due={"value": p.get("ms_after_due"), "src": "result.json:du_pause.ms_after_due"})
    for k, lab in (("du_unpause", "unpause_returned"), ("du_kill", "kill_returned"), ("du_start", "start_returned")):
        x = r.get(k)
        if isinstance(x, dict) and x.get("mono_ns"):
            res[lab] = {"ms": rel(int(x["mono_ns"]), o), "after_due_ms": rel(int(x["mono_ns"]), due), "src": f"result.json:{k}.mono_ns"}

    def what(ln):
        if "EBAR_F1_COST" in ln:
            k = dict(KV.findall(ln))
            return f"F1AP {k.get('message')} queued ({k.get('caller')}, cu={k.get('cu')})"
        m = re.search(r"(EBAR_[A-Z0-9_]+) event=(\w+)", ln)
        if m:
            k = dict(KV.findall(ln))
            return f"{m.group(1)} event={m.group(2)}" + (f" du_ue={k['du_ue']}" if "du_ue" in k else "")
        return re.sub(r"\s+", " ", TS.sub("", ln))[:110]

    def around(fname):
        st = stamped(read_log(d, fname))
        b = [x for x in st if x[0] <= tp]; a = [x for x in st if x[0] > tp]
        f = lambda x: None if x is None else {"ms": rel(x[0], o), "after_due_ms": rel(x[0], due), "src": src(fname, x[1]),
                                              "text": what(x[2])}
        lb = b[-1] if b else None; fa = a[0] if a else None
        return {"last_before_pause_returned": f(lb), "first_after": f(fa),
                "gap_ms": round((fa[0] - lb[0]) / 1e6, 1) if lb and fa else None}
    res["du_log"] = around(name)
    res["ue2_log"] = around(UE2F)
    return res


# ------------------------------------------------------------------ report helpers
def g(rec, path, default=None):
    cur = rec
    for p in path.split("."):
        cur = cur.get(p) if isinstance(cur, dict) else None
        if cur is None:
            return default
    return cur


def rng(vals, unit=" ms"):
    v = [x for x in vals if isinstance(x, (int, float))]
    if not v:
        return "–"
    md = statistics.median(v)
    return f"{round(md, 1)}{unit} (n=1)" if len(v) == 1 else f"median {round(md, 1)}{unit}, range {round(min(v), 1)}–{round(max(v), 1)}{unit}, n={len(v)}"


def scen_order(rs):
    return sorted({r["scenario"] for r in rs})


def seq_key(it, with_transfers=True):
    if not with_transfers and it["message"] in RRC_TRANSFER:
        return None
    return f"{it['side']} {it['message']} [{it['du']}, {it['context']}]"


def compare(runs, with_transfers):
    seqs = {r["tag"]: tuple(k for k in (seq_key(it, with_transfers) for it in r["f1_sequence"]["items"]) if k) for r in runs}
    c = Counter(seqs.values())
    canon, n = c.most_common(1)[0]
    diff = []
    for tag, s in seqs.items():
        if s != canon:
            k = next((i for i, (a, b) in enumerate(zip(s, canon)) if a != b), min(len(s), len(canon)))
            diff.append((tag, len(s), len(canon), k + 1, s[k] if k < len(s) else "(ends)", canon[k] if k < len(canon) else "(ends)"))
    return canon, n, diff


# ------------------------------------------------------------------ report
def report(recs, tags):
    cnt = [r for r in recs if r.get("counted")]
    md = ["# Stack facts", "",
          (f"{len(cnt)} runs{' (tags containing ' + tags + ')' if tags else ''}.") + " Per scenario: " + ", ".join(f"{s} {sum(1 for r in cnt if r['scenario'] == s)}" for s in scen_order(cnt)) + ".", "",
          "Times in ms from o (the instant the CU records for sending UE2's Path Switch Request). UE2 = the refreshed UE (arrives by Xn), "
          "UE1 = the other UE. Every value is in `stack_facts.jsonl` with the file:line it came from.", ""]

    # 1 failure records
    md += ["## 1. Failure records per refresh", "",
           "CU `EBAR_DL event=OBLIGATION_FAILED` lines after o with the refresh's `operation=`. Expected: exactly one in the scenarios whose "
           "refresh fails by design (FAILSETTLE, RESET, DROPCONF_WC, DROPCONF_FB), none in runs whose key is confirmed.", "",
           "| Scenario | Class | Runs with the expected count / runs | Records per run | Records of other operations |", "|---|---|---|---|---|"]
    exc = []
    for s in scen_order(cnt):
        rs = [r for r in cnt if r["scenario"] == s]
        for cls in sorted({r["failure_records"]["class"] for r in rs}):
            rc = [r for r in rs if r["failure_records"]["class"] == cls]
            chk = [r for r in rc if r["failure_records"]["expected"] is not None]
            ok = sum(1 for r in chk if r["failure_records"]["as_expected"])
            per = Counter(r["failure_records"]["refresh_operation"] for r in rc)
            oth = sum(sum(r["failure_records"]["other_operations"].values()) for r in rc)
            md.append(f"| {s} | {cls} | {f'{ok} / {len(chk)}' if chk else 'no expectation'} | "
                      + "; ".join(f"{k}: {v} runs" for k, v in sorted(per.items())) + f" | {oth} |")
            exc += [f"`{r['tag']}`: {r['failure_records']['refresh_operation']} records (expected {r['failure_records']['expected']}) "
                    f"{', '.join(r['failure_records']['srcs'])}" for r in chk if not r["failure_records"]["as_expected"]]
    md += ["", "Exceptions: " + ("; ".join(exc) if exc else "none."), ""]

    # 2 E1 requests per handover
    md += ["## 2. E1 requests per handover", "",
           "Each `Handover triggered for UE n/…` line of the target CU, with the CU's `EBAR_E1 event=HO_E1_REQUEST ue=n requests=… key_change=…` "
           "lines between it and the UE's next handover (at most 2 s). A UE2 handover carries the refresh when the CU logs "
           "`ORDINARY_HO_RIDE` for the refresh within 20 ms of the trigger. The incoming Xn handover is identified by the "
           "`XNAP_EVENT handover-request rx` line that precedes its trigger.", "",
           "| Kind | Phase | Handovers | With one request line and requests=1 | key_change |", "|---|---|---|---|---|"]
    hk = {}
    for r in cnt:
        for h in r["handovers"]:
            hk.setdefault((h["kind"], h["phase"]), []).append((r, h))
    exc = []
    for (k, ph), v in sorted(hk.items()):
        one = sum(1 for _, h in v if h["e1_request_lines"] == 1 and h["requests"] == 1)
        kcd = Counter(",".join(h["key_change"]) or "no line" for _, h in v)
        md.append(f"| {k} | {ph} | {len(v)} (runs: {len({r['tag'] for r, _ in v})}) | {one} of {len(v)} | "
                  + "; ".join(f"{a}: {b}" for a, b in sorted(kcd.items())) + " |")
        if k != "Xn handover into the target CU":
            exp_kc = "1" if k == "UE2 handover carrying the refresh" else "0"
            exc += [f"`{r['tag']}` {k} at {h['ms']} ms ({h['src']}): {h['e1_request_lines']} lines, requests={h['requests']}, "
                    f"key_change={h['key_change']}" for r, h in v if not (h["e1_request_lines"] == 1 and h["requests"] == 1 and h["key_change"] == [exp_kc])]
    md += ["", "Per scenario (handovers in the observation window, kind: count):", ""]
    for s in scen_order(cnt):
        c = Counter(h["kind"] for r in cnt if r["scenario"] == s for h in r["handovers"] if h["phase"] == "observation")
        md.append(f"- {s}: " + ("; ".join(f"{a}: {b}" for a, b in sorted(c.items())) or "none"))
    md += ["", "Exceptions (intra-CU handovers without exactly one request line with requests=1 and key_change 1 for the handover carrying "
           "the refresh, 0 otherwise): " + ("; ".join(exc) if exc else "none."), ""]

    # 3 key derivations
    md += ["## 3. UE2's key derivations: Xn handover and refresh", "",
           "UE2 log: `Received masterKeyUpdate (nextHopChainingCount n)` and the following `EBAR-H1-UE KEYDERIV … received_ncc=n branch=…`. "
           "Xn handover = the last update before o; refresh = the updates in (o, o+5 s]. Expected: Xn handover NCC 0, horizontal; "
           "refresh NCC 2, `vertical_after_nh_sync`.", "",
           "| Scenario | Xn handover NCC 0 horizontal / runs | Runs with a key update after o | Of these, first update NCC 2 vertical_after_nh_sync | Updates after o per run |",
           "|---|---|---|---|---|"]
    exc = []
    for s in scen_order(cnt):
        rs = [r for r in cnt if r["scenario"] == s]
        xok = sum(1 for r in rs if g(r, "ue2_key_derivation.xn_handover.ncc") == "0" and g(r, "ue2_key_derivation.xn_handover.derivation") == "horizontal")
        wa = [r for r in rs if r["ue2_key_derivation"]["after_o"]]
        vok = sum(1 for r in wa if r["ue2_key_derivation"]["after_o"][0]["ncc"] == "2"
                  and r["ue2_key_derivation"]["after_o"][0]["derivation"] == "vertical_after_nh_sync")
        nup = Counter(len(r["ue2_key_derivation"]["after_o"]) for r in rs)
        md.append(f"| {s} | {xok} / {len(rs)} | {len(wa)} | {vok} / {len(wa)} | " + "; ".join(f"{a}: {b} runs" for a, b in sorted(nup.items())) + " |")
        for r in rs:
            x = r["ue2_key_derivation"]["xn_handover"]
            if not (x and x["ncc"] == "0" and x["derivation"] == "horizontal"):
                exc.append(f"`{r['tag']}` Xn handover: {x}")
            a = r["ue2_key_derivation"]["after_o"]
            if a and not (a[0]["ncc"] == "2" and a[0]["derivation"] == "vertical_after_nh_sync"):
                exc.append(f"`{r['tag']}` first update after o: NCC {a[0]['ncc']} {a[0]['derivation']} ({a[0]['src']})")
            if len(a) > 1:
                exc.append(f"`{r['tag']}` {len(a)} updates after o: " + ", ".join(f"NCC {k['ncc']} {k['derivation']} at {k['ms']} ms ({k['src']})" for k in a))
    md += ["", "Exceptions: " + ("; ".join(exc) if exc else "none."), ""]

    # 4 Xn handover requests
    md += ["## 4. Xn handover requests at the target CU", "",
           "Target CU log, `XNAP_EVENT {\"event\":\"handover-request\",\"direction\":…}`. Expected: none transmitted; the request that "
           "brings UE2 is received.", "",
           "| Scenario | Runs with none transmitted / runs | Received per run |", "|---|---|---|"]
    exc = []
    for s in scen_order(cnt):
        rs = [r for r in cnt if r["scenario"] == s]
        ok = sum(1 for r in rs if r["xn_handover_requests_target_cu"]["transmitted"] == 0)
        rx = Counter(r["xn_handover_requests_target_cu"]["received"] for r in rs)
        md.append(f"| {s} | {ok} / {len(rs)} | " + "; ".join(f"{a}: {b} runs" for a, b in sorted(rx.items())) + " |")
        exc += [f"`{r['tag']}` transmitted at {', '.join(r['xn_handover_requests_target_cu']['transmitted_srcs'])}"
                for r in rs if r["xn_handover_requests_target_cu"]["transmitted"]]
    md += ["", "Exceptions: " + ("; ".join(exc) if exc else "none."), ""]

    # 5 key update time
    md += ["## 5. Time of UE2's key update after o", "",
           "First `Received masterKeyUpdate (nextHopChainingCount 2)` in UE2's log in (o, o+5 s], in runs where the CU sent the refresh's "
           "command (`RRC_SENT_BOUND`). The driver's own reading (`result.json` endpoints.E1_ue_key_updates) is compared.", "",
           "| Scenario | Runs with the update / runs with the command sent | Key update at UE2 | Runs where the driver's reading differs by > 0.1 ms |",
           "|---|---|---|---|"]
    exc = []
    for s in scen_order(cnt):
        rs = [r for r in cnt if r["scenario"] == s and r["refresh"]["command_sent"]]
        if not rs:
            continue
        have = [r for r in rs if r["ue2_key_update"]["ms"] is not None]
        dif = [r for r in have if r["ue2_key_update"]["result_json_ms"] is None or abs(r["ue2_key_update"]["ms"] - r["ue2_key_update"]["result_json_ms"]) > 0.1]
        md.append(f"| {s} | {len(have)} / {len(rs)} | {rng([r['ue2_key_update']['ms'] for r in have])} | {len(dif)} |")
        exc += [f"`{r['tag']}`: no NCC 2 update in UE2's log after o" for r in rs if r["ue2_key_update"]["ms"] is None]
        exc += [f"`{r['tag']}`: log {r['ue2_key_update']['ms']} ms, result.json {r['ue2_key_update']['result_json_ms']} ms" for r in dif]
    md += ["", "Per run with its log line: `stack_facts.jsonl` (`ue2_key_update`).", "",
           "Exceptions: " + ("; ".join(exc) if exc else "none."), ""]

    # 6 interface protection
    md += ["## 6. Interface protection", "",
           "From the configuration that each CU prints at start-up (`ciphering_algorithms`, `integrity_algorithms`, `drb_ciphering`, "
           "`drb_integrity`), the CUs' `Selected security algorithms` lines for UE2 (source CU at attach, target CU at the Xn handover) and "
           "UE2's `Security algorithm is set to` / `Integrity protection algorithm is set to` lines. `drb_integrity = \"no\"` means "
           "user-plane (DRB) integrity protection is off. `staged_fixture.json` lists the fixture files the run used; it holds no security setting.", ""]
    vals = Counter()
    for r in cnt:
        s = r["security"]
        vals[(
            "; ".join(f"{k}={v['value']}" for k, v in sorted(s["target_cu_config"].items())),
            "; ".join(f"{k}={v['value']}" for k, v in sorted(s["source_cu_config"].items())),
            f"{g(s, 'source_cu_selected_for_ue2.ciphering')}/{g(s, 'source_cu_selected_for_ue2.integrity')}",
            f"{g(s, 'target_cu_selected_for_ue2.ciphering')}/{g(s, 'target_cu_selected_for_ue2.integrity')}",
            f"{g(s, 'ue2_security_mode.ciphering.value')}/{g(s, 'ue2_security_mode.integrity.value')}",
            str(s.get("user_plane_integrity")))] += 1
    md += ["| Target CU configuration | Source CU configuration | Source CU selected for UE2 | Target CU selected for UE2 | UE2 set | User-plane integrity | Runs |",
           "|---|---|---|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} | {e} | {f} | {n} |" for (a, b, c, d, e, f), n in vals.most_common()]
    ex = next((r for r in cnt), None)
    if ex:
        s = ex["security"]
        md += ["", f"Sources in `{ex['tag']}`: " + ", ".join(f"{k} {v['src']}" for k, v in sorted(s["target_cu_config"].items()))
               + f"; target CU selection {g(s, 'target_cu_selected_for_ue2.src')}; source CU selection {g(s, 'source_cu_selected_for_ue2.src')}; "
               f"UE2 {g(s, 'ue2_security_mode.ciphering.src')}, {g(s, 'ue2_security_mode.integrity.src')}."]
    md.append("")

    if md[-1] == "":
        md.pop()                                      # the last section ends the file
    return md


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", default=None)
    ap.add_argument("--out-dir", default=str(ROOT / VV.SUMMARY))
    a = ap.parse_args()
    man = VV.manifest(ROOT / VV.PLAN)
    sel = [m for m in man if a.tags is None or a.tags in m["tag"]]
    recs = []
    for m in sel:
        try:
            recs.append(extract(m["tag"], m))
        except Exception as ex:                       # a run that cannot be read is listed, not dropped silently
            recs.append({"tag": m["tag"], "scenario": m.get("scenario"), "label": m.get("label"), "counted": False,
                         "not_counted_reason": "extraction error: %s: %s" % (type(ex).__name__, str(ex)[:160])})
    recs = [r for r in recs if r.get("counted")]
    od = Path(a.out_dir); od.mkdir(parents=True, exist_ok=True)
    (od / "stack_facts.jsonl").write_text("\n".join(json.dumps(VV.public(r), ensure_ascii=False) for r in recs) + "\n", encoding="utf-8")
    (od / "STACK_FACTS.md").write_text("\n".join(report(recs, a.tags)) + "\n", encoding="utf-8")
    print(f"{len(recs)} runs read, {sum(1 for r in recs if r.get('counted'))} counted -> {od / 'stack_facts.jsonl'}, {od / 'STACK_FACTS.md'}")


if __name__ == "__main__":
    main()
