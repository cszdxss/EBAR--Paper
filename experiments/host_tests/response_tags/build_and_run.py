#!/usr/bin/env python3
"""Mutation test of rule R2 in the CU's F1 UE Context Modification Response handler.

Extracts the handler from rrc_gNB.c (lines EBAR_R2_FIRST-EBAR_R2_LAST), compares its code with
host/recorded_extract.inc, inserts the six #ifndef MUT_* guards, builds and runs the 13 variants and a LeakSanitizer
control with host/r2_host.c, runs the adapter suite through harness/run_adapter_suite.sh, and checks every matrix row.
Called by `bash run.sh response_tags` as `python3 build_and_run.py --out DIR`, with EBAR_OAI, EBAR_R2_FIRST,
EBAR_R2_LAST, EBAR_HOST_OVERLAY and EBAR_ADAPTER_RUNNER set. Writes into DIR: RESULT.json, RESULT.md, MUTANT_*.diff,
host/response_*.inc and logs/{build,run}_<variant>.log.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import ebar_trees  # noqa: E402

COMMIT = "final"   # ebar_trees.build_tree("final") -> EBAR_OAI = the tree in EBAR_OAI
HANDLER_FILE = "openair2/RRC/NR/rrc_gNB.c"
HANDLER_FIRST, HANDLER_LAST = int(os.environ["EBAR_R2_FIRST"]), int(os.environ["EBAR_R2_LAST"])   # located by run.sh


def hl(spec):
    """Line numbers of rrc_gNB.c given as offsets in a handler that starts at line 4844 -> the located handler."""
    return "-".join(str(int(x) - 4844 + HANDLER_FIRST) for x in spec.split("-"))
RECORDED_EXTRACT = Path(__file__).resolve().parent / "host" / "recorded_extract.inc"   # the handler as extracted from the package tree
HOST_SRC = HERE / "host" / "r2_host.c"

attempts = []


def log(msg):
    line = f"{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    attempts.append(line)
    print(line, flush=True)


def size_file(path):
    return Path(path).stat().st_size


def size_bytes(b):
    return len(b)


def strip_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(" ")
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def code_of(text):
    return " ".join(strip_comments(text).split())


# The six atomic edits: exact-substring rewrites of the pristine extract. Each `old` occurs
# exactly once. The #ifndef branch is always the original text.
EDITS = {
    "E1": {"macro": "MUT_E1", "lines": hl("4874-4880"),
           "what": "remove the ordinary_purpose==1 NOTIFICATION_ACK early return"},
    "E2": {"macro": "MUT_E2", "lines": hl("4881-4891"),
           "what": "remove the ordinary_purpose==2 COMMAND_ACK branch"},
    "E3a": {"macro": "MUT_E3a", "lines": hl("4899-4900"),
            "what": "drop the ebar_sc_accept(...) term of the owner predicate"},
    "E3b": {"macro": "MUT_E3b", "lines": hl("4904"),
            "what": "key the query branch on the current phase==1 instead of the captured step==1"},
    "E3c": {"macro": "MUT_E3c", "lines": hl("4922"),
            "what": "key the retirement (settlement) branch on the current phase==4 instead of the captured step==3"},
    "E4": {"macro": "MUT_E4", "lines": hl("4961"),
           "what": "drop the ordinary_purpose==2 gate of the final inter-CU handover block"},
}
REPLACEMENTS = [
    ("MUT_E1",
     "  /* Ordinary completion notification closes only its original exchange. It\n"
     "   * cannot advance a subsequently prepared handover, even on the same tuple. */\n"
     "  if(resp->ebar_exchange.ordinary_purpose==1 && !resp->ebar_exchange.operation) {\n"
     "    LOG_A(NR_RRC,\"EBAR_MOD_PURPOSE event=NOTIFICATION_ACK ue=%u exchange=%\"PRIu64\" configuration_changed=0\\n\",\n"
     "          UE->rrc_ue_id,resp->ebar_exchange.exchange);\n"
     "    return;\n"
     "  }",
     "#ifndef MUT_E1\n"
     "  /* Ordinary completion notification closes only its original exchange. It\n"
     "   * cannot advance a subsequently prepared handover, even on the same tuple. */\n"
     "  if(resp->ebar_exchange.ordinary_purpose==1 && !resp->ebar_exchange.operation) {\n"
     "    LOG_A(NR_RRC,\"EBAR_MOD_PURPOSE event=NOTIFICATION_ACK ue=%u exchange=%\"PRIu64\" configuration_changed=0\\n\",\n"
     "          UE->rrc_ue_id,resp->ebar_exchange.exchange);\n"
     "    return;\n"
     "  }\n"
     "#endif"),
    ("MUT_E2",
     "  if(resp->ebar_exchange.ordinary_purpose==2) {\n"
     "    nr_ho_source_cu_t *source=UE->ho_context?UE->ho_context->source:NULL;\n"
     "    const bool owned=source && source->cell && source->ebar_command_token\n"
     "      && resp->ebar_exchange.ho_command_token==source->ebar_command_token\n"
     "      && msg_p->ittiMsgHeader.originInstance==source->cell->assoc_id\n"
     "      && resp->gNB_DU_ue_id==source->du_ue_id;\n"
     "    if(!owned){LOG_W(NR_RRC,\"EBAR_MOD_PURPOSE event=OLD_COMMAND_REJECTED ue=%u\\n\",UE->rrc_ue_id);return;}\n"
     "    source->ebar_command_token=0;\n"
     "    LOG_A(NR_RRC,\"EBAR_MOD_PURPOSE event=COMMAND_ACK ue=%u token=%\"PRIu64\" exchange=%\"PRIu64\"\\n\",\n"
     "          UE->rrc_ue_id,resp->ebar_exchange.ho_command_token,resp->ebar_exchange.exchange);\n"
     "  }",
     "#ifndef MUT_E2\n"
     "  if(resp->ebar_exchange.ordinary_purpose==2) {\n"
     "    nr_ho_source_cu_t *source=UE->ho_context?UE->ho_context->source:NULL;\n"
     "    const bool owned=source && source->cell && source->ebar_command_token\n"
     "      && resp->ebar_exchange.ho_command_token==source->ebar_command_token\n"
     "      && msg_p->ittiMsgHeader.originInstance==source->cell->assoc_id\n"
     "      && resp->gNB_DU_ue_id==source->du_ue_id;\n"
     "    if(!owned){LOG_W(NR_RRC,\"EBAR_MOD_PURPOSE event=OLD_COMMAND_REJECTED ue=%u\\n\",UE->rrc_ue_id);return;}\n"
     "    source->ebar_command_token=0;\n"
     "    LOG_A(NR_RRC,\"EBAR_MOD_PURPOSE event=COMMAND_ACK ue=%u token=%\"PRIu64\" exchange=%\"PRIu64\"\\n\",\n"
     "          UE->rrc_ue_id,resp->ebar_exchange.ho_command_token,resp->ebar_exchange.exchange);\n"
     "  }\n"
     "#endif"),
    ("MUT_E3a",
     "      && resp->ebar_exchange.epoch==UE->ebar_samecell.epoch\n"
     "      && ebar_sc_accept(resp->ebar_exchange,UE->ebar_samecell.operation,UE->ebar_samecell.epoch,\n"
     "                        UE->ebar_samecell.phase,&UE->ebar_samecell.responses_seen);",
     "      && resp->ebar_exchange.epoch==UE->ebar_samecell.epoch\n"
     "#ifndef MUT_E3a\n"
     "      && ebar_sc_accept(resp->ebar_exchange,UE->ebar_samecell.operation,UE->ebar_samecell.epoch,\n"
     "                        UE->ebar_samecell.phase,&UE->ebar_samecell.responses_seen);\n"
     "#else\n"
     "      ; /* MUT_E3a: ebar_sc_accept() term dropped; the other owner terms stay */\n"
     "#endif"),
    ("MUT_E3b",
     "    if(resp->ebar_exchange.step==1 && resp->du_to_cu_rrc_info) {",
     "#ifndef MUT_E3b\n"
     "    if(resp->ebar_exchange.step==1 && resp->du_to_cu_rrc_info) {\n"
     "#else\n"
     "    if(UE->ebar_samecell.phase==1 && resp->du_to_cu_rrc_info) {\n"
     "#endif"),
    ("MUT_E3c",
     "    if(resp->ebar_exchange.step==3 && !resp->du_to_cu_rrc_info) {",
     "#ifndef MUT_E3c\n"
     "    if(resp->ebar_exchange.step==3 && !resp->du_to_cu_rrc_info) {\n"
     "#else\n"
     "    if(UE->ebar_samecell.phase==4 && !resp->du_to_cu_rrc_info) {\n"
     "#endif"),
    ("MUT_E4",
     "  if (resp->ebar_exchange.ordinary_purpose==2 && UE->ho_context && UE->ho_context->target && UE->ho_context->source) {",
     "#ifndef MUT_E4\n"
     "  if (resp->ebar_exchange.ordinary_purpose==2 && UE->ho_context && UE->ho_context->target && UE->ho_context->source) {\n"
     "#else\n"
     "  if (UE->ho_context && UE->ho_context->target && UE->ho_context->source) {\n"
     "#endif"),
]

# Variants and the EXPECTED matrix row of each (asserted after the run).
#   A, B        : 1 = the vector kills the variant (cross-assertion fails)
#   port_failed : test_feedback.c CHECK lines that must fail (all others pass)
ALL = ["E1", "E2", "E3a", "E3b", "E3c", "E4"]
VARIANTS = [
    # name            edits                         A  B  port_failed
    ("ORIGINAL",      [],                           0, 0, []),
    ("E1",            ["E1"],                       0, 0, []),
    ("E2",            ["E2"],                       0, 0, []),
    ("E3a",           ["E3a"],                      0, 0, [":56"]),
    ("E3b",           ["E3b"],                      0, 0, []),
    ("E3c",           ["E3c"],                      0, 1, [":51"]),
    ("E4",            ["E4"],                       0, 0, []),
    ("E3",            ["E3a", "E3b", "E3c"],        0, 1, [":49", ":50", ":51", ":56"]),
    ("E1+E3a",        ["E1", "E3a"],                0, 0, [":56"]),
    ("E1+E3c",        ["E1", "E3c"],                0, 1, [":51"]),
    ("E3a+E3c",       ["E3a", "E3c"],               0, 1, [":49", ":50", ":51", ":56"]),
    ("E1+E3a+E3c",    ["E1", "E3a", "E3c"],         1, 1, [":49", ":50", ":51", ":56"]),
    ("FULL",          ALL,                          1, 1, [":49", ":50", ":51", ":56"]),
]
LSAN_CONTROL = "LSAN_CONTROL"


def fname(v):
    return v.replace("+", "_")


def diff_name(v):
    return "MUTANT_NO_PURPOSE.diff" if v == "FULL" else f"MUTANT_{fname(v)}.diff"


_GUARD = re.compile(r"#ifndef\s+(MUT_\S+)$")


def mini_expand(text, defined):
    """Resolve ONLY the #ifndef MUT_*/#else/#endif blocks (textual expansion)."""
    out, stack, emit = [], [], True
    for line in text.split("\n"):
        s = line.strip()
        m = _GUARD.match(s)
        if m:
            stack.append((emit, m.group(1)))
            emit = emit and (m.group(1) not in defined)
        elif s == "#else" and stack:
            parent, mac = stack[-1]
            emit = parent and (mac in defined)
        elif s == "#endif" and stack:
            parent, _mac = stack.pop()
            emit = parent
        elif emit:
            out.append(line)
    return "\n".join(out)


def parse_kv(line):
    return dict(re.findall(r"(\w+)=([^\s]+)", line))


def write_text(path, text):
    with open(path, "w", newline="") as f:
        f.write(text)


SAN_RE = re.compile(r"AddressSanitizer|LeakSanitizer|runtime error:|SUMMARY: .*Sanitizer|ERROR: ")


def run(out):
    logs = out / "logs"
    hostout = out / "host"
    logs.mkdir(parents=True, exist_ok=True)
    hostout.mkdir(parents=True, exist_ok=True)
    root, prov = ebar_trees.build_tree(COMMIT, out / "unused")
    prov.pop("path", None)
    result = {
        "task": "R2 captured-exchange matching: code-level mutation test (atomic edits E1,E2,E3a,E3b,E3c,E4 + combinations; cross-assertion kill matrix with ported-check column; positive controls; positive LeakSanitizer control)",
        "commit": COMMIT, "tree": prov,
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "generated_by": "build_and_run.py (writes RESULT.json and RESULT.md)",
        "handler": {"file": HANDLER_FILE, "lines": [HANDLER_FIRST, HANDLER_LAST]},
        "bytes": {}, "build": {}, "edits": {k: dict(v) for k, v in EDITS.items()},
        "variants": {}, "matrix": {}, "controls": {}, "ported_checks": {}, "adapter_suite_in_host": {},
        "run_sh_as_shipped": {}, "leak_detection": {}, "checks": [],
    }
    tmp = Path(tempfile.mkdtemp(prefix="r2mut_build."))
    try:
        NR = root / "openair2/RRC/NR"
        F1 = root / "openair2/F1AP"
        PORT = F1 / "tests/portable"
        prov_files = {
            "rrc_gNB.c": NR / "rrc_gNB.c",
            "nr_ebar_sc_exchange.h": NR / "nr_ebar_sc_exchange.h",
            "nr_ebar_deadline.c": NR / "nr_ebar_deadline.c",
            "nr_ebar_deadline.h": NR / "nr_ebar_deadline.h",
            "nr_ebar_deadline_oai.c": NR / "nr_ebar_deadline_oai.c",
            "nr_ebar_deadline_oai.h": NR / "nr_ebar_deadline_oai.h",
            "nr_ebar_f1_lifecycle.c": NR / "nr_ebar_f1_lifecycle.c",
            "nr_ebar_deadline_rollback_gate.h": NR / "nr_ebar_deadline_rollback_gate.h",
            "f1ap_ebar_mod_queue.h": F1 / "f1ap_ebar_mod_queue.h",
            "tests/adapter/test_nr_ebar_deadline_oai.c": NR / "tests/adapter/test_nr_ebar_deadline_oai.c",
            "tests/adapter/run.sh": NR / "tests/adapter/run.sh",
            "tests/adapter/stub/nr_ebar_sc_exchange.h(reduced)": NR / "tests/adapter/stub/nr_ebar_sc_exchange.h",
            "F1AP/tests/portable/test_feedback.c": PORT / "test_feedback.c",
            "F1AP/tests/portable/old_response.inc": PORT / "old_response.inc",
            "F1AP/tests/portable/new_response.inc": PORT / "new_response.inc",
            "F1AP/tests/portable/stub/nr_ebar_deadline_oai.c(fixed)": PORT / "stub/nr_ebar_deadline_oai.c",
            "F1AP/tests/portable/stub/nr_ebar_deadline.c(fixed)": PORT / "stub/nr_ebar_deadline.c",
            "F1AP/tests/portable/stub/nr_ebar_f1_lifecycle.c(fixed)": PORT / "stub/nr_ebar_f1_lifecycle.c",
            "F1AP/tests/portable/stub/nr_ebar_sc_exchange.h(fixed)": PORT / "stub/nr_ebar_sc_exchange.h",
            "F1AP/tests/portable/tests/adapter/test_nr_ebar_deadline_oai.c(fixed)": PORT / "tests/adapter/test_nr_ebar_deadline_oai.c",
            "F1AP/tests/mod_feedback/response.inc": F1 / "tests/mod_feedback/response.inc",
            "F1AP/tests/mod_pressure_1/response.inc": F1 / "tests/mod_pressure_1/response.inc",
            "F1AP/tests/mod_pressure_2/response.inc": F1 / "tests/mod_pressure_2/response.inc",
        }
        for k, v in prov_files.items():
            result["bytes"][f"src:{k}"] = size_file(v)
        rinc = prov_files["F1AP/tests/mod_feedback/response.inc"].read_text()
        result["older_response_inc"] = {
            "has_ebar_sc_accept": "ebar_sc_accept(" in rinc,
            "has_step3_keyed_settlement": "resp->ebar_exchange.step==3 && !resp->du_to_cu_rrc_info" in rinc,
            "has_ordinary_purpose_branches": "ordinary_purpose" in strip_comments(rinc),
        }
        runsh = prov_files["tests/adapter/run.sh"].read_text()
        result["run_sh_as_shipped"]["run_sh_mentions_SAN_OPTIONS"] = bool(
            re.search(r"SAN_OPTIONS", "\n".join(l.split("#")[0] for l in runsh.splitlines())))

        # ---- extract the handler verbatim
        with open(NR / "rrc_gNB.c", "r", newline="") as f:
            all_lines = f.read().split("\n")
        extract = "\n".join(all_lines[HANDLER_FIRST - 1:HANDLER_LAST]) + "\n"
        code_same = code_of(extract) == code_of(RECORDED_EXTRACT.read_text())
        result["bytes"]["handler_extract.inc"] = len(extract.encode())
        result["handler"].update(code_identical_to_recorded_extract=code_same)
        log(f"handler extract: code identical to the recorded extract = {code_same}")
        assert code_same, "handler code differs from the recorded extract (comments and whitespace ignored)"
        write_text(hostout / "response_extract.inc", extract)
        extract_path = hostout / "response_extract.inc"

        # ---- insert the guards
        under = extract
        for _mac, old, new in REPLACEMENTS:
            n = under.count(old)
            assert n == 1, f"anchor not unique ({n}x): {old[:60]!r}"
            under = under.replace(old, new)
        write_text(hostout / "response_under_test.inc", under)
        result["bytes"]["response_under_test.inc"] = size_bytes(under.encode())
        orig_expand = mini_expand(under, set())
        if not orig_expand.endswith("\n"):
            orig_expand += "\n"
        identity_ok = (orig_expand == extract)
        result["handler"]["under_test_no_macro_equals_extract_textually"] = identity_ok
        assert identity_ok, "MUT_*-undefined expansion differs from the extract"

        # ---- per-variant expansions + diffs
        for name, edits, *_ in VARIANTS:
            if name == "ORIGINAL":
                continue
            defs = {EDITS[e]["macro"] for e in edits}
            txt = mini_expand(under, defs)
            if not txt.endswith("\n"):
                txt += "\n"
            inc = f"response_mutant_{fname(name)}.inc"
            write_text(hostout / inc, txt)
            d = subprocess.run(["diff", "-u",
                                "--label", f"response_extract.inc (ORIGINAL, rrc_gNB.c:{HANDLER_FIRST}-{HANDLER_LAST} @ {COMMIT})",
                                "--label", f"{inc} ({'+'.join(edits)})",
                                str(extract_path), str(hostout / inc)], capture_output=True, text=True)
            write_text(out / diff_name(name), d.stdout)
            result["bytes"][diff_name(name)] = size_bytes(d.stdout.encode())

        # ---- assemble the work dir (adapter harness + production header + patched stub)
        work = tmp / "work"
        adapter_src = NR / "tests/adapter"
        shutil.copytree(adapter_src / "stub", work)
        shutil.copy(NR / "nr_ebar_sc_exchange.h", work / "nr_ebar_sc_exchange.h")
        result["bytes"]["work:nr_ebar_sc_exchange.h(production)"] = size_file(work / "nr_ebar_sc_exchange.h")
        defs_h = work / "nr_rrc_defs.h"
        dtext = defs_h.read_text()
        old_end = "typedef struct {const struct nr_rrc_cell_container_t *cell;uint64_t ebar_release_cookie;} stub_ho_end_t;"
        new_end = ("typedef struct {const struct nr_rrc_cell_container_t *cell;uint64_t ebar_release_cookie;"
                   "uint64_t ebar_command_token;uint32_t du_ue_id;uint16_t old_rnti;} stub_ho_end_t;\n"
                   "typedef stub_ho_end_t nr_ho_source_cu_t; /* R2 host: the response handler's HO source type */")
        # the overlay stub already carries new_end (and the fields of the tree); use it instead of patching
        shutil.copy2(Path(os.environ["EBAR_HOST_OVERLAY"]) / "nr_rrc_defs.h", defs_h)
        assert new_end.split("\n")[0] in defs_h.read_text(), "overlay lacks the R2 stub_ho_end_t line"
        shutil.copy2(Path(os.environ["EBAR_HOST_OVERLAY"]) / "host_glue.c", work / "host_glue.c")
        result["bytes"]["work:nr_rrc_defs.h(patched stub)"] = size_file(defs_h)
        shutil.copy(adapter_src / "test_nr_ebar_deadline_oai.c", work / "test_nr_ebar_deadline_oai.c")
        shutil.copy(adapter_src / "production_f1_entry.inc", work / "production_f1_entry.inc")
        # the adapter, core and lifecycle are copied verbatim (never edited)
        for fn in ["nr_ebar_f1_lifecycle.c", "nr_ebar_f1_lifecycle.h", "nr_ebar_deadline.c", "nr_ebar_deadline.h",
                   "nr_ebar_deadline_oai.c", "nr_ebar_deadline_oai.h", "nr_ebar_deadline_rollback_gate.h", "nr_ebar_r_claims.c", "nr_ebar_r_claims.h", "nr_ebar_release_state.h", "nr_ebar_e1x4_glue.h", "nr_ebar_e1_evidence.h"]:
            shutil.copy2(NR / fn, work / fn)
        shutil.copy(HOST_SRC, work / "r2_host.c")
        result["bytes"]["host:r2_host.c"] = size_file(HOST_SRC)
        shutil.copy(hostout / "response_under_test.inc", work / "response_under_test.inc")

        CFLAGS = ["-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined",
                  "-fno-omit-frame-pointer", "-Wall", "-Wextra",
                  "-Wno-unused-parameter", "-Wno-unused-function",
                  "-Wno-unused-variable", "-Wno-misleading-indentation", "-pthread"]
        cc = os.environ.get("CC", "gcc")
        UBSAN = "halt_on_error=1:print_stacktrace=0"
        ASAN_FUNC = "detect_leaks=1"
        san_env = dict(os.environ, UBSAN_OPTIONS=UBSAN, ASAN_OPTIONS=ASAN_FUNC)
        scrubbed_env = {k: v for k, v in os.environ.items() if not k.endswith("SAN_OPTIONS")}
        result["build"].update(cc=cc, cflags=" ".join(CFLAGS),
                               asan_options_functional=ASAN_FUNC, ubsan_options_functional=UBSAN)

        def build(name, macros):
            binp = work / ("r2_" + fname(name))
            extra = ["-D" + m for m in sorted(macros)] + [f'-DR2_VARIANT="{name}"']
            cmd = [cc] + CFLAGS + extra + ["-I", str(work), "-o", str(binp),
                                          str(work / "r2_host.c"), str(work / "nr_ebar_deadline.c"),
                                          str(work / "nr_ebar_r_claims.c"), str(work / "host_glue.c")]
            b = subprocess.run(cmd, capture_output=True, text=True)
            write_text(logs / f"build_{fname(name)}.log",
                       "CMD: " + " ".join(cmd).replace(str(tmp), "<scratch>") + "\n\nSTDOUT:\n" + b.stdout
                       + "\n\nSTDERR:\n" + b.stderr.replace(str(tmp), "<scratch>"))
            log(f"build {name}: rc={b.returncode}")
            return binp, b

        def run_bin(logname, binp, env):
            r = subprocess.run([str(binp)], capture_output=True, text=True, env=env)
            text = r.stdout + ("\n[STDERR]\n" + r.stderr if r.stderr.strip() else "")
            write_text(logs / logname, text)
            return r, text

        for name, edits, expA, expB, exp_port in VARIANTS:
            macros = {EDITS[e]["macro"] for e in edits}
            binp, b = build(name, macros)
            entry = {"edits": edits, "defines": sorted(macros), "build_rc": b.returncode,
                     "build_stderr_tail": b.stderr.strip()[-1500:].replace(str(tmp), "<scratch>")}
            result["variants"][name] = entry
            if b.returncode != 0:
                entry.update(run_rc=None, sanitizer="build_failed")
                continue
            r, text = run_bin(f"run_{fname(name)}.log", binp, san_env)
            entry.update(run_rc=r.returncode, stdout=r.stdout,
                         sanitizer="clean" if not SAN_RE.search(text) else "sanitizer_or_error_detected")
            obs = {"handler_event": {}, "controls": {}, "port": {}}
            for line in r.stdout.splitlines():
                if line.startswith("=== R2 "):
                    obs["edits_printed"] = parse_kv(line).get("edits")
                elif line.startswith("R2_OBS "):
                    kv = parse_kv(line)
                    obs["handler_event"][kv["vector"]] = kv.get("handler_event")
                    obs.setdefault("vectors", {})[kv["vector"]] = {k: kv[k] for k in (
                        "held_after", "rel_after", "ue2_admitted", "ord_live", "ho_delta", "ue1_phase", "ue1_step3_dispatched")}
                elif line.startswith("R2_MATRIX "):
                    kv = parse_kv(line)
                    obs["killed_by_A"] = int(kv["killed_by_A"])
                    obs["killed_by_B"] = int(kv["killed_by_B"])
                elif line.startswith("R2_CTL "):
                    kv = parse_kv(line)
                    obs["controls"][kv["name"]] = kv
                elif re.match(r"^\s+PORT :", line):
                    m = re.match(r"^\s+PORT (:\d+)\s+(ok|FAIL)\s+(.*)$", line)
                    obs["port"][m.group(1)] = {"result": m.group(2), "name": m.group(3).strip()}
                elif line.startswith("STEP_PORT "):
                    kv = parse_kv(line)
                    obs["port_checks"] = int(kv["checks"])
                    obs["port_failures"] = int(kv["failures"])
                    obs["port_failed_lines"] = [] if kv["failed_lines"] == "none" else kv["failed_lines"].split(",")
                elif line.startswith("PORT_ORDER_PROBE "):
                    obs["order_probe"] = parse_kv(line)
                    obs["order_probe"]["raw"] = line
                elif line.startswith("R2_RESULT "):
                    kv = parse_kv(line)
                    obs["scen_checks"] = int(kv["scen_checks"])
                    obs["scen_failures"] = int(kv["scen_failures"])
                m = re.search(r"ADAPTER_DESTINATION checks=(\d+) failures=(\d+)", line)
                if m:
                    obs["adapter_suite_checks"], obs["adapter_suite_failures"] = int(m.group(1)), int(m.group(2))
            entry["observed"] = obs
            log(f"run {name}: rc={r.returncode} sani={entry['sanitizer']} A={obs.get('killed_by_A')} "
                f"B={obs.get('killed_by_B')} port_failed={obs.get('port_failed_lines')} "
                f"suite={obs.get('adapter_suite_checks')}/{obs.get('adapter_suite_failures')}")

        # ---- positive LeakSanitizer control: a deliberate leak MUST be reported
        binp, b = build(LSAN_CONTROL, {"R2_LSAN_POSITIVE_CONTROL"})
        lsan = {"build_rc": b.returncode, "deliberate_leak_bytes": 4242}
        leak_re = re.compile(r"Direct leak of 4242 byte\(s\)")
        for tag, env, logname in [("detect_leaks=1", san_env, f"run_{LSAN_CONTROL}.log"),
                                  ("no ASAN_OPTIONS (runtime default)", scrubbed_env, "run_LSAN_CONTROL_default_env.log")]:
            r, text = run_bin(logname, binp, env)
            lsan[tag] = {"run_rc": r.returncode, "log": f"logs/{logname}",
                         "leak_reported": bool(re.search(r"ERROR: LeakSanitizer: detected memory leaks", text)),
                         "deliberate_block_reported": bool(leak_re.search(text)),
                         "leak_summary": (re.search(r"SUMMARY: AddressSanitizer: .*", text).group(0)
                                          if re.search(r"SUMMARY: AddressSanitizer: .*", text) else None)}
        result["leak_detection"] = {
            "functional_runs": f"every variant run with ASAN_OPTIONS={ASAN_FUNC} (LeakSanitizer on, no suppression); a leak report makes the variant's sanitizer status non-clean",
            "positive_control": lsan,
        }

        # ---- the tree's adapter suite through harness/run_adapter_suite.sh (EBAR_ADAPTER_RUNNER): the suite's sources
        # compiled unedited, with the release table and the E1 glue linked (it writes only to TMPDIR)
        removed = sorted(k for k in os.environ if k.endswith("SAN_OPTIONS"))
        pe = subprocess.run(["sh", os.environ["EBAR_ADAPTER_RUNNER"], str(NR)], capture_output=True, text=True,
                            cwd=tmp, env=dict(scrubbed_env, TMPDIR=str(tmp)))
        pe_out = pe.stdout + ("\n[STDERR]\n" + pe.stderr if pe.stderr.strip() else "")
        write_text(logs / "run_run_sh_as_shipped.log",
                   "CMD: sh experiments/host_tests/harness/run_adapter_suite.sh openair2/RRC/NR\n"
                   f"environment: inherited, with *SAN_OPTIONS removed (removed: {removed or 'none present'})\n\n" + pe_out)
        m = re.search(r"checks=(\d+)\s+failures=(\d+)", pe_out)
        result["run_sh_as_shipped"].update({
            "cmd": "sh experiments/host_tests/harness/run_adapter_suite.sh openair2/RRC/NR  (the tree's adapter suite with the release table and the E1 glue linked)",
            "env": "inherited environment with every *SAN_OPTIONS variable removed; neither the runner nor the tree's run.sh sets any, so the sanitizer runtime defaults apply",
            "san_options_removed_from_env": removed,
            "rc": pe.returncode,
            "sanitizer": "clean" if not re.search(r"AddressSanitizer|LeakSanitizer|runtime error:|SUMMARY: .*Sanitizer", pe_out) else "sanitizer_or_error_detected",
            "checks": int(m.group(1)) if m else None,
            "failures": int(m.group(2)) if m else None,
            "stub": "the harness's own reduced tests/adapter/stub/nr_ebar_sc_exchange.h (NOT the production header)",
            "log": "logs/run_run_sh_as_shipped.log",
        })

        # ---- matrix + row assertions
        rows = {}
        for name, edits, expA, expB, exp_port in VARIANTS:
            o = result["variants"][name].get("observed", {})
            row = {
                "edits": edits,
                "killed_by_A": o.get("killed_by_A"), "killed_by_B": o.get("killed_by_B"),
                "handler_event_A": o.get("handler_event", {}).get("A_stale_notification"),
                "handler_event_B": o.get("handler_event", {}).get("B_delayed_command"),
                "ported_failed_lines": o.get("port_failed_lines"),
                "ported_checks": o.get("port_checks"),
                "expected": {"killed_by_A": expA, "killed_by_B": expB, "ported_failed_lines": exp_port},
            }
            row["row_ok"] = (row["killed_by_A"] == expA and row["killed_by_B"] == expB
                             and row["ported_failed_lines"] == exp_port
                             and o.get("edits_printed") == ("+".join(edits) if edits else "none"))
            rows[name] = row
        result["matrix"] = {
            "vectors": {"A": "stale ordinary completion-notification response (ordinary_purpose=1, operation=0, step=0); supplementary robustness vector",
                        "B": "faithful delayed command-delivery case: step-2 response (operation=999, ordinary_purpose=0) dispatched after key confirmation"},
            "definitions": {
                "kill": "the ORIGINAL assertions (held_after==1, rel_after==0, ue2_admitted==0, ord_live_after==0), run unchanged against the variant, fail for that vector",
                "redundant": "backed by another guard in this scenario: removing the guard alone is not killed because another guard still stops the same response",
                "not_reached": "the guarded code is never executed in this scenario, so removing it cannot be observed here",
                "ported_failed_lines": "test_feedback.c CHECK lines (ported) that fail on this variant",
            },
            "rows": rows,
        }
        ov = result["variants"]["ORIGINAL"].get("observed", {})
        result["controls"] = ov.get("controls", {})
        result["adapter_suite_in_host"] = {
            "note": "the tree's tests/adapter suite (adapter_suite_main) called from main() of every variant build, after the ported checks, against the PRODUCTION exchange header; independent of the response mutation",
            "per_variant": {n: [result["variants"][n].get("observed", {}).get("adapter_suite_checks"),
                                result["variants"][n].get("observed", {}).get("adapter_suite_failures")] for n, *_ in VARIANTS},
        }
        result["ported_checks"] = {
            "source": "openair2/F1AP/tests/portable/test_feedback.c of the tree",
            "ported_lines": ":48-66 and :72-81 (CHECKs at :49-63, :65, :66, :73, :75, :78, :80, :81 = 22)",
            "total_checks": ov.get("port_checks"),
            "run_order": "all ported checks run BEFORE adapter_suite_main in the same process",
            "per_variant_failed_lines": {n: result["variants"][n].get("observed", {}).get("port_failed_lines") for n, *_ in VARIANTS},
            "order_probe_after_adapter_suite": ov.get("order_probe"),
        }

        def vok(n):
            v = result["variants"][n]
            return v.get("build_rc") == 0 and v.get("run_rc") == 0 and v.get("sanitizer") == "clean"
        C = result["checks"]

        def chk(name, expected, observed, ok):
            C.append({"name": name, "expected": expected, "observed": observed, "pass": bool(ok)})
        chk("handler extract code identical to the recorded extract (comments ignored)",
            "identical", "identical" if code_same else "differs", code_same)
        chk("no-macro expansion textually equals the extract", "equal", "equal" if identity_ok else "differs", identity_ok)
        chk("all 13 variants build, run rc=0, ASan+UBSan+LSan clean (detect_leaks=1)", "rc=0 clean",
            ";".join(f"{n}:{result['variants'][n].get('sanitizer')}" for n, *_ in VARIANTS),
            all(vok(n) for n, *_ in VARIANTS))
        for name, *_rest in VARIANTS:
            r_ = rows[name]
            chk(f"matrix row {name}", r_["expected"],
                {"killed_by_A": r_["killed_by_A"], "killed_by_B": r_["killed_by_B"],
                 "ported_failed_lines": r_["ported_failed_lines"]}, r_["row_ok"])
        chk("scenario + control checks pass in every variant (scen_failures==0)", "0 in all",
            {n: result["variants"][n].get("observed", {}).get("scen_failures") for n, *_ in VARIANTS},
            all(result["variants"][n].get("observed", {}).get("scen_failures") == 0 for n, *_ in VARIANTS))
        chk("ported checks: 22 per variant", 22,
            sorted({result["variants"][n].get("observed", {}).get("port_checks") for n, *_ in VARIANTS}, key=str),
            all(result["variants"][n].get("observed", {}).get("port_checks") == 22 for n, *_ in VARIANTS))
        chk("adapter suite inside every variant build: checks>0, failures=0", "failures=0",
            result["adapter_suite_in_host"]["per_variant"],
            all((v[0] or 0) > 0 and v[1] == 0 for v in result["adapter_suite_in_host"]["per_variant"].values()))
        rs = result["run_sh_as_shipped"]
        chk("run.sh sets no *SAN_OPTIONS itself", False, rs["run_sh_mentions_SAN_OPTIONS"], not rs["run_sh_mentions_SAN_OPTIONS"])
        chk("adapter suite via harness/run_adapter_suite.sh: rc=0, failures=0, sanitizer clean", "rc=0 failures=0 clean",
            f"rc={rs['rc']} failures={rs['failures']} {rs['sanitizer']}",
            rs["rc"] == 0 and rs["failures"] == 0 and rs["sanitizer"] == "clean")
        lc = result["leak_detection"]["positive_control"]
        chk("positive LSan control: the deliberate 4242-byte leak is reported with detect_leaks=1 (nonzero rc)",
            "reported, rc!=0", f"reported={lc['detect_leaks=1']['deliberate_block_reported']} rc={lc['detect_leaks=1']['run_rc']}",
            lc["build_rc"] == 0 and lc["detect_leaks=1"]["deliberate_block_reported"] and lc["detect_leaks=1"]["run_rc"] != 0)
        chk("positive LSan control: also reported with no ASAN_OPTIONS (so the adapter suite's default run is leak-checked)",
            "reported, rc!=0", f"reported={lc['no ASAN_OPTIONS (runtime default)']['deliberate_block_reported']} rc={lc['no ASAN_OPTIONS (runtime default)']['run_rc']}",
            lc["no ASAN_OPTIONS (runtime default)"]["deliberate_block_reported"] and lc["no ASAN_OPTIONS (runtime default)"]["run_rc"] != 0)
        orc = result["older_response_inc"]
        chk("older response.inc copies (mod_feedback, mod_pressure_1, mod_pressure_2) have ebar_sc_accept + step-keyed settlement, no purpose branches",
            "True,True,False", f"{orc['has_ebar_sc_accept']},{orc['has_step3_keyed_settlement']},{orc['has_ordinary_purpose_branches']}",
            orc["has_ebar_sc_accept"] and orc["has_step3_keyed_settlement"] and not orc["has_ordinary_purpose_branches"])
        result["overall_pass"] = all(c["pass"] for c in C)
    finally:
        write_text(logs / "build_and_run.stdout.log", "\n".join(attempts) + "\n")
        shutil.rmtree(tmp, ignore_errors=True)

    write_text(out / "RESULT.json", json.dumps(result, indent=2))
    write_text(out / "RESULT.md", render_md(result))
    log("wrote RESULT.json and RESULT.md; overall_pass=%s" % result.get("overall_pass"))
    return 0 if result.get("overall_pass") else 1


def render_md(r):
    V = r["variants"]
    M = r["matrix"]["rows"]
    ctl = r.get("controls", {})
    rs = r["run_sh_as_shipped"]
    lc = r["leak_detection"]["positive_control"]
    pc = r["ported_checks"]
    ok = r.get("overall_pass")
    npass = sum(1 for c in r["checks"] if c["pass"])
    L = []
    w = L.append

    def cnum(name, key):
        return ctl.get(name, {}).get(key, "?")

    def yes(x):
        return "**KILLED**" if x == 1 else ("not killed" if x == 0 else f"?{x}")
    ob = V["E3c"].get("observed", {}).get("vectors", {}).get("B_delayed_command", {})
    w("# R2 (captured-exchange matching): code-level mutation test")
    w("")
    w(f"**Result.** With the handler of the tree, a late step-2 command response for UE1 "
      "dispatched after key confirmation leaves UE1's holding in place and UE2's ordinary handover, which takes a permit, "
      "refused at K=1. "
      "With **E3c alone** (the settlement branch keyed on the current `phase==4` instead of the captured `step==3`), the "
      f"same response makes the account **release UE1's holding** (`held_after={ob.get('held_after', '?')}`, "
      f"`rel_after={ob.get('rel_after', '?')}`) and **admit UE2's ordinary handover** "
      f"(`ue2_admitted={ob.get('ue2_admitted', '?')}`, `ord_live={ob.get('ord_live', '?')}`) although the host "
      f"dispatched **no step-3 (DU-retirement) response** for UE1 (`ue1_step3_dispatched={ob.get('ue1_step3_dispatched', '?')}`). "
      "Of the six atomic edits, **only E3c is killed by a vector on its own**; E3a is killed by neither vector but fails "
      "the ported check `test_feedback.c:56`; against vector A the purpose==1 branch (E1), `ebar_sc_accept` and the step "
      "key back each other up (only E1+E3a+E3c is killed); E2, E3b and E4 are not reached in this scenario. All 13 "
      "builds (ORIGINAL and twelve edited ones) are AddressSanitizer / UndefinedBehaviorSanitizer / LeakSanitizer clean with `detect_leaks=1`, and a "
      f"positive LeakSanitizer control shows leaks are reported. `overall_pass = {str(ok).lower()}` "
      f"({npass}/{len(r['checks'])} checks).")
    w("")
    w("## 1. What is built")
    w("")
    w("A single-process gcc host (`host/r2_host.c`) that compiles:")
    w("")
    w("- the **current response handler** `rrc_CU_process_ue_context_modification_response`, extracted byte for byte "
      "from `openair2/RRC/NR/rrc_gNB.c` (located by its signature);")
    w("- the adapter `nr_ebar_deadline_oai.c`, account core `nr_ebar_deadline.c` and F1 lifecycle "
      "`nr_ebar_f1_lifecycle.c` of the same tree, used verbatim;")
    w("- the **production** `nr_ebar_sc_exchange.h`, which carries the `ordinary_purpose` / `ho_command_token` fields "
      "the current handler reads.")
    w("")
    w("The host is built on the tree's adapter harness `openair2/RRC/NR/tests/adapter/` (`test_nr_ebar_deadline_oai.c`), "
      "whose `main` is renamed `adapter_suite_main` so the host owns `main()` and runs the whole suite in-process.")
    w("")
    w("## 2. The atomic edits")
    w("")
    w("Six compile-time edits of the extract, each an `#ifndef MUT_*`/`#else`/`#endif` guard. "
      + ("With no macro defined the handler is the extract."
         if r['handler']['under_test_no_macro_equals_extract_textually']
         else "With no macro defined the handler differs from the extract."))
    w("")
    w("| edit | macro | `rrc_gNB.c` | change |")
    w("|---|---|---|---|")
    for k, e in r["edits"].items():
        w(f"| **{k}** | `{e['macro']}` | {e['lines']} | {e['what']} |")
    w("")
    w("**E3** = E3a+E3b+E3c; **FULL** = all six (`MUTANT_NO_PURPOSE.diff`). One diff per variant: "
      "`MUTANT_<variant>.diff` (`+` written as `_`).")
    w("")
    w("E3 keeps the association, DU id, F1 data, nonce, generation and epoch terms of the owner predicate "
      f"(`rrc_gNB.c:{hl('4894-4898')}`) and the context, failed-lane and association-epoch checks above it "
      f"({hl('4854')}, {hl('4857-4868')}, {hl('4871')}). "
      "E3a removes the `ebar_sc_accept(...)` term, i.e. these clauses of `nr_ebar_sc_exchange.h:22-31`: captured "
      "operation non-zero; event exchange serial non-zero; operation match; epoch match; `event.step` in 1..3; per-step "
      "dedup; step/phase compatibility (1 -> phase 1; 2 -> phase 3 or 4; 3 -> phase 4); and the update of the seen mask. "
      "E3b and E3c replace the captured-step keys of the query and settlement branches by current-phase keys.")
    w("")
    w("## 3. Scenario, vectors and controls")
    w("")
    w("`K = 1` unless stated (`cap_c = 2`, so the per-slot start credit is never the binding constraint).")
    w("")
    w("- **UE1 (rrc_ue_id 11)**: dedicated intra-cell refresh on the samecell-fallback carrier: armed, authorized "
      "(holding in flight in the single K=1 slot), key-confirmed (`ebar_dl_confirm`), handler phase set to 4 by the host, "
      "waiting for its step-3 DU-retirement response.")
    w("- One **late acknowledgement** for UE1 is dispatched:")
    w("  - **Vector A, stale ordinary completion-notification response** (supplementary): `ordinary_purpose=1, "
      "operation=0, step=0` (the producer is `handle_rrcReconfigurationComplete()` in `rrc_gNB.c`).")
    w("  - **Vector B, delayed command-delivery response**: a step-2 command response (`operation=999, "
      "ordinary_purpose=0`) dispatched after key confirmation.")
    w("- **UE2 (rrc_ue_id 22)**: its ordinary intra-CU F1 handover (`itti_f1_ho`, which takes a permit) becomes due.")
    w("- No step-3 response for UE1 is dispatched in either vector.")
    w("")
    w("**Positive controls** (ORIGINAL; asserted in every variant):")
    w("")
    w("| control | observation | meaning |")
    w("|---|---|---|")
    c1 = "C1_install_k1_inside_envelope"
    c1k = "C1k2_install_k2_inside_envelope"
    c1o = "C1out_install_k1_outside_envelope"
    w(f"| **C1** K=1, due inside UE1's holding | `install_rejected={cnum(c1, 'install_rejected')}` "
      f"`code={cnum(c1, 'code')}` (`{cnum(c1, 'code_name')}`) envelope_ms=`{cnum(c1, 'ue1_envelope_ms')}` "
      f"due_ms=`{cnum(c1, 'ue2_due_ms')}` `ue1_held={cnum(c1, 'ue1_held')}` "
      "| a second overlapping refresh is refused at installation while UE1's holding is in flight |")
    w(f"| **C1k2** same install at K=2 | `armed={cnum(c1k, 'armed')}` `code={cnum(c1k, 'code')}` (`{cnum(c1k, 'code_name')}`) "
      f"due_inside_envelope=`{cnum(c1k, 'due_inside_envelope')}` | with the due still inside UE1's holding, the install is armed at K=2: C1's refusal is the K=1 in-flight cap |")
    w(f"| **C1out** K=1, due outside the holding | `armed={cnum(c1o, 'armed')}` `code={cnum(c1o, 'code')}` (`{cnum(c1o, 'code_name')}`) "
      f"envelope_ms=`{cnum(c1o, 'ue1_envelope_ms')}` due_ms=`{cnum(c1o, 'ue2_due_ms')}` "
      "| at K=1 an install that does not overlap UE1's holding is armed: C1's refusal is about the overlap |")
    c2 = "C2_genuine_then_admit"
    c3 = "C3_k2_admits_while_held"
    w(f"| **C2** genuine step-3 then UE2 | `held={cnum(c2, 'held')} released={cnum(c2, 'released')}` then "
      f"`ue2_admitted={cnum(c2, 'ue2_admitted')}` | the host drives the real settlement path; UE2 is admitted once UE1 genuinely settles |")
    w(f"| **C3** K=2 while UE1 held | `held={cnum(c3, 'held')} released={cnum(c3, 'released')} ue2_admitted={cnum(c3, 'ue2_admitted')}` "
      "| the K=1 refusal in the vectors is the in-flight cap |")
    ot = "ontime_step2_phase3"
    w(f"| on-time step-2 at phase 3 | `held={cnum(ot, 'held')} released={cnum(ot, 'released')}` | a step-2 response before key confirmation is harmless |")
    w("")
    w("## 4. Kill matrix")
    w("")
    w("A **kill** is a cross-assertion failure: the ORIGINAL assertions (`held_after==1`, `rel_after==0`, "
      "`ue2_admitted==0`, `ord_live_after==0`) are run unchanged against the variant and fail. *Handler event* is what the "
      "handler logged for the late acknowledgement. *Ported checks failing* lists the `test_feedback.c` CHECK lines "
      "that fail on the variant; all other ported checks pass.")
    w("")
    w("| variant | vector A (stale notification) | A: handler event | vector B (delayed command) | B: handler event | ported checks failing (of 22) | row as expected |")
    w("|---|---|---|---|---|---|---|")
    for name, *_ in VARIANTS:
        row = M[name]
        pf = row["ported_failed_lines"]
        pf_s = "none" if pf == [] else ("`" + ",".join(pf) + "`" if pf else "?")
        w(f"| **{name}** | {yes(row['killed_by_A'])} | `{row['handler_event_A']}` | {yes(row['killed_by_B'])} | "
          f"`{row['handler_event_B']}` | {pf_s} | {'yes' if row['row_ok'] else '**NO**'} |")
    w("")
    w("*Not reached* = the guarded code never executes in this scenario, so its removal cannot be observed here.")
    w("")
    w("- **Vector B is killed by E3c alone.** `ebar_sc_accept` accepts a first step-2 response at phase 4 (step 2 is "
      "compatible with phase 3 or 4), so the only guard against vector B is the captured-step key of the settlement "
      "branch: with `step==3` the response is an `INTERMEDIATE_RESPONSE`; with `phase==4` it is taken as the DU retirement. "
      "Every variant containing E3c is killed by B; no variant without E3c is.")
    w("- **E3a alone is killed by neither vector but fails the ported check `:56`** (old operation rejected after the same "
      "wire identity is reused). That check exercises the operation-match clause of `ebar_sc_accept`; no other owner term "
      "compares the operation.")
    w("- **Against vector A, three guards back each other up:** the purpose==1 early return (E1), `ebar_sc_accept` "
      "(rejects `operation=0` / `step=0`) and the step key (`step=0` is not 3). Only **E1+E3a+E3c** (and FULL) is killed by A.")
    w("- **Dedup:** `:49` (a copied intermediate reply cannot retire at phase 4) and `:50` fail only when E3a and E3c are "
      "removed together. `:51` is the ported form of vector B and fails whenever E3c is present.")
    w("- **Not reached:** E2 (no vector carries `ordinary_purpose==2`), E3b (no response carries `du_to_cu_rrc_info`) and "
      "E4 (`ho_context` is NULL). Their rows match ORIGINAL by construction.")
    w("")
    w("## 5. Ported `test_feedback.c` checks")
    w("")
    ported = pc.get("ported_lines") or "; ".join(x for x in (pc.get("ported_lines_v2"), pc.get("ported_lines_added_v3")) if x)
    w(f"Source: `{pc['source']}`. Ported: {ported}; total per variant: **{pc['total_checks']}**.")
    w("")
    per = r["adapter_suite_in_host"]["per_variant"]
    vals = sorted({tuple(v) for v in per.values()}, key=str)
    inside = (f"{vals[0][0]} checks, {vals[0][1]} failures" if len(vals) == 1
              else "; ".join(f"{c} checks, {f} failures" for c, f in vals))
    through = f"{rs['checks']} checks, {rs['failures']} failures"
    if inside == through:
        head = f"{inside} inside every variant build and through `harness/run_adapter_suite.sh`"
    else:
        head = f"{inside} inside every variant build, {through} through `harness/run_adapter_suite.sh`"
    clean = rs["sanitizer"] == "clean"
    w(f"## 6. Adapter suite: {head}; sanitizers {'clean' if clean else rs['sanitizer']}.")
    w("")
    w("## 7. Sanitizers and leak detection")
    w("")
    d1 = lc.get("detect_leaks=1", {})
    d0 = lc.get("no ASAN_OPTIONS (runtime default)", {})
    w("- Every variant runs with `ASAN_OPTIONS=detect_leaks=1` (`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=0`); "
      "any AddressSanitizer, LeakSanitizer or UBSan report marks the variant non-clean. All 13 are clean.")
    w(f"- Positive LeakSanitizer control: the ORIGINAL host built with `-DR2_LSAN_POSITIVE_CONTROL` leaks one 4242-byte "
      f"block on purpose. With `detect_leaks=1`: rc=`{d1.get('run_rc')}`, leak reported: {'yes' if d1.get('deliberate_block_reported') else 'no'}. "
      f"With no `ASAN_OPTIONS`: rc=`{d0.get('run_rc')}`, leak reported: {'yes' if d0.get('deliberate_block_reported') else 'no'}.")
    w("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="output directory (default: ./out/<UTC>)")
    ap.add_argument("--render", help="re-render RESULT.md from this RESULT.json and exit")
    args = ap.parse_args()
    if args.render:
        src = Path(args.render)
        write_text(src.with_name("RESULT.md"), render_md(json.loads(src.read_text())))
        return 0
    out = Path(args.out) if args.out else HERE / "out" / datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    return run(out.resolve())


if __name__ == "__main__":
    sys.exit(main())
