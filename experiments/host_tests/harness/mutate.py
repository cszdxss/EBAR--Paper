#!/usr/bin/env python3
"""Apply one named mutation to a copy of a source file of the evaluated build.

Usage: mutate.py <name> <copy-of-file> [--report report.json]

Every edit is anchored on text that must occur exactly once and is checked afterwards.

  no-release-request-check   rrc_gNB.c: remove the check that ignores a UE Context Release Request for a reused
                             DU UE identifier (its comment and block)
  no-release-complete-check  rrc_gNB.c: remove the check that applies a Release Complete only to the UE object
                             that holds the DU UE identifier (the if statement)
  no-dispatch-refusal        rrc_gNB_mobility.c: remove the refusal to dispatch a handover while the CU has commanded
                             a release (its comment and the if statement)
  no-per-ue-containment      nr_ebar_deadline.c: ebar_dl_invalidate() stops the whole account on a committed record
                             (`if(was_committed)break_hard(c);`) instead of containing the failure to its UE
  no-context-binding         nr_ebar_deadline_oai.c: the ordinary context, the UE-object test and the lifecycle
                             test use the reusable UE number instead of the UE context object
  no-install-version-check   nr_ebar_deadline_oai.c: remove the installation version check (statement and comment)
"""
import json, re, sys
from pathlib import Path

def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", " ", t)

def once(s, needle, what):
    n = s.count(needle)
    if n != 1:
        sys.exit(f"{what}: anchor found {n} times, expected 1")
    return s.index(needle)

def line_of(s, idx):
    return s.count("\n", 0, idx) + 1

def cut(s, start_anchor, end_anchor, what, keep_end=False):
    """Remove s[start .. end of end_anchor] (or up to the start of end_anchor if keep_end)."""
    i = once(s, start_anchor, what + " start")
    j = s.find(end_anchor, i)
    if j < 0:
        sys.exit(f"{what}: end anchor not found after start")
    j2 = j if keep_end else j + len(end_anchor)
    return s[:i] + s[j2:], (line_of(s, i), line_of(s, j2 - 1))

def m_rr1(s):
    s2, rng = cut(s, "  /* gNB_CU_ue_id is reused across UE objects, so the number alone",
                  "  if (UE->ho_context != NULL) {\n    nr_ho_source_cu_t *source_ctx = UE->ho_context->source;\n    bool from_source_du",
                  "no-release-request-check", keep_end=True)
    assert "event=REL_REQ_IGNORED" not in s2
    return s2, {"removed_lines": rng}

def m_rc1(s):
    start = "      if (!is_current && !is_ho_source && !is_ho_target && !detached) {\n"
    i = once(s, start, "no-release-complete-check start")
    j = s.find("        return;\n      }\n", i)
    if j < 0:
        sys.exit("no-release-complete-check: end not found")
    j2 = j + len("        return;\n      }\n")
    removed = (line_of(s, i), line_of(s, j2 - 1))
    s2 = s[:i] + s[j2:]
    assert "event=REL_COMPLETE_NOT_APPLIED t_ns=%llu cu_ue=%u du_ue=%u assoc=%d reason=du_ue_not_held_by_this_ue_object" not in s2
    assert "event=REL_REQ_IGNORED" in s2                            # the release-request check (other handler) stays
    assert "nr_ebar_rs_tracks(rc1_assoc) && !detached" in s2      # the release-table block stays
    return s2, {"removed_lines": removed}

def m_nd1(s):
    # remove the comment (6 lines) and the if statement (4 lines) together
    i = once(s, "  /* No handover is dispatched", "no-dispatch-refusal start")
    once(s, "  if (ue->an_release) {\n    LOG_A(NR_RRC, \"EBAR_R5_CU event=HO_DISPATCH_REFUSED", "no-dispatch-refusal statement")
    k = s.find("    return;\n  }\n", s.index("event=HO_DISPATCH_REFUSED", i))
    k2 = k + len("    return;\n  }\n")
    removed = (line_of(s, i), line_of(s, k2 - 1))
    s2 = s[:i] + s[k2:]
    assert "HO_DISPATCH_REFUSED" not in s2
    return s2, {"removed_lines": removed}

def m_fix1(s):
    s = s.replace("\r\n", "\n")
    start = "  /* Per-UE containment: a committed record still cannot be silently\n"
    i = once(s, start, "no-per-ue-containment start")
    endtxt = "      if(!quarantine_preserves_all_claims(c))break_capacity(c);\n    }\n  }\n"
    j = s.find(endtxt, i)
    if j < 0:
        sys.exit("no-per-ue-containment: end not found")
    j2 = j + len(endtxt)
    removed = (line_of(s, i), line_of(s, j2 - 1))
    s2 = s[:i] + "  if(was_committed)break_hard(c); /* No silent cancellation of a commitment. */\n" + s[j2:]
    assert "if(!c->isolate_task_failure){break_hard(c);}" not in strip_comments(s2).split("ebar_dl_invalidate(ebar_dl_cell")[1].split("\n}\n")[0]
    return s2, {"replaced_lines": removed, "new_line": "if(was_committed)break_hard(c);"}

def m_lsid(s):
    rep = []
    def sub(old, new, what):
        nonlocal s
        i = once(s, old, what)
        rep.append({"what": what, "line": line_of(s, i)})
        s = s.replace(old, new)
    sub("static uint64_t ord_ctx_of(const gNB_RRC_UE_t *ue)\n{\n  const uint64_t c=ue->ebar_deadline_context;\n"
        "  return (c && !(c&EBAR_ORD_CTX_TAG))?(EBAR_ORD_CTX_TAG|c):0;\n}\n",
        "static uint64_t ord_ctx_of(const gNB_RRC_UE_t *ue)\n{ return EBAR_ORD_CTX_TAG|(uint64_t)ue->rrc_ue_id; } /* mutation: no-context-binding */\n",
        "ord_ctx_of")
    sub("static bool ue_object_of(const gNB_RRC_UE_t *ue,ebar_dl_id id)\n{\n  const uint64_t c=ue?ue->ebar_deadline_context:0;\n"
        "  return c && !(c&EBAR_ORD_CTX_TAG) && (id.context==c || id.context==(EBAR_ORD_CTX_TAG|c));\n}\n",
        "static bool ue_object_of(const gNB_RRC_UE_t *ue,ebar_dl_id id)\n{ (void)id; return ue!=NULL; } /* mutation: no-context-binding */\n",
        "ue_object_of")
    sub("static bool same_lifecycle(ebar_dl_id a,ebar_dl_id b)\n{ return a.session==b.session && (a.context&~EBAR_ORD_CTX_TAG)==(b.context&~EBAR_ORD_CTX_TAG); }\n",
        "static bool same_lifecycle(ebar_dl_id a,ebar_dl_id b)\n{ (void)a; (void)b; return true; } /* mutation: no-context-binding */\n",
        "same_lifecycle")
    return s, {"replaced": rep}

def m_install_check(s):
    # remove the installation version check (the statement and its comment)
    old = ("    /* The watchdog above may have failed or quarantined a record and advanced the version.\n"
           "     * `candidate` was computed at `started`, before that; installing it would discard the\n"
           "     * watchdog's result and admit the new reservation against a claim that is no longer\n"
           "     * finite. Refuse, as the relocation path does. */\n"
           "    if(rc==DL_OK && cell.version+1!=candidate.version)rc=DL_BAD_VERSION;\n")
    i = once(s, old, "no-install-version-check")
    s2 = s.replace(old, "")
    assert "cell.version+1!=candidate.version)rc=DL_BAD_VERSION" not in s2
    assert s2.count("    if(rc==DL_OK && ebar_dl_watchdog(&cell,commit)!=DL_OK)rc=DL_BROKEN;\n") == 1
    return s2, {"removed_lines": (line_of(s, i), line_of(s, i) + 4)}

MUT = {"no-release-request-check": m_rr1, "no-release-complete-check": m_rc1, "no-dispatch-refusal": m_nd1, "no-per-ue-containment": m_fix1, "no-context-binding": m_lsid,
       "no-install-version-check": m_install_check}

def main():
    if len(sys.argv) < 3 or sys.argv[1] not in MUT:
        sys.exit(__doc__)
    name, path = sys.argv[1], Path(sys.argv[2])
    check = "--check" in sys.argv[3:]    # compute and verify, write nothing
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw and name != "no-per-ue-containment"
    s = raw.replace("\r\n", "\n") if crlf else raw
    s2, info = MUT[name](s)
    if crlf:
        s2 = s2.replace("\n", "\r\n")
    info["lines_before"] = raw.count("\n"); info["lines_after"] = s2.count("\n")
    if check:
        info["check_only"] = True
    else:
        path.write_bytes(s2.encode("utf-8"))
    info.update(mutation=name, file=str(path))
    print(json.dumps(info))
    if "--report" in sys.argv:
        Path(sys.argv[sys.argv.index("--report") + 1]).write_text(json.dumps(info, indent=1) + "\n")

if __name__ == "__main__":
    main()
