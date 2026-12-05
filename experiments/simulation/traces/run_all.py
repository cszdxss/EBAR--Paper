#!/usr/bin/env python3
"""One entry point for the checks and tables of the trace-driven simulation.

  python -B run_all.py --check            runs every check.py of this directory (and of ../certificates) and prints
                                          one line per table; exit code 0 only if every value matches
  python -B run_all.py --check -v         also prints every single value that differs
  python -B run_all.py --tables OUTDIR    writes the tables as Markdown into OUTDIR and, if matplotlib is installed,
                                          the trade-off figure

Standard library only (the figure needs matplotlib).  About 30 s for --check.  Nothing here re-runs the simulation;
the full re-runs compile the account code and are described in README.md.
"""
import collections, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKS = [HERE / "comparison", HERE / "candidate_due", HERE / "burst", HERE / "carried_refreshes", HERE / "tradeoff_figure",
          HERE.parent / "certificates"]
ITEM = {"same_due_main": "same planned start, main regimes", "base_refusals": "base regime, refusals of WC at o",
        "summary": "counts of the comparison", "tradeoff": "trade-off figure",
        "eds_bounded": "ED-S and waiting modes, bounded", "eds_bounded_diff": "paired differences, bounded",
        "eds_long_tail": "ED-S and waiting modes, long-tailed", "eds_bounded_counts": "counts, ED-S, bounded",
        "eds_long_tail_counts": "counts, ED-S, long-tailed",
        "regimes": "regimes", "same_due": "same planned start, all regimes", "all_configs": "all 113 configurations",
        "not_confirmed": "keys taken on and not confirmed", "own_settings": "own training-selected settings",
        "long_tail_2300": "long-tailed service times at 2300 ms", "burst": "burst of 12 fresh NHs",
        "carried": "where a refresh is carried", "setup": "counts of the set-up", "same_due_counts": "counts, same planned start",
        "further_counts": "further counts", "store": "stored summaries = recomputation from per-trace data"}


def check(verbose):
    agg = collections.OrderedDict(); bad = []; rc_all = 0
    for d in CHECKS:
        if not (d / "check.py").exists():
            print(f"MISSING {d.relative_to(HERE.parent)}/check.py"); rc_all = 1; continue
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        p = subprocess.run([sys.executable, "-B", "check.py"], cwd=d, capture_output=True, text=True, encoding="utf-8", env=env)
        rc_all |= p.returncode != 0
        if p.returncode != 0 and ("Traceback" in p.stderr or "expected values" not in p.stdout and d.name != "certificates"):
            print(f"ERROR {d.name}/check.py stopped with exit code {p.returncode}:\n{p.stderr[-2000:]}")
            bad.append(f"{d.name}: check.py did not run to the end")
        for line in p.stdout.splitlines():
            if not (line.startswith("OK ") or line.startswith("DIFF ")):
                continue
            status, rest = line.split(" ", 1)
            ident = rest.split(" expected ")[0]
            pre = ident.split("|")[0] if "|" in ident else None
            item = ITEM.get(pre, f"{d.name}: {ident}") if pre else f"{d.name}: {ident}"
            if d.name == "certificates":
                item = f"certificates: {ident}"
            a = agg.setdefault(item, [0, 0]); a[0] += 1
            if status == "DIFF":
                a[1] += 1; bad.append(f"{d.name}: {line}")
        if p.returncode not in (0, 1):
            print(f"ERROR {d.name}/check.py exit {p.returncode}\n{p.stderr[-2000:]}")
    for item, (n, k) in agg.items():
        print(f"{'OK  ' if k == 0 else 'DIFF'} {item} ({n} values{'' if k == 0 else f', {k} differ'})")
    if bad and verbose:
        print("\nDifferences:")
        print("\n".join(bad))
    return 1 if rc_all or bad else 0


def tables(out):
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    steps = [(HERE / "comparison" / "scripts", "same_due_table.py"), (HERE / "comparison" / "scripts", "comparison_tables.py"),
             (HERE / "candidate_due" / "scripts", "eds_tables.py")]
    try:
        import matplotlib  # noqa: F401
        steps.append((HERE / "tradeoff_figure", "fig_tradeoff.py"))
    except ImportError:
        print("matplotlib not installed: figure skipped (python -B tradeoff_figure/fig_tradeoff.py OUTDIR)")
    rc = 0
    for cwd, s in steps:
        p = subprocess.run([sys.executable, "-B", s, str(out)], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        print(p.stdout.strip() or p.stderr.strip()[-500:]); rc |= p.returncode
    return rc


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        sys.exit(check("-v" in a))
    if a[:1] == ["--tables"] and len(a) == 2:
        sys.exit(tables(a[1]))
    print(__doc__); sys.exit(2)
