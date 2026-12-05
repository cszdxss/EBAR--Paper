#!/usr/bin/env python3
"""Extract the production body of rrc_CU_process_ue_context_release_complete verbatim.

Usage: gen_release_complete_host.py <rrc_gNB.c> <outdir>
Writes <outdir>/production_function.h (the function text, unmodified) and <outdir>/extraction.json
(line counts of the extracted text). Brace matching skips comments, strings and
character literals. Same extractor as ../release_request_check/gen_release_request_host.py, for the other handler.
"""
import sys, json, hashlib, pathlib

NAME = "static void rrc_CU_process_ue_context_release_complete("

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
    "source": src.name, "function": "rrc_CU_process_ue_context_release_complete",
    "function_lines": body.count("\n") + 1,
    "patched": "event=REL_COMPLETE_NOT_APPLIED" in body}, indent=1), encoding="utf-8")
print("extracted", body.count("\n") + 1, "lines; patched =", "event=REL_COMPLETE_NOT_APPLIED" in body)
