#!/usr/bin/env python3
"""Reading of the stored runs of experiments/stack_du_release (DUREL), experiments/stack_xn (XNT_*) and
experiments/stack_reoffer (ARMFAIL_REOFFER, ARMFAIL_REOFFER_CTRL), shared by their summary scripts.

Python 3.10 or later, standard library only.  Reads <directory>/plan.tsv and <directory>/runs/<run id>/; write()
writes <directory>/results/<name>.md and .json.

Times.  Every EBAR record carries `t_ns` (CLOCK_MONOTONIC of the host, shared by all containers); other lines are
timed by their log prefix (seconds of the same clock).  o is the instant the target CU-CP records for sending UE2's
Path Switch Request: the `exposure_ns` field of the first PREPARED record of UE2 after the arrival's fresh material
(`XNAP_SECURITY post_pathswitch_fresh_material_tag`, accepted, at our CU); d is that record's
`endpoint_deadline_ns`.  The values of result.json are read only to cross-check o and d and the run's identity.

Key tags.  The logs carry 8-hex tags of keys (never the keys).  This module compares them and returns booleans and
counts only; no tag value leaves it.
"""
import gzip, json, re, statistics
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]          # experiments/

KV = re.compile(r"(\w+)=([-\w.>]+)")
TNS = re.compile(r"\bt_ns=(\d+)")
PFX = re.compile(r"^\s*(\d+)\.(\d+)\s")
EV = re.compile(r"\bevent=(\w+)")


# ---------------------------------------------------------------------------------------------------- reading
def counted_runs(directory, scenarios=None):
    """The runs of experiments/<directory> in the order of its plan.tsv (one per plan line): dicts with tag,
    scenario, label, plan_line and run_dir."""
    lines = [x for x in (EXP / directory / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
    head = lines[0].split("\t")
    out = []
    for x in lines[1:]:
        r = dict(zip(head, x.split("\t")))
        out.append({"tag": r["run_id"], "scenario": r["scenario"], "label": r["label"], "plan_line": int(r["plan_line"]),
                    "run_dir": EXP / directory / "runs" / r["run_id"]})
    if len({r["plan_line"] for r in out}) != len(out):
        raise SystemExit(f"{directory}/plan.tsv: two runs for one plan line")
    out.sort(key=lambda r: r["plan_line"])
    if scenarios is not None:
        out = [r for r in out if r["scenario"] in scenarios]
    return out


def t_of(ln):
    m = TNS.search(ln)
    if m:
        return int(m.group(1))
    m = PFX.match(ln)
    return int(m.group(1)) * 1_000_000_000 + int((m.group(2) + "000000000")[:9]) if m else None


def t_pfx(ln):
    m = PFX.match(ln)
    return int(m.group(1)) * 1_000_000_000 + int((m.group(2) + "000000000")[:9]) if m else None


def log(d, node):
    p = Path(d) / f"{node}.log.gz"
    if not p.exists():
        return []
    return gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines()


def kvs(ln):
    return dict(KV.findall(ln or ""))


def jpart(ln):
    i = ln.find("{")
    if i < 0:
        return None
    try:
        return json.loads(ln[i:])
    except Exception:                                    # noqa: BLE001
        return None


def med(vals):
    v = [x for x in vals if x is not None]
    if not v:
        return None
    return {"median": round(statistics.median(v), 1), "min": round(min(v), 1), "max": round(max(v), 1), "n": len(v)}


def fmt(m, unit=""):
    if not m:
        return "-"
    if m["n"] == 1 or m["min"] == m["max"]:
        return f"{m['median']}{unit}" + (f" (n={m['n']})" if m["n"] != 10 else "")
    s = f"{m['median']} ({m['min']}–{m['max']})"
    return s + (f" [n={m['n']}]" if m["n"] != 10 else "")


# ---------------------------------------------------------------------------------------------------- one run
NOISE = {"ORDINARY_HO_NO_OBLIGATION", "MOVE_FIRST_POLICY", "F1_IDENTITY_RESERVE_TAKEN", "F1_IDENTITY_RESERVE_RELEASED",
         "F1_IDENTITY_RESERVED", "F1_IDENTITY_COLLECTED", "COMMAND_BAD_ID", "COMMAND_BAD_ID_DETAIL", "PROC_SENT",
         "PROC_ANSWERED", "LC_ENDED", "LC_CLOSED", "NUMBER_HELD", "NUMBER_FREED", "NUMBER_RETURNED", "UP_PENDING",
         "RETIRE_CLAIM_INSTANCE", "RELEASE_COMMAND_QUEUED", "RETIRE_LOCAL_BOUND", "COMPLETED_COLLECTED",
         "RECORD_COLLECTED", "F1_ROUTE_DISPATCH", "LC_OPENED"}
EXECUTOR = {"XN_HO_RIDE": "Xn handover", "FALLBACK_AUTHORIZED": "dedicated refresh", "ORDINARY_HO_RIDE": "F1 handover"}
PERMIT_RETURN = ("XN_SETTLED", "RESOURCE_RELEASED", "SAMECELL_RESOURCES_RETIRED", "HOLDING_SETTLED")


class Run:
    """Everything the analysis reads from one run folder."""

    def __init__(self, man):
        self.man = man
        self.tag = man["tag"]
        self.scenario = man["scenario"]
        self.plan_line = man["plan_line"]
        self.d = man["run_dir"]
        self.T = log(self.d, "ebarxn-target-cucp")
        self.S = log(self.d, "ebarxn-source-cucp")
        self.U2 = log(self.d, "ebarxn-ue2")
        self.res = json.loads((self.d / "result.json").read_text(encoding="utf-8"))
        self.problems = []
        self._arrival()

    # -- the arrival, o, d
    def _arrival(self):
        mat = None
        for x in self.T:
            if "XNAP_SECURITY" in x and "post_pathswitch_fresh_material_tag" in x:
                j = jpart(x)
                if j and j.get("accepted"):
                    mat = (t_pfx(x), j); break
        if not mat:
            raise SystemExit(f"{self.tag}: no accepted fresh material of the arrival at our CU")
        self.t_mat = mat[0]
        self.ue = str(mat[1]["local_ue_id"])
        self.arrival_ncc = str(mat[1].get("ncc"))
        self.arrival_xn = (mat[1].get("source_xn_id"), mat[1].get("target_xn_id"))
        prep = next((x for x in self.T if "EBAR_DL event=PREPARED " in x and f" ue={self.ue} " in x
                     and t_of(x) >= self.t_mat - 1_000_000), None)
        k = kvs(prep)
        self.o = int(k["exposure_ns"]); self.dl = int(k["endpoint_deadline_ns"]); self.op1 = k["operation"]
        ob = self.res.get("obligation") or {}
        if ob.get("exposure_ns_t_h") != self.o or ob.get("endpoint_deadline_ns") != self.dl:
            self.problems.append("o or d differs from result.json")
        if str((self.res.get("ue_ids") or {}).get("UE2_target")) != self.ue:
            self.problems.append("UE2's CU UE id differs from result.json")
        ue1 = (self.res.get("ue_ids") or {}).get("UE1_target")
        self.ue1 = str(ue1) if ue1 is not None else None
        # UE2's records after the arrival (EBAR_DL, EBAR_R, EBAR_E1X4 naming this CU UE id)
        self.ev = []
        for x in self.T:
            if ("EBAR_DL event=" in x or "EBAR_R event=" in x or "EBAR_E1X4 event=" in x) and f" ue={self.ue} " in x:
                t = t_of(x)
                if t is not None and t >= self.t_mat - 1_000_000:
                    self.ev.append((t, EV.search(x).group(1), kvs(x), x))
        self.ops = []
        for t, n, k, x in self.ev:
            if n == "PREPARED" and k.get("operation") not in self.ops:
                self.ops.append(k.get("operation"))
        mr = next((k for t, n, k, x in self.ev if n == "MATERIAL_REGISTERED"), None)
        self.last_authorize = int(mr["last_authorize_ns"]) if mr and mr.get("last_authorize_ns") else None

    def ms(self, t):
        return None if t is None else round((t - self.o) / 1e6, 1)

    # -- generic helpers
    def first(self, name, after=None, op=None, pred=None):
        for t, n, k, x in self.ev:
            if n == name and (after is None or t >= after) and (op is None or k.get("operation") == str(op)) \
                    and (pred is None or pred(k)):
                return t, k
        return None, None

    def all(self, name, op=None):
        return [(t, k) for t, n, k, x in self.ev if n == name and (op is None or k.get("operation") == str(op))]

    def xn(self, lines, after=None):
        """XNAP_EVENT records of a CU-CP log: (t, event, direction, json)."""
        out = []
        for x in lines:
            if "XNAP_EVENT" in x:
                j = jpart(x)
                if j:
                    t = t_pfx(x)
                    if after is None or t >= after:
                        out.append((t, j.get("event"), j.get("direction"), j))
        return out

    def chain(self):
        """The ordered event chain of UE2's task: UE2's account and E1X4 records after the arrival (without the
        bookkeeping records in NOISE) and our CU's XnAP messages after the arrival's release, deduplicated where
        the same name repeats at once."""
        items = [(t, n) for t, n, k, x in self.ev if n not in NOISE and n not in ("MATERIAL_REGISTERED",)]
        rel_tx = self.arrival_release_tx()
        for t, e, dr, j in self.xn(self.T, after=self.t_mat):
            if rel_tx is not None and t <= rel_tx:
                continue
            items.append((t, f"Xn:{e}{'/' + dr if dr else ''}"))
        items.sort(key=lambda z: z[0])
        out = []
        self.chain_times = []
        for t, n in items:
            if not out or out[-1] != n:
                out.append(n); self.chain_times.append(self.ms(t))
        return out

    def arrival_release_tx(self):
        for t, e, dr, j in self.xn(self.T, after=self.t_mat - 50_000_000):
            if e == "ue-context-release" and dr == "tx":
                return t
        return None

    # -- the facts of the task
    def task_facts(self):
        f = {"run": self.tag, "scenario": self.scenario, "plan_line": self.plan_line, "ue2_cu_id": self.ue}
        armed = self.all("ARMED")
        f["S_ms"] = self.ms(int(armed[0][1]["due_ns"])) if armed else None
        S = int(armed[0][1]["due_ns"]) if armed else None
        self.S_ns = S
        f["d_ms"] = self.ms(self.dl)
        f["last_authorize_ms"] = self.ms(self.last_authorize)
        f["arrival_release_tx_ms"] = self.ms(self.arrival_release_tx())
        # authorizations and executors
        auths = [(t, n, k) for t, n, k, x in self.ev if n in ("OPPORTUNITY_AUTHORIZED", "FALLBACK_AUTHORIZED")]
        f["authorizations"] = [{"ms": self.ms(t), "record": n, "operation": k.get("operation")} for t, n, k in auths]
        rides = [(t, n, k) for t, n, k, x in self.ev if n in EXECUTOR]
        f["executors_authorized"] = [{"ms": self.ms(t), "executor": EXECUTOR[n], "operation": k.get("operation")} for t, n, k in rides]
        # Xn messages of our CU after the arrival's release
        rel_tx = self.arrival_release_tx()
        xt = [z for z in self.xn(self.T, after=self.t_mat) if rel_tx is None or z[0] > rel_tx]
        f["xn_requests_tx_ms"] = [self.ms(t) for t, e, dr, j in xt if e == "handover-request" and dr == "tx"]
        f["xn_ack_rx_ms"] = [self.ms(t) for t, e, dr, j in xt if e == "handover-ack" and dr == "rx"]
        f["xn_prep_failure_rx_ms"] = [self.ms(t) for t, e, dr, j in xt if e == "handover-preparation-failure" and dr == "rx"]
        f["xn_cancel_tx_ms"] = [self.ms(t) for t, e, dr, j in xt if e == "handover-cancel" and dr == "tx"]
        f["xn_target_release_rx_ms"] = [self.ms(t) for t, e, dr, j in xt if e == "ue-context-release" and dr == "rx"]
        t, k = self.first("XN_COMMAND_DISPATCHED"); f["command_dispatched_ms"] = self.ms(t)
        t, k = self.first("XN_HO_DISPATCHED"); f["xn_request_dispatched_ms"] = self.ms(t)
        f["rearm"] = [{"ms": self.ms(t), "start": k.get("start"), "why": k.get("why"), "start_in_force_ms": self.ms(int(k["due_ns"])) if k.get("due_ns") else None}
                      for t, k in self.all("XN_REARMED")]
        f["rearm_deferred_ms"] = [self.ms(t) for t, k in self.all("XN_REARM_DEFERRED")]
        f["rearm_refused"] = [{"ms": self.ms(t), "reason": k.get("reason")} for t, k in self.all("XN_REARM_REFUSED")]
        f["pairs_stored"] = [{"ms": self.ms(t), "pci": k.get("pci"), "arfcn_ssb": k.get("arfcn_ssb")} for t, k in self.all("DERIVATION_PAIR_STORED")]
        f["pairs_refused"] = [{"ms": self.ms(t), "executor": k.get("executor"), "pci": k.get("pci"), "arfcn_ssb": k.get("arfcn_ssb")}
                              for t, k in self.all("DERIVATION_PAIR_REFUSED")]
        f["unreserved_ho_rejected"] = [{"ms": self.ms(t), "code": k.get("code")} for t, k in self.all("UNRESERVED_HO_REJECTED")]
        f["xn_ho_not_vertical_ms"] = [self.ms(t) for t, k in self.all("XN_HO_NOT_VERTICAL")]
        f["rollback_blocked_ms"] = [self.ms(t) for t, k in self.all("ROLLBACK_BLOCKED")]
        f["xn_ho_not_dispatched_ms"] = [self.ms(t) for t, k in self.all("XN_HO_NOT_DISPATCHED")]
        # key, executor of the key, settlement, permit
        kc = [(t, k) for t, k in self.all("KEY_CONFIRMED") if k.get("code", "0") == "0"]
        f["keys_confirmed"] = len(kc)
        if kc:
            tk, kk = kc[0]
            f["key_ms"] = self.ms(tk); f["key_operation"] = kk.get("operation")
            f["key_by_d"] = tk <= self.dl
            last = None
            for t, n, k, x in self.ev:
                if t > tk:
                    break
                if n in EXECUTOR and k.get("operation") == kk.get("operation"):
                    last = EXECUTOR[n]
                elif n == "XN_REARMED" and k.get("operation") == kk.get("operation"):
                    last = None
            f["key_executor"] = last
        else:
            f["key_ms"] = None; f["key_operation"] = None; f["key_by_d"] = False; f["key_executor"] = None
        ta, ka = (auths[0][0], None) if auths else (None, None)
        pr = None
        for t, n, k, x in self.ev:
            if n in PERMIT_RETURN and ta is not None and t >= ta and k.get("operation") in self.ops:
                pr = (t, n); break
        f["permit_return_ms"] = self.ms(pr[0]) if pr else None
        f["permit_return_record"] = pr[1] if pr else None
        t, k = self.first("XN_SETTLED"); f["xn_settled_ms"] = self.ms(t)
        t, k = self.first("HOLDING_SETTLED"); f["holding_settled_ms"] = self.ms(t)
        t, k = self.first("TAKEOVER_EVIDENCED"); f["takeover_evidenced_ms"] = self.ms(t)
        f["our_du_release_complete_ms"] = [self.ms(t_of(x)) for x in self.T if "EBAR_R5_CU event=F1_REL_COMPLETE_RECEIVED" in x
                                           and f" cu_ue={self.ue} " in x and t_of(x) >= self.t_mat]
        t, k = self.first("UP_COMPLETED"); f["up_completed_ms"] = self.ms(t)
        # failure, retirement, collection
        fl = self.all("OBLIGATION_FAILED")
        f["failures"] = [{"ms": self.ms(t), "condition": k.get("condition_at_report"), "operation": k.get("operation")} for t, k in fl]
        f["retire_requested_ms"] = [self.ms(t) for t, k in self.all("RETIRE_REQUESTED")]
        f["collected_ms"] = [self.ms(t) for t, k in self.all("UNAUTHORIZED_FAILURE_COLLECTED")]
        f["test_dispatch_held_ms"] = [self.ms(t) for t, k in self.all("TEST_DISPATCH_HELD")]
        t, k = self.first("MATERIAL_ENDED"); f["material_ended_ms"] = self.ms(t); f["material_ended_note"] = (k or {}).get("note")
        rm = next((t_pfx(x) for x in self.T if f"(UE ID {self.ue} RNTI" in x and "Remove UE context" in x and t_pfx(x) >= self.t_mat), None)
        f["ue2_context_removed_at_our_cu_ms"] = self.ms(rm)
        # the NH at our CU
        f["nh_taken_ms"] = [self.ms(t_pfx(x)) for x in self.T if "FRESH_NH_TAKEN" in x and f"ue={self.ue} " in x and t_pfx(x) >= self.t_mat]
        f["nh_restored_ms"] = [self.ms(t_pfx(x)) for x in self.T if "FRESH_NH_RESTORED" in x and f"ue={self.ue} " in x and t_pfx(x) >= self.t_mat]
        # UE2 at the UE
        kd = []
        for x in self.U2:
            if "EBAR-H1-UE KEYDERIV" in x and t_pfx(x) >= self.t_mat:
                k = kvs(x); kd.append({"ms": self.ms(t_pfx(x)), "branch": k.get("branch"), "pci": k.get("pci"),
                                        "arfcn_ssb": k.get("arfcn_ssb"), "received_ncc": k.get("received_ncc")})
        f["ue2_keyderiv"] = kd
        f["derivations_from_arrival_nh"] = sum(1 for z in kd if z["branch"] == "vertical_after_nh_sync" and z["received_ncc"] == self.arrival_ncc)
        f["ue2_ignored_handover_ms"] = [self.ms(t_pfx(x)) for x in self.U2 if "EBAR_UE event=IGNORE_HO " in x and t_pfx(x) >= self.t_mat]
        f["reest_requests_at_our_cu"] = sum(1 for x in self.T if "Received RRCReestablishmentRequest" in x and t_pfx(x) >= self.t_mat)
        f["rrc_setup_complete_at_our_cu_after_removal_ms"] = [self.ms(t_pfx(x)) for x in self.T if "Received RRCSetupComplete" in x
                                                              and rm is not None and t_pfx(x) >= rm]
        # the other gNB (the previous Xn source, PCI 0)
        xs = [z for z in self.xn(self.S, after=self.t_mat) if z[1] != "ue-context-release" or z[0] > self.t_mat + 100_000_000]
        f["other_request_rx_ms"] = [self.ms(t) for t, e, dr, j in xs if e == "handover-request" and dr == "rx"]
        f["other_ack_tx_ms"] = [self.ms(t) for t, e, dr, j in xs if e == "handover-ack" and dr == "tx"]
        f["other_prep_failure_tx_ms"] = [self.ms(t) for t, e, dr, j in xs if e == "handover-preparation-failure" and dr == "tx"]
        f["other_release_tx_ms"] = [self.ms(t) for t, e, dr, j in xs if e == "ue-context-release" and dr == "tx"]
        f["other_refused_by_switch_ms"] = [self.ms(t_pfx(x)) for x in self.S if "XN_HO_REFUSED_BY_SWITCH" in x and t_pfx(x) >= self.t_mat]
        hr0 = min([t for t, e, dr, j in xs if e == "handover-request" and dr == "rx"], default=None)
        f["other_reconf_complete_ms"] = [self.ms(t_pfx(x)) for x in self.S if "Received RRCReconfigurationComplete" in x and hr0 is not None and t_pfx(x) >= hr0]
        f["other_path_switch_ack_ms"] = [self.ms(t_pfx(x)) for x in self.S if "Received NG Path Switch Request Acknowledge" in x and hr0 is not None and t_pfx(x) >= hr0]
        # UE1's later ordinary handover (the admission probe)
        f["ue1_probe"] = self.probe(self.ue1)
        return f

    def probe(self, ue):
        """The answer to the last `ci_f1_ho` of this CU UE id after the arrival: the first ORDINARY_* record of it."""
        if ue is None:
            return None
        idx = [i for i, x in enumerate(self.T) if f"ci_f1_ho dequeued on the RRC thread ue={ue} " in x + " " and t_pfx(x) >= self.t_mat]
        if not idx:
            return None
        i = idx[-1]
        for x in self.T[i:]:
            if "EBAR_DL event=ORDINARY_" in x and f" ue={ue} " in x and "ORDINARY_HO_NO_OBLIGATION" not in x:
                k = kvs(x)
                return {"ms": self.ms(t_of(x)), "answer": EV.search(x).group(1), "reason": k.get("reason")}
        return {"ms": None, "answer": None, "reason": None}

    # -- key tags: booleans only
    def key_tags(self, executor):
        """Whether UE2's ciphering key tag after the procedure equals the one the CU-UP of its serving gNB was given,
        and whether a refused preparation's key is the one in use.  Returns booleans and counts only."""
        out = {}
        pd = []
        for x in self.U2:
            if "PDCP_SECURITY_CHANGE" in x and t_pfx(x) >= self.t_mat:
                m = re.search(r"ckey_tag (\w{8})->(\w{8})", x)
                if m:
                    pd.append((t_pfx(x), m.group(2)))
        out["ue2_pdcp_key_changes_after_o"] = len(pd)
        ue_last = pd[-1][1] if pd else None
        # our CU: E1 requests that change UE2's key
        ours = []
        for x in self.T:
            if "EBAR_E1X event=E1_REQ_SENT" in x and f" ue={self.ue} " in x and t_pfx(x) >= self.t_mat:
                k = kvs(x)
                if k.get("key_change") == "1":
                    ours.append((t_pfx(x), k.get("kgnb_tag"), k.get("up_ckey_tag")))
        # Xn: our KgNB* per request (in request order) and the other gNB's received key and E1 requests
        stik = []
        for x in self.T:
            if "source_target_initial_key_tag" in x and t_pfx(x) >= self.t_mat:
                j = jpart(x)
                if j:
                    stik.append((t_pfx(x), j.get("source_xn_id"), j.get("tag")))
        tik = []
        for x in self.S:
            if '"target_initial_key_tag"' in x and t_pfx(x) >= self.t_mat:
                j = jpart(x)
                if j:
                    tik.append((t_pfx(x), j.get("source_xn_id"), j.get("tag")))
        hr0 = min([t for t, sx, tg in tik], default=None)
        other = []
        for x in self.S:
            if "EBAR_E1X event=E1_REQ_SENT" in x and hr0 is not None and t_pfx(x) >= hr0:
                k = kvs(x); other.append((t_pfx(x), k.get("kgnb_tag"), k.get("up_ckey_tag")))
        out["our_key_change_e1_requests"] = len(ours)
        out["xn_requests_with_key"] = len(stik)
        if executor == "Xn handover":
            out["site"] = "other gNB"
            out["ue_equals_cu"] = bool(ue_last and other and other[-1][2] == ue_last)
            out["xn_key_received_equals_sent"] = bool(stik and tik and stik[-1][2] == tik[-1][2])
            out["other_e1_key_equals_sent"] = bool(stik and other and other[-1][1] == stik[-1][2])
        elif executor in ("dedicated refresh", "F1 handover"):
            out["site"] = "our CU"
            out["ue_equals_cu"] = bool(ue_last and ours and ours[-1][2] == ue_last)
        else:
            out["site"] = None
            out["ue_equals_cu"] = None
            out["ue_key_held_by_a_cu_up"] = bool(ue_last and (ue_last in [z[2] for z in ours] or ue_last in [z[2] for z in other]))
        # refused preparations: the request answered by a Preparation Failure
        fails = [t for t, e, dr, j in self.xn(self.T, after=self.t_mat) if e == "handover-preparation-failure" and dr == "rx"]
        refused_keys = []
        for tf in fails:
            prior = [z for z in stik if z[0] <= tf]
            if prior:
                refused_keys.append(prior[-1][2])
        out["refused_preparations_with_key"] = len(refused_keys)
        if refused_keys:
            in_use = [z[1] for z in ours] + [z[1] for z in other]
            out["refused_key_never_in_use"] = all(rk not in in_use for rk in refused_keys)
            out["refused_key_differs_from_confirming_e1"] = (all(rk != ours[-1][1] for rk in refused_keys) if ours else None)
            out["refused_key_reached_other_gnb"] = any(rk in [z[2] for z in tik] for rk in refused_keys)
        return out

    def result_crosscheck(self, f):
        kc = self.res.get("key_confirmed") or {}
        if f.get("key_ms") is not None and kc.get("ms_from_t_h") is not None and abs(kc["ms_from_t_h"] - f["key_ms"]) > 0.15:
            self.problems.append(f"key time differs from result.json ({kc['ms_from_t_h']} vs {f['key_ms']})")
        if (f.get("key_ms") is None) != (not kc):
            self.problems.append("key presence differs from result.json")
        if not self.res.get("set_up") or self.res.get("status") != "OK":
            self.problems.append("result.json not set up / not OK")
        if self.res.get("error_after_set_up") or self.res.get("driver_ended_by_timeout"):
            self.problems.append("driver error after set-up")
        return self.problems


def switches(r):
    return ((r.res.get("part_b_switches") or {}).get("target")) or {}


def write(directory, name, md, js):
    out = EXP / directory / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.md").write_text(md, encoding="utf-8", newline="\n")
    (out / f"{name}.json").write_text(json.dumps(js, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")


def classes_table(rows, key="class"):
    out = {}
    for f in rows:
        out.setdefault(f[key], []).append(f["run"])
    return out


def md_classes(cl):
    lines = []
    for c, runs in cl.items():
        lines.append(f"- {c}: {len(runs)}" + ("" if len(runs) >= 10 else " (" + ", ".join(runs) + ")"))
    return "\n".join(lines)


def md_chains(rows):
    ch = {}
    for f in rows:
        ch.setdefault(" → ".join(f["chain"]), []).append(f["run"])
    out = []
    order = sorted(ch.items(), key=lambda z: -len(z[1]))
    major = order[0][0].split(" → ")
    for i, (c, runs) in enumerate(order):
        out.append(f"{i + 1}. ({len(runs)} run{'s' if len(runs) > 1 else ''}"
                   + ("" if len(ch) == 1 else ": " + ", ".join(runs)) + f") {c}")
        cur = c.split(" → ")
        if i > 0 and sorted(cur) == sorted(major) and len(cur) == len(major):
            pos = [j for j in range(len(cur)) if cur[j] != major[j]]
            gaps = []
            for f in rows:
                if f["run"] in runs and f.get("chain_times"):
                    tt = [f["chain_times"][j] for j in pos]
                    gaps.append(round(max(tt) - min(tt), 1))
            out.append(f"   Same records as chain 1; only the order of {', '.join(sorted({cur[j] for j in pos}))} differs, "
                       f"logged {max(gaps) if gaps else '?'} ms apart at most (two threads of the CU-CP).")
        elif i > 0:
            extra = sorted(set(cur) - set(major)); missing = sorted(set(major) - set(cur))
            out.append(f"   Differs from chain 1: records only here {extra or '-'}, records missing here {missing or '-'}.")
    return "\n".join(out)
