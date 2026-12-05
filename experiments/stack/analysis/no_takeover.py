#!/usr/bin/env python3
"""The series no_takeover (MF7, MF3): UE2's request is made unable to take the refresh over, from the stored runs only.

    python -B analysis/no_takeover.py [--out results]

Reads   plan.tsv (series no_takeover), runs/<run id>/{result.json, *.log.gz}, and IPSEC verdicts from runs/<run id>/ipsec.json
Uses    e2e_summarize.summarize, so target delay (UE2's first request to its RRCReconfigurationComplete in cell C),
        interruption (sum of I_UL over UE2's synchronizations after o), synchronizations, key confirmation time and
        margin to d are defined as in the main series.
Writes  <out>/no_takeover.jsonl and <out>/NO_TAKEOVER.md

Per run, from the target CU-CP log (lines of UE2's refresh operation and UE2's CU UE number): the expected lines of the
scenario, every EBAR_DL event of the operation (to list lines that are not expected), the attributed E1 answer
(UP_EVIDENCED, then UP_COMPLETED, at or before KEY_CONFIRMED), the account's final snapshot (permits returned: every
ordinary booking released, no identity held, the refresh's record released).
"""
import gzip, json, re, statistics, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402
import e2e_summarize as S                                             # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)"); KV = re.compile(r"(\w+)=([-\w.]+)")

# expected EBAR_DL events of the refresh operation per scenario, beyond the common ones (PREPARED, ARMED, ...)
COMMON = {"PREPARED", "F1_IDENTITY_RESERVE_TAKEN", "ARMED", "MOVE_FIRST_POLICY", "F1_IDENTITY_RESERVE_RELEASED",
          "RRC_SENT_BOUND", "KEY_CONFIRMED", "SAMECELL_RESOURCES_RETIRED", "RESOURCE_RELEASED", "HOLDING_SETTLED"}
EXPECT = {   # scenario -> (must appear, must not appear, may appear)
    "MF7": ({"TEST_RIDE_NOT_ELIGIBLE", "RELOCATION_ADMITTED", "RELOCATION_SOURCE_RETIRED", "RELOCATION_REQUALIFIED",
             "FALLBACK_AUTHORIZED", "KEY_CONFIRMED"},
            {"RELOCATION_ADVANCED", "OPPORTUNITY_AUTHORIZED", "ORDINARY_HO_RIDE", "OBLIGATION_FAILED"},
            {"ORDINARY_HO_TICKET_CONSUMED"}),
    "MF3": ({"TEST_RIDE_NOT_ELIGIBLE", "ORDINARY_HO_REFUSED_SOURCE_LOCK", "FALLBACK_AUTHORIZED", "KEY_CONFIRMED"},
            {"RELOCATION_ADMITTED", "RELOCATION_ADVANCED", "OPPORTUNITY_AUTHORIZED", "ORDINARY_HO_RIDE", "OBLIGATION_FAILED"},
            {"ORDINARY_HO_NO_OBLIGATION"}),     # the handover served after the refresh has run
}
N_TEST = {"MF7": 1, "MF3": None}   # TEST_RIDE_NOT_ELIGIBLE lines expected (MF3: one or more)
test_ok = lambda g, n: (n is not None and n >= 1) if N_TEST.get(g) is None else n == N_TEST.get(g)
N_MOVES = {"MF7": 1, "MF3": 0}     # RELOCATION_ADMITTED lines expected
SYNCS = {"MF7": "handover>refresh_intracell", "MF3": "refresh_intracell>handover"}   # UE2's synchronizations after o


def cu_lines(d):
    return gzip.open(d / "ebarxn-target-cucp.log.gz", "rt", encoding="utf-8", errors="replace").read().splitlines()


def extra(d, scen):
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    ob = r.get("obligation") or {}
    if "exposure_ns_t_h" not in ob:
        return {}
    t0 = int(ob["exposure_ns_t_h"]); op = str(ob["operation"]); ue = str((r.get("ue_ids") or {}).get("UE2_target"))
    ev = []
    for ln in cu_lines(d):
        if "EBAR_" not in ln:
            continue
        f = dict(KV.findall(ln)); m = T_NS.search(ln)
        f["_t"] = int(m.group(1)) if m else None; f["_l"] = ln
        ev.append(f)
    # the refresh's lines are those of its operation and of UE2 (an ordinary booking of another UE can carry the same
    # operation number)
    dl = [e for e in ev if " event=" in e["_l"] and "EBAR_DL " in e["_l"] and e.get("operation") == op and e.get("ue") == ue]
    names = [e.get("event") for e in dl]
    test = [e for e in ev if "event=TEST_RIDE_NOT_ELIGIBLE" in e["_l"]]
    must, mustnot, may = EXPECT.get(scen, (set(), set(), set()))
    seen = set(names) | ({"TEST_RIDE_NOT_ELIGIBLE"} if test else set())
    unexpected = sorted(seen - must - may - COMMON - mustnot)
    rel = lambda e: round((e["_t"] - t0) / 1e6, 1) if e and e.get("_t") else None
    firstev = lambda n: next((e for e in dl if e.get("event") == n), None)
    mine = [e for e in ev if e.get("operation") == op and e.get("ue") == ue]
    k = next((e for e in mine if "EBAR_DL event=KEY_CONFIRMED " in e["_l"] and e.get("code", "0") == "0"), None)
    evd = next((e for e in mine if "EBAR_E1X4 event=UP_EVIDENCED " in e["_l"]), None)
    upc = next((e for e in mine if "EBAR_E1X4 event=UP_COMPLETED " in e["_l"]), None)
    snaps = (r.get("snapshots") or {}).get("final") or []
    sn = dict(KV.findall(next((x for x in snaps if "EBAR_V76_SNAPSHOT" in x), "")))
    rec = dict(KV.findall(next((x for x in snaps if "EBAR_V76_RECORD" in x and f"operation={op} " in x), "")))
    ords = [dict(KV.findall(x)) for x in snaps if "EBAR_V76_ORDINARY" in x]
    return {
        "test_line_count": len(test), "test_line_ms": rel(test[0]) if test else None,
        "events_in_order": " > ".join(f"{n}@{rel(e)}" for n, e in zip(names, dl) if n not in ("F1_IDENTITY_RESERVE_TAKEN", "F1_IDENTITY_RESERVE_RELEASED")),
        "must_missing": sorted(must - seen), "must_not_present": sorted(mustnot & seen), "unexpected": unexpected,
        "relocation_admitted_ms": rel(firstev("RELOCATION_ADMITTED")), "source_retired_ms": rel(firstev("RELOCATION_SOURCE_RETIRED")),
        "requalified_ms": rel(firstev("RELOCATION_REQUALIFIED")), "advanced": names.count("RELOCATION_ADVANCED"),
        "n_relocations": names.count("RELOCATION_ADMITTED"),
        "fallback_ms": rel(firstev("FALLBACK_AUTHORIZED")), "opportunity_ms": rel(firstev("OPPORTUNITY_AUTHORIZED")),
        "refused_source_lock": names.count("ORDINARY_HO_REFUSED_SOURCE_LOCK"),
        "e1_attributed": bool(k and evd and upc and evd["_t"] <= upc["_t"] <= k["_t"]) if k else None,
        "final_snapshot": {"ordinary_bookings": len(ords), "ordinary_released": sum(o.get("state") == "2" for o in ords),
                           "active_identity": sn.get("active_identity"), "reserved_identity": sn.get("reserved_identity"),
                           "record_holding": rec.get("holding"), "record_released": rec.get("released"), "record_confirmed": rec.get("confirmed")},
        "permits_returned": bool(ords) and all(o.get("state") == "2" for o in ords) and sn.get("active_identity") == "0"
                            and sn.get("reserved_identity") == "0" and rec.get("holding") == "0" and rec.get("released") == "1",
        "no_ride_switch": r.get("no_ride_switch"),
    }


def ipsec_of(d):
    try:
        return json.loads((d / "ipsec.json").read_text(encoding="utf-8")).get("verdict")
    except (OSError, ValueError):
        return None


rows = []
for m in RUNS.records(dirs=("stack",), series=("no_takeover",)):
    row, checks = S.summarize(m["tag"], m)
    keep = {k: row.get(k) for k in ("tag", "scenario", "label", "reservation", "mode_echo_matches",
                                    "executor", "movement_taken_up_as", "movement_taken_up_ms", "refreshed_request_ms",
                                    "refreshed_handover_start_ms", "refreshed_target_delay_ms", "syncs_after_o", "sync_kinds",
                                    "sync_start_ms", "sync_I_UL_ms", "sum_I_UL_ms", "handover_I_UL_ms", "refresh_I_UL_ms",
                                    "key_change_syncs", "refreshed_target_pci", "t_authorized_ms", "t_key_confirmed_ms",
                                    "margin_to_deadline_ms", "due_ms", "deadline_ms", "relocation", "requests_refused_while_reserved",
                                    "rel_cmd_recorded", "rel_complete_matched", "rel_senders", "settled_by", "K",
                                    "second_target_delay_ms", "other_sync_kinds", "config")}
    keep["image"] = m["image"]; keep["status"] = m["status"]; keep["ipsec"] = ipsec_of(m["run_dir"])
    if m["status"] == "OK":
        keep.update(extra(m["run_dir"], m["scenario"]))
        g = m["scenario"]
        keep["as_expected"] = bool(not keep.get("must_missing") and not keep.get("must_not_present")
                                   and test_ok(g, keep.get("test_line_count")) and keep.get("n_relocations") == N_MOVES.get(g)
                                   and keep.get("margin_to_deadline_ms") is not None and keep["margin_to_deadline_ms"] >= 0
                                   and keep.get("e1_attributed") is True and keep.get("permits_returned") is True
                                   and (g not in SYNCS or keep.get("sync_kinds") == SYNCS[g]))
    rows.append(keep)
out = HERE.parent / RUNS.arg("--out", "results"); out.mkdir(parents=True, exist_ok=True)
(out / "no_takeover.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def stat(v):
    """median (range), n; the value alone when the range is one value; 'to' between the ends when one is negative."""
    v = [x for x in v if isinstance(x, (int, float))]
    if not v:
        return "–"
    lo, hi = min(v), max(v)
    if lo == hi:
        return f"{statistics.median(v):.1f}, n={len(v)}"
    return f"{statistics.median(v):.1f} ({lo:.1f}{' to ' if lo < 0 or hi < 0 else '–'}{hi:.1f}), n={len(v)}"


md = ["# UE2's request unable to take the refresh over (series no_takeover)", "",
      f"Build: {', '.join(sorted({str(r.get('image')) for r in rows}))}. Runs: {len(rows)}. "
      "Times in ms from o (the instant the CU records sending UE2's Path Switch Request); d = o + 3100 ms. Target delay, "
      "interruption and synchronizations as in the main series (`e2e_summarize.summarize`). Median (range), n.", ""]
groups = sorted({r["scenario"] for r in rows}, key=lambda s: ("MF7", "MF3").index(s) if s in ("MF7", "MF3") else 9)
md += ["| | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
G = {g: [r for r in rows if r["scenario"] == g] for g in groups}
V = {g: [r for r in G[g] if r.get("status") == "OK"] for g in groups}
line = lambda name, f: md.append(f"| {name} | " + " | ".join(f(g) for g in groups) + " |")
line("runs", lambda g: f"{len(V[g])}")
line("IPsec PROTECTED", lambda g: f"{sum(r.get('ipsec') == 'PROTECTED' for r in V[g])}/{len(V[g])}")
line("UE2's request taken up as", lambda g: "; ".join(sorted({str(r.get('movement_taken_up_as')) for r in V[g]})))
line("requests refused (source lock)", lambda g: stat([r.get('refused_source_lock') for r in V[g]]))
line("UE2 target delay (first request to Complete in C)", lambda g: stat([r.get('refreshed_target_delay_ms') for r in V[g]]))
line("UE2 synchronizations after o", lambda g: "; ".join(sorted({f"{r.get('syncs_after_o')} ({r.get('sync_kinds')})" for r in V[g]})))
line("of them with a key change", lambda g: ",".join(sorted({str(r.get('key_change_syncs')) for r in V[g]})))
line("UE2 interruption, sum of I_UL", lambda g: stat([r.get('sum_I_UL_ms') for r in V[g]]))
line("executor of the refresh", lambda g: "; ".join(f"{e} {sum(r.get('executor') == e for r in V[g])}" for e in sorted({r.get('executor') for r in V[g]})))
line("refresh authorized (FALLBACK or OPPORTUNITY)", lambda g: stat([r.get('t_authorized_ms') for r in V[g]]))
line("key confirmed after o", lambda g: stat([r.get('t_key_confirmed_ms') for r in V[g]]))
line("margin to d", lambda g: stat([r.get('margin_to_deadline_ms') for r in V[g]]))
line("key confirmed with the attributed E1 answer", lambda g: f"{sum(r.get('e1_attributed') is True for r in V[g])}/{sum(r.get('t_key_confirmed_ms') is not None for r in V[g])}")
line("source context release: commands / completes matched", lambda g: stat([r.get('rel_cmd_recorded') for r in V[g]]) + " / " + stat([r.get('rel_complete_matched') for r in V[g]]))
line("permits returned (final snapshot)", lambda g: f"{sum(r.get('permits_returned') is True for r in V[g])}/{len(V[g])}")
line("outcome as expected", lambda g: f"{sum(r.get('as_expected') is True for r in V[g])}/{len(V[g])}")
v1 = lambda x: "–" if x is None else f"{x:.1f}" if isinstance(x, float) else str(x)
md += ["", "## Per run", "", "The events of each run in order, the expected and unexpected lines: `no_takeover.jsonl`.", "",
       "| Run | UE2's requests refused | UE2 target delay | UE2 interruption | Refresh authorized | Key confirmed | Margin to d |",
       "|---|---|---|---|---|---|---|"]
for r in sorted(rows, key=lambda r: (groups.index(r["scenario"]) if r["scenario"] in groups else 9, r["tag"])):
    md.append(f"| `{r['tag']}` | {v1(r.get('refused_source_lock'))} | {v1(r.get('refreshed_target_delay_ms'))} | {v1(r.get('sum_I_UL_ms'))} | "
              f"{v1(r.get('t_authorized_ms'))} | {v1(r.get('t_key_confirmed_ms'))} | {v1(r.get('margin_to_deadline_ms'))} |")
(out / "NO_TAKEOVER.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("\n".join(md[:36]))
