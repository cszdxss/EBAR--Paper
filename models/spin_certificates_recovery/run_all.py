#!/usr/bin/env python3
"""Run every configuration of recovery.pml with SPIN and write RESULTS.json and trails/.

Usage (Linux, SPIN 6.5.2, gcc):
    python3 run_all.py [--work DIR] [--jobs N] [--only REGEX] [--resume]
Default work directory: $EBAR_RUNS/certificates_recovery/work (wiped at start unless --resume, which reuses
the finished rows' <work>/<row>/row_result.json). RESULTS.json and trails/ next to this script are replaced;
run from a copy to keep the stored ones. SPIN binary: $SPIN, else spin on the PATH.

One row per (configuration, property). Safety rows: -DSAFETY -DNOREDUCE -DREACH -DCOLLAPSE, `pan -i`.
Liveness rows: no -DSAFETY, `pan -a -f` (weak fairness) or `pan -a`. A row that reaches the memory bound
is reported as not exhaustive.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "recovery.pml"
SPIN = os.environ.get("SPIN") or "spin"
MEMLIM_MB = 2000   # per pan run; a search that reaches it is not exhaustive
DEPTH = 200000

SAFE = [("SOUND", "CHK1"), ("SOUND_INV", "CHK1I"), ("COUNT", "CHK2"), ("GEN", "CHK3")]
FULL = dict(IDF=1, PEND=1, EPO=1, NEG=1, EPOCHREC=1, CLEAN=1, CLEANEP=1, TIMEOUT=0, MAXDUP=1, MAXAB=2, DUREUSE=0)
BASES = {"spec": dict(MAXDUP=1), "nodup": dict(MAXDUP=0), "idfout": dict(MAXDUP=1, IDFOUT=1)}
ABL = [("-IDF", dict(IDF=0)), ("-PEND", dict(PEND=0)), ("-EPO", dict(EPO=0)), ("-NEG", dict(NEG=0)),
       ("-EPOCHREC", dict(EPOCHREC=0)), ("+TIMEOUT", dict(TIMEOUT=1)), ("-CLEANEP", dict(CLEANEP=0)),
       ("-CLEAN", dict(CLEAN=0))]
RST = [("", {}), ("P0", dict(RESTART=1, RVAR=0)), ("P1", dict(RESTART=1, RVAR=1)), ("P2", dict(RESTART=1, RVAR=2))]


def cfgs():
    """(config name, group, defines, mode) with mode 'safety' or (ltl index, fairness flag)."""
    out = []
    # full rule set (spec and the two probes), with and without restart variants
    for bname, b in BASES.items():
        for nc in (2, 3):
            for dr in (0, 1):
                for rname, r in RST:
                    d = dict(FULL, **b, NC=nc, DUREUSE=dr, **r)
                    out.append((f"full.{bname}.nc{nc}.du{dr}{('.' + rname) if rname else ''}", "full", d, "safety"))
    # one-at-a-time ablations on each base
    for bname, b in BASES.items():
        for aname, a in ABL:
            for nc in ((2, 3) if bname == "nodup" else (2,)):
                for dr in (0, 1):
                    d = dict(FULL, **b, NC=nc, DUREUSE=dr, **a)
                    out.append((f"abl.{bname}{aname}.nc{nc}.du{dr}", "ablation", d, "safety"))
    # liveness (property 4)
    for bname, b in BASES.items():
        for nc in (2, 3):
            for dr in (0, 1):
                out.append((f"live.{bname}.nc{nc}.du{dr}", "liveness", dict(FULL, **b, NC=nc, DUREUSE=dr, LIVE=1), "wf"))
        for aname, a in ABL:
            if aname in ("+TIMEOUT",):
                continue
            for dr in (0, 1):
                out.append((f"live.{bname}{aname}.nc2.du{dr}", "liveness-ablation",
                            dict(FULL, **b, NC=2, DUREUSE=dr, LIVE=1, **a), "wf"))
        out.append((f"live.{bname}.nc2.du0.nofair", "liveness", dict(FULL, **b, NC=2, DUREUSE=0, LIVE=1), "nf"))
    # property 5: scripted pair, and the unscripted unreachable-DU run
    s = dict(FULL, NC=1, SCRIPT=1, NORESETUP=1)
    out.append(("p5.A.safety", "boundary", dict(s, TIMEOUT=0), "safety"))
    out.append(("p5.A.ltl", "boundary", dict(s, TIMEOUT=0, LIVE=2), "wf"))
    out.append(("p5.B.timer", "boundary", dict(s, TIMEOUT=1), "safety"))
    for bname, b in BASES.items():
        for dr in (0, 1):
            out.append((f"p5.unreach.{bname}.nc2.du{dr}", "boundary", dict(FULL, **b, NC=2, DUREUSE=dr, NORESETUP=1), "safety"))
            out.append((f"p5.unreach.ltl.{bname}.nc2.du{dr}", "boundary",
                        dict(FULL, **b, NC=2, DUREUSE=dr, NORESETUP=1, LIVE=3), "wf"))
    # sensitivity channel: DU->CU duplicates and reorders (NOT what SCTP provides)
    for bname, b in BASES.items():
        for dr in (0, 1):
            out.append((f"dup.{bname}.nc2.du{dr}", "dupreorder", dict(FULL, **b, NC=2, DUREUSE=dr, DUPREORD=1, MAXDD=1), "safety"))
            for aname, a in ABL:
                if aname in ("-CLEAN", "-CLEANEP") or bname == "spec":
                    continue
                out.append((f"dup.{bname}{aname}.nc2.du{dr}", "dupreorder-ablation",
                            dict(FULL, **b, NC=2, DUREUSE=dr, DUPREORD=1, MAXDD=1, **a), "safety"))
    # SETUP_FAIL evidence instead of negative evidence (NEG=0)
    for bname in ("idfout", "spec"):
        for nc in ((2, 3) if bname == "idfout" else (2,)):
            for dr in (0, 1):
                d = dict(FULL, **BASES[bname], NC=nc, DUREUSE=dr, NEG=0, SFAIL=1)
                out.append((f"sfail.{bname}-NEG.nc{nc}.du{dr}", "sfail", d, "safety"))
                out.append((f"live.sfail.{bname}-NEG.nc{nc}.du{dr}", "sfail", dict(d, LIVE=1), "wf"))
    return out


def rows():
    r = []
    for name, group, d, mode in cfgs():
        if mode == "safety":
            for prop, sw in SAFE:
                if d.get("SCRIPT") and name == "p5.B.timer" and prop != "SOUND":
                    continue
                r.append(dict(name=f"{name}:{prop}", config=name, group=group, defines=dict(d, **{sw: 1}),
                              property=prop, mode="safety"))
        else:
            prop = {1: "LIVE", 2: "BOUNDARY_A", 3: "UNREACH"}[d["LIVE"]]
            r.append(dict(name=f"{name}:{prop}", config=name, group=group, defines=d, property=prop, mode=mode))
    return r


def sh(args, cwd, timeout=3600):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def parse(out):
    r = {}
    m = re.search(r"State-vector (\d+) byte, depth reached (\d+), errors: (\d+)", out)
    if m:
        r["state_vector_bytes"], r["depth"], r["errors"] = map(int, m.groups())
    for key, pat in [("states_stored", r"([\d.e+]+) states, stored"), ("transitions", r"([\d.e+]+) transitions")]:
        m = re.search(pat, out)
        if m:
            r[key] = int(float(m.group(1)))
    m = re.search(r"([\d.]+)\s+total actual memory usage", out)
    if m:
        r["memory_mb"] = float(m.group(1))
    r["exhaustive"] = (bool(re.search(r"Full statespace search for", out))
                       and "search not completed" not in out and "MEMLIM" not in out
                       and "max search depth too small" not in out and not r.get("errors"))
    return r


def render(text):
    """Trail -> event list. CU-visible events are marked 'CU'; {...} is ghost information."""
    ev = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("EV "):
            who = s[s.index("[") + 1:s.index("]")]
            body = s[s.index("]") + 1:].strip()
            ev.append(({"CU": "CU", "DU": "  DU", "NET": "  NET"}.get(who, "  ?"), body))
        elif "START OF CYCLE" in s:
            ev.append(("--", "<<< start of cycle (repeats forever) >>>"))
        elif s.startswith("spin: text of failed assertion"):
            ev.append(("!!", s.replace("spin: text of failed assertion: ", "VIOLATION: ")))
    lines = [f"{i + 1:3d}. {t:5} | {b}" for i, (t, b) in enumerate(ev)]
    return ev, lines


def run_row(row, workroot, trails):
    work = workroot / row["name"].replace(":", "__")
    done = work / "row_result.json"
    if done.exists():                      # --resume: row already finished in this work directory
        return json.loads(done.read_text())
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    res = run_row_inner(row, work, trails)
    done.write_text(json.dumps(res))
    return res


def run_row_inner(row, work, trails):
    shutil.copy(MODEL, work / "recovery.pml")
    flags = [f"-D{k}={v}" for k, v in sorted(row["defines"].items())]
    t0 = time.time()
    storage = "exact(COLLAPSE)"
    opt = "-O2" if row["defines"].get("NC", 2) >= 3 else "-O0"   # small models: compile time dominates
    sa = sh([SPIN, "-a"] + flags + ["recovery.pml"], work)
    if sa.returncode:
        return dict(row, result="error", error="spin -a: " + (sa.stdout + sa.stderr)[-1500:])
    if row["mode"] == "safety":
        cc = ["gcc", "-w", opt, "-DSAFETY", "-DNOREDUCE", "-DREACH", f"-DMEMLIM={MEMLIM_MB}",
              "-DCOLLAPSE", "-o", "pan", "pan.c"]
        pan = ["./pan", f"-m{DEPTH}", "-i"]
    else:
        cc = ["gcc", "-w", opt, "-DNOREDUCE", "-DNFAIR=4", f"-DMEMLIM={MEMLIM_MB}",
              "-DCOLLAPSE", "-o", "pan", "pan.c"]
        pan = ["./pan", f"-m{DEPTH}", "-a"] + (["-f"] if row["mode"] == "wf" else [])
    c = sh(cc, work)
    if c.returncode:
        return dict(row, result="error", error="gcc: " + c.stderr[-1500:])
    p = sh(pan, work)
    res = parse(p.stdout)
    res["storage"] = storage
    res["seconds"] = round(time.time() - t0, 2)
    res["commands"] = {"spin": " ".join(["spin", "-a"] + flags + ["recovery.pml"]),
                       "gcc": " ".join(cc), "pan": " ".join(pan)}
    res["pan_tail"] = p.stdout[-1200:]
    errors = res.get("errors")
    if errors is None:
        return dict(row, result="error", error=p.stdout[-1500:] + p.stderr[-500:], **res)
    res["result"] = "violation" if errors else "pass"
    if errors and (work / "recovery.pml.trail").exists():
        t = sh([SPIN, "-t"] + flags + ["recovery.pml"], work)
        ev, lines = render(t.stdout)
        m = re.search(r"trail ends after (\d+) steps", t.stdout)
        res["trail_steps"] = int(m.group(1)) if m else None
        res["trail_events"] = len([e for e in ev if e[0] not in ("--", "!!")])
        res["cu_visible_events"] = len([e for e in ev if e[0].strip() == "CU"])
        fn = row["name"].replace(":", "__") + ".events.txt"
        head = [f"# {row['name']}", f"# defines: {' '.join(flags)}",
                f"# pan: {' '.join(pan)}   (shortest trail found by pan -i for safety rows)",
                "# 'CU' rows are CU-visible events; DU/NET rows are invisible to the CU; {...} is ghost information", ""]
        (trails / fn).write_text("\n".join(head + lines) + "\n")
        (trails / (row["name"].replace(":", "__") + ".spin_t.txt")).write_text(t.stdout)
        res["trail_file"] = "trails/" + fn
        res["trail"] = lines
    return dict(row, **res)


def p5_alignment(trails):
    a = trails / "p5.A.ltl__BOUNDARY_A.events.txt"
    b = trails / "p5.B.timer__SOUND.events.txt"
    if not (a.exists() and b.exists()):
        return None

    def ev(path):
        out = []
        for line in path.read_text().splitlines():
            m = re.match(r"\s*\d+\.\s+(\S+)\s*\| (.*)", line)
            if m:
                out.append((m.group(1), re.sub(r"\s*\{[^}]*\}", "", m.group(2)).strip()))
        return out
    ea, eb = ev(a), ev(b)
    cua = [x[1] for x in ea if x[0] == "CU"]
    cub = [x[1] for x in eb if x[0] == "CU"]
    timer = [x for x in cub if x.startswith("timer expires")]
    cub_wo = [x for x in cub if not x.startswith("timer expires")]
    lines = ["Property 5: CU-visible event sequences (ghost {..} removed)", "",
             f"{'A: DU released, answer lost (no timer)':<60} | B: DU still live, timer fires", "-" * 125]
    for i in range(max(len(cua), len(cub))):
        l = cua[i] if i < len(cua) else ""
        r = cub[i] if i < len(cub) else ""
        lines.append(f"{l:<60} | {r}")
    same = cua == cub_wo
    lines += ["", f"identical up to the timer: {same}", f"timer events in B: {timer}"]
    lines += ["", "Full A (all events):"] + [f"  {t:5} | {b_}" for t, b_ in ea]
    lines += ["", "Full B (all events):"] + [f"  {t:5} | {b_}" for t, b_ in eb]
    (trails / "P5_alignment.txt").write_text("\n".join(lines) + "\n")
    return dict(identical_up_to_timer=same, A_cu=cua, B_cu=cub)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.join(os.environ.get("EBAR_RUNS", "/tmp/ebar_runs"),
                                                  "certificates_recovery", "work"))
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", help="regex on row names")
    ap.add_argument("--resume", action="store_true",
                    help="keep the work directory and reuse rows already finished there (after an interruption)")
    args = ap.parse_args()
    work = Path(args.work)
    if work.exists() and not args.resume:
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    trails = HERE / "trails"
    if not args.only and not args.resume:
        if trails.exists():
            shutil.rmtree(trails)
    trails.mkdir(exist_ok=True)
    allrows = rows()
    sel = [r for r in allrows if not args.only or re.search(args.only, r["name"])]
    version = sh([SPIN, "-V"], HERE).stdout.strip()
    t0 = time.time()
    with ThreadPoolExecutor(args.jobs) as ex:
        res = list(ex.map(lambda r: run_row(r, work, trails), sel))
    for r in res:
        print(f"{r['name']:48} {r.get('result','?'):9} states={r.get('states_stored','?'):>9} "
              f"depth={r.get('depth','?'):>5} exh={r.get('exhaustive','?')!s:5} "
              f"t={r.get('seconds','?')}s steps={r.get('trail_steps','-')}", flush=True)
    if args.only and (HERE / "RESULTS.json").exists():
        old = json.loads((HERE / "RESULTS.json").read_text())["runs"]
        names = {r["name"] for r in res}
        res = [r for r in old if r["name"] not in names] + res
        order = {r["name"]: i for i, r in enumerate(allrows)}
        res.sort(key=lambda r: order.get(r["name"], 1 << 30))
    align = p5_alignment(trails)
    summary = {"spin": version, "gcc": sh(["gcc", "--version"], HERE).stdout.splitlines()[0],
               "model": "recovery.pml", "memlim_mb": MEMLIM_MB, "wall_seconds": round(time.time() - t0, 1),
               "rows": len(res), "p5_alignment": align, "runs": res}
    (HERE / "RESULTS.json").write_text(json.dumps(summary, indent=1))
    bad = [r["name"] for r in res if r.get("result") == "error" or (r.get("result") == "pass" and not r.get("exhaustive"))]
    print(f"{len(res)} rows, wall {summary['wall_seconds']}s; errors or non-exhaustive passes: {bad}")


if __name__ == "__main__":
    main()
