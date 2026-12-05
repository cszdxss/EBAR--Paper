#!/usr/bin/env python3
"""The series replanning (MK1, MK0): a reservation re-planned inside its window to admit another UE's handover, from
the stored runs only.

    python -B analysis/replanning.py [--out results]

Reads   plan.tsv (series replanning), runs/<run id>/{result.json, ipsec.json, *.log.gz}; for the EBAR_ROOM table the
        target CU-CP log of every run of experiments/stack, stack_directed and stack_variants
Uses    e2e_summarize.summarize, so interruption, synchronizations, key confirmation time and margin to d are defined
        as in the main series.
Writes  <out>/replanning.jsonl, <out>/REPLANNING.md and <out>/EBAR_ROOM_LINES.md (EBAR_ROOM lines in every stored run
        of the three directories).

Schedule: K = 1, C_start = 2, d = o + 3.1 s; UE2's refresh installed with its planned start at o + 900 ms (dedicated,
local=7); UE1's ordinary handover request at o + 350 ms, repeated every 100 ms until booked.
Expected
  MK1  UE1 booked at its first request; exactly one EBAR_ROOM event=REPLANNED of UE2's operation, old start o + 900,
       new start o + 1200, for_procedure=ordinary, for_ue = UE1, set_size=1, at the booking's instant; UE1 not refused;
       FALLBACK_AUTHORIZED of the refresh at its new start (1200 <= a < 1250 ms) and not before; KEY_CONFIRMED code 0 at
       or before d after the attributed E1 answer; no OBLIGATION_FAILED; permits returned.
  MK0  the CU's EBAR_ROOM event=POLICY enabled=0 line; no REPLANNED; UE1's first request refused with code 5
       (capacity); UE1 refused (code 5 before the refresh starts, code 8 while it runs) until the refresh's holding has
       settled, then booked; FALLBACK_AUTHORIZED at 900 <= a < 950 ms; KEY_CONFIRMED at or before d after the
       attributed E1 answer; no OBLIGATION_FAILED; permits returned.
Refusals are kept apart: code 5 = capacity, 8 = busy, a refusal within 5 ms after an EBAR_ROOM event=COMMIT_REFUSED line
of the same UE (a plan was found but its commit check failed; the request is then refused with code 5) is counted as
refused at the commit instant, and an install refused with code 4 (stale plan version) is never counted as a capacity
refusal.
"""
import gzip, json, re, statistics, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402
import e2e_summarize as S                                             # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)"); KV = re.compile(r"(\w+)=([-\w.]+)")
MS = 1_000_000
DUE0, NEW1, REQ1 = 900, 1200, 350
COMMON = {"PREPARED", "F1_IDENTITY_RESERVE_TAKEN", "ARMED", "MOVE_FIRST_POLICY", "F1_IDENTITY_RESERVE_RELEASED",
          "RRC_SENT_BOUND", "KEY_CONFIRMED", "SAMECELL_RESOURCES_RETIRED", "RESOURCE_RELEASED", "HOLDING_SETTLED",
          "FALLBACK_AUTHORIZED"}
MUSTNOT = {"OBLIGATION_FAILED", "OPPORTUNITY_AUTHORIZED", "ORDINARY_HO_RIDE", "RELOCATION_ADMITTED"}


def cu_lines(d):
    return gzip.open(d / "ebarxn-target-cucp.log.gz", "rt", encoding="utf-8", errors="replace").read().splitlines()


def parse(lines):
    ev = []
    for ln in lines:
        if "EBAR_" not in ln:
            continue
        f = dict(KV.findall(ln)); m = T_NS.search(ln)
        f["_t"] = int(m.group(1)) if m else None; f["_l"] = ln
        ev.append(f)
    return ev


def extra(d, scen):
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}
    if "exposure_ns_t_h" not in ob:
        return {}
    t0 = int(ob["exposure_ns_t_h"]); op = str(ob["operation"]); ids = r.get("ue_ids") or {}
    ue2 = str(ids.get("UE2_target")); ue1 = str(ids.get("UE1_target")); dline = int(ob["endpoint_deadline_ns"])
    rel = lambda t: round((t - t0) / 1e6, 1) if t else None
    ev = parse(cu_lines(d))
    # the refresh's own lines: its operation and UE2 (an ordinary booking of UE1 can carry the same operation number)
    dl = [e for e in ev if "EBAR_DL " in e["_l"] and e.get("operation") == op and e.get("ue") == ue2]
    names = [e.get("event") for e in dl]
    first = lambda n: next((e for e in dl if e.get("event") == n), None)
    room = [e for e in ev if "EBAR_ROOM " in e["_l"]]
    repl = [e for e in room if e.get("event") == "REPLANNED"]
    pol = [e for e in room if e.get("event") == "POLICY"]
    u1 = [e for e in ev if "EBAR_DL " in e["_l"] and e.get("ue") == ue1 and str(e.get("event", "")).startswith("ORDINARY_")
          and e.get("event") not in ("ORDINARY_HO_NO_OBLIGATION",) and (e["_t"] or 0) >= t0]
    answers = [e for e in u1 if e.get("event") in ("ORDINARY_BOOKED", "ORDINARY_DEFERRED", "ORDINARY_REFUSED")]
    booked = next((e for e in answers if e.get("event") == "ORDINARY_BOOKED"), None)
    released = next((e for e in u1 if e.get("event") == "ORDINARY_RELEASED" and booked and e.get("operation") == booked.get("operation")), None)
    refusals = [e for e in answers if e.get("event") != "ORDINARY_BOOKED" and (not booked or e["_t"] < booked["_t"])]
    # a plan found but refused at the commit instant (EBAR_ROOM event=COMMIT_REFUSED reason=..., then the request's
    # refusal line): its own category, neither capacity nor stale version
    cref = [e for e in room if e.get("event") == "COMMIT_REFUSED"]
    cref_ue1 = [c for c in cref if c.get("for_ue") == ue1]
    by_commit = [e for e in refusals if any(0 <= (e["_t"] or 0) - (c["_t"] or 0) <= 5 * MS for c in cref_ue1)]
    cap = [e for e in refusals if e not in by_commit and e.get("code") == "5"]
    inst4 = [e for e in ev if e.get("event") == "INSTALL_REJECTED" and e.get("code") == "4" and e.get("ue") == ue2]
    fb = first("FALLBACK_AUTHORIZED"); kc = next((e for e in dl if e.get("event") == "KEY_CONFIRMED" and e.get("code", "0") == "0"), None)
    settled = first("HOLDING_SETTLED") or first("SAMECELL_RESOURCES_RETIRED")
    mine = [e for e in ev if e.get("operation") == op and e.get("ue") == ue2]
    evd = next((e for e in mine if "EBAR_E1X4 event=UP_EVIDENCED " in e["_l"]), None)
    upc = next((e for e in mine if "EBAR_E1X4 event=UP_COMPLETED " in e["_l"]), None)
    snaps = (r.get("snapshots") or {}).get("final") or []
    sn = dict(KV.findall(next((x for x in snaps if "EBAR_V76_SNAPSHOT" in x), "")))
    rec = dict(KV.findall(next((x for x in snaps if "EBAR_V76_RECORD" in x and f"operation={op} " in x), "")))
    ords = [dict(KV.findall(x)) for x in snaps if "EBAR_V76_ORDINARY" in x]
    rp = repl[0] if repl else {}
    x = {
        "ue1_answers": [f"{e.get('event')}:{e.get('code')}:{e.get('reason')}@{rel(e['_t'])}" for e in answers][:30],
        "ue1_first_answer": (answers[0].get("event"), answers[0].get("code")) if answers else None,
        "ue1_first_answer_ms": rel(answers[0]["_t"]) if answers else None,
        "ue1_refusals_before_booking": len(refusals),
        "ue1_refusal_codes": sorted({e.get("code") for e in refusals}),
        "ue1_refusals_capacity": len(cap), "ue1_refusals_commit_refused": len(by_commit),
        "commit_refused_lines": len(cref), "commit_refused_reasons": sorted({str(c.get("reason")) for c in cref}),
        "ue1_booked_ms": rel(booked["_t"]) if booked else None,
        "ue1_released_ms": rel(released["_t"]) if released else None,
        "replanned_lines": len(repl), "policy_lines": [e.get("enabled") for e in pol],
        "replanned_operation_is_ue2": bool(rp) and rp.get("operation") == op,
        "replanned_old_ms": rel(int(rp["old_due_ns"])) if rp.get("old_due_ns") else None,
        "replanned_new_ms": rel(int(rp["new_due_ns"])) if rp.get("new_due_ns") else None,
        "replanned_for": (rp.get("for_procedure"), rp.get("for_ue"), rp.get("set_size")) if rp else None,
        "replanned_ms": rel(rp["_t"]) if rp else None,
        "replanned_minus_booked_ms": round((booked["_t"] - rp["_t"]) / 1e6, 3) if rp and booked else None,
        "replanned_version": rp.get("version"),
        "install_rejected_stale_version": len(inst4),
        "fallback_ms": rel(fb["_t"]) if fb else None,
        "fallback_count": names.count("FALLBACK_AUTHORIZED"),
        "settled_ms": rel(settled["_t"]) if settled else None,
        "ue1_booked_minus_settled_ms": round((booked["_t"] - settled["_t"]) / 1e6, 1) if booked and settled else None,
        "key_ms": rel(kc["_t"]) if kc else None, "margin_ms": round((dline - kc["_t"]) / 1e6, 1) if kc else None,
        "e1_attributed": bool(kc and evd and upc and evd["_t"] <= upc["_t"] <= kc["_t"]) if kc else None,
        "must_not_present": sorted(MUSTNOT & set(names)),
        "unexpected": sorted(set(names) - COMMON - MUSTNOT - {"ORDINARY_HO_NO_OBLIGATION"}),
        "permits_returned": bool(ords) and all(o.get("state") == "2" for o in ords) and sn.get("active_identity") == "0"
                            and sn.get("reserved_identity") == "0" and rec.get("holding") == "0" and rec.get("released") == "1",
        "mk_record": r.get("mk"),
        "events_in_order": " > ".join(f"{n}@{rel(e['_t'])}" for n, e in zip(names, dl)
                                      if n not in ("F1_IDENTITY_RESERVE_TAKEN", "F1_IDENTITY_RESERVE_RELEASED")),
    }
    if scen == "MK1":
        x["as_expected"] = bool(
            x["ue1_first_answer"] == ("ORDINARY_BOOKED", "0") and x["ue1_refusals_before_booking"] == 0
            and x["replanned_lines"] == 1 and x["replanned_operation_is_ue2"]
            and x["replanned_old_ms"] is not None and abs(x["replanned_old_ms"] - DUE0) < 0.5
            and x["replanned_new_ms"] is not None and abs(x["replanned_new_ms"] - NEW1) < 0.5
            and x["replanned_for"] == ("ordinary", ue1, "1") and x["replanned_minus_booked_ms"] is not None
            and 0 <= x["replanned_minus_booked_ms"] <= 5
            and x["fallback_count"] == 1 and x["fallback_ms"] is not None and NEW1 <= x["fallback_ms"] < NEW1 + 50
            and x["key_ms"] is not None and x["margin_ms"] >= 0 and x["e1_attributed"] is True
            and not x["must_not_present"] and x["permits_returned"] and x["policy_lines"] == []
            and x["commit_refused_lines"] == 0)
    elif scen == "MK0":
        x["as_expected"] = bool(
            x["policy_lines"] == ["0"] and x["replanned_lines"] == 0
            and x["ue1_first_answer"] is not None and x["ue1_first_answer"][1] == "5"
            and x["ue1_refusals_before_booking"] >= 1 and set(x["ue1_refusal_codes"]) <= {"5", "8"}
            and x["ue1_booked_ms"] is not None and x["ue1_booked_minus_settled_ms"] is not None and x["ue1_booked_minus_settled_ms"] >= 0
            and x["fallback_count"] == 1 and x["fallback_ms"] is not None and DUE0 <= x["fallback_ms"] < DUE0 + 50
            and x["key_ms"] is not None and x["margin_ms"] >= 0 and x["e1_attributed"] is True
            and not x["must_not_present"] and x["permits_returned"] and x["commit_refused_lines"] == 0)
    return x


def ipsec_of(d):
    try:
        return json.loads((d / "ipsec.json").read_text(encoding="utf-8")).get("verdict")
    except (OSError, ValueError):
        return None


rows = []
for m in RUNS.records(dirs=("stack",), series=("replanning",)):
    row, checks = S.summarize(m["tag"], m)
    keep = {k: row.get(k) for k in ("tag", "scenario", "label", "reservation", "executor",
                                    "syncs_after_o", "sync_kinds", "sync_I_UL_ms", "sum_I_UL_ms", "key_change_syncs",
                                    "t_authorized_ms", "t_key_confirmed_ms", "margin_to_deadline_ms", "due_ms", "deadline_ms",
                                    "K", "second_target_delay_ms", "other_sync_kinds", "other_booked_ms", "other_released_ms",
                                    "settled_by", "t_cp_ms", "t_e1_ms")}
    keep["image"] = m["image"]; keep["status"] = m["status"]; keep["ipsec"] = ipsec_of(m["run_dir"])
    if m["status"] == "OK":
        keep.update(extra(m["run_dir"], m["scenario"]))
    rows.append(keep)
out = HERE.parent / RUNS.arg("--out", "results"); out.mkdir(parents=True, exist_ok=True)
(out / "replanning.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def stat(v):
    """median (range), n; the value alone when the range is one value; 'to' between the ends when one is negative."""
    v = [x for x in v if isinstance(x, (int, float))]
    if not v:
        return "–"
    lo, hi = min(v), max(v)
    if lo == hi:
        return f"{statistics.median(v):.1f}, n={len(v)}"
    return f"{statistics.median(v):.1f} ({lo:.1f}{' to ' if lo < 0 or hi < 0 else '–'}{hi:.1f}), n={len(v)}"


md = ["# A reservation re-planned to admit another UE's handover (series replanning)", "",
      f"Build: {', '.join(sorted({str(r.get('image')) for r in rows}))}. Runs: {len(rows)}. Times in ms from o (the instant the CU "
      "records sending UE2's Path Switch Request); d = o + 3100 ms. K = 1. UE2's planned start at installation o + 900; "
      "UE1's ordinary request at o + 350, repeated every 100 ms until booked. Interruption, synchronizations and key "
      "confirmation as in the main series (`e2e_summarize.summarize`). Median (range), n.", ""]
groups = [g for g in ("MK1", "MK0") if any(r["scenario"] == g for r in rows)]
md += ["| | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
G = {g: [r for r in rows if r["scenario"] == g] for g in groups}
V = {g: [r for r in G[g] if r.get("status") == "OK"] for g in groups}
line = lambda name, f: md.append(f"| {name} | " + " | ".join(f(g) for g in groups) + " |")
cnt = lambda g, f: f"{sum(1 for r in V[g] if f(r))}/{len(V[g])}"
line("runs", lambda g: f"{len(V[g])}")
line("IPsec PROTECTED", lambda g: cnt(g, lambda r: r.get("ipsec") == "PROTECTED"))
line("UE1's first request: answer", lambda g: "; ".join(sorted({f"{a[0]}, code {a[1]}" if a else "–" for a in (r.get('ue1_first_answer') for r in V[g])})))
line("UE1's refusals before its booking", lambda g: stat([r.get("ue1_refusals_before_booking") for r in V[g]]))
line("… their codes (5 capacity, 8 busy)", lambda g: "; ".join(sorted({",".join(r.get("ue1_refusal_codes") or []) or "none" for r in V[g]})))
line("UE1 booked", lambda g: stat([r.get("ue1_booked_ms") for r in V[g]]))
line("UE1's permit returned (ORDINARY_RELEASED)", lambda g: stat([r.get("ue1_released_ms") for r in V[g]]))
line("UE1 booked − refresh's holding settled", lambda g: stat([r.get("ue1_booked_minus_settled_ms") for r in V[g]]))
line("EBAR_ROOM REPLANNED lines per run", lambda g: ",".join(sorted({str(r.get('replanned_lines')) for r in V[g]})))
line("… old / new planned start", lambda g: stat([r.get("replanned_old_ms") for r in V[g]]) + " / " + stat([r.get("replanned_new_ms") for r in V[g]]))
line("… for: procedure, UE, set size", lambda g: "; ".join(sorted({f"{x[0]}, CU UE {x[1]}, set of {x[2]}" if x else "–" for x in (r.get('replanned_for') for r in V[g])})))
line("… booking − re-plan line", lambda g: stat([r.get("replanned_minus_booked_ms") for r in V[g]]))
line("… of them for capacity (code 5) / refused at the commit instant (COMMIT_REFUSED)",
     lambda g: stat([r.get("ue1_refusals_capacity") for r in V[g]]) + " / " + stat([r.get("ue1_refusals_commit_refused") for r in V[g]]))
line("EBAR_ROOM COMMIT_REFUSED lines per run", lambda g: ",".join(sorted({str(r.get('commit_refused_lines')) for r in V[g]}))
     + ("".join(f" ({x})" for x in ["; ".join(sorted({y for r in V[g] for y in (r.get('commit_refused_reasons') or [])}))] if x)))
line("install refused for a stale plan version (code 4)", lambda g: stat([r.get("install_rejected_stale_version") for r in V[g]]))
line("refresh authorized (FALLBACK_AUTHORIZED)", lambda g: stat([r.get("fallback_ms") for r in V[g]]))
line("key confirmed after o", lambda g: stat([r.get("key_ms") for r in V[g]]))
line("margin to d", lambda g: stat([r.get("margin_ms") for r in V[g]]))
line("key confirmed with the attributed E1 answer", lambda g: cnt(g, lambda r: r.get("e1_attributed") is True))
line("UE2 synchronizations after o", lambda g: "; ".join(sorted({f"{r.get('syncs_after_o')} ({r.get('sync_kinds')})" for r in V[g]})))
line("UE2 interruption, sum of I_UL", lambda g: stat([r.get("sum_I_UL_ms") for r in V[g]]))
line("permits returned (final snapshot)", lambda g: cnt(g, lambda r: r.get("permits_returned") is True))
line("outcome as expected", lambda g: cnt(g, lambda r: r.get("as_expected") is True))
v1 = lambda x: "–" if x is None else f"{x:.1f}" if isinstance(x, float) else str(x)
md += ["", "## Per run", "", "UE1's answers and the refresh's events in order: `replanning.jsonl`.", "",
       "| Run | UE1's refusals before its booking | UE1 booked | UE1's permit returned | UE2's planned start | Refresh authorized | Key confirmed | Margin to d |",
       "|---|---|---|---|---|---|---|---|"]
for r in sorted(rows, key=lambda r: (groups.index(r["scenario"]) if r["scenario"] in groups else 9, r["tag"])):
    ps = (f"{r['replanned_old_ms']:.0f} → {r['replanned_new_ms']:.0f}" if r.get("replanned_old_ms") is not None and r.get("replanned_new_ms") is not None
          else v1(r.get("due_ms")))
    md.append(f"| `{r['tag']}` | {v1(r.get('ue1_refusals_before_booking'))} | {v1(r.get('ue1_booked_ms'))} | {v1(r.get('ue1_released_ms'))} | {ps} | "
              f"{v1(r.get('fallback_ms'))} | {v1(r.get('key_ms'))} | {v1(r.get('margin_ms'))} |")
(out / "REPLANNING.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md[:34]))

# EBAR_ROOM lines in every stored run of the three directories: REPLANNED is expected in MK1 only (one per run)
agg = {}
for m in RUNS.records():
    d = m["run_dir"]
    if not (d / "ebarxn-target-cucp.log.gz").exists():
        continue
    ls = [ln for ln in cu_lines(d) if "EBAR_ROOM " in ln]
    k = (m["directory"], m["series"], m["scenario"]); a = agg.setdefault(k, [0, 0, 0, 0, 0]); n = sum("event=REPLANNED" in ln for ln in ls)
    a[0] += 1; a[1] += n > 0; a[2] += n; a[3] += sum("event=COMMIT_REFUSED" in ln for ln in ls); a[4] += sum("event=POLICY" in ln for ln in ls)
tab = ["# EBAR_ROOM lines in every stored run", "",
       "Lines of the target CU-CP: `REPLANNED` (a reservation moved to admit another UE's handover), `COMMIT_REFUSED` (a plan "
       "refused at its commit), `POLICY` (the test switch that turns re-planning off). Per series and scenario in `replanning.jsonl` "
       "for the series `replanning`.", "",
       "| Directory | Runs | Runs with REPLANNED (scenarios) | REPLANNED lines | COMMIT_REFUSED lines | POLICY lines (scenarios) |",
       "|---|---|---|---|---|---|"]
for dn in sorted({k[0] for k in agg}, key=lambda x: ("stack", "stack_directed", "stack_variants").index(x) if x in ("stack", "stack_directed", "stack_variants") else 9):
    it = [(k, a) for k, a in agg.items() if k[0] == dn]
    tot = [sum(a[i] for _, a in it) for i in range(5)]
    rsc = ", ".join(sorted({k[2] for k, a in it if a[1]}))
    psc = ", ".join(sorted({k[2] for k, a in it if a[4]}))
    tab.append(f"| {dn} | {tot[0]} | {tot[1]}" + (f" ({rsc})" if rsc else "") + f" | {tot[2]} | {tot[3]} | {tot[4]}" + (f" ({psc})" if psc else "") + " |")
unexpected = [f"{se} {c}" for (dn, se, c), a in agg.items() if a[1] and c != "MK1"]
cr = [f"{se} {c}" for (dn, se, c), a in agg.items() if a[3]]
tab += ["", f"Runs: {sum(a[0] for a in agg.values())}. Runs with REPLANNED outside MK1: {'none' if not unexpected else ', '.join(unexpected)}.",
        f"Series and scenarios with a COMMIT_REFUSED line: {'none' if not cr else ', '.join(cr)}."]
(out / "EBAR_ROOM_LINES.md").write_text("\n".join(tab) + "\n", encoding="utf-8")
print("\n".join(tab[-3:]))
