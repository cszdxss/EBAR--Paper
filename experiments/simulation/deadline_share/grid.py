#!/usr/bin/env python3
"""Deadline-by-share grid: WC, TC and ED-S for D = 1.6, 3.1, 5, 10, 20 and 30 s at four shares of keys with a
qualifying request (set-up in README.md).  Linux, gcc; about 2 minutes on one core.

  python3 -B grid.py [OUTDIR]      # writes OUTDIR/grid.csv, OUTDIR/GRID.md, OUTDIR/GRID_CHECK.txt (default results/)
  python -B grid.py --md [DIR]     # any OS: GRID.md from the stored DIR/grid.csv

Generator experiments.gen2 with the base settings of ../traces, d = o + D, latest authorization o + D - 500 and
n_ue = max(6, ceil((D + 500) / 600)).  Share = keys whose UE has a qualifying request in (o, o + D - 500].
The larger record tables are needed because up to D / 600 ms refreshes are open at once.
"""
import csv, json, math, os, re, shutil, statistics, subprocess, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SIM = HERE.parent                                        # experiments/simulation
os.environ.setdefault("COORD_BUILD", "/tmp/ebar_deadline_share_build")
sys.path.insert(0, str(SIM / "traces" / "bench"))
sys.path.insert(0, str(SIM / "traces" / "comparison" / "scripts"))
import schemes as S          # noqa: E402
import run_study as RS       # noqa: E402

H, E = S.H, S.E
WAITS = [1600, 3100, 5000, 10000, 20000, 30000]
ARCH = SIM / "traces" / "comparison" / "data" / "archives"


def set_q_from_archive():
    """The thinning share q of P10 and P04 as stored in the archives."""
    import gzip, json
    for rg, R in RS.REGIMES.items():
        if "opp" in R:
            with gzip.open(ARCH / f"{rg}.json.gz", "rt") as f:
                R["q"] = json.load(f)["q"]


def big_account():
    """../account_code with EBAR_DL_MAX 32 -> 128 and EBAR_DL_ORD_MAX 8 -> 32, written to the build directory."""
    d = H.BUILD / "account_code_big"; d.mkdir(parents=True, exist_ok=True)
    src = SIM / "account_code"
    shutil.copyfile(src / "nr_ebar_deadline.c", d / "nr_ebar_deadline.c")
    h = (src / "nr_ebar_deadline.h").read_text()
    h, n1 = re.subn(r"#define EBAR_DL_MAX 32", "#define EBAR_DL_MAX 128", h)
    h, n2 = re.subn(r"#define EBAR_DL_ORD_MAX 8", "#define EBAR_DL_ORD_MAX 32", h)
    assert n1 == 1 and n2 == 1
    (d / "nr_ebar_deadline.h").write_text(h)
    return d


def build_custom(tag, account_dir, D):
    """Bridge = the synthetic executor's bridge.c + the MR, MR-flex and candidate-due additions, with reopening after
    release (as every result of ../traces), latest authorization now + D - 500 and deadline now + D."""
    b = H.BUILD / tag; b.mkdir(parents=True, exist_ok=True)
    for f in ("nr_ebar_deadline.c", "nr_ebar_deadline.h"):
        shutil.copyfile(Path(account_dir) / f, b / f)
    for f in ("nr_ebar_room.c", "nr_ebar_room.h"):           # re-planning of reservations, beside the account code
        shutil.copyfile(SIM / "account_code" / f, b / f)
    src = (H.EXEC / "bridge.c").read_text() + (H.MRS / "bridge_mr_additions.c").read_text() + \
        (H.MRF / "bridge_mrflex_additions.c").read_text() + (H.HERE / "bridge_coord_additions.c").read_text()
    iso = "m->c.isolate_task_failure=true;"
    src = src.replace(iso, iso + "\n  m->c.resume_after_release=true;")
    assert src.count("m->c.resume_after_release=true;") == 2
    if D != 3100:
        src, n1 = re.subn(r"now\s*\+\s*2600", f"now+{D - 500}", src)
        src, n2 = re.subn(r"now\s*\+\s*3100", f"now+{D}", src)
        assert n1 == 2 and n2 == 2, (n1, n2)
    (b / "bridge.c").write_text(src)
    so = b / f"bridge_D{D}.so"
    q = subprocess.run(["gcc", "-std=c11", "-O2", "-shared", "-fPIC", "-I", str(b), str(b / "bridge.c"),
                        str(b / "nr_ebar_deadline.c"), "-o", str(so)], text=True, capture_output=True)
    assert not q.returncode, q.stderr
    return str(so)


def grid(W):
    top = W - S.B_SVC - S.J
    return sorted({g for g in E.GRID if g + S.J <= W - S.B_SVC} | {round(f * top) for f in (0.25, 0.5, 0.75, 1.0)})


def trace(sd, W, q):
    n_ue = max(6, math.ceil((W + 500) / 600))
    tr = E.gen2(sd, dict(E.BASE, n_ue=n_ue))
    if q is not None:
        RS.thin(tr, q)
    return tr, n_ue


def share(tr, W):
    LA = W - S.B_SVC
    return sum(any(r["u"] == k["u"] and r["eligible"] and k["t"] < r["t"] <= k["t"] + LA for r in tr["requests"]) for k in tr["keys"]), len(tr["keys"])


def tot(rows):
    ex = sorted(e for m in rows for e in m["exposure"])
    s = lambda f: sum(m[f] for m in rows)
    ref = sum(m["misses"].get("refused_at_o", 0) for m in rows)
    acc_nc = sum(m["accepted_keys"] - m["timely_keys"] for m in rows if m["accepted_keys"] >= m["timely_keys"])
    return dict(offered=s("offered_keys"), accepted=s("accepted_keys"), confirmed=s("timely_keys"), refused_at_o=ref,
                accepted_not_confirmed=acc_nc, dedicated=s("dedicated"), targets=s("satisfied_targets"), carried=s("rides"),
                procedures=s("procedures"), mean_delay=round(statistics.mean(ex), 1) if ex else "", p95_delay=ex[round((len(ex) - 1) * .95)] if ex else "")


def main():
    outd = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "results"
    outd.mkdir(parents=True, exist_ok=True)
    set_q_from_archive()
    qs = {"base": None, "P10": RS.REGIMES["P10"]["q"], "P04": RS.REGIMES["P04"]["q"], "S30": RS.thin_q(0.30, H.TRAIN_SEEDS)}
    print("q:", qs, flush=True)
    acc = big_account()
    out = []; reg = []; md = {}
    for W in WAITS:
        t0 = time.time()
        so = build_custom(f"grid_D{W}", acc, W)
        Base, Coord, BRun = S.make_classes(H.load(so))
        LA = W - S.B_SVC; G = grid(W)

        def run(name, g, sd, q):
            tr, nu = trace(sd, W, q)
            sch = S.CoreScheme("ED", 40, search=S.earliest(LA)) if name == "ED-S" else \
                S.NoReservation("timer", g) if name == "TC" else S.CoreScheme("WC", g)
            m = S.metrics(BRun(tr, 2, sch, W).execute(), W)
            return {k: m[k] for k in ("offered_keys", "accepted_keys", "timely_keys", "exposure", "procedures", "dedicated", "rides", "satisfied_targets", "misses")}

        for sn, q in qs.items():
            a = b = 0
            for sd in H.TEST_SEEDS:
                x, y = share(trace(sd, W, q)[0], W); a += x; b += y
            nu = trace(H.TEST_SEEDS[0], W, q)[1]
            test = {}; best = {}
            for name in ("WC", "TC"):
                bb = None
                for g in G:
                    tr_rows = [run(name, g, sd, q) for sd in H.TRAIN_SEEDS]
                    sc = (sum(m["timely_keys"] + m["satisfied_targets"] for m in tr_rows), -sum(m["procedures"] for m in tr_rows))
                    if bb is None or sc > bb[0]:
                        bb = (sc, g)
                best[name] = bb[1]
                for g in sorted({bb[1], G[-1]} | ({1100} if W == 3100 else set())):
                    test[(name, g)] = tot([run(name, g, sd, q) for sd in H.TEST_SEEDS])
            eds = tot([run("ED-S", None, sd, q) for sd in H.TEST_SEEDS])
            if W == 3100:
                w = test[("WC", 1100)]
                reg.append(f"D 3.1 s {sn}: WC at 1100 ms {w['confirmed']}/{w['dedicated']}")
            for choice in ("tuned", "latest"):
                for name in ("WC", "TC", "ED-S"):
                    g = None if name == "ED-S" else (best[name] if choice == "tuned" else G[-1])
                    t = eds if name == "ED-S" else test[(name, g)]
                    out.append(dict(wait_s=W / 1000, share_setting=sn, q=q if q is not None else 1.0, n_ue=nu, share=round(a / b, 4),
                                    due_choice=choice, policy=name, due_ms=g if g is not None else "", **t))
                    md[(W, sn, choice, name)] = t
            print(f"D {W} {sn}: share {a}/{b}, tuned WC {best['WC']} TC {best['TC']} [{time.time() - t0:.0f} s]", flush=True)
    with open(outd / "grid.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(out[0])); wr.writeheader(); wr.writerows(out)
    C = json.loads((SIM / "traces" / "comparison" / "results" / "comparison.json").read_text(encoding="utf-8"))
    exp = {k: "{confirmed}/{dedicated}".format(**C[rg]["fixed"]["1100"]["WC"]) for k, rg in (("base", "R0"), ("P10", "P10"), ("P04", "P04"))}
    ok = all(any(l.startswith(f"D 3.1 s {k}:") and l.endswith(v) for l in reg) for k, v in exp.items())
    (outd / "GRID_CHECK.txt").write_text("\n".join(reg) + "\n" + ("base, P10 and P04 equal to the WC rows of ../traces at 1100 ms"
                                         if ok else "base, P10 or P04 differs from the WC rows of ../traces at 1100 ms") + "\n")
    print("\n".join(reg))
    write_md(out, outd)


def write_md(out, outd):
    """GRID.md from the rows of grid.csv (dicts as written by main or read back from the file)."""
    f = lambda v: v if isinstance(v, (int, float)) else (float(v) if "." in v else int(v)) if v != "" else ""
    out = [{k: (v if k in ("share_setting", "due_choice", "policy") else f(v)) for k, v in r.items()} for r in out]
    qs = {}
    for r in out:
        qs.setdefault(r["share_setting"], None if r["share_setting"] == "base" else r["q"])
    waits = sorted({r["wait_s"] for r in out})
    md = {(r["wait_s"], r["share_setting"], r["due_choice"], r["policy"]): r for r in out}
    L = ["Saving in dedicated synchronizations against ED-S (WC; TC) and WC mean key delay (ms); share in parentheses. "
         "tuned = planned start chosen on the training traces, latest = D - 0.5 s - J.", "",
         "| Deadline D (s) | Planned start | " + " | ".join(f"{s} (q={'1' if q is None else q})" for s, q in qs.items()) + " |", "|---|---|" + "---|" * len(qs)]
    pc = lambda a, b: f"{100 * (b - a) / b:.1f}%"
    for W in waits:
        for choice in ("tuned", "latest"):
            cells = []
            for sn in qs:
                wc, tc, e = md[(W, sn, choice, "WC")], md[(W, sn, choice, "TC")], md[(W, sn, choice, "ED-S")]
                cells.append(f"({100 * wc['share']:.0f}%) WC {pc(wc['dedicated'], e['dedicated'])}; TC {pc(tc['dedicated'], e['dedicated'])}; {wc['mean_delay']}")
            L.append(f"| {W:g} | {choice} | " + " | ".join(cells) + " |")
    (outd / "GRID.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--md":           # any OS: GRID.md from the stored grid.csv
        d = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE / "results"
        write_md(list(csv.DictReader(open(d / "grid.csv", encoding="utf-8"))), d)
    else:
        main()
