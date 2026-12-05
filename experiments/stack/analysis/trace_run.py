#!/usr/bin/env python3
"""Compute the four-mode quantities of one run from its logs, with file and line of each event, and compare them with
the run's row in <results directory>/runs.jsonl. Exit code 1 when a value differs.

    python -B trace_run.py <results directory> <tag or part of a tag> [...]      e.g.  trace_run.py results WC_Q_q01

Everything comes from the logs, not from result.json: o, K (the CU's reservation line), the query grid (the CU's query
offers), and what UE2 (refreshed) and UE1 did. Does not import e2e_summarize.py.
"""
import gzip
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "runs"
KV = re.compile(r"(\w+)=([-\w.]+)")
TS = re.compile(r"^\s*(\d+)\.(\d{6})\s")
CTX = ("UEContextSetupRequest", "UEContextSetupResponse", "UEContextSetupFailure", "UEContextReleaseCommand", "UEContextReleaseComplete",
       "UEContextReleaseRequest", "UEContextModificationRequest", "UEContextModificationResponse", "UEContextModificationFailure",
       "UEContextModificationRequired", "UEContextModificationConfirm", "UEContextModificationRefuse")


def lines(d, name):
    p = d / (name + ".log.gz")
    return gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines() if p.exists() else []


def pre(ln):
    m = TS.match(ln)
    return int(m.group(1)) * 10**9 + int(m.group(2)) * 1000 if m else None


def tns(ln):
    m = re.search(r"\bt_ns=(\d+)", ln)
    return int(m.group(1)) if m else pre(ln)


def recompute(d, row):
    out = []; src = {}

    def put(key, value, where, field=None):
        out.append((key, value, where, field))

    cu = lines(d, "ebarxn-target-cucp")
    arm = next(((i, ln) for i, ln in enumerate(cu, 1) if "EBAR_DL event=ARMED " in ln), None)
    if arm is None:
        return [("reservation", "no ARMED line in the CU log: not a run with an accepted refresh", "", None)]
    f = dict(KV.findall(arm[1])); o = int(f["exposure_ns"]); ue2 = f["ue"]; op = f["operation"]; end = o + 5_000_000_000
    put("o (exposure_ns of the reservation), UE2's CU number, operation", f"{o}, {ue2}, {op}", f"target-cucp:{arm[0]}")
    put("K (cap_k of the reservation line)", int(f["cap_k"]), f"target-cucp:{arm[0]}", "K")
    put("deadline d - o (ms)", (int(f["endpoint_deadline_ns"]) - o) / 1e6, f"target-cucp:{arm[0]}", "deadline_ms")
    put("mode bits local / ride", f"{f.get('local')} / {f.get('ride')}", f"target-cucp:{arm[0]}")
    ms = lambda t: round((t - o) / 1e6, 1)

    def first(pat, lo=o, hi=None, extra=None):
        for i, ln in enumerate(cu, 1):
            if pat in ln and (extra is None or extra in ln):
                t = tns(ln)
                if t is not None and t >= lo and (hi is None or t <= hi):
                    return i, ln, t
        return None

    # ---- the refreshed UE (UE2) ----
    au = first("event=OPPORTUNITY_AUTHORIZED ", extra=f" operation={op} ") or first("event=FALLBACK_AUTHORIZED ", extra=f" operation={op} ")
    kc = first("event=KEY_CONFIRMED ", extra=f" operation={op} ")
    put("UE2: refresh authorized (ms)", ms(au[2]) if au else None, f"target-cucp:{au[0]}" if au else "", "t_authorized_ms")
    put("UE2: executor", ("handover" if au and "OPPORTUNITY" in au[1] else "dedicated" if au else "none"), f"target-cucp:{au[0]}" if au else "", "executor")
    put("UE2: key confirmed q - o (ms)", ms(kc[2]) if kc else None, f"target-cucp:{kc[0]}" if kc else "", "t_key_confirmed_ms")
    ho2 = first(f"Handover triggered for UE {ue2}/", extra="towards cell 22222222/")
    cp2 = None
    if ho2:
        cp2 = next(((i, ln, pre(ln)) for i, ln in enumerate(cu, 1) if i >= ho2[0] and "Received RRCReconfigurationComplete" in ln
                    and f"(cellID 153158e, UE ID {ue2} RNTI " in ln), None)
    put("UE2: handover to cell C started (ms)", ms(ho2[2]) if ho2 else None, f"target-cucp:{ho2[0]}" if ho2 else "", "refreshed_handover_start_ms")
    put("UE2: target delay = Complete in cell C - (o + 850 ms)", round((cp2[2] - o) / 1e6 - 850, 1) if cp2 else None,
        f"target-cucp:{cp2[0]}" if cp2 else "", "refreshed_target_delay_ms")
    tot = 0; where = []
    for n in ("ebarxn-target-cucp", "ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3"):
        b = 0; k = 0
        for ln in (cu if n == "ebarxn-target-cucp" else lines(d, n)):
            if "EBAR_F1_COST event=SCTP_ENQUEUE" in ln:
                g = dict(KV.findall(ln))
                if g.get("rc") == "0" and g.get("meta") == "1" and g.get("cu") == ue2 and g.get("message") in CTX and o <= int(g["t_ns"]) <= end:
                    b += int(g["bytes"]); k += 1
        tot += b; where.append(f"{n.replace('ebarxn-', '')}: {k} messages, {b} bytes")
    put("UE2: context bytes in [o, o + 5 s]", tot, "; ".join(where), "refreshed_context_bytes")
    # UE2's own log: synchronizations after o and their I_UL
    u2 = lines(d, "ebarxn-ue2"); dus = {n: lines(d, n) for n in ("ebarxn-target-du", "ebarxn-target-du2", "ebarxn-target-du3")}

    def syncs(ul, name):
        res = []
        procs = [(i, pre(ln)) for i, ln in enumerate(ul, 1) if "Processing reconfigurationWithSync" in ln]
        for k, (i, tp) in enumerate(procs):
            rx = None
            for j in range(i - 1, max(0, i - 400), -1):
                ln = ul[j - 1]
                if "V76C_PDCP phase=before" in ln and re.search(r"\bsrb=1\b", ln):
                    t = pre(ln)
                    if t is not None and tp - 5_000_000 <= t <= tp:
                        rx = (j, t)
                    break
            t_rx = rx[1] if rx else tp
            if t_rx < o or t_rx > end:
                continue
            nxt = procs[k + 1][0] if k + 1 < len(procs) else len(ul) + 1
            new = None; tgt = None
            for j in range(i, nxt):
                ln = ul[j - 1]
                m = re.search(r"RNTI 0x([0-9a-fA-F]{1,4})\s+Logical Channel UL-DCCH \(SRB1\), Generating RRCReconfigurationComplete", ln)
                if m and new is None:
                    new = int(m.group(1), 16)
                m = re.search(r"Starting re-sync detection for target Nid_cell (\d+)", ln)
                if m and tgt is None:
                    tgt = int(m.group(1))
            ul1 = None
            if new is not None:
                c = []
                for n, dl in dus.items():
                    for j, ln in enumerate(dl, 1):
                        m = re.search(r"\(rnti 0x([0-9a-fA-F]{1,4})\) CFRA procedure succeeded", ln)
                        if m and int(m.group(1), 16) == new and pre(ln) >= t_rx:
                            c.append((pre(ln), n.replace("ebarxn-", ""), j)); break
                ul1 = min(c) if c else None
            res.append(dict(start=ms(t_rx), target_pci=tgt, i_ul=round((ul1[0] - t_rx) / 1e6, 3) if ul1 else None,
                            where=f"{name}:{rx[0] if rx else i}" + (f", {ul1[1]}:{ul1[2]}" if ul1 else "")))
        return res

    s2 = syncs(u2, "ue2")
    put("UE2: synchronizations after o", len(s2), "; ".join(f"at {x['start']} ms to PCI {x['target_pci']}, I_UL {x['i_ul']} ms [{x['where']}]" for x in s2), "syncs_after_o")
    put("UE2: sum of I_UL (ms)", round(sum(x["i_ul"] for x in s2), 3) if s2 and all(x["i_ul"] is not None for x in s2) else None, "", "sum_I_UL_ms")
    # ---- the other UE (UE1) ----
    ho1 = first("Handover triggered for UE ", extra="towards cell 11111111/")
    ue1 = re.search(r"Handover triggered for UE (\d+)/", ho1[1]).group(1) if ho1 else None
    cp1 = None
    if ho1 and ho1[2] <= end:
        cp1 = next(((i, ln, pre(ln)) for i, ln in enumerate(cu, 1) if i >= ho1[0] and "Received RRCReconfigurationComplete" in ln
                    and f"(cellID a98ac7, UE ID {ue1} RNTI " in ln), None)
        put("UE1: CU number; handover to cell B started (ms)", f"{ue1}; {ms(ho1[2])}", f"target-cucp:{ho1[0]}")
        put("UE1: handover started (ms)", ms(ho1[2]), f"target-cucp:{ho1[0]}", "second_handover_start_ms")
        put("UE1: target delay = Complete in cell B - (o + 800 ms)", round((cp1[2] - o) / 1e6 - 800, 1) if cp1 else None,
            f"target-cucp:{cp1[0]}" if cp1 else "", "second_target_delay_ms")
        s1 = syncs(lines(d, "ebarxn-ue"), "ue")
        put("UE1: synchronizations after o (its own log)", len(s1), "; ".join(f"at {x['start']} ms to PCI {x['target_pci']}, I_UL {x['i_ul']} ms [{x['where']}]" for x in s1), "other_syncs_after_o")
        put("UE1: key change in a synchronization after o", sum("Received masterKeyUpdate" in ln and o <= (pre(ln) or 0) <= end for ln in lines(d, "ebarxn-ue")), "ue log", "other_key_change_syncs")
    else:
        put("UE1: handover to cell B in [o, o + 5 s]", "none", "", None)
    nho = [(i, ln) for i, ln in enumerate(cu, 1) if "Handover triggered for UE " in ln and o <= (pre(ln) or 0) <= end]
    nfb = [(i, ln) for i, ln in enumerate(cu, 1) if "event=FALLBACK_AUTHORIZED " in ln and o <= (tns(ln) or 0) <= end]
    put("procedures of both UEs in [o, o + 5 s] (handovers + dedicated refreshes)", len(nho) + len(nfb),
        "handovers at target-cucp:" + ",".join(str(i) for i, _ in nho) + "; dedicated at:" + ",".join(str(i) for i, _ in nfb), "procedures_0_5s")
    # ---- the query grid as the CU saw it ----
    off = sorted((int(dict(KV.findall(ln))["enqueued_ns"]), i) for i, ln in enumerate(cu, 1) if "V728 event=QUERY_OFFER" in ln and o <= (tns(ln) or 0) <= end)
    if len(off) > 2:
        step = statistics.median(b[0] - a[0] for a, b in zip(off, off[1:])) / 1e6
        iv = min((25, 50), key=lambda x: abs(x - step)); ph = round((off[0][0] - o) / 1e6 - 100)
        put("query offers seen at the CU: count, median spacing (ms), first offer - o (ms)", f"{len(off)}, {round(step, 1)}, {round((off[0][0] - o) / 1e6, 1)}",
            f"target-cucp:{off[0][1]}..{off[-1][1]}")
        put("query grid (interval/phase) from the CU log", f"{iv}/{min((0, 12, 25), key=lambda x: abs(x - ph))}", "", "query_sent")
    else:
        put("query grid from the CU log", "none", f"{len(off)} offers", "query_sent")
    return out


def main():
    sumdir = ROOT / sys.argv[1]
    rows = {}
    for x in (sumdir / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        if x.strip():
            r = json.loads(x); rows[r["tag"]] = r
    bad = 0
    for part in sys.argv[2:]:
        tags = sorted(t.name for t in RAW.iterdir() if part in t.name)
        for tag in tags:
            row = rows.get(tag, {})
            print(f"\n== {tag}   plan {row.get('plan')} line {row.get('plan_line')}; summary configuration: {row.get('config')}")
            for key, val, where, field in recompute(RAW / tag, row):
                mark = ""
                if field is not None:
                    sv = row.get(field)
                    same = (sv == val) or (isinstance(sv, (int, float)) and isinstance(val, (int, float)) and abs(sv - val) <= 0.15)
                    mark = "  [= results]" if same else f"  [DIFF: results {field} = {sv}]"
                    bad += not same
                print(f"  {key}: {val}{mark}" + (f"      <- {where}" if where else ""))
    print("\nequal to the results" if not bad else f"\n{bad} values differ from the results")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
