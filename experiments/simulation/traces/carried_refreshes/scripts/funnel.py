#!/usr/bin/env python3
"""Opportunity funnel of EBAR obligations from an observe-only event record (schema ebar-opp/1).
An obligation is a refresh the account has accepted (the term of the record schema).

    python3 funnel.py EVENTS.jsonl[.gz] [more files ...] [--json OUT.json] [--label TEXT]

Denominator: ACCEPTED obligations (A).  Stages, per obligation:
  O  at least one potential take-over procedure of the same UE occurs in the window [o, L]
     (L = latest authorization time).  A potential procedure is a `mobility` event with needs_sync = true and
     cause = "own" (not the EBAR fallback) that is outstanding at some instant of [o, L]:
     arrival <= L and (no end, or end >= o).
  Q  at least one of those procedures passed every qualification check for this obligation and was
     authorized to carry it (`qualify` event with result = "carry" and ob = this obligation).
  C  the carrying procedure's key was confirmed by the deadline d and its resources were settled.

Attribution rule.  An obligation counts once.  It is carried if a `qualify` event with result "carry"
references it (at most one may; checked).  Otherwise exactly one loss reason is assigned: the candidate
procedure in the window that reached the furthest check decides; ties go to the earliest candidate.
Check order of the CU for a candidate (furthest last):
  3 other CU < 7 obligation still replaceable? (no: already committed to its executor, or closed)
  < 3D executor type admitted by the rule set? < 4 NH/NCC < Qx unspecified qualification flag
  < 5 UE state (busy, request no longer valid) < 6 account admits the replacement?
  then, for a carried obligation: 8 execution failed < 9 no confirmation or settlement evidence.
A candidate's reason is the furthest check over all its qualification decisions in [o, L]; a decision taken
after the obligation was committed or closed counts as 7.  So 3D/4/Qx/5/6 are reported only for candidates
that met the obligation while it could still be replaced.
Reasons 1 (no potential procedure before d) and 2 (only after L) apply when the window holds no candidate.
"U" = candidates exist but the record holds no qualification decision for them (not identifiable).
3D and Qx are not in the list of outcomes; they are reported separately rather than folded into another reason.

Also reported, never mixed with the obligation level:
  request level      potential procedures; those that met an ARMED obligation of their UE; those that passed
                     the type/CU/NH/flag checks at such a meeting; those that carried a refresh
  execution level    commits by executor kind; confirmed by d; settled; failed
  structural level   per rule set, obligations whose window holds a same-CU procedure of an admitted type
                     (no account, no UE state): an upper bound that needs only mobility events
"""
import collections, gzip, json, sys

SCHEMA = "ebar-opp/1"
RANK = {"3": 1, "7": 2, "3D": 3, "4": 4, "Qx": 5, "5": 6, "6": 7}
REASON_OF = {"other_cu": "3", "rule_excluded_type": "3D", "nh_unavailable": "4", "flag_ineligible": "Qx",
             "ue_state": "5", "validity": "5", "committed": "7", "account": "6"}
LOSS_NAMES = collections.OrderedDict([
    ("1", "no second potential procedure before d"), ("2", "a procedure occurred, but only after L"),
    ("3", "procedure leads to another CU"), ("3D", "executor type excluded by the rule set (DU rule)"),
    ("4", "NH/NCC requirement not met"), ("Qx", "unspecified qualification flag (synthetic generator)"),
    ("5", "UE in an inadmissible state (busy, executing, request expired)"), ("6", "account refuses the replacement"),
    ("7", "executor already committed / obligation no longer replaceable"), ("8", "execution failed"),
    ("9", "no trustworthy confirmation or settlement evidence"), ("U", "candidates without a recorded qualification decision")])
# Procedure types admitted per rule set (structural level).  Rule set 3 adds intra-CU CHO and
# Rel-19 key-changing LTM.
RULE_TYPES = {"RS1": {"intra_cu_inter_du"},
              "RS2": {"intra_cu_inter_du", "intra_du_inter_cell"},
              "RS3": {"intra_cu_inter_du", "intra_du_inter_cell", "cho_intra_cu", "ltm_key_change"},
              "RS4": {"intra_cu_inter_du", "intra_du_inter_cell", "cho_intra_cu", "ltm_key_change", "ltm_no_key_change",
                      "intra_cell", "unknown_intra_cu"}}
REQUIRED = {"obligation": ("ob", "decision", "o_ns", "latest_auth_ns", "deadline_ns"),
            "mobility": ("proc", "ptype", "needs_sync"), "qualify": ("proc", "result"),
            "commit": ("ob", "executor"), "confirm": ("ob", "ok"), "settle": ("ob", "ok"), "fail": ("ob",),
            "mobility_end": ("proc",)}


def read(paths):
    evs = []
    for p in paths:
        op = gzip.open if str(p).endswith(".gz") else open
        with op(p, "rt", encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                e = json.loads(line)
                if e.get("v") != SCHEMA:
                    raise ValueError(f"{p}:{n}: schema {e.get('v')!r}, expected {SCHEMA}")
                for k in ("ev", "ts_ns", "ue") + REQUIRED.get(e["ev"], ()):
                    if k not in e:
                        raise ValueError(f"{p}:{n}: event {e.get('ev')} lacks field {k}")
                evs.append(e)
    return evs


def scope(e):
    """Events of different runs/CUs never correlate: (src, cu, ue)."""
    return (e.get("src", ""), e.get("cu", ""), e["ue"])


def analyse(evs):
    evs = sorted(evs, key=lambda e: e["ts_ns"])
    obs, procs = {}, {}
    by_ue_procs = collections.defaultdict(list)
    quals = collections.defaultdict(list)          # proc key -> qualify events
    commits, confirms, settles, fails = {}, {}, {}, {}
    for e in evs:
        s = scope(e); ev = e["ev"]
        if ev == "obligation":
            obs[(s, e["ob"])] = e
        elif ev == "mobility":
            k = (s, e["proc"]); procs[k] = dict(e, end=None); by_ue_procs[s].append(k)
        elif ev == "mobility_end":
            k = (s, e["proc"])
            if k in procs:
                procs[k]["end"] = e["ts_ns"]
        elif ev == "qualify":
            quals[(s, e["proc"])].append(e)
        elif ev == "commit":
            commits[(s, e["ob"])] = e
        elif ev == "confirm":
            confirms.setdefault((s, e["ob"]), e)
        elif ev == "settle":
            settles.setdefault((s, e["ob"]), e)
        elif ev == "fail":
            fails.setdefault((s, e["ob"]), e)

    offered = len(obs)
    acc = {k: o for k, o in obs.items() if o["decision"] == "accepted"}
    refused = collections.Counter(o.get("refuse_reason") or "unspecified" for o in obs.values() if o["decision"] != "accepted")
    stage = collections.Counter(); loss = collections.Counter(); loss_detail = collections.Counter()
    struct = {r: collections.Counter() for r in RULE_TYPES}
    per_ob = []
    for (s, obid), o in sorted(acc.items(), key=lambda kv: kv[1]["o_ns"]):
        o_ns, L, d = o["o_ns"], o["latest_auth_ns"], o["deadline_ns"]
        cu = o.get("cu")
        own = [procs[k] for k in by_ue_procs[s] if procs[k]["needs_sync"] and procs[k].get("cause", "own") == "own"]
        alive = lambda p, hi: p["ts_ns"] <= hi and (p["end"] is None or p["end"] >= o_ns)
        win = [p for p in own if alive(p, L)]
        before_d = [p for p in own if alive(p, d)]
        for r, types in RULE_TYPES.items():
            struct[r]["A"] += 1
            if win:
                struct[r]["O"] += 1
            if any((p.get("tgt_cu", cu) == cu) and p["ptype"] in types for p in win):
                struct[r]["Q_struct"] += 1
        rec = dict(src=s[0], ue=s[2], ob=obid, o_ns=o_ns, n_window=len(win))
        carried = [q for p in win for q in quals[(s, p["proc"])] if q.get("ob") == obid and q["result"] == "carry"]
        stage["A"] += 1
        if any(p["ts_ns"] >= o_ns for p in win):
            stage["O_new"] += 1                     # a candidate that ARRIVES inside [o, L] (not one carried over)
        if not win:
            reason = "2" if before_d else "1"
            loss[reason] += 1; rec.update(stage="A", reason=reason); per_ob.append(rec); continue
        stage["O"] += 1
        if carried:
            if len({q["proc"] for q in carried}) > 1:
                raise ValueError(f"obligation {obid} carried by more than one procedure")
            stage["Q"] += 1
            cf, st, fl = confirms.get((s, obid)), settles.get((s, obid)), fails.get((s, obid))
            ok_conf = cf is not None and cf["ok"] and cf["ts_ns"] <= d
            ok_set = st is not None and st["ok"]
            if ok_conf and ok_set and fl is None:
                stage["C"] += 1; rec.update(stage="C", reason=None)
            else:
                reason = "8" if (fl is not None or (cf is not None and not cf["ok"]) or (cf is not None and cf["ts_ns"] > d)) else "9"
                loss[reason] += 1; rec.update(stage="Q", reason=reason)
            per_ob.append(rec); continue
        best = None                                 # (rank, -ts, reason, detail)
        for p in win:
            if p.get("tgt_cu", cu) != cu:
                cand = (RANK["3"], -p["ts_ns"], "3", "other_cu")
            else:
                cand = None
                for q in quals[(s, p["proc"])]:
                    if q["ts_ns"] < o_ns or q["ts_ns"] > L:
                        continue
                    if q.get("ob") == obid and q["result"] == "refused":
                        rs = REASON_OF.get(q.get("reason"), "U"); det = q.get("reason") + (f":{q['detail']}" if q.get("detail") is not None else "")
                    elif q.get("ob") != obid:
                        rs, det = "7", "obligation_closed_or_other:" + str(q.get("result"))
                    else:
                        continue
                    c = (RANK.get(rs, 0), -p["ts_ns"], rs, det)
                    if cand is None or c[0] > cand[0]:
                        cand = c
                if cand is None:
                    cand = (0, -p["ts_ns"], "U", "no_qualification_record")
            if best is None or cand[0] > best[0] or (cand[0] == best[0] and cand[1] > best[1]):
                best = cand
        loss[best[2]] += 1; loss_detail[best[3]] += 1
        rec.update(stage="O", reason=best[2], detail=best[3]); per_ob.append(rec)

    # request level
    req = collections.Counter()
    for k, p in procs.items():
        if not (p["needs_sync"] and p.get("cause", "own") == "own"):
            continue
        req["potential_procedures"] += 1
        qs = quals[k]
        req["by_type:" + p["ptype"]] += 1
        if any(q.get("met_armed") for q in qs):
            req["met_armed_obligation"] += 1
            if any(q.get("met_armed") and q.get("rule_ok") for q in qs):
                req["met_armed_and_type_flag_ok"] += 1
        if any(q["result"] == "carry" for q in qs):
            req["carried_a_refresh"] += 1
    # execution level
    exe = collections.Counter()
    for (s, obid), c in commits.items():
        o = obs.get((s, obid)); kind = c["executor"]
        exe[kind + ":committed"] += 1
        cf = confirms.get((s, obid)); st = settles.get((s, obid))
        if cf is not None and cf["ok"] and o is not None and cf["ts_ns"] <= o["deadline_ns"]:
            exe[kind + ":confirmed_by_d"] += 1
        if st is not None and st["ok"]:
            exe[kind + ":settled"] += 1
        if (s, obid) in fails:
            exe[kind + ":failed"] += 1
    nA = stage["A"]
    def ratio(a, b):
        return round(a / b, 6) if b else None
    out = dict(schema=SCHEMA, obligations_offered=offered, obligations_refused=dict(refused),
               funnel=dict(A=nA, O=stage["O"], Q=stage["Q"], C=stage["C"],
                           P_O_given_A=ratio(stage["O"], nA), P_Q_given_OA=ratio(stage["Q"], stage["O"]),
                           P_C_given_QOA=ratio(stage["C"], stage["Q"]), P_C_given_A=ratio(stage["C"], nA),
                           O_arrival_in_window=stage["O_new"], P_Onew_given_A=ratio(stage["O_new"], nA)),
               loss_reasons={k: loss[k] for k in LOSS_NAMES if loss[k]}, loss_shares={k: ratio(loss[k], nA) for k in LOSS_NAMES if loss[k]},
               loss_details=dict(loss_detail.most_common()),
               structural={r: dict(c, P_Qstruct_given_A=ratio(c["Q_struct"], c["A"]), P_O_given_A=ratio(c["O"], c["A"])) for r, c in struct.items()},
               request_level=dict(req), execution_level=dict(exe))
    assert stage["A"] == stage["C"] + sum(loss.values()), "every accepted obligation is carried or has one loss reason"
    return out, per_ob


def show(out, label=""):
    f = out["funnel"]
    print(f"== {label}")
    print(f"   obligations offered {out['obligations_offered']}, refused {sum(out['obligations_refused'].values())} {out['obligations_refused']}")
    print(f"   OBLIGATION LEVEL  A={f['A']}  O={f['O']}  Q={f['Q']}  C={f['C']}   P(O|A)={f['P_O_given_A']}  P(Q|O,A)={f['P_Q_given_OA']}  "
          f"P(C|Q,O,A)={f['P_C_given_QOA']}  product P(C|A)={f['P_C_given_A']}")
    print("   loss reasons (accepted, not carried): " + ", ".join(f"{k}={v} ({100 * out['loss_shares'][k]:.1f}%)" for k, v in out["loss_reasons"].items()))
    print("   structural (type/CU only, no account): " + ", ".join(f"{r}: {c['Q_struct']}/{c['A']}" for r, c in out["structural"].items()))
    print(f"   REQUEST LEVEL     {out['request_level']}")
    print(f"   EXECUTION LEVEL   {out['execution_level']}")


if __name__ == "__main__":
    args = sys.argv[1:]
    jout = label = None
    if "--json" in args:
        i = args.index("--json"); jout = args[i + 1]; del args[i:i + 2]
    if "--label" in args:
        i = args.index("--label"); label = args[i + 1]; del args[i:i + 2]
    if not args:
        sys.exit(__doc__)
    out, per_ob = analyse(read(args))
    show(out, label or " ".join(args))
    if jout:
        with open(jout, "w", encoding="utf-8") as f:
            json.dump(dict(out, per_obligation=per_ob), f, indent=1)
