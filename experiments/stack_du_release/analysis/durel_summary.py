#!/usr/bin/env python3
"""Table and per-run record of the DUREL runs (the DU removes UE1's context on its own; the CU's later release
command for it is answered and the claim settles).

    python -B analysis/durel_summary.py          (from experiments/stack_du_release/; Python 3.10 or later, standard library)

Reads plan.tsv and runs/<run id>/ (result.json; the target CU-CP, target DU (UE1's DU) and UE2 logs); writes
results/DUREL.md and results/DUREL.json. Times: UE1's part from UE1's ORDINARY_BOOKED at our CU, UE2's part from o.

Outcome class (one per run):
  as designed   the DU's own removal (EBAR_R5_DU CLEANUP_COMPLETE cause=ul_failure_self_release of UE1's RNTI), no
                UE Context Release Request from that DU before the command, the CU's command received for an unknown
                context (REL_CMD_RECEIVED context_known=0) and answered (REL_UNKNOWN_UE_ECHO, Release Complete sent),
                nothing removed at the command, UE1's claim settled (HOLDING_SETTLED of UE1's ordinary operation),
                UE2's key confirmed by d
  other         anything else, with its run ids
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stack" / "analysis"))
import task_runs as C  # noqa: E402


def facts(r):
    T = [x for x in r.T if C.t_of(x) is not None]
    D = [x for x in C.log(r.d, "ebarxn-target-du") if C.t_of(x) is not None]
    dd = r.res.get("du_drop") or {}
    rnti = dd.get("ue1_rnti")
    # UE1's booking: the ORDINARY_BOOKED of the pinned handover before o
    bk = next((x for x in T if "EBAR_DL event=ORDINARY_BOOKED " in x and C.t_of(x) < r.o), None)
    kb = C.kvs(bk)
    ue1 = kb.get("ue"); tb = C.t_of(bk); op1 = kb.get("operation")
    rb = lambda t: None if t is None else round((t - tb) / 1e6, 1)
    f = {"run": r.tag, "scenario": r.scenario, "plan_line": r.plan_line, "ue1_cu_id": ue1, "ue2_cu_id": r.ue}
    f["booking_ms_before_o"] = round((r.o - tb) / 1e6, 1)
    # the DU
    self_rm = [(C.t_of(x), x) for x in D if "EBAR_R5_DU event=CLEANUP_COMPLETE " in x and f" rnti={rnti} " in x and "cause=ul_failure_self_release" in x]
    f["du_drop_received_ms"] = next((rb(C.t_of(x)) for x in D if "EBAR_R_DU event=UL_FAILURE_DROP" in x and f"rnti={rnti}" in x), None)
    f["du_removed_on_its_own_ms"] = rb(self_rm[0][0]) if self_rm else None
    cmd = [(C.t_of(x), C.kvs(x)) for x in D if "EBAR_R5_DU event=REL_CMD_RECEIVED " in x and f" rnti={rnti} " in x]
    f["du_command_received_ms"] = rb(cmd[0][0]) if cmd else None
    f["du_command_context_known"] = cmd[0][1].get("context_known") if cmd else None
    echo = [(C.t_of(x), C.kvs(x)) for x in D if "EBAR_R5_DU event=REL_UNKNOWN_UE_ECHO " in x and f" rnti={rnti} " in x]
    f["du_echo_ms"] = rb(echo[0][0]) if echo else None
    f["du_echo_removal"] = echo[0][1].get("removal") if echo else None
    f["du_echo_release_complete_enqueued"] = echo[0][1].get("rel_complete_enqueued") if echo else None
    t_cmd = cmd[0][0] if cmd else None
    f["du_removed_anything_at_command"] = bool(t_cmd) and any(
        ("CLEANUP_START" in x or "RLC_MAC_REMOVED" in x) and C.t_of(x) is not None and t_cmd <= C.t_of(x) <= t_cmd + 100_000_000
        and f" rnti={rnti} " in x for x in D)
    t_self = self_rm[0][0] if self_rm else None
    f["du_release_request_before_command"] = sum(1 for x in D if "message=UEContextReleaseRequest" in x and t_self and t_cmd
                                                 and t_self - 5_000_000 <= C.t_of(x) <= t_cmd)
    # reuse of identifiers
    f["stale_rnti_given_to_another_ue_before_command"] = sum(1 for x in D if t_self and t_cmd and t_self < C.t_of(x) < t_cmd
                                                             and (f"new UE context with RNTI 0x{rnti}" in x or f"CFRA process for UE RNTI {rnti}" in x
                                                                  or f"TC-RNTI {rnti}" in x))
    f["ue2_takes_ue1_cu_id"] = (r.ue == ue1)
    # the CU
    def cu1(name, src="EBAR_DL"):
        return next((C.t_of(x) for x in T if f"{src} event={name} " in x and f" ue={ue1} " in x and f" operation={op1} " in x and C.t_of(x) >= tb), None)
    to = next((x for x in T if "EBAR_DL event=ORDINARY_TIMEOUT " in x and f" ue={ue1} " in x and C.t_of(x) >= tb), None)
    f["cu_booking_timeout_ms"] = rb(C.t_of(to)); f["cu_timeout_reason"] = C.kvs(to).get("reason")
    tx = next((C.t_of(x) for x in T if "EBAR_R5_CU event=F1_REL_CMD_TRANSMITTED " in x and f" cu_ue={ue1} " in x and " tracked=1 " in x and C.t_of(x) >= tb), None)
    f["cu_release_command_tx_ms"] = rb(tx)
    ev = next((x for x in T if "EBAR_R5_CU event=REL_EVIDENCE_ROUTED " in x and f" ue={ue1} " in x and " tracked=1 " in x and C.t_of(x) >= tb), None)
    f["cu_release_evidence_ms"] = rb(C.t_of(ev)); f["cu_release_evidence_branch"] = C.kvs(ev).get("branch")
    rl = next((x for x in T if "EBAR_DL event=ORDINARY_RELEASED " in x and f" ue={ue1} " in x and C.t_of(x) >= tb), None)
    f["cu_ordinary_released_ms"] = rb(C.t_of(rl)); f["cu_ordinary_released_reason"] = C.kvs(rl).get("reason")
    f["cu_holding_settled_ms"] = rb(cu1("HOLDING_SETTLED", "EBAR_R"))
    f["cu_release_deferred_for_target_ms"] = rb(next((C.t_of(x) for x in T if "ORDINARY_RELEASE_DEFERRED" in x and f" ue={ue1} " in x and C.t_of(x) >= tb), None))
    f["cu_release_completed_note"] = next((C.kvs(x).get("note") for x in T if "ORDINARY_RELEASE_COMPLETED" in x and f" ue={ue1} " in x and C.t_of(x) >= tb), None)
    rm = next((C.t_pfx(x) for x in T if f"(UE ID {ue1} RNTI" in x and "Remove UE context" in x and C.t_pfx(x) >= tb and C.t_pfx(x) < r.t_mat), None)
    f["ue1_context_removed_at_cu_ms"] = rb(rm)
    f["settled_minus_command_at_du_ms"] = round(f["cu_holding_settled_ms"] - f["du_command_received_ms"], 1) if f["cu_holding_settled_ms"] is not None and f["du_command_received_ms"] is not None else None
    # UE2's refresh
    tf = r.task_facts()
    for k in ("S_ms", "key_ms", "key_by_d", "key_executor", "permit_return_ms", "permit_return_record", "derivations_from_arrival_nh"):
        f[k] = tf[k]
    f["ue2_authorized_ms"] = (tf["authorizations"] or [{}])[0].get("ms")
    f["chain"] = r.chain(); f["chain_times"] = r.chain_times
    f["key_tags"] = r.key_tags(tf["key_executor"])
    f["problems"] = r.result_crosscheck(tf)
    ok = (f["du_removed_on_its_own_ms"] is not None and f["du_release_request_before_command"] == 0 and f["du_command_context_known"] == "0"
          and f["du_echo_ms"] is not None and f["du_echo_release_complete_enqueued"] == "1" and not f["du_removed_anything_at_command"]
          and f["cu_holding_settled_ms"] is not None and f["key_by_d"])
    f["class"] = ("as designed: DU removed UE1's context on its own; the CU's later Release Command answered for an unknown context, "
                  "nothing removed; UE1's claim settled; UE2's key confirmed by d" if ok else "other")
    return f


def main():
    runs = C.counted_runs("stack_du_release", {"DUREL"})
    rows = [facts(C.Run(m)) for m in runs]
    g = lambda k: [f.get(k) for f in rows]
    cnt = lambda v: ", ".join(f"{k}: {n}" for k, n in sorted({str(x): v.count(x) for x in v}.items()))
    n = len(rows)
    T = [("UE1's booking, before o", C.fmt(C.med(g("booking_ms_before_o")))),
         ("DU: the removal command received (UL_FAILURE_DROP), after the booking", C.fmt(C.med(g("du_drop_received_ms")))),
         ("DU: UE1's context removed on its own (CLEANUP_COMPLETE ul_failure_self_release)", C.fmt(C.med(g("du_removed_on_its_own_ms")))),
         ("DU: UE Context Release Request sent to the CU between its removal and the command", cnt(g("du_release_request_before_command"))),
         ("CU: UE1's booking timed out (ORDINARY_TIMEOUT)", C.fmt(C.med(g("cu_booking_timeout_ms")))),
         ("CU: time-out reason", cnt(g("cu_timeout_reason"))),
         ("CU: Release Command for UE1's context at this DU transmitted (tracked)", C.fmt(C.med(g("cu_release_command_tx_ms")))),
         ("DU: the command received (REL_CMD_RECEIVED), context known", C.fmt(C.med(g("du_command_received_ms"))) + "; context_known " + cnt(g("du_command_context_known"))),
         ("DU: answered for an unknown context (REL_UNKNOWN_UE_ECHO), Release Complete enqueued", C.fmt(C.med(g("du_echo_ms"))) + "; enqueued " + cnt(g("du_echo_release_complete_enqueued"))),
         ("DU: anything removed at the command (100 ms after it)", f"{sum(1 for x in g('du_removed_anything_at_command') if x)} of {n}"),
         ("CU: release evidence routed (tracked), branch", C.fmt(C.med(g("cu_release_evidence_ms"))) + "; " + cnt(g("cu_release_evidence_branch"))),
         ("CU: the release of the handover's target context waited for (ORDINARY_RELEASE_DEFERRED)", C.fmt(C.med(g("cu_release_deferred_for_target_ms")))),
         ("CU: ORDINARY_RELEASED, reason", C.fmt(C.med(g("cu_ordinary_released_ms"))) + "; " + cnt(g("cu_ordinary_released_reason"))),
         ("CU: UE1's claim settled (HOLDING_SETTLED)", C.fmt(C.med(g("cu_holding_settled_ms")))),
         ("CU: settled minus the command's arrival at the DU", C.fmt(C.med(g("settled_minus_command_at_du_ms")))),
         ("CU: UE1's context removed", C.fmt(C.med(g("ue1_context_removed_at_cu_ms")))),
         ("the stale RNTI given to another UE at that DU between the removal and the command", cnt(g("stale_rnti_given_to_another_ue_before_command"))),
         ("UE2 arrives with UE1's former CU UE number", f"{sum(1 for x in g('ue2_takes_ue1_cu_id') if x)} of {n}"),
         ("UE2: authorization (ms after o)", C.fmt(C.med(g("ue2_authorized_ms")))),
         ("UE2: executor of the key", cnt(g("key_executor"))),
         ("UE2: key confirmed (ms after o)", C.fmt(C.med(g("key_ms")))),
         ("UE2: key confirmed by d", f"{sum(1 for x in g('key_by_d') if x)} of {n}"),
         ("UE2: permit returned (ms after o), record", C.fmt(C.med(g("permit_return_ms"))) + "; " + cnt(g("permit_return_record"))),
         ("UE2: derivations from the arrival's NH", cnt(g("derivations_from_arrival_nh")))]
    kt = [f["key_tags"] for f in rows]
    md = ["# DUREL: a UE context the DU removed on its own", "",
          f"{n} runs (plan lines 607-616 of `testbed/oai/plans/plan.tsv`). UE1's part in ms after UE1's booking, UE2's part in ms after o; median (range). "
          "Written by `analysis/durel_summary.py`.", "", "## Outcome classes", "", C.md_classes(C.classes_table(rows)), "",
          "## UE2's chain", "", C.md_chains(rows), "", "## Times", "", "| Quantity | Value |", "|---|---|"]
    md += [f"| {a} | {b} |" for a, b in T]
    md += ["", f"Key tags: UE2's ciphering key tag after the procedure equals the one given to our CU-UP in {sum(1 for k in kt if k.get('ue_equals_cu'))} of {n} runs.", ""]
    pr = [f for f in rows if f["problems"]]
    md.append(f"Cross-check against result.json: {'no difference' if not pr else '; '.join(f['run'] + ': ' + ', '.join(f['problems']) for f in pr)}.")
    dd = [(r.get("du_drop") or {}) for r in [C.Run(m).res for m in runs]]
    md.append(f"Driver's record (`du_drop` in result.json) agrees: command after the DU's own removal in {sum(1 for x in dd if x.get('command_after_own_removal'))} of {n}, "
              f"nothing removed at the command in {sum(1 for x in dd if x.get('du_removed_anything_at_command') is False)} of {n}, CU settled in {sum(1 for x in dd if x.get('cu_settled'))} of {n}.")
    C.write("stack_du_release", "DUREL", "\n".join(md) + "\n", {"runs": rows})
    print(C.classes_table(rows).keys())


if __name__ == "__main__":
    main()
