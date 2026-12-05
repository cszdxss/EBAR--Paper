#!/usr/bin/env python3
"""results/RESULTS.txt -> results/RESULTS.json, results/TABLE_CONFIGURATIONS.txt, results/TABLE_ARMS.txt,
results/TABLE_OTHER.txt (E1 evidence, release table, target-context table), results/TABLE_REESTABLISHMENT.txt (the
configurations with a re-establishment window and their controls), results/TABLE_TAKEOVER_AND_COLLECTION.txt (the
Xn takeover's and the collection's configurations and their controls) and results/TABLE_CONTROLS.txt (every control
row: what it removes, its result, its trace length).  With --markdown, prints the tables of
README.md instead.  The last line of each kind per label counts.

Environment: OUT, the directory that holds results/ and traces/ (default: this directory)."""
import json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
O = Path(os.environ.get("OUT", HERE))
R, T = O / "results", O / "traces"

# run.sh: group, search, store bound, program and options of every explore_room line written out in full
RUN = {}
for l in (HERE / "run.sh").read_text().splitlines():
    m = re.match(r"x (\w+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.*)$", l)
    if m:
        g, mode, mb, prog, label, opts = m.groups()
        dl = re.search(r"--due-list (\S+)", opts)
        RUN[label] = {"group": g, "search_mode": mode, "store_bound_mb": int(mb), "options": opts,
                      "program": prog.replace("${E}", "explore_room").replace("$E", "explore_room"),
                      "due_list": dl.group(1) if dl else None}

CORE_ARMS = {  # label prefix -> (build, rule removed)
    "A1": ("A1", "R1: no cross-claim recheck at authorization (holders gate and coverage)"),
    "A1c": ("A1c", "R1, coverage half: holders gate kept"),
    "N1": ("N1", "R1, holders-gate half: coverage kept"),
    "A2": ("A2", "R2: same-cell settlement keyed on the phase, not the captured step (explorer)"),
    "A3": ("A3", "R3: key confirmation settles the holding"),
    "X1": ("base", "task and overrun isolation off (configuration)"),
    "X2": ("X2", "per-UE containment in ebar_dl_invalidate (mutate.py no-per-ue-containment)"),
    "PTO": ("PTO", "permit returned at an ordinary booking's time-out (variants/permit-at-timeout.patch)"),
    "N2": ("N2", "resumption after release without the complete-family test"),
    "MVA1": ("base", "move admitted without the envelope condition (--mv-arm 1)"),
    "MVA2": ("base", "dedicated refresh started while the move is pending (--mv-arm 2)"),
}
ROOM_ARMS = json.loads((HERE / "arms_room.json").read_text()) if (HERE / "arms_room.json").exists() else {}
ROOM_ARMS = {k: v["change"] for k, v in ROOM_ARMS.items()}
ROOM_ARMS.update({
    "RA1base": "none: the unmodified module, beside RA1 on the same configuration",
    "RM0": "margin 0 instead of the CU's margin",
    "GAPa": "commit one guard (one step) after the decision, without the commit-time check",
    "GAPa2": "commit two steps after the decision, without the commit-time check",
    "GAPa3": "commit three steps after the decision, without the commit-time check",
    "GAPa4": "commit four steps after the decision, without the commit-time check",
    "GAPb": "commit one guard after the decision, with the CU's pre-commit check through the module's hook",
})
AC = {1: "takeover, 2 UEs, K = 1", 2: "ordinary handover of a UE without a refresh", 3: "move first, 2 UEs",
      4: "a faulty UE", 5: "3 UEs, K = 2, one due time", 6: "3 UEs, K = 1", 7: "2 UEs and an ordinary handover, K = 1",
      8: "C = 1", 9: "3 UEs, K = 2, dues 2, 3, 4", 10: "3 UEs, K = 2, offers at t0 and t1",
      11: "2 UEs and an ordinary handover, K = 2", 12: "3 UEs and an ordinary handover, K = 2",
      13: "2 UEs and two ordinary handovers, K = 2", 14: "3 UEs, K = 2, C = 1"}


def core_arm(label):
    for k in sorted(CORE_ARMS, key=len, reverse=True):
        if label == k or (label.startswith(k) and label[len(k):] in ("nf", "o", "b", "bs", "s", "k1", "f", "fk1")):
            return k
    return None


def room_arm(label):
    m = re.match(r"(RA\w*?|RM0|GAPa\d?|GAPb)_c(\d+)(n?)$", label)
    return (m.group(1), int(m.group(2)), m.group(3) == "n") if m else None


def group(label):
    if label in RUN:
        return RUN[label]["group"]
    return "replan" if room_arm(label) else None


# ---- read
runs, extra, other = {}, {}, []
for line in (R / "RESULTS.txt").read_text().splitlines():
    kv = dict(re.findall(r"(\w+)=(\S+)", line))
    kind = line.split(" ", 1)[0]
    if kind == "RESULT" and "label" not in kv:
        kv["kind"] = line.split()[1]
        other.append(kv)
    elif kind == "RESULT":
        runs[kv["label"]] = kv
    elif kind == "ROOMB":
        extra.setdefault(kv["label"], {})["switches"] = kv
    elif kind == "ROOM":
        extra.setdefault(kv["label"], {})["room"] = kv
    elif kind in ("LAYERS", "LEVELS"):
        extra.setdefault(kv["label"], {})["layers_detail"] = {"stopped_by": kv["stopped_by"],
                                                      "states_per_layer": [int(x) for x in line.split()[-1].split(",")]}
for lab, r in runs.items():
    r["group"] = group(lab)
    r.setdefault("search", "breadth_first")
    if lab in RUN:
        r.update({k: v for k, v in RUN[lab].items() if k != "group" and v is not None})
    r.update(extra.get(lab, {}))


def trace_len(label):
    p = T / f"{label}.trace"
    if not p.exists():
        return None
    m = re.search(r"trace length: (\d+) transitions", p.read_text())
    return m.group(1) if m else None


def yn(v):
    return "yes" if v == "1" else "no"


def rides(m):
    return {0: "none", 1: "F1", 2: "Xn", 3: "F1, Xn"}[int(m, 0)]


def nlayers(r):
    return int(r["horizon"]) // (50 if r["profile"] == "R" else 1) + 1


def search(r):
    if r["search"] != "time_layered":
        return "BFS"
    if r["complete_search"] == "1" or r["violation"] != "none":
        return "layered"
    last = r.get("layers_detail", {}).get("states_per_layer", [])
    return (f"layered, stopped in layer {r['layers']} of {nlayers(r)}"
            + (f" ({int(last[-1]):,} states in that layer)" if last else ""))


CHECK_BITS = ["CAP", "SOUND", "DONE", "ONCE", "FEAS", "G3", "ABSORB", "G1", "TERM", "COMPLETE", "DEADLOCK", "PERUE",
              "QUAL", "RPWIN", "RPWHO", "RPATOM", "RPJOINT", "RPLATE", "RPEND", "PAIR", "COLLECT", "STALE", "PREC",
              "REPORT", "LOST", "SETTLE"]   # --checks: bit i is CHECK_BITS[i]


def fault_names(r):
    """--faulty mask as names: bit u is refresh UE u, bit 4+v ordinary UE v (its booking)."""
    v = int(r["fault"], 16)
    names = [f"UE{u}" for u in range(4) if v >> u & 1]
    names += ["booking" if o == 0 else f"booking {o + 1}" for o in range(4) if v >> (4 + o) & 1]
    return names or ["none"]


def check_names(r):
    """--checks mask as invariant names."""
    v = int(r["checks"], 16)
    on = [n for i, n in enumerate(CHECK_BITS) if v >> i & 1]
    off = [n for i, n in enumerate(CHECK_BITS) if not v >> i & 1]
    if not off:
        return "all"
    return " ".join(on) + " only" if len(on) <= 3 else "all but " + " ".join(off)


def dues(r):
    return r.get("due_list", "").replace(",", ", ") or r["dues"]


def commits(r):
    return r.get("room", {}).get("committed", "-")


def trace_cell(r):
    n = trace_len(r["label"])
    return f"`traces/{r['label']}.trace` ({n})" if r["violation"] != "none" and n else "-"


def outcome(r):
    if r["violation"] != "none":
        return r["violation"]
    return "none" if r["complete_search"] == "1" else "none, stopped at the store bound"


CONTROL = [  # (label pattern, what the control removes)
    (r"^F12$", "isolation, reopening and retirement off"),
    (r"^P01$", "the adapter: the account module alone, the second refresh offered with the first one's material"),
    (r"_noxn$", "the Xn takeover switched off (no --b1): a refused preparation fails the task after its authorization"),
    (r"^CO\d\d_off$", "the collection off"),
    (r"_off$", "re-planning off"),
    (r"^REA1_", "the qualification check at the issue (--issue-check 0)"),
    (r"^REA2_", "the block of the issue while a re-establishment is pending (--re-noblock 1)"),
    (r"^REA3_", "both: no qualification check at the issue, no block while a re-establishment is pending"),
    (r"^XTA1_", "the stage test: re-arm also after the commit point (--b1-arm 1)"),
    (r"^XTA2_", "the pair test (--b1-arm 2)"),
    (r"^XTA3_", "the holding kept until the source DU's Release Complete: released at the XnAP release (--b1-arm 3)"),
    (r"^XTA4_", "the admission check at the re-arm (core REARMnoadm)"),
    (r"^XTA5_", "the last authorization instant as the bound of the re-install (--b1-arm 5)"),
    (r"^XTA6$", "the ending of the preparation at a re-establishment in another cell (--f1-fix 0)"),
    (r"^XTA7$", "the handling of an Xn answer only by its own preparation (--f2-fix 0)"),
    (r"^XTA7f$", "the handling of a token-zero answer while an F1 ride is in flight (--f2-fix 2)"),
    (r"^XTA7m$", "the handling of a token-zero answer during the UE's own move (--f2-fix 2)"),
    (r"^XTA8$", "the refusal of a restorable NH take after the authorization (--f9-fix 0)"),
    (r"^XTA9$", "the task kept while its re-install is pending (--f4-fix 0)"),
    (r"^XTA9c$", "the same, with the collection off as well"),
    (r"^XTA10$", "the requalification during the pending re-install (--f5-fix 0)"),
    (r"^XTA11$", "the retirement that settles the claim (--f13-fix 0)"),
    (r"^XTA12b?$", "the expiry scan before every call of the core (--f7-fix 0)"),
    (r"^XTA13$", "every correction of the Xn takeover (--present 1)"),
    (r"^COA1_", "the condition 'never authorized' of the collection clause (core COLauth)"),
    (r"^COA2_", "the condition 'holds nothing' (core COLheld)"),
    (r"^COA3_", "the condition 'nothing released' (core COLrel)"),
    (r"^COA4_", "the condition 'not confirmed' (core COLconf)"),
    (r"^COA5_", "the clause reduced to 'FAILED' (the core's own test arm, COLtest)"),
    (r"^COA6", "the collection before a second offer (--reoffer-arm 1)"),
    (r"^COA7$", "the pair set kept when the material ends (--f12-fix 0)"),
    (r"^COA8$", "the report of the failure before its collection (--f3-fix 0)"),
]


def removed(r):
    lab = r["label"]
    if r["group"] == "replan":
        a = room_arm(lab)
        return f"{a[0]}: {ROOM_ARMS[a[0]]}" + ("; invariants of re-planning not checked" if a[2] else "")
    if r["group"] == "arms":
        k = core_arm(lab)
        return f"{k}: {CORE_ARMS[k][1]}" + ("" if check_names(r) == "all" else f"; checks {check_names(r)}")
    for pat, txt in CONTROL:
        if re.search(pat, lab):
            return txt
    return None


def result(r):
    if r["violation"] != "none":
        return f"violation {r['violation']}"
    return "searched to the end, no violation" if r["complete_search"] == "1" else \
        f"stopped at the store bound ({r.get('store_bound_mb', '?')} MB), no violation"


acc = [r for r in runs.values() if r["group"] == "account"]
off = {r["label"][:-4]: r for r in runs.values() if r["group"] == "off"}
sc = [r for r in runs.values() if r["group"] == "selfcheck"]
rarm = [r for r in runs.values() if r["group"] == "replan"]
carm = [r for r in runs.values() if r["group"] == "arms"]
e1 = [r for r in other if r["kind"] == "e1"]
rs = [r for r in other if r["kind"] == "rs"]
pt = [r for r in other if r["kind"] == "pt"]

def totals():
    done = [r for r in acc if r["complete_search"] == "1" and r["violation"] == "none"]
    viol = [r for r in acc if r["violation"] != "none"]
    nf = [r for r in acc if r["complete_search"] != "1" and r["violation"] == "none"]
    big = max(done, key=lambda r: int(r["states"]))
    return (f"{len(acc)} configurations: {len(done)} searched to the end without a violation, {len(viol)} with a "
            f"violation ({', '.join(r['label'] + ' ' + r['violation'] for r in viol)}), {len(nf)} stopped at the "
            f"store bound without a violation ({', '.join(r['label'] for r in nf)}); the largest finished search is "
            f"{big['label']} with {big['states']} states and {big['transitions']} transitions")


def cfg(r):
    return (f"profile {r['profile']}, {r['ues']} UE x {r['refreshes']} refresh, {r['ord']} ordinary, K={r['K']} "
            f"C={r['C']}, faulty {'+'.join(fault_names(r))}, takeover by {rides(r['rides'])}, copies<={r['dup']}, "
            f"offers<=t{r['offer_max']}, horizon {r['horizon']}, dues {dues(r)}, moves={r['moves']} (<= {r['mv_max']}), "
            f"mv_arm={r['mv_arm']}, isolation {'on' if r['iso'] == '1' else 'off'}, COMPLETE={yn(r['complete'])}, "
            f"checks {check_names(r)}" + switches(r))


FIXES = ["f1", "f2", "f3", "f4", "f5", "f7", "f9", "r2"]   # order of the fix= field of the ROOMB line


def switches(r):
    """The window, the Xn takeover, the collection and the corrections, from the ROOM and ROOMB lines."""
    s, rm, out = r.get("switches", {}), r.get("room", {}), []
    if rm.get("reest") == "1":
        out.append(f"re-establishment window (rs_max {rm['rs_max']}, rwait_max {rm['rwait_max']}"
                   + (", no qualification check at the issue" if rm.get("issue_check") == "0" else "")
                   + (", a pending re-establishment does not block the issue" if rm.get("re_noblock") == "1" else "")
                   + ")")
    if s.get("b1") == "1":
        out.append("Xn takeover" + (f" (arm {s['b1_arm']})" if s.get("b1_arm", "0") != "0" else ""))
    if s.get("b2") == "1":
        out.append("collection")
    if s.get("reoffer") == "1":
        out.append("second offer" + (" before the collection (arm)" if s.get("reoffer_arm") == "1" else ""))
    if s.get("late_tick", "0") != "0":
        out.append(f"tick {s['late_tick']} step(s) late")
    fx = s.get("fix", "")
    off = [n for n, v in zip(FIXES, fx) if v == "0"]
    if off:
        out.append("corrections off: " + " ".join(f"--{n}-fix 0" for n in off))
    return (", " + ", ".join(out)) if out else ""


def text_row(r, arm=""):
    rm = r.get("room", {})
    return " | ".join([f"{r['label']:11}", arm or r.get("program", "-"), cfg(r), search(r), f"states {r['states']}",
                       f"transitions {r['transitions']}", f"exhaustive {yn(r['complete_search'])}",
                       f"violation {r['violation']}", f"trace {trace_len(r['label']) or '-'}",
                       f"re-plans committed {rm.get('committed', '-')}",
                       f"final states re-planned and confirmed {rm.get('final_states_replanned_done', '-')}"
                       f" (twice {rm.get('final_states_replanned_twice_done', '-')})", f"{r['time_s']} s"])


if "--markdown" not in sys.argv:
    (R / "RESULTS.json").write_text(json.dumps({"runs": list(runs.values()), "e1_rs_pt": other}, indent=1) + "\n",
                                    newline="\n")
    hdr = ("# label | program | configuration | search | states | transitions | exhaustive | violation | trace length | "
           "re-plans committed | final states with a re-planned refresh confirmed | time\n")
    (R / "TABLE_CONFIGURATIONS.txt").write_text(
        "# Configurations with re-planning on\n# " + totals() + "\n" + hdr + "\n".join(text_row(r) for r in acc)
        + "\n\n# The configurations RN, RF, R05-R07 with re-planning off\n" + hdr
        + "\n".join(text_row(r) for r in off.values())
        + "\n\n# Self-check build, re-planning on\n" + hdr + "\n".join(text_row(r) for r in sc) + "\n", newline="\n")
    (R / "TABLE_ARMS.txt").write_text(
        "# Removal arms of re-planning (configurations c1-c14; suffix n: the invariants of re-planning not checked)\n"
        + "\n".join(text_row(r, f"{room_arm(r['label'])[0]}: {ROOM_ARMS[room_arm(r['label'])[0]]}") for r in rarm)
        + "\n\n# Removal arms of the account core's rules and of the move rule (re-planning on)\n"
        + "\n".join(text_row(r, f"{core_arm(r['label'])}: {CORE_ARMS[core_arm(r['label'])][1]}") for r in carm) + "\n",
        newline="\n")
    (R / "TABLE_OTHER.txt").write_text(
        "# E1 evidence (e1), release table (rs), target-context table (pt)\n"
        + "\n".join(" | ".join(f"{k}={v}" for k, v in r.items() if k != "kind") for r in e1 + rs + pt) + "\n",
        newline="\n")
    def section(groups, title):
        rows = [r for r in runs.values() if r["group"] in groups]
        return f"# {title}\n" + hdr + "\n".join(text_row(r, removed(r) or "") for r in rows) + "\n"
    (R / "TABLE_REESTABLISHMENT.txt").write_text(
        section({"window"}, "Configurations with a re-establishment window, every rule on") + "\n"
        + section({"window_controls"}, "Their controls (third column: what the control removes)"), newline="\n")
    (R / "TABLE_TAKEOVER_AND_COLLECTION.txt").write_text(
        section({"xn"}, "The outgoing Xn handover that takes the refresh over, every rule on") + "\n"
        + section({"xn_controls"}, "Its controls (third column: what the control removes)") + "\n"
        + section({"collect"}, "The collection of a refresh that failed before authorization and the second offer, "
                  "every rule on") + "\n"
        + section({"collect_controls"}, "Their controls (third column: what the control removes)"), newline="\n")
    ctl = [r for r in runs.values() if removed(r) and r["group"] != "selfcheck"]
    (R / "TABLE_CONTROLS.txt").write_text(
        "# Every control row: the configuration of its group with one rule, correction or check removed\n"
        "# label | removed | states | transitions | result | trace length\n"
        + "\n".join(" | ".join([r["label"], removed(r), r["states"], r["transitions"], result(r),
                                 trace_len(r["label"]) or "-"]) for r in ctl) + "\n", newline="\n")
    print(len(runs) + len(other), "runs;", totals(), f"; {len(ctl)} control rows")
    sys.exit(0)


# ---- markdown tables of README.md
def md(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(b) + " |" for b in body])


def faulty(r):
    return ", ".join(fault_names(r))


print("<!-- totals -->\n" + totals())
print("\n<!-- account -->")
print(md(["Label", "Profile", "UEs x refreshes", "Ordinary UEs", "K", "C", "Faulty", "Takeover by", "Copies", "Dues",
          "Moves per refresh", "COMPLETE", "Search", "States", "Transitions", "Exhaustive", "Violation",
          "Re-plans committed", "Trace"],
         [[r["label"] + (" (Xn rollback build)" if r.get("program", "").endswith("_XRB") else "")
           + (" (isolation off)" if r["iso"] == "0" else ""), r["profile"], f"{r['ues']} x {r['refreshes']}", r["ord"],
           r["K"], r["C"], faulty(r), rides(r["rides"]), r["dup"], dues(r), r["mv_max"] if r["moves"] == "1" else "-",
           yn(r["complete"]), search(r), r["states"], r["transitions"], yn(r["complete_search"]), r["violation"],
           commits(r), trace_cell(r)] for r in acc]))
print("\n<!-- off -->")
print(md(["Label", "States with re-planning", "Outcome with re-planning", "Re-plans committed",
          "States without re-planning", "Outcome without re-planning", "Trace without re-planning"],
         [[k, runs[k]["states"], outcome(runs[k]), commits(runs[k]), v["states"], outcome(v), trace_cell(v)]
          for k, v in off.items()]))
print("\n<!-- selfcheck -->")
print(md(["Label", "Configuration", "States", "Transitions", "Exhaustive", "Violation"],
         [[r["label"], f"as {'RN01' if r['label'] == 'SC1' else 'RF06 with an F1 ride'}", r["states"], r["transitions"],
           yn(r["complete_search"]), r["violation"]] for r in sc]))
print("\n<!-- replan arms -->")
print(md(["Label", "Arm", "Configuration", "Invariants of re-planning checked", "States", "Transitions", "Exhaustive",
          "Violation", "Re-plans committed", "Trace (transitions)"],
         [[r["label"], room_arm(r["label"])[0], f"c{room_arm(r['label'])[1]}: {AC[room_arm(r['label'])[1]]}",
           "no" if room_arm(r["label"])[2] else "yes", r["states"], r["transitions"], yn(r["complete_search"]),
           r["violation"], commits(r), trace_cell(r)] for r in rarm]))
print("\n<!-- core arms -->")
print(md(["Label", "Removal", "UEs x refreshes", "Ordinary UEs", "K", "Faulty", "Takeover by", "Copies", "Dues",
          "Moves per refresh", "Isolation", "COMPLETE", "Invariants checked", "Search", "States", "Transitions", "Violation",
          "Trace (transitions)"],
         [[r["label"], CORE_ARMS[core_arm(r["label"])][0] if not core_arm(r["label"]).startswith("MVA")
           else "--mv-arm " + r["mv_arm"], f"{r['ues']} x {r['refreshes']}", r["ord"], r["K"], faulty(r),
           rides(r["rides"]), r["dup"], dues(r), r["mv_max"] if r["moves"] == "1" else "-", "on" if r["iso"] == "1" else "off",
           yn(r["complete"]), check_names(r), search(r), r["states"], r["transitions"], r["violation"], trace_cell(r)]
          for r in carm]))
def env(r):
    return (f"{r['ues']} x {r['refreshes']}, {r['ord']} ordinary, K={r['K']}, faulty {faulty(r)}, takeover by "
            f"{rides(r['rides'])}, copies {r['dup']}, dues {dues(r)}" + switches(r))


for g, title in (("window", "window"), ("xn", "xn"), ("collect", "collect")):
    print(f"\n<!-- {title} -->")
    print(md(["Label", "Configuration", "Search", "States", "Transitions", "Exhaustive", "Violation", "Trace"],
             [[r["label"], env(r), search(r), r["states"], r["transitions"], yn(r["complete_search"]), r["violation"],
               trace_cell(r)] for r in runs.values() if r["group"] == g]))
    print(f"\n<!-- {title} controls -->")
    print(md(["Label", "Removes", "Configuration", "States", "Transitions", "Result", "Trace"],
             [[r["label"], removed(r), env(r), r["states"], r["transitions"], result(r), trace_cell(r)]
              for r in runs.values() if r["group"] == g + "_controls"]))
print("\n<!-- e1 -->")
print(md(["DRBs", "Duplicate scope", "States", "Transitions", "Exhaustive", "Violation", "Output"],
         [[r["nb"], r["dupscope"], r["states"], r["transitions"], yn(r["complete_search"]), r["violation"],
           f"`traces/E1_nb{r['nb']}_dup{r['dupscope']}.trace`"] for r in e1]))
print("\n<!-- rs -->")
def rsname(r):
    if r["dups"] == "1":
        return "RS_age0_cmds3_latedup"
    return f"RS_age{r['maxage']}_ord{r['ordered']}_cmds{r['maxcmds']}"
print(md(["Max age", "Commands", "Late duplicates", "Ordered", "Stop at RS4", "States", "Transitions", "Exhaustive",
          "Violation", "Duplicate or unsolicited Complete matched", "Answer completed another object's entry", "Output"],
         [[r["maxage"], r["maxcmds"], yn(r["dups"]), yn(r["ordered"]), yn(r["objcheck"]), r["states"], r["transitions"],
           yn(r["complete_search"]), r["violation"],
           r["transitions_where_a_duplicate_or_unsolicited_complete_matched"],
           r["transitions_where_an_answer_completed_another_objects_entry"], f"`traces/{rsname(r)}.trace`"] for r in rs]))
print("\n<!-- pt -->")
def ptname(r):
    if r["nopending"] == "1":
        return "PT_removal_nopending" + ("" if r["pt3_checked"] == "1" else "_pt1")
    return f"PT_age{r['maxage']}_h{r['horizon']}"
print(md(["Max age", "Horizon", "Entry at request", "PT3 checked", "States", "Transitions", "Exhaustive", "Violation",
          "States at horizon", "Permit returned", "Held: source Complete missing", "Held: setup unanswered",
          "Held: late release refused", "Held: target release not commanded", "Held: target release not completed",
          "Held: OTHER", "Output"],
         [[r["maxage"], r["horizon"], yn("0" if r["nopending"] == "1" else "1"), yn(r["pt3_checked"]), r["states"],
           r["transitions"], yn(r["complete_search"]), r["violation"], r["horizon_states"], r["permit_returned"],
           r["held_source_complete_missing"], r["held_setup_unanswered_no_reset_ack"],
           r["held_late_release_refused_no_reset_ack"], r["held_target_release_not_commanded_no_reset_ack"],
           r["held_target_release_not_completed_on_its_epoch_no_reset_ack"], r["held_OTHER"], f"`traces/{ptname(r)}.trace`"]
          for r in pt]))
