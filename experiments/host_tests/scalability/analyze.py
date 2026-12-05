"""analyze.py -- aggregate raw_<mode>/ of the EBAR resource-account scalability study.

    python analyze.py final [RAW_DIR]   # -> RESULTS.json, scalability_time_vs_claims.png
    python analyze.py short [RAW_DIR]   # -> RESULTS_short.json, scalability_short.png
    python analyze.py session RAW_DIR   # RAW_DIR holds the build's files and rep1/, rep2/, ... -> RESULTS.json and the figure

Needs matplotlib + numpy. RAW_DIR defaults to raw_<mode>/ next to this script; the outputs are
written next to RAW_DIR (for results/scalability/raw: over the stored RESULTS.json and figure).
"""
import json
import math
import pathlib
import platform
import re
import sys
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
MODE = sys.argv[1] if len(sys.argv) > 1 else "final"
RAW = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE / f"raw_{MODE}"
OUT_JSON = RAW.parent / ("RESULTS.json" if MODE in ("final", "session") else f"RESULTS_{MODE}.json")
OUT_PNG = RAW.parent / ("scalability_time_vs_claims.png" if MODE in ("final", "session") else f"scalability_{MODE}.png")
# session: RAW holds the build's files and rep1/, rep2/, ... with the timing output of each run (timing_session.sh;
# runs of several sessions are put in one RAW as rep1..repN); the reported value of a case is the median of the runs'
# medians (and of their p99), its spread (largest - smallest median) / reported value.
REP_DIRS = sorted((p for p in RAW.glob("rep[0-9]*") if p.is_dir()), key=lambda p: int(p.name[3:])) if MODE == "session" else []

MS = 1e6
TICK_MS, GUARD_MS = 5.0, 10.0   # adapter: 5 ms watchdog timer, 10 ms guard (install check-to-commit bound)


def jl(path):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                out.append({"kind": "unparsable", "text": line[:200]})
    return out


def parse_su(path):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        loc, size, qual = parts[0], parts[1], parts[2]
        func = loc.rsplit(":", 1)[-1].split(".")[0]   # authorize_check.part.0 -> authorize_check
        fname = pathlib.PurePosixPath(loc.split(":")[0]).name
        try:
            rows.append({"file": fname, "func": func, "bytes": int(size), "qualifier": qual})
        except ValueError:
            pass
    return rows


def machine_info():
    txt = (RAW / "machine.txt").read_text(errors="replace") if (RAW / "machine.txt").exists() else ""

    def grab(pat):
        m = re.search(pat, txt, re.M)
        return m.group(1).strip() if m else None

    return {
        "cpu": grab(r"^Model name:\s*(.+)$"),
        "logical_cpus": grab(r"^CPU\(s\):\s*(\d+)$"),
        "kernel": grab(r"^Linux \S+ (\S+)"),
        "distro": grab(r'^PRETTY_NAME="?([^"\n]+)'),
        "compiler": grab(r"^(gcc .+)$"),
        "mem_total_mib": grab(r"^Mem:\s+(\d+)"),
        "host_os": platform.platform(),
        "virtualization": "WSL2 (Hyper-V); clocksource hyperv_clocksource_tsc_page",
        "pinning": "taskset -c 2 (one vCPU), single thread",
    }


def fit_exponent(ms, ts):
    pts = [(math.log(m), math.log(t)) for m, t in zip(ms, ts) if m > 0 and t > 0]
    if len(pts) < 2:
        return None
    x = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    slope, _ = np.polyfit(x, y, 1)
    return round(float(slope), 2)


def main():
    status = jl(RAW / "status.jsonl")
    timings, sizes, timers = [], {}, []
    per_rep = []
    for rd in (REP_DIRS or [RAW]):
        rows = []
        for f in sorted(rd.glob("bench_v*.jsonl")):
            for d in jl(f):
                if d.get("kind") == "timing":
                    rows.append(d)
                elif d.get("kind") == "sizes":
                    sizes[d["N"]] = d
                elif d.get("kind") == "timer":
                    timers.append(dict(d, repetition=rd.name) if REP_DIRS else d)
        per_rep.append(rows)
    runs = None
    if REP_DIRS:
        key = lambda d: (d["N"], d["pattern"], d["op"], d["n"], d["o"])
        index = [{key(d): d for d in rows} for rows in per_rep]
        runs = {"runs": [p.name for p in REP_DIRS], "cases_missing_in_a_run": []}
        for k, d0 in index[0].items():
            reps = [(p.name, ix[k]) for p, ix in zip(REP_DIRS, index) if k in ix]
            if len(reps) != len(index):
                runs["cases_missing_in_a_run"].append("/".join(map(str, k)))
            meds = sorted(r["median_ns"] for _, r in reps)
            p99s = sorted(r["p99_ns"] for _, r in reps)
            mid = float(np.median(meds))
            d = dict(d0, median_ns=round(mid, 2), p99_ns=round(float(np.median(p99s)), 2), reps=d0["reps"],
                     per_repetition=[dict({f: r[f] for f in ("reps", "median_ns", "p99_ns", "min_ns", "mean_ns", "max_ns")},
                                          repetition=name) for name, r in reps])
            d["spread_of_medians"] = round((meds[-1] - meds[0]) / mid, 4) if mid > 0 else 0.0
            timings.append(d)
    else:
        timings = per_rep[0]
    Ns = sorted(sizes)
    NMAX = max(Ns) if Ns else None

    checks = []
    for f in sorted(RAW.glob("check_v*.jsonl")) + sorted(RAW.glob("san_check_v*.jsonl")):
        rows = jl(f)
        edges = [d for d in rows if d.get("kind") == "edges"]
        done = [d for d in rows if d.get("kind") == "done"]
        err = (f.with_suffix(".err")).read_text(errors="replace").strip() if f.with_suffix(".err").exists() else ""
        checks.append({"file": f.name, "sanitizer": f.name.startswith("san_"), "edges": edges[0] if edges else None,
                       "done": done[0] if done else None, "stderr": err[:400]})

    define_probe = jl(RAW / "define_probe.jsonl")
    define_log = (RAW / "define_probe_build.log").read_text(errors="replace") if (RAW / "define_probe_build.log").exists() else ""
    werror = [s for s in status if s.get("kind") == "define_probe_werror"]

    unit = [s for s in status if s.get("kind") == "unit_test"]
    grid = [s for s in status if s.get("kind") == "grid"]
    harness = [s for s in status if s.get("kind") == "harness_check"]
    adapter_suites = [s for s in status if s.get("kind") == "adapter_suite"]
    patches = [s for s in status if s.get("kind") == "patch"]
    bench_runs = [s for s in status if s.get("kind") == "bench_run"]

    # ------------------------------------------------------------------ memory
    key_core = ["ebar_dl_install", "authorize_check", "ebar_dl_authorize", "ebar_dl_can_authorize", "ord_feasible_at",
                "ord_next_free", "ebar_dl_ordinary_check", "ebar_dl_ordinary_book", "quarantine_preserves_all_claims",
                "task_failure", "ebar_dl_watchdog", "rollback_check", "ebar_dl_rollback_opportunity", "ebar_dl_inflight",
                "ebar_dl_collect_completed", "ebar_dl_invalidate", "ebar_dl_release", "ebar_dl_ordinary_release"]
    memory = []
    for N in Ns:
        s = sizes[N]
        core_su = parse_su(RAW / f"core_v{N}.su")
        core_frames = {r["func"]: r["bytes"] for r in core_su}
        adp_su = [r for r in parse_su(RAW / f"adapter_v{N}.su") if r["file"] in ("nr_ebar_deadline_oai.c", "nr_ebar_f1_lifecycle.c")]
        adp_top = sorted(adp_su, key=lambda r: -r["bytes"])[:10]
        adp_sizes = next((d for d in jl(RAW / f"adapter_sizes_v{N}.jsonl") if d.get("kind") == "adapter_sizes"), None)
        adapter_static_total = None
        if adp_sizes and not adp_sizes.get("build_failed"):
            adapter_static_total = (adp_sizes["binds_bytes"] + adp_sizes["ord_binds_bytes"] + adp_sizes["ord_tombs_bytes"]
                                    + adp_sizes["f1_lives_bytes"] + adp_sizes["f1_associations_bytes"] + adp_sizes["cell_bytes"])
        memory.append({
            "N": N, "ord_max": s["ord_max"], "claim_max": s["claim_max"],
            "sizeof_cell": s["sizeof_cell"], "sizeof_record": s["sizeof_record"], "sizeof_ordinary": s["sizeof_ordinary"],
            "claim_family_array_bytes": s["claim_max"] * s["sizeof_claim_private"],
            "core_stack_frames_bytes": {k: core_frames[k] for k in key_core if k in core_frames},
            "core_stack_frame_max": max(core_su, key=lambda r: r["bytes"]) if core_su else None,
            "core_functions_not_in_su_inlined": [k for k in key_core if k not in core_frames],
            "adapter_tables": adp_sizes,
            "adapter_static_bytes_total_incl_cell": adapter_static_total,
            "adapter_stack_frames_top": adp_top,
        })

    # ------------------------------------------------------------------ derived
    def series(N, pattern, op):
        rows = sorted([t for t in timings if t["N"] == N and t["pattern"] == pattern and t["op"] == op], key=lambda t: t["m"])
        return rows

    ops = sorted({(t["pattern"], t["op"]) for t in timings})
    derived = {"growth_exponent_fit": {}, "first_m_exceeding": {}, "full_table": {}, "fixed_cost_at_n1": {},
               "shipped_config_full_table_N32": {}}
    if NMAX:
        for pattern, op in ops:
            rows = series(NMAX, pattern, op)
            up = [r for r in rows if r["n"] >= 64]
            key = f"{pattern}/{op}"
            derived["growth_exponent_fit"][key] = {
                "fit_range_m": [up[0]["m"], up[-1]["m"]] if up else None,
                "median_exponent": fit_exponent([r["m"] for r in up], [r["median_ns"] for r in up]),
                "p99_exponent": fit_exponent([r["m"] for r in up], [r["p99_ns"] for r in up]),
            }
            thr = {}
            for label, ms in (("1ms", 1.0), ("5ms_tick", TICK_MS), ("10ms_guard", GUARD_MS)):
                fm = next((r["m"] for r in rows if r["median_ns"] > ms * MS), None)
                fp = next((r["m"] for r in rows if r["p99_ns"] > ms * MS), None)
                thr[label] = {"median": fm, "p99": fp}
            derived["first_m_exceeding"][key] = thr
    for N in Ns:
        full = {}
        for pattern, op in ops:
            r = next((t for t in timings if t["N"] == N and t["pattern"] == pattern and t["op"] == op and t["n"] == N), None)
            if r:
                full[f"{pattern}/{op}"] = {"m": r["m"], "median_us": round(r["median_ns"] / 1e3, 3),
                                           "p99_us": round(r["p99_ns"] / 1e3, 3), "reps": r["reps"]}
        derived["full_table"][str(N)] = full
        fc = {}
        for op in ("can_authorize", "ordinary_check_accept", "install_refresh", "install_refresh_adapter_shape",
                   "watchdog_quiet", "authorize_commit"):
            r = next((t for t in timings if t["N"] == N and t["pattern"] == "dense" and t["op"] == op and t["n"] == 1), None)
            if r:
                fc[op] = {"median_ns": r["median_ns"], "p99_ns": r["p99_ns"]}
        derived["fixed_cost_at_n1"][str(N)] = fc
    derived["shipped_config_full_table_N32"] = derived["full_table"].get("32", {})

    grid_same = all(g.get("identical_to_first_size") for g in grid)
    results = {
        "study": "EBAR resource-account scalability microbenchmark",
        "mode": MODE,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {"repo": "$EBAR_OAI (read-only)",
                   "core": "openair2/RRC/NR/nr_ebar_deadline.{c,h}", "inputs_file": f"raw_{MODE}/inputs.txt"},
        "machine": machine_info(),
        "measurement": "times per call on the machine above; single thread on one pinned core; -O2 -march=native, no sanitizers",
        "method": {
            "variants": "EBAR_DL_MAX=N in {32..1024}, EBAR_DL_ORD_MAX=N/4 (shipped 4:1 ratio); EBAR_DL_CLAIM_MAX derived",
            "workload": "n ARMED obligation records + o=floor(n/4) ordinary bookings; m=n+o live claims; n=1,2,4..N",
            "patterns": {
                "dense": "C=K=m+2, b=0; every reservation and in-flight booking overlaps one instant (worst case, every claim relevant)",
                "sparse": "C=K=1 (shipped), b=0; reservations 900 ms apart; bookings are released tombstones (typical)",
                "refusal_chain": "C=m+2, K=1; back-to-back reservations; ordinary request refused, hint walks all end points",
                "refusal_chain_c1": "same chain at shipped C=K=1",
            },
            "timer": "RDTSCP+LFENCE on the pinned vCPU, calibrated against CLOCK_MONOTONIC (300 ms) at start and end",
            "reps": ("1000 unrecorded warm-up calls, then 20000 timed calls; a call longer than 0.5 ms: 3 warm-up calls, "
                     "then as many timed calls as fit in 2 s, at least 21; median and p99 (nearest rank)"
                     + ("; reported value: median over the repetitions of their medians (and of their p99)" if REP_DIRS else "")),
            "state_restoration": "outside the timed region (memcpy of a template for the watchdog-firing ops)",
        },
        "limit_raising": {
            "define_probe_without_header_edit": define_probe[0] if define_probe else None,
            "define_probe_warnings": [l.strip() for l in define_log.splitlines() if "redefined" in l],
            "fails_with_Werror": werror[0]["build_fails_with_Werror"] == 1 if werror else None,
            "header_patch": patches,
        },
        "correctness": {
            "unit_tests": unit,
            "grid_decision_table": {"per_size": grid, "identical_across_sizes": grid_same},
            "harness_check_status": harness,
            "harness_check_outputs": checks,
            "adapter_suites_exploratory": adapter_suites,
        },
        "memory": memory,
        "timer": timers,
        "bench_runs": bench_runs,
        "derived": derived,
        "runs": runs,
        "repetition_sources": (RAW / "SOURCE.txt").read_text().splitlines() if (RAW / "SOURCE.txt").exists() else None,
        "timings": timings,
    }
    OUT_JSON.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT_JSON.name}: {len(timings)} timing rows, sizes {Ns}")
    if timings:
        plot(timings, memory, Ns, NMAX)
        print(f"wrote {OUT_PNG.name}")


# fixed categorical order (reference palette, light mode); colour follows the operation in every panel
OPS = [
    ("install_refresh", "install (complete-family check)", "#2a78d6"),
    ("install_refresh_adapter_shape", "install, adapter copy-and-swap", "#eb6834"),
    ("can_authorize", "authorization check", "#1baf7a"),
    ("ordinary_check_accept", "ordinary handover gate (admit)", "#eda100"),
    ("watchdog_quiet", "watchdog pass (nothing fires)", "#e87ba4"),
    ("watchdog_fire_all_isolated", "watchdog, all n overrun (isolation on)", "#008300"),
    ("ordinary_check_refuse_hint", "gate refuses + next-free hint (C>=2)", "#4a3aa7"),
    ("ordinary_check_refuse_hint_c1", "gate refuses + next-free hint (C=K=1)", "#e34948"),
]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"


def style(ax):
    ax.set_facecolor("#fcfcfb")
    ax.grid(True, which="major", color=GRID, linewidth=0.6)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#b5b4ae")
    ax.tick_params(colors=INK2, labelsize=8)


def ref_lines(ax, xmax):
    for y, lab in ((TICK_MS * MS, "5 ms watchdog tick"), (GUARD_MS * MS, "10 ms guard")):
        ax.axhline(y, color="#8a8984", linestyle=(0, (4, 3)), linewidth=0.9, zorder=1)
        ax.text(xmax, y * 1.12, lab, color=INK2, fontsize=7, ha="right", va="bottom")


def time_panel(ax, timings, N, pattern_for_op, title):
    xs_all = []
    for op, label, col in OPS:
        pat = pattern_for_op.get(op)
        if not pat:
            continue
        rows = sorted([t for t in timings if t["N"] == N and t["op"] == op and t["pattern"] == pat], key=lambda t: t["m"])
        if not rows:
            continue
        m = [r["m"] for r in rows]
        med = [r["median_ns"] for r in rows]
        p99 = [r["p99_ns"] for r in rows]
        xs_all += m
        ax.fill_between(m, med, p99, color=col, alpha=0.14, linewidth=0, zorder=2)
        ax.plot(m, med, color=col, linewidth=2, marker="o", markersize=4, markeredgecolor="#fcfcfb",
                markeredgewidth=0.8, label=label, zorder=3)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    style(ax)
    ax.set_xlabel("live claims m  (n records + n/4 bookings)", fontsize=8, color=INK2)
    ax.set_ylabel("time per call (ns, log); line = median, band = to p99", fontsize=8, color=INK2)
    ax.set_title(title, fontsize=9, color=INK, loc="left")
    if xs_all:
        ticks = sorted(set(xs_all))
        ax.set_xticks(ticks)
        ax.set_xticklabels([str(t) for t in ticks], fontsize=7)
        ref_lines(ax, max(ticks))
        # the shipped build is full at 32 records + 8 bookings = 40 live claims
        ax.axvline(40, color="#8a8984", linestyle=(0, (1, 2)), linewidth=1.0, zorder=1)
        ax.text(40 * 1.05, ax.get_ylim()[0] * 1.6, "shipped tables full\n(32 + 8 = 40 claims)", color=INK2, fontsize=7,
                ha="left", va="bottom")


def plot(timings, memory, Ns, NMAX):
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 10), dpi=130)
    fig.patch.set_facecolor("#fcfcfb")
    dense = {op: "dense" for op, _, _ in OPS}
    dense["ordinary_check_refuse_hint"] = "refusal_chain"
    dense.pop("ordinary_check_refuse_hint_c1")
    sparse = {"install_refresh": "sparse", "install_refresh_adapter_shape": "sparse", "can_authorize": "sparse",
              "ordinary_check_accept": "sparse", "watchdog_quiet": "sparse",
              "ordinary_check_refuse_hint_c1": "refusal_chain_c1"}
    time_panel(axes[0, 0], timings, NMAX, dense,
               f"A  Worst case: every claim overlaps (C=K=m+2), N={NMAX} build")
    time_panel(axes[0, 1], timings, NMAX, sparse,
               f"B  Typical: shipped caps C=K=1, disjoint claims, N={NMAX} build")

    ax = axes[1, 0]
    for op, label, col in OPS[:5]:
        pts = [(N, next((t["median_ns"] for t in timings if t["N"] == N and t["op"] == op and t["pattern"] == "dense" and t["n"] == 1), None)) for N in Ns]
        pts = [p for p in pts if p[1] is not None]
        if pts:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=col, linewidth=2, marker="o", markersize=4,
                    markeredgecolor="#fcfcfb", markeredgewidth=0.8, label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    style(ax)
    ax.set_xticks(Ns)
    ax.set_xticklabels([str(n) for n in Ns], fontsize=7)
    ax.set_xlabel("table capacity N = EBAR_DL_MAX  (EBAR_DL_ORD_MAX = N/4)", fontsize=8, color=INK2)
    ax.set_ylabel("median ns per call with ONE live claim (log)", fontsize=8, color=INK2)
    ax.set_title("C  Fixed cost paid even when the account is almost empty", fontsize=9, color=INK, loc="left")

    ax = axes[1, 1]
    mem_series = [
        ("core account struct (sizeof ebar_dl_cell)", lambda r: r["sizeof_cell"], "#2a78d6"),
        ("adapter static tables incl. cell", lambda r: r["adapter_static_bytes_total_incl_cell"], "#eb6834"),
        ("largest core stack frame", lambda r: (r["core_stack_frame_max"] or {}).get("bytes"), "#1baf7a"),
        ("largest adapter stack frame", lambda r: (r["adapter_stack_frames_top"][0]["bytes"] if r["adapter_stack_frames_top"] else None), "#eda100"),
    ]
    for label, fn, col in mem_series:
        pts = [(r["N"], fn(r)) for r in memory]
        pts = [p for p in pts if p[1]]
        if pts:
            ax.plot([p[0] for p in pts], [p[1] / 1024 for p in pts], color=col, linewidth=2, marker="o", markersize=4,
                    markeredgecolor="#fcfcfb", markeredgewidth=0.8, label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    style(ax)
    ax.set_xticks(Ns)
    ax.set_xticklabels([str(n) for n in Ns], fontsize=7)
    ax.axhline(8192, color="#8a8984", linestyle=(0, (4, 3)), linewidth=0.9)
    ax.text(Ns[-1], 8192 * 1.1, "8 MiB default thread stack", color=INK2, fontsize=7, ha="right", va="bottom")
    ax.set_xlabel("table capacity N", fontsize=8, color=INK2)
    ax.set_ylabel("KiB (log)", fontsize=8, color=INK2)
    ax.set_title("D  Memory footprint vs capacity", fontsize=9, color=INK, loc="left")

    for a in (axes[0, 0], axes[0, 1], axes[1, 0]):
        a.legend(fontsize=7, frameon=False, loc="upper left")
    axes[1, 1].legend(fontsize=7, frameon=False, loc="lower right")
    fig.suptitle("EBAR resource account: CPU time per operation vs live claims  "
                 "(single thread, one pinned core, -O2 -march=native; i5-12400F, WSL2)", fontsize=11, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT_PNG, facecolor=fig.get_facecolor())


if __name__ == "__main__":
    main()
