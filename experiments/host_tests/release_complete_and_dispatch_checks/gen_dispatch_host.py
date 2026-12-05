#!/usr/bin/env python3
"""Extract the production body of nr_rrc_trigger_f1_ho verbatim.

Usage: gen_dispatch_host.py <rrc_gNB_mobility.c> <outdir>
Writes <outdir>/production_function.h (the function text, unmodified) and <outdir>/extraction.json.
Same extractor as gen_release_complete_host.py, for the F1 handover trigger.
"""
import sys, json, hashlib, pathlib

NAME = "void nr_rrc_trigger_f1_ho("

def extract(s):
    i = s.index(NAME)
    j = s.index("{", i)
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
            if depth == 0: return s[i:k + 1]
        k += 1
    raise SystemExit("unbalanced braces")

src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
text = src.read_text(encoding="utf-8")
body = extract(text)
(out / "production_function.h").write_text(body + "\n", encoding="utf-8", newline="\n")
(out / "extraction.json").write_text(json.dumps({
    "source": src.name, "function": "nr_rrc_trigger_f1_ho",
    "function_lines": body.count("\n") + 1,
    "patched": "event=HO_DISPATCH_REFUSED" in body}, indent=1), encoding="utf-8")
print("extracted", body.count("\n") + 1, "lines; patched =", "event=HO_DISPATCH_REFUSED" in body)
