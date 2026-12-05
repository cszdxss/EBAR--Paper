#!/usr/bin/env python3
"""Write the fixture directories of the runs into a work directory, or check the stored copies.

    python3 make_fixture.py DEST        writes DEST/RFX and every fixture below (refuses to overwrite)
    python3 make_fixture.py --check     checks that RFX/compose.yaml and the compose.yaml of each fixture next to this
                                        script are what this script writes
    python3 make_fixture.py --store     rewrites the stored copies next to this script (RFX/compose.yaml and the
                                        other fixtures) from RFX/compose.yaml

The fixtures and the lines in which they differ from RFX are listed in ../SCENARIOS.md (Fixtures). Not listed there:
RFX_DRB2 (UE2's CI telnet line for `ciUE add_pdu_session 2`, and OAI_EBAR_SAMECELL_SYNC "0" at the source DU, which
then never runs a same-cell sync; with the switch on it refuses a UE Context Modification that adds a DRB),
RFX_HOLDDISPATCH (the content of RFX_HOLDXN) and RFX_HOLDXNUE (the same and UE2's CI line). If RFX/compose.yaml lacks the wait for /tmp/ebar_ipsec_ready, this script adds it to the eight RAN
entrypoints.
"""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE = ('n=$$(readlink /proc/self/ns/net); until [ "$$(cat /tmp/ebar_ipsec_ready 2>/dev/null)" = "$$n" ]; '
        'do sleep 0.05; done; ')
ENTRY = re.compile(r"^(    - )(mkdir -p /opt/oai-gnb/etc && exec /oai-ran/docker/scripts/gnb_entrypoint.sh "
                   r"/oai-build/nr-(softmodem|cuup))$")
GATE_OFF = ('      OAI_EBAR_V76_RELEASE_GATE: "off"\n'
            '      OAI_EBAR_V76_RELEASE_AT_FILE: /opt/ebar-v720/target_ns\n')
GATE_LATE = ('      OAI_EBAR_V76_RELEASE_GATE: "late"\n'
             '      OAI_EBAR_V76_RELEASE_AT_FILE: ""\n')
SETUP_HOLD = ('      OAI_EBAR_T_HO_SETUP_RESP_HOLD_MS: "1000"\n'
              '      OAI_EBAR_T_HO_SETUP_RESP_HOLD_N: "1"\n')
CAP_K = '      OAI_EBAR_DEADLINE_CAP_K: "${R6_CAP_K:-1}"\n'     # the no-ride lines follow this line
NO_RIDE = '      OAI_EBAR_T_NO_RIDE_UE: "2"\n'
NO_RIDE_ALL = NO_RIDE + '      OAI_EBAR_T_NO_RIDE_N: "99"\n'
DL_BG = '      OAI_EBAR_DEADLINE_BG: "0"\n'                  # the line of the re-planning switch follows this line
NO_MAKE_ROOM = '      OAI_EBAR_T_NO_MAKE_ROOM: "1"\n'
XN_VERTICAL = '      OAI_EBAR_XN_VERTICAL_NH: "1"\n'
HOLD_DISPATCH = '      OAI_EBAR_T_HOLD_DISPATCH_UE: "2"\n'
UE_CI = " --telnetsrv --telnetsrv.shrmod ciUE --telnetsrv.listenaddr 127.0.0.1 --telnetsrv.listenport 9090"
DU_CI = " --telnetsrv --telnetsrv.shrmod ci --telnetsrv.listenaddr 127.0.0.1 --telnetsrv.listenport 9090"
UE_IMAGE = "    image: ${XN_UE_IMAGE:?XN_UE_IMAGE is not set (scripts/local.env)}"


def gated(text):
    """The compose text with the wait on the eight RAN entrypoints (unchanged when it is already there)."""
    if text.count("/tmp/ebar_ipsec_ready") == 8:
        return text
    lines = text.split("\n")
    n = 0
    for i, ln in enumerate(lines):
        m = ENTRY.match(ln)
        if m:
            lines[i] = f"{m.group(1)}'{GATE}{m.group(2)}'"
            n += 1
    assert n == 8, f"expected 8 RAN entrypoints, found {n}"
    return "\n".join(lines)


def per_service(text, edit):
    """Apply edit(service, line) -> line to every line; the service is the compose service the line belongs to."""
    out, svc = [], None
    for ln in text.split("\n"):
        if re.match(r"^  [a-z0-9-]+:$", ln):
            svc = ln.strip()[:-1]
        out.append(edit(svc, ln))
    return "\n".join(out)


def ue_image(text):
    """The two UE services on ${XN_UE_IMAGE}."""
    n = [0]

    def e(svc, ln):
        if svc in ("ue", "ue2") and ln.startswith("    image: "):
            n[0] += 1
            return UE_IMAGE
        return ln
    out = per_service(text, e)
    assert n[0] == 2, n
    return out


def add_options(text, services, extra):
    n = [0]

    def e(svc, ln):
        if svc in services and ln.startswith("      USE_ADDITIONAL_OPTIONS: "):
            n[0] += 1
            return ln + extra
        return ln
    out = per_service(text, e)
    assert n[0] == len(services), (services, n)
    return out


def source_du_no_samecell(text):
    n = [0]

    def e(svc, ln):
        if svc == "source-du" and ln == '      OAI_EBAR_SAMECELL_SYNC: "1"':
            n[0] += 1
            return '      OAI_EBAR_SAMECELL_SYNC: "0"'
        return ln
    out = per_service(text, e)
    assert n[0] == 1, n
    return out


PB_LINES = ('      OAI_EBAR_XN_TAKEOVER: "${PB_XN_TAKEOVER:-1}"\n'
            '      OAI_EBAR_ARMED_FAILURE_FREE: "${PB_ARMED_FREE:-1}"')
TRACE = '      OAI_EBAR_V76_TRACE: "1"'
PB_VERTICAL = '      OAI_EBAR_XN_VERTICAL_NH: "${PB_XN_VERTICAL:-1}"'


def after_trace(text, services, lines):
    """Insert `lines` after the OAI_EBAR_V76_TRACE line of each service in `services` (one such line per service)."""
    n = [0]

    def e(svc, ln):
        if svc in services and ln == TRACE:
            n[0] += 1
            return ln + "\n" + lines
        return ln
    out = per_service(text, e)
    assert n[0] == len(services), (services, n)
    return out


def part_b(text):
    """The takeover and collection switches at both CU-CPs (OAI_EBAR_XN_TAKEOVER, OAI_EBAR_ARMED_FAILURE_FREE), on
    unless the driver sets PB_XN_TAKEOVER / PB_ARMED_FREE to 0 (the controls).  An image without the switches ignores them."""
    if "OAI_EBAR_XN_TAKEOVER" not in text:
        text = after_trace(text, ("source-cucp", "target-cucp"), PB_LINES)
    # the evaluated configuration sets both OAI_EBAR_XN_TAKEOVER and
    # OAI_EBAR_XN_VERTICAL_NH at our CU (target CU-CP); the other gNB's configuration does not change
    if "OAI_EBAR_XN_VERTICAL_NH" not in text:
        text = after_trace(text, ("target-cucp",), PB_VERTICAL)
    return text


def base():
    return part_b(ue_image(gated((HERE / "RFX" / "compose.yaml").read_text(encoding="utf-8"))))


def variants(text):
    assert text.count(GATE_OFF) == 1, "the release-gate lines of the target CU-CP were not found once"
    assert text.count(CAP_K) == 1, "the permit-count line of the target CU-CP was not found once"
    assert text.count(DL_BG) == 1, "the background line of the target CU-CP was not found once"
    first = GATE_OFF.split("\n")[0] + "\n"        # the setup-hold lines follow the OAI_EBAR_V76_RELEASE_GATE line
    reest = add_options(text, ("ue2",), UE_CI)
    hold = text.replace(CAP_K, CAP_K + HOLD_DISPATCH)
    refuse = ('      OAI_EBAR_T_XN_REFUSE_HO_N: "1"\n'
              '      OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS: "${PB_REFUSE_DELAY_MS:-0}"')
    xnrefuse = after_trace(text, ("source-cucp",), refuse)
    xnnoarr = after_trace(text, ("ue2",), '      OAI_EBAR_UE_IGNORE_HO_NTH: "2"')
    return {
            "RFX_XNREFUSE": xnrefuse,
            "RFX_XNNOARRIVAL": xnnoarr,
            "RFX_HOLDXN": hold,
            "RFX_HOLDXNUE": add_options(hold, ("ue2",), UE_CI),"RFX_LATE": text.replace(GATE_OFF, GATE_LATE),
            "RFX_SETUPHOLD": text.replace(GATE_OFF, first + SETUP_HOLD + GATE_OFF[len(first):]),
            "RFX_NORIDE": text.replace(CAP_K, CAP_K + NO_RIDE),
            "RFX_NORIDE99": text.replace(CAP_K, CAP_K + NO_RIDE_ALL),
            "RFX_NOMKROOM": text.replace(DL_BG, DL_BG + NO_MAKE_ROOM),
            "RFX_REEST_UE": reest,
            "RFX_DRB2": source_du_no_samecell(add_options(text, ("ue2",), UE_CI)),
            "RFX_DUCI": add_options(text, ("target-du", "target-du2", "target-du3"), DU_CI),
            "RFX_HOLDDISPATCH": text.replace(CAP_K, CAP_K + HOLD_DISPATCH)}


def write_dir(d, t):
    d.mkdir(parents=True, exist_ok=True)
    for f in sorted((HERE / "RFX").iterdir()):
        if f.is_file() and f.name != "compose.yaml":
            if d.resolve() != (HERE / "RFX").resolve():
                shutil.copyfile(f, d / f.name)
    (d / "compose.yaml").write_text(t, encoding="utf-8", newline="\n")


def main():
    b = base()
    allv = [("RFX", b)] + list(variants(b).items())
    if sys.argv[1:] == ["--check"]:
        bad = [v for v, t in allv if not (HERE / v / "compose.yaml").exists()
               or (HERE / v / "compose.yaml").read_text(encoding="utf-8") != t]
        print("fixture variants: " + ("as written by this script" if not bad else "differ: " + ", ".join(bad)))
        return 1 if bad else 0
    if sys.argv[1:] == ["--store"]:
        # the other fixtures first: they are written from the base text already read, then RFX itself
        for v, t in allv[1:] + allv[:1]:
            (HERE / v).mkdir(exist_ok=True)
            (HERE / v / "compose.yaml").write_text(t, encoding="utf-8", newline="\n")
            print(f"stored {v}")
        return 0
    dest = Path(sys.argv[1])
    for v, t in allv:
        d = dest / v
        if (d / "compose.yaml").exists():
            sys.exit(f"ABORT: {d}/compose.yaml exists; not overwritten")
        write_dir(d, t)
        print(f"wrote {d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
