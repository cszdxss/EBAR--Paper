#!/usr/bin/env python3
"""Tables per scenario and per-run record of the outgoing Xn handover runs (XNT_*).

    python -B analysis/xn_takeover_summary.py          (from experiments/stack_xn/; Python 3.10 or later, standard library)

Reads plan.tsv and runs/<run id>/ (result.json; the target CU-CP, source CU-CP and UE2 logs); writes
results/XN_TAKEOVER.md and results/XN_TAKEOVER.json. The evaluated configuration has OAI_EBAR_XN_TAKEOVER=1,
OAI_EBAR_XN_VERTICAL_NH=1 and OAI_EBAR_ARMED_FAILURE_FREE=1 at our CU; XNT_TAKEN_C0 has takeover and vertical
derivation off, XNT_REFUSED_EARLY_C1 takeover off. The switches read back from the run (result.json
part_b_switches) are checked against the scenario name. "Our CU" is the target CU-CP of UE2's arrival (gNB 0xb00);
"the other gNB" is the previous Xn source (PCI 0), the only target of the outgoing handover.

Outcome classes (one per run, decided in this order from UE2's records at our CU):
  taken over        XN_COMMAND_DISPATCHED, a KEY_CONFIRMED whose last executor before it is XN_HO_RIDE, XN_SETTLED
  no arrival        XN_COMMAND_DISPATCHED, no key, OBLIGATION_FAILED, RETIRE_REQUESTED
  refused, re-armed no command, a Handover Preparation Failure received, XN_REARMED, key confirmed by the dedicated
                    refresh (FALLBACK_AUTHORIZED the last executor); start kept / re-installed from XN_REARMED start=;
                    with a DERIVATION_PAIR_REFUSED and no second Handover Request named separately
  refused at trigger XN_HO_NOT_VERTICAL, no Handover Request sent, key confirmed by the dedicated refresh
  refused, failed   a Handover Preparation Failure, no XN_REARMED, OBLIGATION_FAILED, no key
  other             anything else (listed with its run ids)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stack" / "analysis"))
import task_runs as C  # noqa: E402

SCEN = ["XNT_TAKEN", "XNT_REFUSED_EARLY", "XNT_REFUSED_LATE", "XNT_NO_ARRIVAL", "XNT_SAME_CELL", "XNT_TAKEN_C0",
        "XNT_REFUSED_EARLY_C1"]
EXPECT_SW = {"": ("1", "1", "1"), "_C0": ("0", "0", "1"), "_C1": ("0", "1", "1")}


def klass(f):
    cmd = f["command_dispatched_ms"] is not None
    if cmd and f["key_executor"] == "Xn handover" and f["xn_settled_ms"] is not None:
        return "taken over by the Xn handover: command dispatched, key confirmed after the other gNB's UE Context Release, settled on our DU's Release Complete"
    if cmd and f["keys_confirmed"] == 0 and f["failures"] and f["retire_requested_ms"]:
        return f"command dispatched, no arrival: one failure after commit ({f['failures'][0]['condition']}), context retired, no key"
    if not cmd and f["xn_prep_failure_rx_ms"] and f["rearm"] and f["key_executor"] == "dedicated refresh":
        s = f"refused before the commit point, re-armed (start {f['rearm'][0]['start']}), key confirmed by the dedicated refresh"
        if f["pairs_refused"] and len(f["xn_requests_tx_ms"]) == 1:
            s += "; the second trigger refused by the pair check (no second Handover Request)"
        return s
    if f["xn_ho_not_vertical_ms"] and not f["xn_requests_tx_ms"] and f["key_executor"] == "dedicated refresh":
        return "the outgoing Xn handover refused at the trigger (XN_HO_NOT_VERTICAL), no Handover Request; key confirmed by the dedicated refresh"
    if f["xn_prep_failure_rx_ms"] and not f["rearm"] and f["failures"] and f["keys_confirmed"] == 0:
        return f"the refused preparation failed the task with its authorization ({f['failures'][0]['condition']}); no key"
    return "other"


def run_facts(r):
    f = r.task_facts()
    sw = C.switches(r)
    suf = "_C0" if r.scenario.endswith("_C0") else "_C1" if r.scenario.endswith("_C1") else ""
    got = (sw.get("OAI_EBAR_XN_TAKEOVER"), sw.get("OAI_EBAR_XN_VERTICAL_NH"), sw.get("OAI_EBAR_ARMED_FAILURE_FREE"))
    f["switches_as_label"] = got == EXPECT_SW[suf]
    f["xn_triggers_ms"] = [r.ms(C.t_pfx(x)) for x in r.T if f"ci_xn_ho dequeued on the RRC thread ue={r.ue} " in x and C.t_pfx(x) >= r.t_mat]
    f["chain"] = r.chain()
    f["chain_times"] = r.chain_times
    a0 = (f["authorizations"] or [{}])[0].get("ms")
    fl = (f["failures"] or [{}])[0].get("ms")
    f["failure_minus_authorization_ms"] = round(fl - a0, 1) if fl is not None and a0 is not None else None
    f["failure_minus_command_ms"] = round(fl - f["command_dispatched_ms"], 1) if fl is not None and f["command_dispatched_ms"] is not None else None
    f["permit_minus_failure_ms"] = round(f["permit_return_ms"] - fl, 1) if fl is not None and f["permit_return_ms"] is not None else None
    rel = (f["xn_target_release_rx_ms"] or [None])[0]
    f["key_minus_target_release_ms"] = round(f["key_ms"] - rel, 1) if rel is not None and f["key_ms"] is not None else None
    du = [x for x in f["our_du_release_complete_ms"] if f["key_ms"] is not None and x >= f["key_ms"]]
    f["permit_after_our_du_release_complete"] = (f["permit_return_ms"] >= du[0]) if du and f["permit_return_ms"] is not None else None
    f["permit_minus_target_release_ms"] = round(f["permit_return_ms"] - rel, 1) if rel is not None and f["permit_return_ms"] is not None else None
    f["key_tags"] = r.key_tags(f["key_executor"])
    f["class"] = klass(f)
    f["problems"] = r.result_crosscheck(f)
    S = r.S_ns
    f["refusal_minus_S_ms"] = [round(x - f["S_ms"], 1) for x in f["xn_prep_failure_rx_ms"]] if f["S_ms"] is not None else []
    ded = [a["ms"] for a in f["executors_authorized"] if a["executor"] == "dedicated refresh"]
    f["dedicated_authorized_ms"] = ded[0] if ded else None
    return f


def g(rows, k):
    return [f.get(k) for f in rows]


def g0(rows, k):
    return [(f.get(k) or [None])[0] if isinstance(f.get(k), list) else f.get(k) for f in rows]


def count(rows, pred):
    return sum(1 for f in rows if pred(f))


def sec(name, rows):
    n = len(rows)
    L = [f"## {name}", "", f"Runs: {n}. Switches at our CU as the scenario name says: {count(rows, lambda f: f['switches_as_label'])} of {n}.", "",
         "**Outcome classes**", "", C.md_classes(C.classes_table(rows)), "", "**Ordered event chain** (UE2's records at our CU and our CU's XnAP messages after the arrival)", "",
         C.md_chains(rows), "", "**Times** (ms after o; median (range) over the runs)", "", "| Quantity | Value |", "|---|---|"]
    T = []
    T.append(("planned start S", C.fmt(C.med(g(rows, "S_ms")))))
    T.append(("last authorization instant of the material (MATERIAL_REGISTERED)", C.fmt(C.med(g(rows, "last_authorize_ms")))))
    T.append(("arrival's XnAP UE Context Release toward the other gNB (tx)", C.fmt(C.med(g(rows, "arrival_release_tx_ms")))))
    T.append(("Xn trigger(s) dequeued at our CU", "; ".join(C.fmt(C.med([(f["xn_triggers_ms"] + [None, None])[i] for f in rows])) for i in range(max(len(f["xn_triggers_ms"]) for f in rows)))))
    T.append(("first authorization (OPPORTUNITY_AUTHORIZED / FALLBACK_AUTHORIZED)", C.fmt(C.med([(f["authorizations"] or [{}])[0].get("ms") for f in rows]))))
    T.append(("Handover Requests sent (count per run)", ", ".join(f"{k}: {v}" for k, v in sorted(_cnt([len(f['xn_requests_tx_ms']) for f in rows]).items()))))
    T.append(("Handover Request tx", C.fmt(C.med(g0(rows, "xn_requests_tx_ms")))))
    T.append(("Handover Request Acknowledge rx", C.fmt(C.med(g0(rows, "xn_ack_rx_ms")))))
    T.append(("Handover Preparation Failure rx", C.fmt(C.med(g0(rows, "xn_prep_failure_rx_ms")))))
    T.append(("Handover Preparation Failure rx, minus S", C.fmt(C.med(g0(rows, "refusal_minus_S_ms")))))
    T.append(("handover command dispatched (XN_COMMAND_DISPATCHED, commit point)", C.fmt(C.med(g(rows, "command_dispatched_ms")))))
    T.append(("other gNB: Handover Request rx", C.fmt(C.med(g0(rows, "other_request_rx_ms")))))
    T.append(("other gNB: UE2's RRCReconfigurationComplete", C.fmt(C.med(g0(rows, "other_reconf_complete_ms")))))
    T.append(("other gNB: Path Switch Request Acknowledge", C.fmt(C.med(g0(rows, "other_path_switch_ack_ms")))))
    T.append(("other gNB: XnAP UE Context Release tx", C.fmt(C.med(g0(rows, "other_release_tx_ms")))))
    T.append(("our CU: the other gNB's XnAP UE Context Release rx", C.fmt(C.med(g0(rows, "xn_target_release_rx_ms")))))
    T.append(("TAKEOVER_EVIDENCED (E1 Bearer Context Release Complete)", C.fmt(C.med(g(rows, "takeover_evidenced_ms")))))
    T.append(("key confirmed minus the other gNB's release rx", C.fmt(C.med(g(rows, "key_minus_target_release_ms")))))
    T.append(("permit returned minus the other gNB's release rx", C.fmt(C.med(g(rows, "permit_minus_target_release_ms")))))
    pa = [f["permit_after_our_du_release_complete"] for f in rows if f["permit_after_our_du_release_complete"] is not None]
    if pa:
        T.append(("permit returned at or after our DU's UE Context Release Complete for UE2 ", f"{sum(pa)} of {len(pa)}"))
    T.append(("re-arm (XN_REARMED)", C.fmt(C.med([(f["rearm"] or [{}])[0].get("ms") for f in rows]))))
    T.append(("re-arm branch", ", ".join(f"{k}: {v}" for k, v in _cnt([(f["rearm"] or [{}])[0].get("start") for f in rows]).items())))
    T.append(("start in force after the re-arm", C.fmt(C.med([(f["rearm"] or [{}])[0].get("start_in_force_ms") for f in rows]))))
    T.append(("dedicated refresh authorized (FALLBACK_AUTHORIZED)", C.fmt(C.med(g(rows, "dedicated_authorized_ms")))))
    T.append(("dedicated refresh authorized, minus S", C.fmt(C.med([None if f["dedicated_authorized_ms"] is None or f["S_ms"] is None else round(f["dedicated_authorized_ms"] - f["S_ms"], 1) for f in rows]))))
    T.append(("dedicated refresh authorized, minus the refusal", C.fmt(C.med([None if f["dedicated_authorized_ms"] is None or not f["xn_prep_failure_rx_ms"] else round(f["dedicated_authorized_ms"] - f["xn_prep_failure_rx_ms"][0], 1) for f in rows]))))
    T.append(("key confirmed (KEY_CONFIRMED)", C.fmt(C.med(g(rows, "key_ms")))))
    T.append(("key confirmed by d", f"{count(rows, lambda f: f['key_by_d'])} of {n}"))
    T.append(("executor of the confirmed key", ", ".join(f"{k}: {v}" for k, v in _cnt(g(rows, "key_executor")).items())))
    T.append(("settled: XN_SETTLED (our DU's Release Complete, attributed)", C.fmt(C.med(g(rows, "xn_settled_ms")))))
    T.append(("settled: HOLDING_SETTLED", C.fmt(C.med(g(rows, "holding_settled_ms")))))
    T.append(("permit returned (first of XN_SETTLED, RESOURCE_RELEASED, SAMECELL_RESOURCES_RETIRED, HOLDING_SETTLED)", C.fmt(C.med(g(rows, "permit_return_ms")))))
    T.append(("permit returned, record", ", ".join(f"{k}: {v}" for k, v in _cnt(g(rows, "permit_return_record")).items())))
    T.append(("failure (OBLIGATION_FAILED)", C.fmt(C.med([(f["failures"] or [{}])[0].get("ms") for f in rows]))))
    T.append(("failure condition", ", ".join(f"{k}: {v}" for k, v in _cnt([(f["failures"] or [{}])[0].get("condition") for f in rows]).items())))
    T.append(("failure minus the authorization", C.fmt(C.med(g(rows, "failure_minus_authorization_ms")))))
    T.append(("failure minus the command dispatch", C.fmt(C.med(g(rows, "failure_minus_command_ms")))))
    T.append(("authorizations of the task (count per run)", ", ".join(f"{k}: {v}" for k, v in _cnt([len(f['authorizations']) for f in rows]).items())))
    T.append(("retirement requested (RETIRE_REQUESTED)", C.fmt(C.med(g0(rows, "retire_requested_ms")))))
    T.append(("permit returned minus the failure", C.fmt(C.med(g(rows, "permit_minus_failure_ms")))))
    T.append(("UE2's context removed at our CU", C.fmt(C.med(g(rows, "ue2_context_removed_at_our_cu_ms")))))
    T.append(("NH taken / restored at our CU (records per run)", ", ".join(f"{k}: {v}" for k, v in _cnt([f"{len(f['nh_taken_ms'])}/{len(f['nh_restored_ms'])}" for f in rows]).items())))
    T.append(("UE2's derivations from the arrival's NH", ", ".join(f"{k}: {v}" for k, v in _cnt(g(rows, "derivations_from_arrival_nh")).items())))
    T.append(("UE2's derivations: target pair (branch, PCI, SSB ARFCN)", ", ".join(f"{k}: {v}" for k, v in _cnt([";".join(f"{z['branch']},{z['pci']},{z['arfcn_ssb']}" for z in f['ue2_keyderiv']) or "none" for f in rows]).items())))
    T.append(("pairs stored with the material (PCI per DERIVATION_PAIR_STORED)", ", ".join(f"{k}: {v}" for k, v in _cnt([",".join(p["pci"] for p in f["pairs_stored"]) or "none" for f in rows]).items())))
    T.append(("pair refused (DERIVATION_PAIR_REFUSED executor)", ", ".join(f"{k}: {v}" for k, v in _cnt([",".join(p["executor"] for p in f["pairs_refused"]) or "none" for f in rows]).items())))
    T.append(("pair refused at", C.fmt(C.med([(f["pairs_refused"] or [{}])[0].get("ms") for f in rows]))))
    T.append(("other gNB: Handover Requests received (count per run)", ", ".join(f"{k}: {v}" for k, v in _cnt([len(f['other_request_rx_ms']) for f in rows]).items())))
    T.append(("other gNB: refusals by its test switch (count per run)", ", ".join(f"{k}: {v}" for k, v in _cnt([len(f['other_refused_by_switch_ms']) for f in rows]).items())))
    T.append(("UE2 ignored a handover command (test switch)", f"{count(rows, lambda f: bool(f['ue2_ignored_handover_ms']))} of {n}"))
    T.append(("re-establishment requests at our CU after o", ", ".join(f"{k}: {v}" for k, v in _cnt(g(rows, "reest_requests_at_our_cu")).items())))
    T.append(("RRC Setup Complete at our CU after UE2's removal", ", ".join(f"{k}: {v}" for k, v in _cnt([len(f["rrc_setup_complete_at_our_cu_after_removal_ms"]) for f in rows]).items())))
    T.append(("UE1's later ordinary handover (answer/reason)", ", ".join(f"{k}: {v}" for k, v in _cnt([(f['ue1_probe'] or {}).get('answer', 'none') + ('/' + f['ue1_probe']['reason'] if (f['ue1_probe'] or {}).get('reason') else '') for f in rows]).items())))
    T.append(("UE1's later ordinary handover, instant", C.fmt(C.med([(f["ue1_probe"] or {}).get("ms") for f in rows]))))
    for k, v in T:
        if v not in ("-", "", "none: %d" % n):
            L.append(f"| {k} | {v} |")
    kt = [f["key_tags"] for f in rows]
    L += ["", "**Key tags** (compared in the logs, never listed)", ""]
    L.append(f"- UE2's ciphering key tag after the procedure equals the one given to the CU-UP of its serving gNB: "
             f"{sum(1 for k in kt if k.get('ue_equals_cu'))} of {sum(1 for k in kt if k.get('ue_equals_cu') is not None)} runs with a confirmed key"
             + (f" (site: {', '.join(sorted({k['site'] for k in kt if k.get('site')}))})" if any(k.get('site') for k in kt) else ""))
    if any("xn_key_received_equals_sent" in k for k in kt):
        L.append(f"- the KgNB* our CU sent equals the key the other gNB received: {sum(1 for k in kt if k.get('xn_key_received_equals_sent'))} of {sum(1 for k in kt if 'xn_key_received_equals_sent' in k)}; "
                 f"and the key of the other gNB's E1 request: {sum(1 for k in kt if k.get('other_e1_key_equals_sent'))} of {sum(1 for k in kt if 'other_e1_key_equals_sent' in k)}")
    if any(k.get("refused_preparations_with_key") for k in kt):
        m = [k for k in kt if k.get("refused_preparations_with_key")]
        L.append(f"- the key of the refused preparation is never the key in use (no E1 request at either gNB carries it): {sum(1 for k in m if k['refused_key_never_in_use'])} of {len(m)}; "
                 + (f"it differs from the key of the E1 request of the confirmed refresh: {sum(1 for k in m if k['refused_key_differs_from_confirming_e1'])} of {sum(1 for k in m if k['refused_key_differs_from_confirming_e1'] is not None)}; "
                    if any(k['refused_key_differs_from_confirming_e1'] is not None for k in m) else "no refresh confirmed a key; ")
                 + f"it reached the other gNB as a received key: {sum(1 for k in m if k['refused_key_reached_other_gnb'])} of {len(m)}")
    nk = [k for k in kt if k.get("ue_equals_cu") is None]
    if nk:
        L.append(f"- runs without a confirmed key: {len(nk)}; UE2 changed its PDCP key after o in {sum(1 for k in nk if k['ue2_pdcp_key_changes_after_o'])}; "
                 f"that key is one given to a CU-UP of either gNB in {sum(1 for k in nk if k.get('ue_key_held_by_a_cu_up'))}")
    pr = [f for f in rows if f["problems"]]
    L += ["", f"Cross-check against result.json: {'no difference' if not pr else '; '.join(f['run'] + ': ' + ', '.join(f['problems']) for f in pr)}.", ""]
    return "\n".join(L)


def _cnt(v):
    out = {}
    for x in v:
        out[str(x)] = out.get(str(x), 0) + 1
    return out


def controls(by):
    """What each switch-off control loses that the evaluated build keeps, from the two scenarios' records."""
    def frac(rows, pred):
        return f"{count(rows, pred)} of {len(rows)}"
    E, C0 = by["XNT_TAKEN"], by["XNT_TAKEN_C0"]
    E1, C1 = by["XNT_REFUSED_EARLY"], by["XNT_REFUSED_EARLY_C1"]
    rows = [
        ("XNT_TAKEN_C0 vs XNT_TAKEN", "outgoing Xn handover of UE2 sent (Handover Request tx)",
         frac(C0, lambda f: bool(f["xn_requests_tx_ms"])), frac(E, lambda f: bool(f["xn_requests_tx_ms"])), "XnAP_EVENT handover-request tx; XN_HO_NOT_VERTICAL"),
        ("", "UE2 handed to the other gNB (RRCReconfigurationComplete there)",
         frac(C0, lambda f: bool(f["other_reconf_complete_ms"])), frac(E, lambda f: bool(f["other_reconf_complete_ms"])), "source CU-CP log"),
        ("", "key confirmed by d", frac(C0, lambda f: f["key_by_d"]), frac(E, lambda f: f["key_by_d"]), "KEY_CONFIRMED"),
        ("", "executor of the key", ", ".join(f"{k}: {v}" for k, v in _cnt(g(C0, "key_executor")).items()), ", ".join(f"{k}: {v}" for k, v in _cnt(g(E, "key_executor")).items()), "last of XN_HO_RIDE / FALLBACK_AUTHORIZED before KEY_CONFIRMED"),
        ("", "key confirmed (ms after o)", C.fmt(C.med(g(C0, "key_ms"))), C.fmt(C.med(g(E, "key_ms"))), "KEY_CONFIRMED"),
        ("", "permit returned", frac(C0, lambda f: f["permit_return_ms"] is not None), frac(E, lambda f: f["permit_return_ms"] is not None), "permit-return records"),
        ("", "UE1's later handover booked", frac(C0, lambda f: (f["ue1_probe"] or {}).get("answer") == "ORDINARY_BOOKED"), frac(E, lambda f: (f["ue1_probe"] or {}).get("answer") == "ORDINARY_BOOKED"), "ORDINARY_BOOKED ue=UE1"),
        ("XNT_REFUSED_EARLY_C1 vs XNT_REFUSED_EARLY", "task kept after the refusal (re-armed)", frac(C1, lambda f: bool(f["rearm"])), frac(E1, lambda f: bool(f["rearm"])), "XN_REARMED; control: ROLLBACK_BLOCKED, XN_HO_NOT_DISPATCHED, OBLIGATION_FAILED"),
        ("", "key confirmed by d", frac(C1, lambda f: f["key_by_d"]), frac(E1, lambda f: f["key_by_d"]), "KEY_CONFIRMED"),
        ("", "NH restored after the refusal", frac(C1, lambda f: bool(f["nh_restored_ms"])), frac(E1, lambda f: bool(f["nh_restored_ms"])), "EBAR-H1 FRESH_NH_TAKEN / FRESH_NH_RESTORED"),
        ("", "UE2 derives one key from the NH", frac(C1, lambda f: f["derivations_from_arrival_nh"] == 1), frac(E1, lambda f: f["derivations_from_arrival_nh"] == 1), "UE2 EBAR-H1-UE KEYDERIV"),
        ("", "permit returned", frac(C1, lambda f: f["permit_return_ms"] is not None), frac(E1, lambda f: f["permit_return_ms"] is not None), "permit-return records"),
        ("", "UE1's later handover booked", frac(C1, lambda f: (f["ue1_probe"] or {}).get("answer") == "ORDINARY_BOOKED"), frac(E1, lambda f: (f["ue1_probe"] or {}).get("answer") == "ORDINARY_BOOKED"), "ORDINARY_BOOKED / ORDINARY_REFUSED reason ue=UE1"),
        ("", "UE1's later handover answer", ", ".join(f"{k}: {v}" for k, v in _cnt([(f['ue1_probe'] or {}).get('answer', '') + '/' + str((f['ue1_probe'] or {}).get('reason')) for f in C1]).items()),
         ", ".join(f"{k}: {v}" for k, v in _cnt([(f['ue1_probe'] or {}).get('answer', '') + '/' + str((f['ue1_probe'] or {}).get('reason')) for f in E1]).items()), ""),
        ("", "UE2's context kept at our CU (not removed during the run)", frac(C1, lambda f: f["ue2_context_removed_at_our_cu_ms"] is None), frac(E1, lambda f: f["ue2_context_removed_at_our_cu_ms"] is None), "'Remove UE context' of UE2's CU UE id"),
        ("", "UE2's context removed at (ms after o)", C.fmt(C.med(g(C1, "ue2_context_removed_at_our_cu_ms"))), C.fmt(C.med(g(E1, "ue2_context_removed_at_our_cu_ms"))), ""),
        ("", "a new RRC connection of a UE at our CU after UE2's removal (RRCSetupComplete)", frac(C1, lambda f: bool(f["rrc_setup_complete_at_our_cu_after_removal_ms"])), "-", ""),
        ("", "that RRC Setup Complete at (ms after o)", C.fmt(C.med(g0(C1, "rrc_setup_complete_at_our_cu_after_removal_ms"))), "-", ""),
        ("", "failure (ms after o) / condition", C.fmt(C.med([(f["failures"] or [{}])[0].get("ms") for f in C1])) + " / " + ", ".join(_cnt([(f["failures"] or [{}])[0].get("condition") for f in C1])), "-", "OBLIGATION_FAILED"),
    ]
    L = ["## The switch-off controls: what each loses that the evaluated build keeps", "",
         "| Pair | Quantity | Control | Evaluated build | Records |", "|---|---|---|---|---|"]
    for a, b, c, d, e in rows:
        L.append(f"| {a} | {b} | {c} | {d} | {e} |")
    return "\n".join(L) + "\n", rows


def main():
    runs = C.counted_runs("stack_xn", set(SCEN))
    rows = [run_facts(C.Run(m)) for m in runs]
    by = {s: [f for f in rows if f["scenario"] == s] for s in SCEN}
    md = ["# An outgoing Xn handover takes the refresh over", "",
          f"{len(rows)} runs (plan lines 617-686 of `testbed/oai/plans/plan.tsv`, ten per scenario, one per line). "
          "Times in ms after o, the instant our CU records for sending UE2's Path Switch Request; median (range) over the "
          "runs of a scenario. Planned start S = o + 1700 ms, d = o + 3100 ms. Written by `analysis/xn_takeover_summary.py`.", ""]
    for s in SCEN:
        md.append(sec(s, by[s]))
    cmd, crow = controls(by)
    md.append(cmd)
    js = {"runs": rows, "controls": [dict(zip(("pair", "quantity", "control", "evaluated", "records"), r)) for r in crow]}
    C.write("stack_xn", "XN_TAKEOVER", "\n".join(md), js)
    for s in SCEN:
        print(s, len(by[s]), C.classes_table(by[s]).keys())


if __name__ == "__main__":
    main()
