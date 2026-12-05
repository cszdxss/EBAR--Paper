#!/usr/bin/env python3
"""WC-SB with the rules of the design turned off against the stored results, in the corridor and on random arrivals.

  python -B contrast.py replan CORRIDOR_DIR WCSB_DIR [OUT.md]                  # runs made with EBAR_MK=0
  python -B contrast.py move   CORRIDOR_DIR WCSB_DIR MK_CORRIDOR MK_WCSB [OUT.md]   # runs made with EBAR_MF=0 EBAR_MK=0

replan: a handover request refused only because of other UEs' reservations stays refused (no re-planning).
        CORRIDOR_DIR holds corridor_cells.csv of a corridor run of phases A and B, WCSB_DIR the archives
        <regime>.json.gz of wc_sb_run.py for the nine regimes.
move:   in addition, a request that cannot carry the UE's accepted refresh is refused instead of moving the UE first.
        CORRIDOR_DIR holds corridor_cells.csv of phase A, WCSB_DIR the archives R0.json.gz and P10.json.gz, both with
        both rules off; MK_CORRIDOR and MK_WCSB are the two directories of `replan` (moving first alone).
The values with both rules are the stored results (corridor/results/, traces/comparison/data/wc_sb/).  Prints the
table as Markdown (and writes it to OUT.md if given).  Standard library only.  The runs (Linux, gcc) and the stored
tables are in ../README.md (contrast_results/).
"""
import csv, gzip, json, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = [str(s) for s in range(8200001, 8200041)]
REG = ["R0", "R1", "R2_K1", "K4", "R3_load", "P10", "P04", "D2100", "D1600"]
RNAME = {"R0": "Base", "R1": "Long-tailed", "R2_K1": "K=1", "K4": "K=4", "R3_load": "Key every 400 ms",
         "P10": "11% qualifying", "P04": "5% qualifying", "D2100": "D=2.1 s", "D1600": "D=1.6 s"}


def cells(p):
    return {(r["phase"], r["N"], r["S"], r["T0"], r["q"], r["K"], r["D"], r["policy"], r["rule"]): r
            for r in csv.DictReader(open(p, encoding="utf-8"))}


def num(x):
    if x in (None, "", "None"):
        return None
    f = float(x)
    return int(f) if f == int(f) else f


def fm(x):
    if x is None:
        return "-"
    return f"{x:.1f}" if isinstance(x, float) else str(x)


def pct(xs, p):
    xs = sorted(xs)
    return xs[round((len(xs) - 1) * p)] if xs else None


def gz(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def replanned():
    """Keys re-planned per (phase, cell, policy, start rule) in the stored phase-A and phase-B aggregates."""
    out = {}
    for ph in ("A", "B"):
        for k, v in gz(HERE / "corridor" / "results" / f"{ph}.json.gz")["res"].items():
            out[(ph,) + tuple(k.split("|"))] = v["agg"]
    return out


def replan(cdir, wdir):
    off, on = cells(cdir / "corridor_cells.csv"), cells(HERE / "corridor" / "results" / "corridor_cells.csv")
    agg = replanned()
    L = ["WC-SB without and with the re-planning of other UEs' reservations (without -> with; one value where both are equal).",
         "Both have the move of a UE before its refresh; same planned start, same 40 test traces. Never authorized: handover",
         "requests not authorized within their validity (corridor: 2.4 s; random arrivals: neither authorized nor at their",
         "target). Delay: mean confirmation delay of the confirmed keys (ms). Wait: arrival to authorization of the",
         "authorized requests, mean / 95th percentile (ms). Re-planned: keys whose reservation was re-planned.", "",
         "| study | cell | keys confirmed | accepted, not confirmed | dedicated | never authorized | delayed | wait mean / p95 | targets | mean confirmation delay | re-planned (keys) |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    cen = ("24", "5000", "11300", "1.0", "4", "15000")
    cl = [("A", cen, "centre"), ("A", ("24", "5000", "19300", "1.0", "4", "15000"), "T0 19.3 s"),
          ("A", ("24", "5000", "11300", "1.0", "2", "15000"), "K 2"), ("A", ("24", "5000", "19300", "1.0", "2", "15000"), "T0 19.3 s, K 2"),
          ("A", ("24", "5000", "11300", "1.0", "8", "15000"), "K 8"), ("A", ("24", "5000", "11300", "1.0", "16", "15000"), "K 16")]
    cl += [("A", ("24", "5000", "11300", q, "4", D), f"q {q}, D {int(D) // 1000} s") for q in ("0.8", "0.5") for D in ("15000", "25000", "40000")]
    cl += [("B", ("48", "5000", "11300", "1.0", "4", "15000"), "N 48"), ("B", ("12", "5000", "11300", "1.0", "4", "15000"), "N 12"),
           ("B", ("24", "1000", "11300", "1.0", "4", "15000"), "S 1 s")]
    for ph, c, lab in cl:
        k = (ph,) + c + ("WC-SB", "a")
        a, b = off[k], on[k]
        pr = lambda f: fm(num(a[f])) if num(a[f]) == num(b[f]) else f"{fm(num(a[f]))} -> {fm(num(b[f]))}"
        wt = lambda r: f"{fm(num(r['req_delay_mean']))} / {fm(num(r['req_delay_p95']))}"
        ak = (ph, "N" + c[0], "S" + c[1], "T" + c[2], "q" + c[3], "K" + c[4], "D" + c[5], "WC-SB", "a")
        L.append(f"| corridor | {lab} (latest start) | {pr('confirmed')} | {pr('accepted_not_confirmed')} | {pr('dedicated')} | "
                 f"{pr('req_never')} | {pr('req_delayed')} | {wt(a)} -> {wt(b)} | {pr('targets')} | {pr('key_delay_mean')} | "
                 f"{agg.get(ak, {}).get('mk_keys_moved', '-')} |")
    for rg in REG:
        o = gz(wdir / f"{rg}.json.gz"); n = gz(HERE / "traces" / "comparison" / "data" / "wc_sb" / f"{rg}.json.gz")
        gs = sorted({1100 if 1100 in n["grid"] else 900, 2580 if 2580 in n["grid"] else max(n["grid"])})
        for g in gs:
            a, b = o["rows"][f"test|WCSB|{g}"], n["rows"][f"test|WCSB|{g}"]
            f = lambda r, k: sum(r[s].get(k, 0) for s in TEST)
            w = lambda r: (lambda xs: f"{statistics.mean(xs):.1f} / {pct(xs, .95)}" if xs else "-")([x for s in TEST for x in r[s].get("req_wait", [])])
            ex = lambda r: (lambda xs: round(statistics.mean(xs), 1) if xs else None)([e for s in TEST for e in r[s]["exposure"]])
            anc = lambda r: sum(r[s]["accepted_keys"] - r[s]["timely_keys"] for s in TEST)
            pv = lambda x, y: str(x) if x == y else f"{x} -> {y}"
            L.append(f"| random arrivals | {RNAME[rg]}, start {g} ms | {pv(f(a, 'timely_keys'), f(b, 'timely_keys'))} | {pv(anc(a), anc(b))} | "
                     f"{pv(f(a, 'dedicated'), f(b, 'dedicated'))} | {pv(f(a, 'nv_all'), f(b, 'nv_all'))} | "
                     f"{pv(f(a, 'requests_delayed'), f(b, 'requests_delayed'))} | {w(a)} -> {w(b)} | "
                     f"{pv(f(a, 'satisfied_targets'), f(b, 'satisfied_targets'))} | {pv(fm(ex(a)), fm(ex(b)))} | {f(b, 'mk_keys_moved')} |")
    return L


def ra(p, g):
    rows = gz(p)["rows"][f"test|WCSB|{g}"]
    tot = lambda k: sum(rows[s][k] for s in TEST)
    ex = [e for s in TEST for e in rows[s]["exposure"]]
    return dict(never=tot("nv_all"), targets=tot("satisfied_targets"), confirmed=tot("timely_keys"),
                dedicated=tot("dedicated"), delay=round(statistics.mean(ex), 1))


def move(cdir, wdir, mcdir, mwdir):
    off, mk, on = (cells(d / "corridor_cells.csv") for d in (cdir, mcdir, HERE / "corridor" / "results"))
    L = ["WC-SB with both rules off -> with moving first alone (re-planning off) -> with both rules. Never authorized:",
         "handover requests not authorized within their validity (corridor: 2.4 s) or neither authorized nor at their",
         "target (random arrivals). Delay: mean confirmation delay of the confirmed keys (ms). Same planned start, totals",
         "over the 40 test traces.", "",
         "| study | cell | never authorized | targets | keys confirmed | dedicated | mean confirmation delay |",
         "|---|---|---|---|---|---|---|"]
    for q in ("0.5", "0.8"):
        for D in ("15000", "25000", "40000"):
            k = ("A", "24", "5000", "11300", q, "4", D, "WC-SB", "a")
            a, m, b = off[k], mk[k], on[k]
            pr = lambda f: f"{fm(num(a[f]))} -> {fm(num(m[f]))} -> {fm(num(b[f]))}"
            L.append(f"| corridor | T0 11.3 s, q {q}, K 4, D {int(D) // 1000} s (latest start) | {pr('req_never')} | {pr('targets')} | "
                     f"{pr('confirmed')} | {pr('dedicated')} | {pr('key_delay_mean')} |")
    for rg, name in (("R0", "Base"), ("P10", "11% qualifying")):
        for g in (1100, 2580):
            a = ra(wdir / f"{rg}.json.gz", g); m = ra(mwdir / f"{rg}.json.gz", g)
            b = ra(HERE / "traces" / "comparison" / "data" / "wc_sb" / f"{rg}.json.gz", g)
            L.append(f"| random arrivals | {name}, start {g} ms | " +
                     " | ".join(f"{a[f]} -> {m[f]} -> {b[f]}" for f in ("never", "targets", "confirmed", "dedicated", "delay")) + " |")
    return L


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("replan", "move") or len(a) < (3 if a[0] == "replan" else 5):
        sys.exit(__doc__)
    if a[0] == "replan":
        L, out = replan(Path(a[1]), Path(a[2])), a[3:]
    else:
        L, out = move(Path(a[1]), Path(a[2]), Path(a[3]), Path(a[4])), a[5:]
    txt = "\n".join(L) + "\n"
    sys.stdout.write(txt)
    if out:
        Path(out[0]).write_text(txt, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
