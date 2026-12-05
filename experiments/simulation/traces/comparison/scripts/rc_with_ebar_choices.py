#!/usr/bin/env python3
"""Compare RC with EBAR's handling choices (S3-as-WC, key S3wc) with WC (S4) on four counts.

Reads the nine per-trace archives of ../data/archives.  For every (regime, due) configuration, on the 40 test
traces: timely_keys (confirmed by d), satisfied_targets, dedicated, procedures; equal totals, and equal on every
trace.  Default S3 (no search / with search) and S3core are listed separately.
"""
import gzip, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent / "data" / "archives"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "results"
REGIMES = ["R0", "R1", "R2_K1", "K4", "R3_load", "P10", "P04", "D2100", "D1600"]
TEST = [str(s) for s in range(8200001, 8200041)]
F4 = ("timely_keys", "satisfied_targets", "dedicated", "procedures")


def load(rg):
    with gzip.open(ARCH / f"{rg}.json.gz", "rt") as f:
        return json.load(f)


def row(d, name, par):
    return d["rows"].get(f"test|{name}|{json.dumps(par)}")


def compare(a, b):
    """a, b: per-seed rows.  Returns (totals equal, traces equal on all four, per-field total difference a-b,
    number of traces that differ in any of the four)."""
    assert set(TEST) <= set(a) and set(TEST) <= set(b)
    dt = {f: sum(a[s][f] for s in TEST) - sum(b[s][f] for s in TEST) for f in F4}
    ntr = sum(any(a[s][f] != b[s][f] for f in F4) for s in TEST)
    return all(v == 0 for v in dt.values()), ntr == 0, dt, ntr


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}; md = []
    md.append("# Recount: RC with EBAR's handling choices against WC, four counts, per (regime, due) configuration\n")
    md.append("Source: the nine per-trace archives `data/archives/<regime>.json.gz`, "
              "40 test traces each, read without `analyze.py`. Compared counts: keys confirmed by d, mobility targets "
              "satisfied, dedicated synchronizations, total procedures. Synthetic traces.\n")
    md.append("| Regime | Due times in the grid | RC with EBAR's choices = WC, totals | RC with EBAR's choices = WC, every trace | Configurations that differ (due: Δconfirmed / Δtargets / Δdedicated / Δprocedures; traces differing) |")
    md.append("|---|---:|---:|---:|---|")
    tot_cfg = tot_eq = tot_eq_tr = 0
    other = {"S3 (generic, no search)": lambda g: ("S3", [g, 0]), "S3 (generic, with search)": lambda g: ("S3", [g, 1]),
             "S3core (generic, busy planning off, no search)": lambda g: ("S3core", [g, 0])}
    oth = {k: dict(cfg=0, eq=0, eq_tr=0, per={}) for k in other}
    for rg in REGIMES:
        d = load(rg); grid = d["grid"]; eq = eq_tr = 0; diffs = []
        for g in grid:
            a = row(d, "S3wc", g); b = row(d, "S4", g)
            assert a is not None and b is not None, (rg, g)
            e, etr, dt, ntr = compare(a, b)
            eq += e; eq_tr += etr
            if not e or not etr:
                diffs.append(f"{g}: {dt['timely_keys']:+d} / {dt['satisfied_targets']:+d} / {dt['dedicated']:+d} / {dt['procedures']:+d}; {ntr} of 40")
            res[f"{rg}|{g}"] = dict(totals_equal=e, traces_equal=etr, diff=dt, traces_differing=ntr)
        tot_cfg += len(grid); tot_eq += eq; tot_eq_tr += eq_tr
        md.append(f"| {rg} | {len(grid)} | {eq} | {eq_tr} | {'; '.join(diffs) or '–'} |")
        for lab, mk in other.items():
            c = e_ = et_ = 0
            for g in grid:
                nm, par = mk(g); a = row(d, nm, par); b = row(d, "S4", g)
                if a is None:
                    continue
                e, etr, dt, ntr = compare(a, b); c += 1; e_ += e; et_ += etr
            oth[lab]["cfg"] += c; oth[lab]["eq"] += e_; oth[lab]["eq_tr"] += et_; oth[lab]["per"][rg] = (e_, et_, c)
    md.append(f"| **All nine** | **{tot_cfg}** | **{tot_eq}** | **{tot_eq_tr}** | |")
    md.append("")
    md.append(f"Result: with EBAR's six handling choices, RC gives the same four totals as EBAR at **{tot_eq} of {tot_cfg}** "
              f"(regime, due) configurations, and the same four counts on every one of the 40 traces at {tot_eq_tr} of {tot_cfg}.\n")
    md.append("## Other RC variants against WC at the same due time (listed separately)\n")
    md.append("| Variant | Configurations | Same four totals | Same on every trace | Per regime (equal totals / equal every trace / configurations) |")
    md.append("|---|---:|---:|---:|---|")
    for lab, o in oth.items():
        per = "; ".join(f"{rg} {a}/{b}/{c}" for rg, (a, b, c) in o["per"].items())
        md.append(f"| {lab} | {o['cfg']} | {o['eq']} | {o['eq_tr']} | {per} |")
    md.append("")
    md.append("The six choices that turn RC into RC with EBAR's choices (`schemes.py`, `S3_AS_WC`): no retry after the due "
              "time; a key that arrives while its UE executes a procedure is refused; every admission requires the "
              "complete claim family to fit (otherwise all admission stops); a refresh still held at start + L fails; "
              "the pending record is kept after a failure; a UE whose committed task failed gets no further "
              "obligation or ordinary handover.\n")
    (OUT / "RC_WITH_EBAR_CHOICES.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT / "rc_with_ebar_choices.json").write_text(json.dumps(dict(total_cfg=tot_cfg, totals_equal=tot_eq, traces_equal=tot_eq_tr,
                                                                per_cfg=res, other={k: {kk: vv for kk, vv in v.items()} for k, v in oth.items()}), indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
