#!/usr/bin/env python3
r"""Compose helpers of the two-UE Xn/F1 topology: the compose command and variables, the UEs' identities and
addresses from their logs, and the teardown.

The compose project is `ebarxn-abc` unless EBAR_COMPOSE_PROJECT names another one; the container names are fixed by
the compose file.  The driver (../driver/e2e_driver.py) brings the services up in order.
"""
from pathlib import Path
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import testbed_env as env            # noqa: E402

COMPOSE_PROJECT = os.environ.get("EBAR_COMPOSE_PROJECT") or "ebarxn-abc"
TARGET_DU3 = "ebarxn-target-du3"
COLLECTED = (env.TARGET_CUCP, env.SOURCE_CUCP, env.TARGET_CUUP, env.SOURCE_CUUP,
             env.TARGET_DU, env.TARGET_DU2, TARGET_DU3, env.SOURCE_DU, env.UE, "ebarxn-ue2")

# openair2/RRC/NR/rrc_gNB_du.c:658 -- the CU-CP's own record of every DU it accepted.
TARGET_DU_IDS = re.compile(r"Received F1 Setup Request from gNB_DU (\d+)")


def compose_argv(compose_file, *arguments):
    return ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", str(compose_file),
            "--profile", "evidence", *arguments]


def compose_env(payload):
    values = {
        "XN_OAI_IMAGE": str(payload["image"]),
        "XN_OAI_CONF_DIR": str(payload["conf_dir"]),
        "XN_UICC_CONFIG": str(payload["uicc_config"]),
        "XN_UICC2_CONFIG": str(payload["uicc2_config"]),
        "V76_RELEASE_GATE": str(payload["release_gate"]),
        "XN_TRIAL_DIR": str(payload["trial_dir"]),
        "XN_PHASE_A0_RUN_ID": str(payload["run_id"]),
        "COMPOSE_PARALLEL_LIMIT": "1",
    }
    return {**os.environ, **values}


def up(compose_file, payload, *services, timeout=600):
    return env.run(compose_argv(compose_file, "up", "-d", "--no-deps", *services),
                   timeout=timeout, env=compose_env(payload))


def compose_config(compose_file, payload):
    """`docker compose config --quiet` -- parse the model before anything is created."""
    return env.run(compose_argv(compose_file, "config", "--quiet"), timeout=180,
                   env=compose_env(payload))


def source_ue_id(source_log_text, ue_log_text):
    """The UE's RRC id on the SOURCE CU-CP, found by its RNTI in the RRCSetupComplete line."""
    by_rnti = {m.group("rnti").lower(): int(m.group("uid"))
               for m in env.SETUP_COMPLETE.finditer(source_log_text)}
    candidates = {by_rnti[m.group("rnti").lower()] for m in env.RNTI.finditer(ue_log_text)
                  if m.group("rnti").lower() in by_rnti}
    if len(candidates) != 1:
        raise env.TrialError("single-UE topology produced an ambiguous source-CU RRC mapping "
                             f"({len(candidates)} candidates)")
    return next(iter(candidates))


def ue_tun_ip(ue_log_text):
    values = {m.group("ip") for m in env.UE_TUN_IPV4.finditer(ue_log_text)}
    if len(values) != 1:
        raise env.TrialError(f"expected exactly one UE TUN IPv4, found {len(values)}")
    return next(iter(values))


# There is no target-side UE-id parser: the RRC UE id on the target CU-CP comes from the Path Switch material itself
# (`ran_ue_id` on the `EBAR_A0_META event=pending` line, rrc_gNB_NGAP.c:2782).


def teardown(compose_file, payload, attempts=3):
    """Serialized `down --volumes --remove-orphans`; always attempted and recorded."""
    record = {"attempts": [], "cleanup_success": False, "volumes_requested": True,
              "compose_project": COMPOSE_PROJECT}
    for attempt in range(1, attempts + 1):
        completed = subprocess.run(
            compose_argv(compose_file, "down", "--volumes", "--remove-orphans", "--timeout", "20"),
            text=True, capture_output=True, timeout=600, env=compose_env(payload))
        record["attempts"].append({"attempt": attempt, "returncode": completed.returncode,
                                   "stderr_tail": (completed.stderr or "")[-300:]})
        if completed.returncode == 0:
            record["cleanup_success"] = True
            record["down_returncode"] = 0
            break
        time.sleep(3)
    record.setdefault("down_returncode", record["attempts"][-1]["returncode"])
    record["down_attempted"] = True
    return record
