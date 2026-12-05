#!/usr/bin/env python3
r"""Give the nr-UE one RFsim frontend per DU carrier.

The driver passes a plan of (serverport, rf_freq) per UE, three entries for UE1 and four for UE2. The one-element
`rfsimulator = ( ... );` list that `ue_config_fixture.py fixture` writes is replaced by one frontend, RU and cell per
entry; nothing else in the file changes. The UE picks its RU by the nearest configured carrier
(`executables/nr-ue-ru.c:369-410`).
"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import testbed_env as env  # noqa: E402

# (serverport, rf_freq Hz): default plan of three frontends.
# rf_freq values: carrier centre = pointA + 106 PRB x 12 x 30 kHz / 2 = pointA + 19.08 MHz.
P1_FRONTEND_PLAN = (
    (4043, 3619200000),   # source-du
    (4044, 3649440000),   # target-du2 / cell B  (nr_cellid 11111111)
    (4045, 3679680000),   # target-du3 / cell C  (nr_cellid 22222222)
)
EXPECTED_SHAPE = (3, 3, 3)
CELL_TEMPLATE = ("    {{ru_id={index};band=78;rf_freq={freq}L;numerology=1;"
                 "N_RB_DL=106;ssb_start=516;}}")


def shape(text):
    """(serverport count, RUs count, cells count) -- the frontend triple."""
    return (text.count("serverport"), text.count("nb_tx=1"), text.count("ru_id="))


def add_rfsim_frontends(text, plan=P1_FRONTEND_PLAN):
    """Rewrite the one-element `rfsimulator = (...)` list into `len(plan)` frontends, with matching `RUs` and `cells`.

    The nr-UE counts its frontends by `RUs` (`executables/nr-ue-ru.c:195-260`), each cell's `rf_freq` must match the
    DU it serves, and `radio/rfsimulator/simulator.cpp:491-496` asserts at least as many `rfsimulator` entries as RUs.
    Raises `testbed_env.TrialError` on any other input.
    """
    plan = tuple(plan)
    if len(plan) < 1:
        raise env.TrialError("the RFsim frontend plan is empty")
    ports = [int(port) for port, _ in plan]
    if len(set(ports)) != len(ports):
        raise env.TrialError(f"the RFsim frontend plan repeats a serverport: {ports}")

    match = env.SECOND_FRONTEND.search(text)
    if match is None:
        raise env.TrialError("UE config has no `rfsimulator = ( ... );` list to extend")
    body = match.group("body")
    entries = [entry for entry in body.split("}") if "{" in entry]
    if len(entries) != 1:
        raise env.TrialError(
            f"expected exactly one RFsim frontend in the UE config, found {len(entries)}")
    if "RUs" in text or "cells" in text:
        raise env.TrialError("UE config already declares RUs/cells; refusing to double them")
    if any(str(port) in body for port in ports[1:]):
        raise env.TrialError("the UE config already names one of the new serverports; "
                             "refusing to extend a file that is not the pristine fixture")

    frontends = ",\n".join(
        f'    {{ serveraddr = "server"; serverport = {port}; }}' for port in ports)
    rus = ", ".join("{nb_tx=1;nb_rx=1;}" for _ in plan)
    cells = ",\n".join(CELL_TEMPLATE.format(index=index, freq=freq)
                       for index, (_, freq) in enumerate(plan))
    replacement = (
        "rfsimulator = (\n" + frontends + "\n);\n"
        # one RU per frontend, one cell per RU on the carrier of the DU behind that port;
        # nr-uesoftmodem.c:367-381 requires the cell -> ru_id map to be injective
        "RUs = (" + rus + ");\n"
        "cells = (\n" + cells + "\n);")
    return text[:match.start()] + replacement + text[match.end():]


def materialize_ue_config(support_script, manifest, private_dir, stamp,
                          plan=P1_FRONTEND_PLAN, expected=EXPECTED_SHAPE):
    """UE configuration from `support_script` (ue_config_fixture.py, which writes K and OPc), then the frontends of
    the plan, written 0600. `private_dir` must not be under a mounted host path (/mnt). Returns (path, shape)."""
    private_dir = Path(private_dir)
    if str(private_dir).startswith("/mnt/"):
        raise env.TrialError(
            f"the private UE config may not be written under a mounted host path: {private_dir}")
    private_dir.mkdir(parents=True, exist_ok=True)
    private_dir.chmod(0o700)
    base = private_dir / f"nrue.uicc.{stamp}.base.conf"
    env.run([sys.executable, str(support_script), "fixture",
             "--manifest", str(manifest), "--output", str(base)], timeout=60)
    text = base.read_text(encoding="utf-8")
    extended = add_rfsim_frontends(text, plan)
    target = private_dir / f"nrue.uicc.{stamp}.conf"
    env.write_private(target, extended)          # mode 0600, atomic
    base.unlink(missing_ok=True)
    observed = shape(extended)
    if observed != tuple(expected):
        target.unlink(missing_ok=True)
        raise env.TrialError(
            "UE config must declare three RFsim frontends with three RUs and three cells; "
            f"got serverport={observed[0]} RUs={observed[1]} cells={observed[2]}")
    return target, observed
