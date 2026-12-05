#!/usr/bin/env python3
"""The check of each run of the groups of experiments/stack_reest, stack_du_release, stack_xn and stack_reoffer
against the outcome its scenario is designed to produce (testbed/oai/SCENARIOS.md).

    python -B run_check.py DIRECTORY [DIRECTORY ...]      (DIRECTORY: stack_reest, stack_du_release, stack_xn,
                                                           stack_reoffer; Python 3.10 or later, standard library)

Reads experiments/<DIRECTORY>/plan.tsv and runs/<run id>/ (result.json; the target CU-CP, source CU-CP and UE2 logs)
and writes experiments/<DIRECTORY>/results/RUN_CHECK.txt: one line per run, `<run id>: <word> <facts>`, the word one
of PASS, RECORD (RE_NEAR, whose branch the test bed does not control: the facts only), MISMATCH.  The rules:

 1. The release toward the previous source of this arrival: our CU's XnAP UE Context Release (tx) with the Xn UE
    identifiers (source_xn_id, target_xn_id) of UE2's arrival (the Handover Request rx), our CU's release trigger
    naming UE2's CU UE id, within RELEASE_AT_ARRIVAL_MS of o; at the previous source the release received with the
    same identifiers, its cleanup naming UE2's source UE id, and that UE context removed.
 2. A scenario that expects a key confirmed by d: the record of the operation in question (the refresh's, or the
    second offer's) confirmed by d.  The re-establishment cells: UE2's task requalified, the executor that
    authorized it and the key of that operation before d.
 3. No driver error after the set-up instant and no driver time-out; an error of the endpoint table only in the two
    scenarios in which UE2 leaves our CU by design (XNT_TAKEN, XNT_NO_ARRIVAL).
 4. The controls are judged from their definition (CONTROLS, C1 below): a control that behaves like the evaluated
    build is a MISMATCH.
 Every run: UE2's key derivations from the NH of the arrival.  The arrival's NH is our CU's XNAP_SECURITY
    post_pathswitch_fresh_material_tag line (accepted, local_ue_id = UE2's CU id, the arrival's Xn ids); its `ncc` is
    the arrival's NCC.  Counted: UE2's `EBAR-H1-UE KEYDERIV` lines after that instant with branch=vertical_after_nh_sync
    and received_ncc = that NCC.  More than one is a MISMATCH in any scenario; the expected count (EXPECT_DERIV) is
    checked where the scenario fixes it.
 XNT_NO_ARRIVAL: after the commit point nothing is authorized again (one authorization of the task) and the task is
    retired: OBLIGATION_FAILED, then `EBAR_R event=RETIRE_REQUESTED` of UE2's operation.
 The refusal scenarios: the Handover Request of UE2 is the first one our CU sends after the RRC thread's dequeue of
    UE2's Xn trigger; the refusal must fall in the scenario's window (before the planned start S; or after S + J and
    not after the last authorization instant), and the re-arm must keep S or install a later start accordingly.
"""
import gzip, json, os, re, sys
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]
DIRECTORIES = ("stack_reest", "stack_du_release", "stack_xn", "stack_reoffer")
RELEASE_AT_ARRIVAL_MS = 150      # the Path Switch Acknowledge comes within tens of ms of o
B = {   # scenario: (events that must appear, events that must not appear)
    'XNT_TAKEN': (['OPPORTUNITY_AUTHORIZED', 'XN_HO_RIDE', 'DERIVATION_PAIR_STORED', 'XN_COMMAND_DISPATCHED', 'KEY_CONFIRMED', 'XN_SETTLED'],
                  ['FALLBACK_AUTHORIZED', 'OBLIGATION_FAILED', 'XN_REARMED']),
    'XNT_REFUSED_EARLY': (['XN_REARMED', 'FALLBACK_AUTHORIZED', 'KEY_CONFIRMED'], ['XN_COMMAND_DISPATCHED', 'OBLIGATION_FAILED']),
    'XNT_REFUSED_LATE': (['XN_REARMED', 'FALLBACK_AUTHORIZED', 'KEY_CONFIRMED'], ['XN_COMMAND_DISPATCHED', 'OBLIGATION_FAILED', 'XN_REARM_REFUSED']),
    'XNT_NO_ARRIVAL': (['XN_COMMAND_DISPATCHED', 'OBLIGATION_FAILED'], ['KEY_CONFIRMED', 'XN_REARMED', 'FALLBACK_AUTHORIZED']),
    'XNT_SAME_CELL': (['XN_REARMED', 'DERIVATION_PAIR_REFUSED', 'FALLBACK_AUTHORIZED', 'KEY_CONFIRMED'], ['XN_COMMAND_DISPATCHED', 'OBLIGATION_FAILED']),
    'XNT_TAKEN_C0': (['XN_HO_NOT_VERTICAL', 'FALLBACK_AUTHORIZED', 'KEY_CONFIRMED'], ['XN_COMMAND_DISPATCHED', 'XN_HO_RIDE']),
    'ARMFAIL_REOFFER': (['TEST_DISPATCH_HELD', 'OBLIGATION_FAILED', 'UNAUTHORIZED_FAILURE_COLLECTED', 'ORDINARY_BOOKED', 'KEY_CONFIRMED'],
                        ['SOURCE_RELEASE_DEFERRED']),
}
RECORD_ONLY = ('RE_NEAR',)
AUTHS = ('OPPORTUNITY_AUTHORIZED', 'FALLBACK_AUTHORIZED')
# ARMFAIL_REOFFER_CTRL (OAI_EBAR_ARMED_FAILURE_FREE=0): the failed record is kept: no collection, UE2's own request
# refused with reason=material_locked (not booked), the second offer not accepted, no key.
CONTROLS = {
    'ARMFAIL_REOFFER_CTRL': (['TEST_DISPATCH_HELD', 'OBLIGATION_FAILED'],
                             ['UNAUTHORIZED_FAILURE_COLLECTED', 'ORDINARY_BOOKED', 'KEY_CONFIRMED']),
}
# XNT_REFUSED_EARLY_C1 (takeover off, vertical derivation on): a refused preparation fails the task with its
# authorization: the task failed, no key, none of the takeover's records.
TAKEOVER_RECORDS = ['DERIVATION_PAIR_STORED', 'XN_COMMAND_DISPATCHED', 'XN_SETTLED', 'XN_REARMED']
C1 = {'XNT_REFUSED_EARLY_C1': (['OBLIGATION_FAILED'], TAKEOVER_RECORDS + ['KEY_CONFIRMED'])}
# expected number of UE2's derivations from the arrival's NH: 1 wherever a key is confirmed; XNT_NO_ARRIVAL 1 (UE2
# applies the ignored command's masterKeyUpdate: OAI_EBAR_UE_IGNORE_HO_NTH drops only the reconfigurationWithSync);
# ARMFAIL_REOFFER_CTRL 0 (no key).
EXPECT_DERIV = {'XNT_NO_ARRIVAL': 1, 'ARMFAIL_REOFFER_CTRL': 0}
UE2_LEAVES = ('XNT_TAKEN', 'XNT_NO_ARRIVAL')          # endpoint-table errors are part of these designed outcomes
J_MS = 20                     # the start jitter J
RESERVE_MS = 520              # the last start of a task: d - 520 ms = o + 2580 ms
REFUSED = ('XNT_REFUSED_EARLY', 'XNT_REFUSED_LATE', 'XNT_SAME_CELL', 'XNT_REFUSED_EARLY_C1')

_logs = {}


def log(d, n):
    k = (d, n)
    if k not in _logs:
        if len(_logs) > 8:
            _logs.clear()
        p = os.path.join(d, n + ".log.gz")
        _logs[k] = gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(p) else []
    return _logs[k]


def t(x):
    try:
        return float(x.split()[0]) * 1e9
    except Exception:
        return None


def js(x):
    m = re.search(r'XNAP_(?:EVENT|STAGE) (\{.*\})', x)
    try:
        return json.loads(m.group(1)) if m else None
    except Exception:
        return None


def kvs(x):
    return {m.group(1): m.group(2) for m in re.finditer(r'(\w+)=([-\w.]+)', x or '')}


def release_of_this_arrival(d, r):
    """Rule 1.  Returns (ok, facts)."""
    o = (r.get("obligation") or {}).get("exposure_ns_t_h"); ids = r.get("ue_ids") or {}
    tue2, sue2 = ids.get("UE2_target"), ids.get("UE2_source")
    if not o or tue2 is None or sue2 is None:
        return False, "no arrival recorded (o, UE2's ids)"
    T = log(d, "ebarxn-target-cucp"); S = log(d, "ebarxn-source-cucp")
    arr = next((j for x in T if (j := js(x)) and j.get("event") == "handover-request" and j.get("direction") == "rx" and (t(x) or 0) <= o), None)
    if not arr:
        return False, "no Handover Request rx of the arrival at our CU before o"
    key = (arr.get("source_xn_id"), arr.get("target_xn_id"))
    trig = next(((t(x), j) for x in T if (j := js(x)) and j.get("stage") == "ue-context-release-trigger" and j.get("local_ue_id") == tue2
                 and (j.get("source_xn_id"), j.get("target_xn_id")) == key), None)
    tx = next((t(x) for x in T if (j := js(x)) and j.get("event") == "ue-context-release" and j.get("direction") == "tx"
               and (j.get("source_xn_id"), j.get("target_xn_id")) == key and (t(x) or 0) >= o - 200e6), None)
    if not trig or not tx:
        return False, f"no release trigger naming CU UE {tue2} and no tx with the arrival's Xn ids {key}"
    rx = next((t(x) for x in S if (j := js(x)) and j.get("event") == "ue-context-release" and j.get("direction") == "rx"
               and (j.get("source_xn_id"), j.get("target_xn_id")) == key and (t(x) or 0) >= tx - 1e6), None)
    cl = next(((t(x), j) for x in S if (j := js(x)) and j.get("stage") == "source-cleanup-started" and j.get("ran_ue_id") == sue2
               and (j.get("source_xn_id"), j.get("target_xn_id")) == key), None)
    rm = next((t(x) for x in S if f"(UE ID {sue2} " in x and "Remove UE context" in x and cl and (t(x) or 0) >= cl[0]), None)
    ms = lambda v: round((v - o) / 1e6, 1) if v else None
    facts = (f"release_tx_ms={ms(tx)} xn_ids={key} source_rx_ms={ms(rx)} source_cleanup_ms={ms(cl[0]) if cl else None} "
             f"amf_ue_id={cl[1].get('amf_ue_id') if cl else None} source_context_removed_ms={ms(rm)}")
    ok = tx - o <= RELEASE_AT_ARRIVAL_MS * 1e6 and rx is not None and cl is not None and rm is not None
    return ok, facts


def nh_derivations(d, r):
    """UE2's derivations from the arrival's NH.  Returns (count or None, fact)."""
    ids = r.get("ue_ids") or {}; tue2 = ids.get("UE2_target")
    T = log(d, "ebarxn-target-cucp")
    arr = next((j for x in T if (j := js(x)) and j.get("event") == "handover-request" and j.get("direction") == "rx"), None)
    key = (arr.get("source_xn_id"), arr.get("target_xn_id")) if arr else None
    mat = None
    for x in T:
        if "XNAP_SECURITY" in x and "post_pathswitch_fresh_material_tag" in x:
            try:
                j = json.loads(x[x.index("{"):])
            except Exception:
                continue
            if j.get("accepted") and j.get("local_ue_id") == tue2 and (j.get("source_xn_id"), j.get("target_xn_id")) == key:
                mat = (t(x), j.get("ncc")); break
    if not mat or mat[1] is None:
        return None, "derivations=no arrival NH record"
    U = log(d, "ebarxn-ue2")
    n = sum(1 for x in U if "EBAR-H1-UE KEYDERIV" in x and (t(x) or 0) >= mat[0]
            and kvs(x).get("branch") == "vertical_after_nh_sync" and kvs(x).get("received_ncc") == str(mat[1]))
    return n, f"derivations_from_arrival_nh={n} (ncc {mat[1]})"


def dl_lines(T, ue, o_ns, op=None):
    out = []
    for x in T:
        if "EBAR_DL event=" in x and f" ue={ue} " in x and (t(x) or 0) >= o_ns and (op is None or f" operation={op} " in x):
            out.append((t(x), re.search(r"event=(\w+)", x).group(1), kvs(x)))
    return out


def refusal_of_this_run(d, r):
    """Our CU's Handover Request tx for UE2 and the Handover Preparation Failure rx with the same source_xn_id.  The
    request is the first tx after the RRC thread's dequeue of UE2's Xn trigger ("ci_xn_ho dequeued on the RRC thread
    ue=<UE2>"); the queued line and the tx line come from two threads and can carry the same millisecond in either
    order.  Returns (facts dict or None, fact text)."""
    ob = r.get("obligation") or {}; o = ob.get("exposure_ns_t_h"); tue2 = (r.get("ue_ids") or {}).get("UE2_target")
    T = log(d, "ebarxn-target-cucp")
    q = next((t(x) for x in T if (j := js(x)) and j.get("stage") == "handover-request-queued" and j.get("local_ue_id") == tue2
              and (t(x) or 0) >= o), None)
    if q is None:
        return None, "no Handover Request queued for UE2 after o"
    dq = next((t(x) for x in T if "ci_xn_ho dequeued on the RRC thread" in x and f" ue={tue2} " in x + " " and (t(x) or 0) >= o), None)
    lo = dq if dq is not None and dq <= q else q
    tx = next(((t(x), j) for x in T if (j := js(x)) and j.get("event") == "handover-request" and j.get("direction") == "tx"
               and (t(x) or 0) >= lo), None)
    if not tx:
        return None, "no Handover Request tx for UE2"
    xid = tx[1].get("source_xn_id")
    rf = next((t(x) for x in T if (j := js(x)) and j.get("event") == "handover-preparation-failure" and j.get("direction") == "rx"
               and j.get("source_xn_id") == xid and (t(x) or 0) >= tx[0]), None)
    if rf is None:
        return None, f"no Handover Preparation Failure rx for the request with source_xn_id {xid}"
    S = next((int(k["due_ns"]) for tt, e, k in dl_lines(T, tue2, o, ob.get("operation")) if e == "ARMED" and k.get("due_ns", "0") != "0"), None)
    last = ob["endpoint_deadline_ns"] - RESERVE_MS * 1e6
    ms = lambda v: round((v - o) / 1e6, 1)
    f = {"tx_ms": ms(tx[0]), "xn_id": xid, "refusal_ms": ms(rf), "S_ms": ms(S) if S else None, "last_start_ms": ms(last),
         "refusal_minus_S_ms": round((rf - S) / 1e6, 1) if S else None, "refusal_ns": rf, "S_ns": S, "last_ns": last}
    return f, (f"refusal: request tx o+{f['tx_ms']} (xn id {xid}), Preparation Failure rx o+{f['refusal_ms']}, "
               f"S=o+{f['S_ms']}, refusal-S={f['refusal_minus_S_ms']} ms, last start o+{f['last_start_ms']}")


def reest_succeeded(r):
    """The forced failure sent, UE2's re-establishment request received by our CU, accepted with the context kept
    (RRCReestablishment sent, Complete received), no fallback to an RRC setup.  (ok, fact)."""
    q = r.get("reest") or {}
    f = (f"reest: force_rlf o+{q.get('rlf_sent_ms')} request o+{q.get('reest_request_ms')} reestablishment_sent o+{q.get('reest_sent_ms')} "
         f"complete o+{q.get('reest_complete_ms')} fallback_to_setup={q.get('fallback_to_setup')}")
    ok = (q.get("rlf_sent_ms") is not None and q.get("reest_request_ms") is not None and q.get("reest_sent_ms") is not None
          and q.get("reest_complete_ms") is not None and not q.get("fallback_to_setup"))
    return ok, f


def key_record(r, d_ns, operation):
    """Rule 2: the confirmation record of `operation`, confirmed by d.  Returns (ok, fact)."""
    kc = r.get("key_confirmed") or {}
    if not kc or not kc.get("line"):
        return False, "no key confirmation record"
    op = kvs(kc["line"]).get("operation")
    if str(op) != str(operation):
        return False, f"the key confirmation is of operation {op}, not {operation}"
    if not kc.get("confirmed_by_endpoint") or not kc.get("t_ns") or kc["t_ns"] > d_ns:
        return False, f"key of operation {op} not confirmed by d (at o + {kc.get('ms_from_t_h')} ms)"
    return True, f"key_op={op} key_ms={kc.get('ms_from_t_h')}"


def switches_expected(scen):
    """The values of the three switches at our CU (target CU-CP) that the scenario's name says."""
    if scen.endswith("_C0"):
        return {"OAI_EBAR_XN_TAKEOVER": "0", "OAI_EBAR_XN_VERTICAL_NH": "0", "OAI_EBAR_ARMED_FAILURE_FREE": "1"}
    if scen.endswith("_C1"):
        return {"OAI_EBAR_XN_TAKEOVER": "0", "OAI_EBAR_XN_VERTICAL_NH": "1", "OAI_EBAR_ARMED_FAILURE_FREE": "1"}
    if scen.endswith("_CTRL"):
        return {"OAI_EBAR_XN_TAKEOVER": "1", "OAI_EBAR_XN_VERTICAL_NH": "1", "OAI_EBAR_ARMED_FAILURE_FREE": "0"}
    return {"OAI_EBAR_XN_TAKEOVER": "1", "OAI_EBAR_XN_VERTICAL_NH": "1", "OAI_EBAR_ARMED_FAILURE_FREE": "1"}


def check(d):
    r = json.load(open(os.path.join(d, "result.json"), encoding="utf-8"))
    scen = r.get("scenario") or ""
    facts = []
    sw = (r.get("part_b_switches") or {}).get("target")          # the switches read back at our CU (result.json)
    if not sw:
        return "MISMATCH no read-back of the switches at our CU"
    want = switches_expected(scen)
    wrong = {k: sw.get(k) for k, v in want.items() if sw.get(k) != v}
    if wrong:
        return f"MISMATCH the run does not have the switches its scenario says: {wrong}, expected {want}"
    facts.append("switches=" + ",".join(f"{k.split('OAI_EBAR_')[1]}={sw.get(k)}" for k in want))
    ok, f = release_of_this_arrival(d, r); facts.append(f)
    if not ok:
        return "MISMATCH release toward the previous source of this arrival: " + f
    if r.get("driver_ended_by_timeout"):
        return "MISMATCH driver ended by time-out: " + (r.get("error") or "")[:120]
    if r.get("error_after_set_up"):
        return "MISMATCH error after the set-up: " + (r.get("error") or "")[:160]
    if r.get("endpoints_error") and scen not in UE2_LEAVES:
        return "MISMATCH endpoint table error: " + r["endpoints_error"][:120]
    ob = r.get("obligation") or {}
    d_ns = ob.get("endpoint_deadline_ns"); op = ob.get("operation")
    pbev = (r.get("part_b") or {}).get("ue2_dl_events") or []
    names = {e["event"] for e in pbev} | {e["event"] for e in r.get("obligation_events", [])}
    nd, nd_f = nh_derivations(d, r); facts.append(nd_f)
    if nd is None:
        return "MISMATCH derivations from the arrival's NH: " + " ".join(facts)
    if nd > 1:
        return f"MISMATCH {nd} derivations of UE2 from the arrival's NH " + " ".join(facts)

    def deriv_expected(key_expected):
        exp = EXPECT_DERIV.get(scen, 1 if key_expected else None)
        return (exp is None or nd == exp), f"expected {exp} derivations from the arrival's NH, counted {nd}"
    if scen in RECORD_ONLY:
        kc = r.get("key_confirmed") or {}
        q = r.get("reest") or {}
        rm = q.get("request_minus_planned_start_ms")
        side = None if rm is None else ("before_planned_start" if rm < 0 else "after_planned_start")
        re_ok, re_f = reest_succeeded(r)
        return (f"RECORD re_near_side={side} request_minus_start_ms={rm} " + re_f + " " + " ".join(facts)
                + f" key_ms={kc.get('ms_from_t_h')} events=" + ",".join(sorted(names))[:300])
    if scen in B or scen in CONTROLS or scen in C1:
        must, mustnot = CONTROLS.get(scen) or C1.get(scen) or B[scen]
        miss = [n for n in must if n not in names]; bad = [n for n in mustnot if n in names]
        key_expected = 'KEY_CONFIRMED' in must
        if scen in C1 or scen == 'XNT_REFUSED_EARLY':      # UE1's later request: admitted or not
            a1 = ((r.get("admission") or {}).get("ue1_ordinary_handover") or {}).get("first") or ""
            facts.append(f"ue1_later_request={(a1.split('event=')[-1].split()[0] if 'event=' in a1 else None)}"
                         f"{'/' + kvs(a1).get('reason') if kvs(a1).get('reason') else ''}")
        if scen == 'XNT_REFUSED_EARLY_C1':                  # facts recorded for the control
            T = log(d, "ebarxn-target-cucp"); tue2 = (r.get("ue_ids") or {}).get("UE2_target")
            o_ns = ob.get("exposure_ns_t_h", 0)
            taken = sum(1 for x in T if "FRESH_NH_TAKEN" in x and f" ue={tue2} " in x and (t(x) or 0) >= o_ns)
            restored = sum(1 for x in T if "FRESH_NH_RESTORED" in x and f"ue={tue2} " in x and (t(x) or 0) >= o_ns)
            at = lambda n: next((e.get("ms") for e in pbev if e["event"] == n), None)
            adm = {k: ((v.get("first") or "").split("event=")[-1].split()[0] if v.get("first") else None)
                   for k, v in (r.get("admission") or {}).items()}
            facts.append(f"nh_taken={taken} nh_restored={restored} failed_ms={at('OBLIGATION_FAILED')} "
                         f"failure_condition={next((e.get('condition') for e in pbev if e['event'] == 'OBLIGATION_FAILED'), None)} "
                         f"dedicated_refresh_after={'FALLBACK_AUTHORIZED' in names} later_handover={adm} "
                         f"events_after_failure={','.join(e['event'] for e in pbev if at('OBLIGATION_FAILED') is not None and (e.get('ms') or 0) > at('OBLIGATION_FAILED'))[:200]}")
        if scen in CONTROLS:
            ro = r.get("reoffer") or {}
            facts.append(f"second_offer_accepted={ro.get('accepted')} ue2_request_answer={ro.get('ue2_request_answer')}")
            if ro.get("accepted"):
                bad.append("second offer accepted")
            # UE2's own request refused by the kept record; the record still present at the second offer; the
            # second offer refused by the account, with its answer recorded
            T = log(d, "ebarxn-target-cucp"); tue2 = (r.get("ue_ids") or {}).get("UE2_target")
            o_ns = ob.get("exposure_ns_t_h", 0)
            fence = next((x for x in T if "EBAR_DL event=ORDINARY_REFUSED " in x and f" ue={tue2} " in x
                          and kvs(x).get("reason") == "material_locked" and (t(x) or 0) >= o_ns), None)
            facts.append(f"ue2_refused_ms={round((t(fence) - o_ns) / 1e6, 1) if fence else None}")
            if not fence:
                miss.append(f"UE2's own request refused by the kept record (ORDINARY_REFUSED ue={tue2} reason=material_locked)")
            offers = ro.get("offers") or []
            last_offer = offers[-1] if offers else {}
            offer_ns = o_ns + (last_offer.get("sent_ms") or 0) * 1e6
            coll = next((x for x in T if "event=UNAUTHORIZED_FAILURE_COLLECTED " in x and f" ue={tue2} " in x
                         and o_ns <= (t(x) or 0) <= offer_ns), None)
            kept = not coll and str(ro.get("offered_operation")) == str(op)
            facts.append(f"record_present_at_second_offer={kept} second_offer_answer={last_offer.get('answer')} "
                         f"code={last_offer.get('code')} qualification_reason={last_offer.get('qualification_reason')}")
            if not offers:
                miss.append("a second offer sent")
            elif not kept:
                miss.append("the failed record still present at the second offer (same operation, not collected)")
            if offers and last_offer.get("answer") not in ("INSTALL_REJECTED", "ADMISSION_REFUSED"):
                miss.append(f"the second offer refused by the account (answer {last_offer.get('answer')})")
        if key_expected:
            want_op = op
            if scen == 'ARMFAIL_REOFFER':
                ro = r.get("reoffer") or {}
                if not ro.get("accepted") or ro.get("offered_operation") is None:
                    return "MISMATCH second offer not accepted: " + json.dumps(ro.get("offers"))[:200]
                want_op = ro["offered_operation"]
            k_ok, k_f = key_record(r, d_ns, want_op); facts.append(k_f)
            if not k_ok:
                miss.append(k_f)
        if scen in REFUSED:               # the refusal of this run, in its window; the re-arm's start
            rfx, rf_f = refusal_of_this_run(d, r); facts.append(rf_f)
            if rfx is None or rfx["S_ns"] is None:
                return "MISMATCH the fixture did not produce the scenario: " + rf_f + " " + " ".join(facts)
            S, rf, last, J = rfx["S_ns"], rfx["refusal_ns"], rfx["last_ns"], J_MS * 1e6
            kind = 'late' if scen == 'XNT_REFUSED_LATE' else 'early'
            inside = {'early': rf < S, 'late': S + J < rf <= last}[kind]
            if not inside:
                window = {'early': 'before S', 'late': 'after S + J and not after the last start'}[kind]
                return (f"MISMATCH the fixture did not produce the scenario: the refusal at o+{rfx['refusal_ms']} is not {window} "
                        + " ".join(facts))
            if scen != 'XNT_REFUSED_EARLY_C1':
                T = log(d, "ebarxn-target-cucp"); tue2 = (r.get("ue_ids") or {}).get("UE2_target")
                L = dl_lines(T, tue2, ob["exposure_ns_t_h"], op)
                ra = next(((tt, k) for tt, e, k in L if e == "XN_REARMED"), None)
                fb = next((tt for tt, e, k in L if e == "FALLBACK_AUTHORIZED"), None)
                ms = lambda v: round((v - ob["exposure_ns_t_h"]) / 1e6, 1) if v else None
                if ra is None:
                    miss.append("XN_REARMED of the task")
                elif kind == 'early':
                    facts.append(f"rearm_start=kept fallback_authorized_ms={ms(fb)}")
                    if ra[1].get("start") != "kept":
                        miss.append(f"XN_REARMED start=kept (the record says start={ra[1].get('start')})")
                    if fb is None or not (S <= fb <= S + J):
                        miss.append(f"the dedicated refresh authorized at S within J (it was at o+{ms(fb)}, S=o+{ms(S)})")
                else:
                    new_s = int(ra[1].get("due_ns") or 0)
                    facts.append(f"rearm_start=reinstalled new_start_ms={ms(new_s)} fallback_authorized_ms={ms(fb)}")
                    if ra[1].get("start") != "reinstalled":
                        miss.append(f"XN_REARMED start=reinstalled (the record says start={ra[1].get('start')})")
                    if not new_s or new_s <= S + J:
                        miss.append(f"a new start later than S + J (o+{ms(new_s)})")
                    if fb is None or not (rf < fb <= last):
                        miss.append(f"the dedicated refresh authorized after the refusal and by the last start (o+{ms(fb)})")
        if scen == 'XNT_NO_ARRIVAL':       # nothing authorized again after the commit point; the task retired
            auths = [e for e in pbev if e["event"] in AUTHS and str(e.get("operation")) == str(op)]
            facts.append(f"authorizations_of_the_task={len(auths)}")
            if len(auths) > 1:
                bad.append(f"a second authorization of the task ({','.join(e['event'] for e in auths)})")
            T = log(d, "ebarxn-target-cucp"); tue2 = (r.get("ue_ids") or {}).get("UE2_target")
            ret = next((x for x in T if "EBAR_R event=RETIRE_REQUESTED " in x and f" ue={tue2} " in x
                        and f" operation={op} " in x and (t(x) or 0) >= ob.get("exposure_ns_t_h", 0)), None)
            facts.append(f"retired_ms={round((t(ret) - ob['exposure_ns_t_h']) / 1e6, 1) if ret else None}")
            if not ret:
                miss.append("RETIRE_REQUESTED of the task")
        g_ok, g_f = deriv_expected(key_expected)
        if not g_ok:
            miss.append(g_f)
        if scen == 'XNT_TAKEN':
            kd = [k for k in ((r.get("part_b") or {}).get("ue2_keyderiv") or []) if k.get("pci") == "0"]
            facts.append(f"ue2_derivation_toward_pci0={kd[:1]}")
            if not kd:
                miss.append("UE2 KEYDERIV toward PCI 0")
            adm = (r.get("admission") or {}).get("ue1_ordinary_handover") or {}
            if "ORDINARY_BOOKED" not in (adm.get("first") or ""):
                miss.append("UE1 admitted after the settlement")
        if miss or bad:
            return f"MISMATCH missing {miss} present {bad} " + " ".join(facts)
        return "PASS " + " ".join(facts)
    if scen == 'DUREL':
        dd = r.get("du_drop") or {}
        k_ok, k_f = key_record(r, d_ns, op); facts.append(k_f)
        g_ok, g_f = deriv_expected(True)
        if not g_ok:
            facts.append(g_f)
        ok = dd.get("command_after_own_removal") and not dd.get("du_removed_anything_at_command") and dd.get("cu_settled") and k_ok and g_ok
        facts.append(f"du_answer={dd.get('du_answer')} cu_settled={dd.get('cu_settled')}")
        return ("PASS " if ok else "MISMATCH DUREL ") + " ".join(facts)
    if scen in ('RE_DED', 'RE_RIDE'):
        T = log(d, "ebarxn-target-cucp")
        requalifying = any("REESTABLISH_POLICY" in x for x in T)      # absent on the build without the requalification
        tue2 = (r.get("ue_ids") or {}).get("UE2_target")
        mine = [x for x in T if "EBAR_DL event=" in x and f" ue={tue2} " in x and f" operation={op} " in x]
        at = lambda n: next((round((t(x) - ob["exposure_ns_t_h"]) / 1e6, 1) for x in mine if f"event={n} " in x), None)
        q = r.get("reest") or {}
        facts.append(f"requalifying_build={requalifying} request_after_failure_ms={q.get('request_after_failure_ms')} "
                     f"requalified_ms={at('REESTABLISH_REQUALIFIED')} fallback_authorized_ms={at('FALLBACK_AUTHORIZED')} "
                     f"ride_ms={at('ORDINARY_HO_RIDE')} failed_ms={at('OBLIGATION_FAILED')}")
        re_ok, re_f = reest_succeeded(r); facts.insert(0, re_f)
        if not re_ok:
            return "MISMATCH the re-establishment did not succeed: " + " ".join(facts)
        if not requalifying:             # the control: qualification lost, the task fails, nothing requalified, no key
            ok = (at('QUALIFICATION_LOST') is not None and at('OBLIGATION_FAILED') is not None and at('REESTABLISH_REQUALIFIED') is None
                  and 'KEY_CONFIRMED' not in {x.split('event=')[1].split()[0] for x in mine})
            return ("PASS control " if ok else "MISMATCH control ") + " ".join(facts)
        executor = at('ORDINARY_HO_RIDE') if scen == 'RE_RIDE' else at('FALLBACK_AUTHORIZED')
        k_ok, k_f = key_record(r, d_ns, op); facts.append(k_f)
        g_ok, g_f = deriv_expected(True)
        if not g_ok:
            return "MISMATCH re-establishment: " + g_f + " " + " ".join(facts)
        d_ms = (d_ns - ob["exposure_ns_t_h"]) / 1e6
        if at('REESTABLISH_REQUALIFIED') is None or at('REESTABLISH_REQUALIFIED') > d_ms or executor is None or executor > d_ms or not k_ok:
            return "MISMATCH re-establishment: " + " ".join(facts)
        return "PASS " + " ".join(facts)
    return "MISMATCH no rule for scenario " + scen


def main():
    dirs = sys.argv[1:] or list(DIRECTORIES)
    for dn in dirs:
        lines = [x for x in (EXP / dn / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
        head = lines[0].split("\t")
        out = []; words = {}
        for x in lines[1:]:
            run = dict(zip(head, x.split("\t")))["run_id"]
            try:
                v = check(str(EXP / dn / "runs" / run))
            except Exception as ex:                                     # noqa: BLE001
                v = "MISMATCH the check could not read the run: " + repr(ex)[:200]
            out.append(f"{run}: {v}")
            w = v.split()[0]; words[w] = words.get(w, 0) + 1
        (EXP / dn / "results").mkdir(exist_ok=True)
        (EXP / dn / "results" / "RUN_CHECK.txt").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
        print(dn, len(out), "runs:", ", ".join(f"{k} {v}" for k, v in sorted(words.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
