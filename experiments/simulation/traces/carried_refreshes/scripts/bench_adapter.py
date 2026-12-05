#!/usr/bin/env python3
"""Adapter: runs the trace bench (../../bench) and writes, per configuration,
an event record in schema ebar-opp/1, then evaluates it with funnel.py.  Linux: python3 -B, gcc.

Every handover here comes from the study's trace generator (gen2).  The addition to the bench is a recording
subclass of the bench's runner whose hooks call the original methods; reconcile() compares its totals with the
bench's own.

Rule sets (run on the bench, WC mode = wait and consume):
  RS1  inter-DU only: only intra-CU inter-DU handovers may carry (a request marked intra-DU is not eligible)
  RS2  plus intra-DU inter-cell handovers (both kinds eligible as in the trace)
  RS3  not expressible: the generator has no CHO / LTM procedures
  RS4  eligibility upper bound: every handover of the UE inside the CU qualifies (the generator's 15%
       qualification flag is ignored), same deadline, same account (K, C_start)
The intra-DU mark is drawn as below
(rng(seed, request id, "handover_kind") < alpha), alpha in {0, 0.5, 0.9} only.  DU and cell labels written to the
record are synthetic labels derived from that mark.

    python3 -B bench_adapter.py EVENTS_DIR RESULTS_JSON [regime ...]
"""
import collections, gzip, json, multiprocessing as mp, os, sys, time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1] / "bench"                # harness.py and experiments.py
sys.path.insert(0, str(STUDY)); sys.path.insert(0, str(HERE))
import harness as H          # noqa: E402
import experiments as E      # noqa: E402
import funnel as F           # noqa: E402

ALPHAS = [0.0, 0.5, 0.9]
RULES = ["RS1", "RS2", "RS4"]
LATEST_AUTH_MS = 2600      # bridge.c / bridge_coord_additions.c: last_authorize = now + 2600
DEADLINE_MS = 3100         # endpoint_deadline = now + 3100
PHASE = {-1: "collected_done", 0: "unarmed", 1: "ARMED", 2: "RUNNING", 3: "DONE", 4: "FAILED"}
NS = 1_000_000
CLS = {}


def init(so):
    Base, Coord = H.make_classes(H.load(so))

    class Rec(Coord):
        """Records, never decides.  Every hook calls the bench's own method and only reads state."""

        def __init__(self, trace, mode, due, cap, tag, rule):
            self.ev = []; self.tag = tag; self.rule = rule
            super().__init__(trace, mode, due, cap)

        def emit(self, ev, ts_ms, u, **kw):
            self.ev.append(dict(v=F.SCHEMA, ev=ev, ts_ns=int(ts_ms) * NS, src=self.tag, cu="CU-1", ue=f"u{u}", **kw))

        def start(self, k, r):
            rc = super().start(k, r)
            if rc == 0 and k:
                self.emit("commit", self.t, k["u"], ob=f"k{k['id']}", executor="mobility" if r else "dedicated",
                          proc=f"r{r['id']}" if r else None)
            return rc

        def try_request(self, r):
            if r.get("satisfied") is not None:
                return super().try_request(r)
            u = r["u"]
            if "_rec_seen" not in r:
                r["_rec_seen"] = self.t; r["_rec_src"] = self.pos[u]; r["_rec_need"] = False
            if self.pos[u] != r["target"]:
                r["_rec_need"] = True       # at this attempt the UE is not in the target cell: a handover is needed
            k = self.pending[u]
            phase = self.c("phase", u, k["id"]) if k is not None else None
            busy = self.busy[u]
            met = (not busy and k is not None and self.pos[u] != r["target"] and self.t + 500 <= r["expires"] and phase == 1)
            n0 = len(self.proc)
            super().try_request(r)
            if len(self.proc) > n0:
                p = self.proc[-1]
                result = "carry" if p["kind"] == "ride" else "dispatched_ordinary"; reason = None; detail = None
                if p.get("mf_key") is not None:     # the request moved the UE first; for this refresh it is a request
                    result = "refused"; reason = "flag_ineligible"; detail = "moved_first"   # that does not qualify (Qx)
            elif r.get("satisfied") is not None:
                return
            else:
                result = "refused"; lr = r.get("last_refusal", ""); detail = lr
                if k is not None and phase != 1:
                    reason = "committed"
                elif lr == "process_in_flight":
                    reason = "ue_state"
                elif lr == "insufficient_validity":
                    reason = "validity"
                elif lr.startswith("relocation_"):  # a non-qualifying request whose move was refused
                    reason = "flag_ineligible"
                elif lr == "ride_ineligible":
                    reason = "rule_excluded_type" if (self.rule == "RS1" and r["kind"] == "intraDU") else "flag_ineligible"
                elif lr.startswith("ride_core_"):
                    reason = "account"; detail = lr[len("ride_core_"):]
                else:
                    reason = "other"
            self.emit("qualify", self.t, u, proc=f"r{r['id']}", ob=f"k{k['id']}" if k is not None else None,
                      ob_phase=PHASE.get(phase) if phase is not None else None, result=result, reason=reason, detail=detail,
                      met_armed=met, rule_ok=bool(r["eligible"]))

        def finish(self):
            """Obligation, confirmation, settlement and end events from the bench's own records."""
            phases = self.extra["phase_by_key"]
            for k in self.keys.values():
                o = k["t"]; u = k["u"]; acc = k["accepted"]; rc = k["accept_rc"]
                self.emit("obligation", o, u, ob=f"k{k['id']}", decision="accepted" if acc else "refused",
                          refuse_reason=None if acc else {5: "capacity", 8: "ue_busy_or_obligation_pending"}.get(rc, f"core_rc_{rc}"),
                          o_ns=o * NS, due_ns=k["due"] * NS, latest_auth_ns=(o + LATEST_AUTH_MS) * NS, deadline_ns=(o + DEADLINE_MS) * NS,
                          nh_available=True, nh_gen=k["id"], ncc=None)
                if not acc:
                    continue
                if "q_observed" in k:
                    self.emit("confirm", k["q_observed"], u, ob=f"k{k['id']}", ok="confirmed" in k, code=k.get("confirm_rc"))
                if phases.get(k["id"]) == 4:
                    self.emit("fail", o + DEADLINE_MS, u, ob=f"k{k['id']}", reason="task_failed")
            for p in self.proc:
                if p["key"] is not None and "release_rc" in p:
                    self.emit("settle", p["z"], p["u"], ob=f"k{p['key']}", ok=p["release_rc"] == 0, code=p["release_rc"])
            for r in self.reqs.values():
                if "_rec_seen" not in r:
                    continue
                src = r["_rec_src"]; intra = r["kind"] == "intraDU"
                self.emit("mobility", r["_rec_seen"], r["u"], proc=f"r{r['id']}",
                          ptype="intra_du_inter_cell" if intra else "intra_cu_inter_du",
                          src_cell=src, tgt_cell=r["target"], src_du=f"DU-{src}", tgt_du=f"DU-{src}" if intra else f"DU-{r['target']}",
                          src_cu="CU-1", tgt_cu="CU-1", needs_sync=bool(r["_rec_need"]), cause="own",
                          x_flag_eligible=bool(r["eligible_base"]), x_expires_ns=r["expires"] * NS)
                if r.get("satisfied") is None:
                    # never served: it stops being a potential procedure when it can no longer be dispatched
                    # (the bench refuses a request with less than its 500 ms service budget of validity left)
                    self.emit("mobility_end", max(r["_rec_seen"], r["expires"] - 500), r["u"], proc=f"r{r['id']}", outcome="expired")
                else:
                    self.emit("mobility_end", r["satisfied"], r["u"], proc=f"r{r['id']}", outcome="reached_target")

    CLS["Rec"] = Rec


def trace_for(seed, g, alpha, rule):
    tr = E.gen2(seed, g)
    for r in tr["requests"]:
        r["kind"] = "intraDU" if E.rng(seed, r["id"], "handover_kind").random() < alpha else "interDU"
        r["eligible_base"] = r["eligible"]
        if rule == "RS1" and r["kind"] == "intraDU":
            r["eligible"] = False
        elif rule == "RS4":
            r["eligible"] = True
    return tr


def run_config(a):
    regime, alpha, rule, due, evdir = a
    g = E.REGIMES[regime]
    evs = []; bench = []
    for s in H.TEST_SEEDS:
        tag = f"bench/{regime}/a{alpha}/{rule}/d{due}/s{s}"
        run = CLS["Rec"](trace_for(s, g, alpha, rule), "WC", due, g["K"], tag, rule)
        run.execute(); run.finish()
        m = H.metrics(run)
        m["met_armed_requests"] = sum(1 for r in run.reqs.values() if r.get("_rec_seen") and any(
            e["ev"] == "qualify" and e["proc"] == f"r{r['id']}" and e["met_armed"] for e in run.ev))
        bench.append(m); evs.extend(run.ev)
    name = f"{regime}__a{alpha}__{rule}__d{due}.jsonl.gz"
    with gzip.open(Path(evdir) / name, "wt", encoding="utf-8") as f:
        for e in evs:
            f.write(json.dumps(e, separators=(",", ":")) + "\n")
    out, _ = F.analyse(evs)
    tot = H.total([{k: v for k, v in m.items() if k != "wall_ms"} for m in bench])
    return (regime, alpha, rule, due), dict(file=name, funnel=out, bench=tot)


def tuned_wc(regime):
    return json.loads((STUDY / "results" / f"{regime}.json").read_text())["tuned"]["WC"]


if __name__ == "__main__":
    evdir, rjson = sys.argv[1], sys.argv[2]
    regimes = sys.argv[3:] or list(E.REGIMES)
    Path(evdir).mkdir(parents=True, exist_ok=True)
    so, _ = H.build(reopen=True)
    print("account code built, reopening on", flush=True)
    jobs = []
    for rg in regimes:
        # 1100 ms (the planned start the tables report) is evaluated as well
        for due in sorted({900, tuned_wc(rg), 2580} | ({1100} if __import__("os").environ.get("EBAR_MF", "1") == "1" else set())):
            for alpha in ALPHAS:
                for rule in RULES:
                    jobs.append((rg, alpha, rule, due, evdir))
    t0 = time.time(); res = {}
    with mp.Pool(2, initializer=init, initargs=(so,)) as pool:
        for key, val in pool.imap_unordered(run_config, jobs):
            res["|".join(map(str, key))] = val
            f = val["funnel"]["funnel"]
            print(f"{key}: A={f['A']} O={f['O']} Q={f['Q']} C={f['C']} rides={val['bench']['rides']} [{time.time() - t0:.0f} s]", flush=True)
    Path(rjson).write_text(json.dumps(dict(latest_auth_ms=LATEST_AUTH_MS, deadline_ms=DEADLINE_MS,
                                           tuned_wc={rg: tuned_wc(rg) for rg in regimes}, configs=res), indent=1))
    print("written", rjson)
