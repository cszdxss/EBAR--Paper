#!/usr/bin/env python3
"""Classify the dedicated synchronizations left at the corridor's centre cell (phase A: N 24, S 5 s, T0 11.3 s, q 1,
K 4, D 15 s) for WC-SB at the latest start, on the 40 test traces of corridor.py.

  python3 -B classify_dedicated.py [OUTDIR]   # a few seconds; OUTDIR/CENTRE_DEDICATED.json and .txt (default results/)
  python -B classify_dedicated.py --text [DIR] # any OS: CENTRE_DEDICATED.txt from the stored DIR/CENTRE_DEDICATED.json

Per key confirmed by a dedicated synchronization, the JSON holds the planned start accepted at arrival, the re-plans
(count, final start), the refresh's start and confirmation, and the UE's first handover request (arrival,
qualification, dispatch, takeover attempts and refusals, last refusal, whether it moved the UE first).  The text file
sorts these keys by whether the accepted start was the latest, whether the refresh started before that request, and
whether and in which direction the reservation was re-planned.
"""
import collections, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TEXT_ONLY = len(sys.argv) > 1 and sys.argv[1] == "--text"
ARGS = sys.argv[2:] if TEXT_ONLY else sys.argv[1:]
out = Path(ARGS[0]).resolve() if ARGS else HERE / "results"
out.mkdir(parents=True, exist_ok=True)
if TEXT_ONLY:
    _j = json.loads((out / "CENTRE_DEDICATED.json").read_text())
    rows, tot = _j["rows"], collections.Counter(_j["totals"])
else:
    import corridor as CR  # noqa: E402
    S, H = CR.S, CR.H
    assert S.MK_ON and S.MF_ON, "run with the defaults (EBAR_MK=1, EBAR_MF=1)"
    c = dict(CR.CENTRE); D = c["D"]; K = c["K"]; LA = D - CR.B_SVC; due = CR.latest(D)
    rows = []; tot = collections.Counter()
    for seed in H.TEST_SEEDS:
        tr, G = CR.gen(seed, c)
        Base, Coord, BRun = CR.classes(D)
        run = BRun(tr, K, CR.scheme("WC-SB", due, LA), D).execute()
        m = S.metrics(run, D)
        tot["dedicated_metric"] += m["dedicated"]; tot["mk_moved_dedicated"] += m.get("mk_moved_dedicated", 0)
        tot["confirmed"] += m["timely_keys"]
        reqs_by_u = collections.defaultdict(list)
        for r in run.reqs.values():
            reqs_by_u[r["u"]].append(r)
        for k in run.keys.values():
            if k.get("carrier") != "samecell":
                continue
            o = k["t"]; rs = sorted(reqs_by_u[k["u"]], key=lambda r: r["nth"])
            r1 = rs[0] if rs else None
            acc = k.get("mk_first_due", k["due"])              # planned start accepted at arrival
            rows.append(dict(seed=seed, key=k["id"], o=o, latest=o + due, accepted_start=acc, final_start=k["due"],
                             replans=k.get("mk_n", 0), started=k.get("authorized"), confirmed=k.get("confirmed"),
                             deadline=o + D, busy_at_o=bool(k.get("busy_at_o")),
                             req1_t=r1["t"] if r1 else None, req1_eligible=r1["eligible"] if r1 else None,
                             req1_dispatched=r1.get("dispatched") if r1 else None,
                             req1_ride_attempts=r1.get("ride_attempts", 0) if r1 else 0,
                             req1_ride_refusals=r1.get("ride_refusals", 0) if r1 else 0,
                             req1_refusals=r1.get("refusals", 0) if r1 else 0,
                             req1_last_refusal=r1.get("last_real_refusal") if r1 else None,
                             req1_mf_moved=bool(r1.get("mf_moved")) if r1 else False))
    (out / "CENTRE_DEDICATED.json").write_text(json.dumps(dict(cell=c, due=due, totals=tot, rows=rows), indent=1))

T = []
p = T.append
n = len(rows)
p(f"dedicated keys: {n} | metric dedicated: {tot['dedicated_metric']} | dedicated after a re-plan: {tot['mk_moved_dedicated']}"
  f" | confirmed: {tot['confirmed']}")
cls = collections.Counter(); detail = collections.Counter()
for x in rows:
    early_acc = x["accepted_start"] < x["latest"]
    start_before_req = x["req1_t"] is None or x["started"] < x["req1_t"]
    acc_before_req = x["req1_t"] is None or x["accepted_start"] < x["req1_t"]
    rp = x["replans"] > 0
    direction = None if not rp else ("later" if x["final_start"] > x["accepted_start"] else "earlier" if x["final_start"] < x["accepted_start"] else "same")
    cls[(f"accepted start {'< latest' if early_acc else '= latest'}",
         f"dedicated started {'before' if start_before_req else 'after'} the 1st request",
         f"replanned {direction}" if rp else "not replanned",
         f"accepted start {'before' if acc_before_req else 'after'} the 1st request")] += 1
    if not start_before_req:
        why = {"process_in_flight": "a procedure of the UE executing"}.get(x["req1_last_refusal"], x["req1_last_refusal"])
        detail[(f"takeover attempts {x['req1_ride_attempts']}", f"takeover refusals {x['req1_ride_refusals']}",
                f"refusals {x['req1_refusals']}", f"last refusal: {why}",
                "request dispatched" if x["req1_dispatched"] is not None else "request not dispatched",
                "UE moved first" if x["req1_mf_moved"] else "UE not moved first")] += 1
for k, v in sorted(cls.items(), key=lambda kv: (-kv[1], kv[0])):
    p(f"{v} " + " | ".join(k))
p("-- dedicated keys whose refresh started after the UE's first request:")
for k, v in sorted(detail.items(), key=lambda kv: (-kv[1], kv[0])):
    p(f"{v} " + " | ".join(k))
gap = sorted(x["req1_t"] - x["started"] for x in rows if x["req1_t"] is not None and x["started"] < x["req1_t"])
if gap:
    p(f"start-to-request gap ms (started before request): min {gap[0]} median {gap[len(gap) // 2]} max {gap[-1]}")
rp_rows = [x for x in rows if x["replans"]]
p(f"re-planned: {len(rp_rows)} | later: {sum(x['final_start'] > x['accepted_start'] for x in rp_rows)}"
  f" | earlier: {sum(x['final_start'] < x['accepted_start'] for x in rp_rows)}"
  f" | accepted start before 1st request: {sum(x['accepted_start'] < x['req1_t'] for x in rp_rows)}"
  f" | final start before 1st request: {sum(x['final_start'] < x['req1_t'] for x in rp_rows)}"
  f" | final start = latest: {sum(x['final_start'] == x['latest'] for x in rp_rows)}"
  f" | final start <= latest - 800: {sum(x['final_start'] <= x['latest'] - 800 for x in rp_rows)}")
p(f"busy at arrival: {sum(x['busy_at_o'] for x in rows)}")
txt = "\n".join(T) + "\n"
(out / "CENTRE_DEDICATED.txt").write_text(txt, encoding="utf-8", newline="\n")
sys.stdout.write(txt)
