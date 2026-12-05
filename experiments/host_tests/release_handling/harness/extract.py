#!/usr/bin/env python3
"""Extract production RRC function bodies verbatim for the release-handling harness.

Usage: extract.py <srcdir> <outfile.inc> <outfile.json>
<srcdir> is openair2/RRC/NR of the tree and holds rrc_gNB.c, rrc_gNB_NGAP.c and rrc_gNB_mobility.c; nothing in it is
written.  Brace matching skips comments, strings and character literals (the same matcher as
../../release_complete_and_dispatch_checks/gen_release_complete_host.py).  Every extracted text is emitted unmodified;
its first line and length are recorded in the JSON file.
"""
import sys, json, hashlib, pathlib

ITEMS = [  # (file, kind, anchor)
    ("rrc_gNB.c", "typedef", "} deliver_ue_ctxt_release_data_t;"),
    ("rrc_gNB.c", "func", "static void rrc_deliver_ue_ctxt_release_cmd("),
    ("rrc_gNB.c", "func", "void nr_ebar_r_request_core_release(gNB_RRC_UE_t *UE)"),
    ("rrc_gNB.c", "func", "bool nr_ebar_r_send_du_release(uint32_t cu_ue_id"),
    ("rrc_gNB.c", "func", "bool nr_ebar_r_send_du_release_cookie("),
    ("rrc_gNB.c", "func", "static void rrc_CU_process_ue_context_release_complete("),
    ("rrc_gNB.c", "func", "void rrc_gNB_generate_RRCRelease(gNB_RRC_INST *rrc, gNB_RRC_UE_t *UE)"),
    ("rrc_gNB_NGAP.c", "func", "int rrc_gNB_process_NGAP_UE_CONTEXT_RELEASE_COMMAND("),
    ("rrc_gNB_mobility.c", "func", "static void nr_rrc_f1_ho_complete("),
    ("rrc_gNB_mobility.c", "func", "static void nr_rrc_cancel_f1_ho("),
    ("rrc_gNB_mobility.c", "func", "void nr_rrc_trigger_f1_ho(gNB_RRC_INST *rrc,"),
]

def body_end(s, j):
    depth = 0; k = j; n = len(s)
    while k < n:
        c = s[k]
        if s.startswith("/*", k):
            k = s.index("*/", k) + 2; continue
        if s.startswith("//", k):
            k = s.index("\n", k); continue
        if c == '"' or c == "'":
            q = c; k += 1
            while s[k] != q:
                k += 2 if s[k] == "\\" else 1
            k += 1; continue
        if c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return k + 1
        k += 1
    raise SystemExit("unbalanced braces")

def extract_func(s, anchor):
    pos = 0
    while True:
        i = s.find(anchor, pos)
        if i < 0: raise SystemExit("anchor not found: " + anchor)
        # definition: the first of '{' / ';' after the anchor is '{'
        b = s.find("{", i); sc = s.find(";", i)
        if b >= 0 and (sc < 0 or b < sc):
            if s.find(anchor, body_end(s, b)) >= 0 and anchor.startswith("static"):
                pass
            return s[i:body_end(s, b)]
        pos = i + len(anchor)

def extract_typedef(s, anchor):
    e = s.index(anchor) + len(anchor)
    i = s.rindex("typedef struct", 0, e)
    return s[i:e]

srcdir = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); meta = pathlib.Path(sys.argv[3])
texts = {}; parts = []; rec = {"srcdir": str(srcdir), "files": {}, "items": []}
for f, kind, anchor in ITEMS:
    if f not in texts:
        p = srcdir / f
        texts[f] = p.read_text(encoding="utf-8")
        rec["files"][f] = len(texts[f].splitlines())
    s = texts[f]
    if s.count(anchor) < 1: raise SystemExit("missing " + anchor)
    t = extract_typedef(s, anchor) if kind == "typedef" else extract_func(s, anchor)
    line = s[:s.index(t)].count("\n") + 1
    parts.append("/* ---- verbatim: %s:%d (%s) ---- */\n%s\n" % (f, line, anchor.strip(), t))
    rec["items"].append({"file": f, "anchor": anchor, "line": line, "lines": t.count("\n") + 1})
out.write_text("/* Written by extract.py; every block below is the production text, unmodified. */\n" + "".join(parts),
               encoding="utf-8", newline="\n")
meta.write_text(json.dumps(rec, indent=1), encoding="utf-8")
print("extracted %d items from %s" % (len(ITEMS), srcdir))
