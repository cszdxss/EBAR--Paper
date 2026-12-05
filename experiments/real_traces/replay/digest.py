#!/usr/bin/env python3
"""../results/REPLAY_DIGEST.md and ../results/REPLAY_DIGEST_CELLS.md from the stored result files of ../results/data/
(replay_<config>_<stage>.json, start_sweep.json, openireland.json).  Counts over every cell that ran; the cells behind
each count are listed in REPLAY_DIGEST_CELLS.md.  Standard library only.
  python3 -B digest.py"""
import collections, json
from pathlib import Path

HERE = Path(__file__).resolve().parent; RES = HERE.parent / "results"; O = RES / "data"
L, CL = [], ["# Cells behind every count of REPLAY_DIGEST.md", ""]


def load(cfg):
    cells = []
    for st in ("A", "B"):
        for c in json.loads((O / f"replay_{cfg}_{st}.json").read_text())["cells"]:
            c["stage"] = st; cells.append(c)
    return cells


def cid(c):
    return f"{c['ds']}|{c['cls']}|N{c['N']}|{c['variant']}|D{c['D'] / 1000:g}|K{c['K']}"


def ran(cells):
    return [c for c in cells if c.get("schemes")]


def three(a, b):            # a against b
    return "more" if a > b else ("same" if a == b else "fewer")


def tally(name, pairs, field):
    """pairs: [(cell id, a dict, b dict)]; count a against b on field; list the cells."""
    cnt = collections.Counter(); who = collections.defaultdict(list); ta = tb = 0
    for c, a, b in pairs:
        r = three(a[field], b[field]); cnt[r] += 1; who[r].append(c); ta += a[field]; tb += b[field]
    CL.append(f"## {name}: {field}")
    for r in ("more", "same", "fewer"):
        CL.append(f"- {r} ({cnt[r]}): " + ", ".join(who[r]))
    CL.append("")
    return cnt, ta, tb


on, first, off = load("on"), load("first"), load("off")
RAN_ON, RAN_FIRST = ran(on), ran(first)
notrun = [cid(c) + f" ({c['status']})" for c in on if not c.get("schemes")]
Ks = sorted(set(c["K"] for c in RAN_ON))

L += ["# Replay of recorded handover sequences: digest over all cells", "",
      "Source: `data/replay_{on,first,off}_{A,B}.json`, `data/start_sweep.json`, `data/openireland.json`; written by "
      "`../replay/digest.py`. The cells behind every count are listed in `REPLAY_DIGEST_CELLS.md`.", "",
      "## a. Definitions", "",
      "1. A cell: data set and class of the records (Vienna LTE vehicle, DoNext vehicle and railway, UCC 5G vehicle, "
      "SIGCOMM 2022 vehicle and pedestrian), N (sites per CU: 1, 3, 7, 19; stage A holds N 1, 7 and 19, stage B N 3), "
      "variant (changes as logged / returns removed), deadline D (3.1, 15, 30 s) and K = C_start (2, 4); 40 test traces, "
      "60 keys each (2,400 keys per cell). N = 1 is a gNB of one site; for N > 1 the sites of an operator are grouped "
      "into CUs of N sites by region growing on the graph of observed changes between sites, starting from the site "
      "with the most changes and adding the neighbour with the most changes toward the CU.",
      "2. Latest planned start: D - 500 - 20 ms. Trained: chosen on the 20 training traces (most keys confirmed by d "
      "plus satisfied targets, ties: fewer procedures, then the earlier start) over the corridor's grid of starts.",
      "3. ED-S immediate refresh (no planned start); TC timer without reservation; TC-ST timer with starts spread by "
      "arrival order; WC EBAR with one planned start; WC-SB EBAR with further offers.",
      "4. Count pairs: keys confirmed by d / dedicated synchronizations; inside requests delayed at least once / not "
      "authorized within their validity; outgoing requests / carried as takeover / not admitted in their validity; "
      "tasks failed before / after authorization.",
      "5. Configurations: `on`, the evaluated configuration (the outgoing handover takes a waiting refresh over); "
      "`first`, the same with the takeover by an outgoing handover switched off (EBAR schemes only); `off`, the timer "
      "schemes with the takeover switched off.", "",
      f"Cells: {len(on)} per configuration; {len(RAN_ON)} ran in `on`, {len(RAN_FIRST)} in `first`; {len(notrun)} not run (no "
      "drawable record in the evaluation half; listed in the cells file). Tasks failed before or after authorization: "
      f"{sum((s.get('tasks_failed_before_auth') or 0) + (s.get('tasks_failed_after_auth') or 0) for c in RAN_ON + RAN_FIRST + ran(off) for s in c['schemes'].values())} "
      "over every cell, scheme and configuration.", ""]
CL += ["## not run", ", ".join(notrun), ""]

L += ["## b. WC at the latest start against ED-S, evaluated configuration: dedicated as % of ED-S's; keys confirmed by d as % of keys", "",
      "| data set | class | N | variant | D (s) | " + " | ".join(f"K {k}: WC ded / ED-S ded (%) | K {k}: WC conf / keys (%)" for k in Ks) + " |",
      "|---|---|---|---|---|" + "---|---|" * len(Ks)]
byrow = collections.defaultdict(dict)
for c in RAN_ON:
    byrow[(c["ds"], c["cls"], c["N"], c["variant"], c["D"])][c["K"]] = c
sumw = sume = sumc = sumk = 0
for key in sorted(byrow):
    cells = []
    for k in Ks:
        c = byrow[key].get(k)
        if c is None:
            cells += ["-", "-"]; continue
        w, e = c["schemes"]["WC|latest"], c["schemes"]["ED-S"]
        sumw += w["dedicated"]; sume += e["dedicated"]; sumc += w["confirmed"]; sumk += w["keys"]
        cells += [f"{w['dedicated']} / {e['dedicated']} ({100 * w['dedicated'] / e['dedicated']:.1f})" if e["dedicated"] else f"{w['dedicated']} / 0",
                  f"{w['confirmed']} / {w['keys']} ({100 * w['confirmed'] / w['keys']:.1f})"]
    L.append(f"| {key[0]} | {key[1]} | {key[2]} | {key[3]} | {key[4] / 1000:g} | " + " | ".join(cells) + " |")
L += ["", f"Summed over the {len(RAN_ON)} cells: WC dedicated {sumw:,} = {100 * sumw / sume:.1f}% of ED-S's {sume:,}; WC confirmed {sumc:,} of {sumk:,} keys ({100 * sumc / sumk:.1f}%).", ""]


def compare(name, A, B, cells, starts=("latest", "trained")):
    out = ["| start | cells | confirmed by d: more / same / fewer | " + A + " total | " + B + " total | dedicated: more / same / fewer | " + A + " total | " + B + " total |",
           "|---|---|---|---|---|---|---|---|"]
    for stt in starts:
        pairs = [(cid(c), c["schemes"][f"{A}|{stt}"], c["schemes"][f"{B}|{stt}"]) for c in cells if f"{A}|{stt}" in c["schemes"] and f"{B}|{stt}" in c["schemes"]]
        cc, ca, cb = tally(f"{name}, {stt}", pairs, "confirmed")
        dc, da, db = tally(f"{name}, {stt}", pairs, "dedicated")
        out.append(f"| {stt} | {len(pairs)} | {cc['more']} / {cc['same']} / {cc['fewer']} | {ca:,} | {cb:,} | {dc['more']} / {dc['same']} / {dc['fewer']} | {da:,} | {db:,} |")
    return out


def best(c, s, starts=("latest", "trained")):
    xs = [c["schemes"][f"{s}|{t}"] for t in starts if f"{s}|{t}" in c["schemes"]]
    return min(xs, key=lambda a: (-a["confirmed"], a["dedicated"])) if xs else None


def equal_guarantee(name, A, B, cells):
    pairs = []; one = 0
    for c in cells:
        a, b = best(c, A), best(c, B)
        if a is None or b is None:
            continue
        if all(c["schemes"][f"{s}|latest"].get("start") == c["schemes"][f"{s}|trained"].get("start") for s in (A, B)):
            one += 1
        pairs.append((cid(c), a, b))
    cc, ca, cb = tally(f"{name}, best of latest/trained", pairs, "confirmed")
    dc, da, db = tally(f"{name}, best of latest/trained", pairs, "dedicated")
    return [f"| best of latest / trained | {len(pairs)} | {cc['more']} / {cc['same']} / {cc['fewer']} | {ca:,} | {cb:,} | {dc['more']} / {dc['same']} / {dc['fewer']} | {da:,} | {db:,} |"], one


for title, A, B in (("c. WC against TC", "WC", "TC"), ("d1. TC-ST against TC", "TC-ST", "TC"), ("d2. WC-SB against WC", "WC-SB", "WC")):
    L += [f"## {title}, evaluated configuration (more / same / fewer = {A} against {B})", ""]
    L += compare(f"{A} vs {B}", A, B, RAN_ON)
    eg, one = equal_guarantee(f"{A} vs {B}", A, B, RAN_ON); L += eg
    L += ["", "By K (latest and trained):", ""]
    for k in Ks:
        L += [f"K = {k}:", ""] + compare(f"{A} vs {B}, K {k}", A, B, [c for c in RAN_ON if c["K"] == k]) + [""]
    L += [f"Best of latest / trained: for each scheme the start of the two that confirms the most keys, ties by fewer "
          f"dedicated. In {one} of {len(RAN_ON)} cells the trained start equals the latest for both schemes, so only one start "
          "is compared there. The start sweep below compares every start of a grid.", ""]

S = json.loads((O / "start_sweep.json").read_text())
grp = collections.defaultdict(dict)
for k, v in S["res"].items():
    mode, N, D, K, sch, due = k.split("|")
    grp[(mode, N, D, K)].setdefault(sch, []).append((due, v))
L += ["## c'. Best start of the sweep (`data/start_sweep.json`: Vienna LTE, vehicle, changes as logged; every start of the grid)", "",
      "For each scheme the start of the sweep that confirms the most keys (ties: fewer dedicated), evaluated "
      "configuration. Cells covered: " +
      ", ".join(sorted(f"N {n}, D {int(d) / 1000:g} s, K {kk}" for (m, n, d, kk) in grp if m == "2")) + ".", "",
      "| pair | cells | confirmed: more / same / fewer | totals | dedicated: more / same / fewer | totals |", "|---|---|---|---|---|---|"]
for A, B in (("WC", "TC"), ("TC-ST", "TC"), ("WC-SB", "WC"), ("WC-SB", "TC")):
    pairs = []
    for g, d in grp.items():
        if g[0] != "2" or A not in d or B not in d:
            continue
        ba = min((v for _, v in d[A]), key=lambda a: (-a["confirmed"], a["dedicated"]))
        bb = min((v for _, v in d[B]), key=lambda a: (-a["confirmed"], a["dedicated"]))
        pairs.append(("sweep|" + "|".join(g[1:]), ba, bb))
    cc, ca, cb = tally(f"sweep {A} vs {B}", pairs, "confirmed"); dc, da, db = tally(f"sweep {A} vs {B}", pairs, "dedicated")
    L.append(f"| {A} vs {B} | {len(pairs)} | {cc['more']} / {cc['same']} / {cc['fewer']} | {ca:,} / {cb:,} | {dc['more']} / {dc['same']} / {dc['fewer']} | {da:,} / {db:,} |")
L.append("")

L += ["## e. Requests inside the CU and outgoing handovers, evaluated configuration", "",
      "| start | inside delayed: WC more / same / fewer than TC | WC total | TC total | inside never authorized: more / same / fewer | WC total | TC total |", "|---|---|---|---|---|---|---|"]
for stt in ("latest", "trained"):
    pairs = [(cid(c), c["schemes"][f"WC|{stt}"], c["schemes"][f"TC|{stt}"]) for c in RAN_ON]
    a, x, y = tally(f"inside WC vs TC, {stt}", pairs, "in_delayed"); b, u, v = tally(f"inside WC vs TC, {stt}", pairs, "in_never")
    L.append(f"| {stt} | {a['more']} / {a['same']} / {a['fewer']} | {x:,} | {y:,} | {b['more']} / {b['same']} / {b['fewer']} | {u:,} | {v:,} |")
L += ["", "| scheme | outgoing requests | carried as takeover | not admitted in validity | keys not confirmed: outgoing request expired |", "|---|---|---|---|---|"]
for s in ("ED-S", "TC|latest", "TC|trained", "TC-ST|latest", "TC-ST|trained", "WC|latest", "WC|trained", "WC-SB|latest", "WC-SB|trained"):
    t = [sum(c["schemes"][s][f] for c in RAN_ON if s in c["schemes"]) for f in ("out_requests", "out_as_takeover", "out_not_admitted", "not_confirmed_out_expired")]
    L.append(f"| {s.replace('|', ', ')} | " + " | ".join(f"{x:,}" for x in t) + " |")
L.append("")

L += ["## f. WC, the evaluated configuration against the takeover by an outgoing handover switched off", "",
      "| start | field | evaluated more / same / fewer | total evaluated | total takeover off | largest difference (evaluated - off), cell | smallest difference, cell |", "|---|---|---|---|---|---|---|"]
i1 = {cid(c): c for c in RAN_FIRST}
for stt in ("latest", "trained"):
    pairs = [(cid(c), c["schemes"][f"WC|{stt}"], i1[cid(c)]["schemes"][f"WC|{stt}"]) for c in RAN_ON if cid(c) in i1]
    for f in ("confirmed", "dedicated", "out_not_admitted", "not_confirmed_out_expired"):
        cnt, ta, tb = tally(f"WC evaluated vs takeover off, {stt}", pairs, f)
        ds = sorted(((a[f] - b[f]), c) for c, a, b in pairs)
        L.append(f"| {stt} | {f} | {cnt['more']} / {cnt['same']} / {cnt['fewer']} | {ta:,} | {tb:,} | {ds[-1][0]:+d}, {ds[-1][1]} | {ds[0][0]:+d}, {ds[0][1]} |")
L.append("")

OI = json.loads((O / "openireland.json").read_text())
L += ["## g. OpenIreland O-RAN (`data/openireland.json`; no UE leaves the CU)", "",
      "| records | D (s) | K | scheme | start (ms) | confirmed / keys | dedicated | trained on (recorded / shuffled) |", "|---|---|---|---|---|---|---|---|"]
for k in sorted(OI["res"], key=lambda k: (k.split("|")[0], int(k.split("|")[1]), int(k.split("|")[2]), k.split("|")[3], int(k.split("|")[4]) if k.split("|")[4] != "None" else -1)):
    v = OI["res"][k]; r, D, K, s, due = k.split("|")
    L.append(f"| {r} | {int(D) / 1000:g} | {K} | {s} | {due} | {v['confirmed']} / {v['keys']} | {v['dedicated']} | {'yes' if v.get('trained_recorded') else '-'} / {'yes' if v.get('trained_shuffled') else '-'} |")
L.append("")

(RES / "REPLAY_DIGEST.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
(RES / "REPLAY_DIGEST_CELLS.md").write_text("\n".join(CL) + "\n", encoding="utf-8", newline="\n")
print("written REPLAY_DIGEST.md, REPLAY_DIGEST_CELLS.md; cells run", len(RAN_ON), len(RAN_FIRST))
