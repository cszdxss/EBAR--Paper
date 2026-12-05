#!/usr/bin/env python3
"""Tables and per-run record of ARMFAIL_REOFFER and ARMFAIL_REOFFER_CTRL: does a refresh that fails before
authorization leave the NH and the UE free?

    python -B analysis/armfail_summary.py          (from experiments/stack_reoffer/; Python 3.10 or later, standard library)

Reads plan.tsv and runs/<run id>/ (result.json; the target CU-CP and UE2 logs); writes results/ARMFAIL.md and
results/ARMFAIL.json. The first task fails at the planned start plus J; the driver's second offer (kind-0 command
first) comes at the next 100 ms grid point after UE2's release. OAI_EBAR_ARMED_FAILURE_FREE is 1 in the evaluated
cell and 0 in the control.

Outcome classes (one per run):
  freed      OBLIGATION_FAILED of the first task with no authorization before it, UNAUTHORIZED_FAILURE_COLLECTED,
             UE2's handover ORDINARY_BOOKED, a second PREPARED with the same generation and NCC accepted (ARMED), its
             KEY_CONFIRMED by d
  fenced     OBLIGATION_FAILED with no authorization before it, no collection, UE2's handover ORDINARY_REFUSED
             reason=material_locked, the second offer answered INSTALL_REJECTED or ADMISSION_REFUSED, no key
  other      anything else, with its run ids
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stack" / "analysis"))
import task_runs as C  # noqa: E402

SCEN = ["ARMFAIL_REOFFER", "ARMFAIL_REOFFER_CTRL"]


def facts(r):
    tf = r.task_facts()
    f = {k: tf[k] for k in ("run", "scenario", "plan_line", "S_ms", "d_ms", "last_authorize_ms", "key_ms", "key_by_d", "key_operation",
                            "key_executor", "permit_return_ms", "permit_return_record", "derivations_from_arrival_nh", "nh_taken_ms",
                            "nh_restored_ms", "pairs_stored", "test_dispatch_held_ms", "collected_ms", "ue2_context_removed_at_our_cu_ms")}
    sw = C.switches(r)
    f["armed_failure_free"] = sw.get("OAI_EBAR_ARMED_FAILURE_FREE")
    f["switches_as_label"] = (sw.get("OAI_EBAR_XN_TAKEOVER"), sw.get("OAI_EBAR_XN_VERTICAL_NH"), sw.get("OAI_EBAR_ARMED_FAILURE_FREE"), sw.get("OAI_EBAR_T_HOLD_DISPATCH_UE")) == \
        ("1", "1", "0" if r.scenario.endswith("_CTRL") else "1", r.ue)
    op1 = r.op1
    fl = [x for x in tf["failures"] if x["operation"] == op1]
    f["failure_ms"] = fl[0]["ms"] if fl else None
    f["failure_condition"] = fl[0]["condition"] if fl else None
    tfail = None
    for t, n, k, x in r.ev:
        if n == "OBLIGATION_FAILED" and k.get("operation") == op1:
            tfail = t; break
    f["authorized_before_failure"] = any(n in ("OPPORTUNITY_AUTHORIZED", "FALLBACK_AUTHORIZED") and k.get("operation") == op1 and t < (tfail or 0)
                                         for t, n, k, x in r.ev)
    f["failure_minus_S_ms"] = round(f["failure_ms"] - f["S_ms"], 1) if f["failure_ms"] is not None else None
    f["collected_minus_failure_ms"] = round(f["collected_ms"][0] - f["failure_ms"], 1) if f["collected_ms"] and f["failure_ms"] is not None else None
    # UE2's own handover request
    p = r.probe(r.ue)
    f["ue2_request_answer"] = (p or {}).get("answer"); f["ue2_request_reason"] = (p or {}).get("reason"); f["ue2_request_answer_ms"] = (p or {}).get("ms")
    t, k = r.first("ORDINARY_RELEASED"); f["ue2_handover_released_ms"] = r.ms(t); f["ue2_handover_release_reason"] = (k or {}).get("reason")
    # the second offer: the PREPARED records after the failure
    first_prep = next(k for t, n, k, x in r.ev if n == "PREPARED")
    preps = [(t, k) for t, n, k, x in r.ev if n == "PREPARED" and tfail is not None and t > tfail]
    f["second_offers"] = len(preps)
    if preps:
        t2, k2 = preps[0]
        f["second_prepared_ms"] = r.ms(t2)
        f["second_operation"] = k2.get("operation")
        f["second_operation_new"] = k2.get("operation") != op1
        f["second_prepared_code"] = k2.get("code")
        f["second_same_material"] = (k2.get("generation"), k2.get("ncc"), k2.get("exposure_ns"), k2.get("endpoint_deadline_ns")) == \
            (first_prep.get("generation"), first_prep.get("ncc"), first_prep.get("exposure_ns"), first_prep.get("endpoint_deadline_ns"))
        ans = next(((t, n, k) for t, n, k, x in r.ev if t >= t2 and k.get("operation") == k2.get("operation")
                    and n in ("ARMED", "INSTALL_REJECTED", "ADMISSION_REFUSED")), None)
        f["second_answer"] = ans[1] if ans else None
        f["second_answer_code"] = ans[2].get("code") if ans else None
        f["second_answer_ms"] = r.ms(ans[0]) if ans else None
        f["second_planned_start_ms"] = r.ms(int(ans[2]["due_ns"])) if ans and ans[1] == "ARMED" else None
        fb = next((t for t, n, k, x in r.ev if n == "FALLBACK_AUTHORIZED" and k.get("operation") == k2.get("operation")), None)
        f["second_authorized_ms"] = r.ms(fb)
    else:
        for k in ("second_prepared_ms", "second_operation", "second_operation_new", "second_prepared_code", "second_same_material",
                  "second_answer", "second_answer_code", "second_answer_ms", "second_planned_start_ms", "second_authorized_ms"):
            f[k] = None
    # the failed record at the end of the run (the build's own record listing)
    fin = [x for x in r.T if "EBAR_V76_RECORD" in x and f" operation={op1} " in x]
    f["failed_record_listed_at_end"] = bool(fin) and " phase=4 " in fin[-1]
    f["records_listed_at_end"] = len({C.kvs(x).get("operation") for x in fin})
    f["chain"] = r.chain(); f["chain_times"] = r.chain_times
    f["key_tags"] = r.key_tags(tf["key_executor"])
    f["problems"] = r.result_crosscheck(tf)
    if (f["failure_ms"] is not None and not f["authorized_before_failure"] and f["collected_ms"] and f["ue2_request_answer"] == "ORDINARY_BOOKED"
            and f["second_answer"] == "ARMED" and f["second_same_material"] and f["key_by_d"] and f["key_operation"] == f["second_operation"]):
        f["class"] = (f"failed before authorization ({f['failure_condition']}), collected; UE2's handover booked and released; "
                      "second offer of the same material accepted; key confirmed by the dedicated refresh by d")
    elif (f["failure_ms"] is not None and not f["authorized_before_failure"] and not f["collected_ms"] and f["ue2_request_answer"] == "ORDINARY_REFUSED"
          and f["ue2_request_reason"] == "material_locked" and f["second_answer"] in ("INSTALL_REJECTED", "ADMISSION_REFUSED") and f["key_ms"] is None):
        f["class"] = (f"failed before authorization ({f['failure_condition']}), record kept; UE2's handover refused (material_locked); "
                      f"second offer {f['second_answer']}; no key")
    else:
        f["class"] = "other"
    return f


def sec(name, rows):
    n = len(rows)
    g = lambda k: [f.get(k) for f in rows]
    cnt = lambda v: ", ".join(f"{k}: {c}" for k, c in sorted({str(x): v.count(x) for x in v}.items()))
    T = [("switches as the label says", f"{sum(1 for x in g('switches_as_label') if x)} of {n}"),
         ("planned start S", C.fmt(C.med(g("S_ms")))),
         ("dispatch held (TEST_DISPATCH_HELD)", C.fmt(C.med([(f["test_dispatch_held_ms"] or [None])[0] for f in rows]))),
         ("failure of the first task (OBLIGATION_FAILED)", C.fmt(C.med(g("failure_ms")))),
         ("failure minus S", C.fmt(C.med(g("failure_minus_S_ms")))),
         ("failure condition", cnt(g("failure_condition"))),
         ("an authorization before the failure", f"{sum(1 for x in g('authorized_before_failure') if x)} of {n}"),
         ("record collected (UNAUTHORIZED_FAILURE_COLLECTED)", C.fmt(C.med([(f["collected_ms"] or [None])[0] for f in rows]))),
         ("collected minus the failure", C.fmt(C.med(g("collected_minus_failure_ms")))),
         ("UE2's handover request: answer/reason", cnt([f"{f['ue2_request_answer']}/{f['ue2_request_reason']}" for f in rows])),
         ("UE2's handover request: answered at", C.fmt(C.med(g("ue2_request_answer_ms")))),
         ("UE2's handover released (ORDINARY_RELEASED)", C.fmt(C.med(g("ue2_handover_released_ms")))),
         ("second offer: PREPARED records after the failure (count per run)", cnt(g("second_offers"))),
         ("second offer: prepared at", C.fmt(C.med(g("second_prepared_ms")))),
         ("second offer: a new operation", f"{sum(1 for x in g('second_operation_new') if x)} of {n}"),
         ("second offer: the same material (generation, NCC, o, d)", f"{sum(1 for x in g('second_same_material') if x)} of {n}"),
         ("second offer: PREPARED code", cnt(g("second_prepared_code"))),
         ("second offer: answer (code)", cnt([f"{f['second_answer']} ({f['second_answer_code']})" for f in rows])),
         ("second offer: answered at", C.fmt(C.med(g("second_answer_ms")))),
         ("second offer: planned start", C.fmt(C.med(g("second_planned_start_ms")))),
         ("second offer: dedicated refresh authorized", C.fmt(C.med(g("second_authorized_ms")))),
         ("key confirmed (KEY_CONFIRMED of the second offer)", C.fmt(C.med(g("key_ms")))),
         ("key confirmed by d", f"{sum(1 for x in g('key_by_d') if x)} of {n}"),
         ("executor of the key", cnt(g("key_executor"))),
         ("permit returned, record", C.fmt(C.med(g("permit_return_ms"))) + "; " + cnt(g("permit_return_record"))),
         ("NH taken at our CU (records per run)", cnt([len(f["nh_taken_ms"]) for f in rows])),
         ("UE2's derivations from the arrival's NH", cnt(g("derivations_from_arrival_nh"))),
         ("pairs stored with the material (PCI)", cnt([",".join(p["pci"] for p in f["pairs_stored"]) or "none" for f in rows])),
         ("the failed record still listed at the end of the run (EBAR_V76_RECORD phase=4)", f"{sum(1 for x in g('failed_record_listed_at_end') if x)} of {n}"),
         ("UE2's context removed at our CU during the run", f"{sum(1 for x in g('ue2_context_removed_at_our_cu_ms') if x is not None)} of {n}")]
    kt = [f["key_tags"] for f in rows]
    L = [f"## {name}", "", f"Runs: {n}.", "", "**Outcome classes**", "", C.md_classes(C.classes_table(rows)), "",
         "**Ordered event chain**", "", C.md_chains(rows), "", "**Times and facts** (ms after o)", "", "| Quantity | Value |", "|---|---|"]
    L += [f"| {a} | {b} |" for a, b in T if b not in ("-", "- ; None: 10")]
    L += ["", f"Key tags: UE2's ciphering key tag after the procedure equals the one given to our CU-UP: "
          f"{sum(1 for k in kt if k.get('ue_equals_cu'))} of {sum(1 for k in kt if k.get('ue_equals_cu') is not None)} runs with a confirmed key; "
          f"UE2 changed its PDCP key after o in {sum(1 for k in kt if k['ue2_pdcp_key_changes_after_o'])} of {n} runs.", ""]
    pr = [f for f in rows if f["problems"]]
    L.append(f"Cross-check against result.json: {'no difference' if not pr else '; '.join(f['run'] + ': ' + ', '.join(f['problems']) for f in pr)}.")
    return "\n".join(L) + "\n"


def main():
    runs = C.counted_runs("stack_reoffer", set(SCEN))
    rows = [facts(C.Run(m)) for m in runs]
    by = {s: [f for f in rows if f["scenario"] == s] for s in SCEN}
    md = ["# A refresh that fails before authorization leaves the NH and the UE free", "",
          f"{len(rows)} runs (plan lines 687-706 of `testbed/oai/plans/plan.tsv`, ten rounds, alternating). Times in ms "
          "after o; median (range). Written by `analysis/armfail_summary.py`.", ""]
    for s in SCEN:
        md.append(sec(s, by[s]))
    E, K = by["ARMFAIL_REOFFER"], by["ARMFAIL_REOFFER_CTRL"]
    fr = lambda rows, p: f"{sum(1 for f in rows if p(f))} of {len(rows)}"
    ctl = [("the failed record collected", fr(K, lambda f: bool(f["collected_ms"])), fr(E, lambda f: bool(f["collected_ms"])), "UNAUTHORIZED_FAILURE_COLLECTED"),
           ("UE2's own handover admitted", fr(K, lambda f: f["ue2_request_answer"] == "ORDINARY_BOOKED"), fr(E, lambda f: f["ue2_request_answer"] == "ORDINARY_BOOKED"),
            "ORDINARY_BOOKED / ORDINARY_REFUSED reason=material_locked of UE2"),
           ("second offer of the same material accepted", fr(K, lambda f: f["second_answer"] == "ARMED"), fr(E, lambda f: f["second_answer"] == "ARMED"),
            "PREPARED (code 1 and the failed operation in the control), then ARMED / INSTALL_REJECTED"),
           ("the NH used (taken for a refresh)", fr(K, lambda f: bool(f["nh_taken_ms"])), fr(E, lambda f: bool(f["nh_taken_ms"])), "EBAR-H1 FRESH_NH_TAKEN"),
           ("key confirmed by d", fr(K, lambda f: f["key_by_d"]), fr(E, lambda f: f["key_by_d"]), "KEY_CONFIRMED"),
           ("UE2 derives one key from the NH", fr(K, lambda f: f["derivations_from_arrival_nh"] == 1), fr(E, lambda f: f["derivations_from_arrival_nh"] == 1), "UE2 KEYDERIV"),
           ("the failed record still listed at the end", fr(K, lambda f: f["failed_record_listed_at_end"]), fr(E, lambda f: f["failed_record_listed_at_end"]), "EBAR_V76_RECORD phase=4")]
    md += ["## The control: what bars what", "", "| Quantity | Control (ARMED_FAILURE_FREE=0) | Evaluated build | Records |", "|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in ctl]
    md.append("")
    C.write("stack_reoffer", "ARMFAIL", "\n".join(md), {"runs": rows, "control": [dict(zip(("quantity", "control", "evaluated", "records"), x)) for x in ctl]})
    for s in SCEN:
        print(s, C.classes_table(by[s]).keys())


if __name__ == "__main__":
    main()
