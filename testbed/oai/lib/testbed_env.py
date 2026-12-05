#!/usr/bin/env python3
r"""Container names, log patterns, docker helpers, the CI telnet transport and the private-file writer of the test bed.

  * container names and addresses: ../fixture/RFX/compose.yaml (two gNBs, CU-CP/CU-UP split)
  * the source trigger of the Xn handover: `ci trigger_xn_ho 1,<source_ue_id>` on the source CU-CP
    (oai/common/utils/telnetsrv/telnetsrv_ci.c; usage: neighbour_pci,rrc_ue_id)
  * neighbour PCIs: ../fixture/conf/neighbour-config.conf: gNB 0xe00 (source, nr_cellid 0, PCI 0) lists PCI 1;
    gNB 0xb00 (target, nr_cellid 1, PCI 1) lists PCI 0
  * telnet transport: one CI telnet line per CU-CP (127.0.0.1:9090 inside each CU-CP container)
  * redaction: uicc.redact_sensitive()
"""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from uicc import redact_sensitive  # noqa: E402


# --- containers (container_name fields of ../fixture/RFX/compose.yaml) -----
SOURCE_CUCP = "ebarxn-source-cucp"
TARGET_CUCP = "ebarxn-target-cucp"
SOURCE_CUUP = "ebarxn-source-cuup"
TARGET_CUUP = "ebarxn-target-cuup"
SOURCE_DU = "ebarxn-source-du"
TARGET_DU = "ebarxn-target-du"
TARGET_DU2 = "ebarxn-target-du2"
UE = "ebarxn-ue"
UPF = "ebarxn-upf"
MONGO = "ebarxn-mongo"
PROVISION = "ebarxn-provision"
CORE_SERVICES = ("nrf", "scp", "ausf", "udm", "udr", "pcf", "nssf", "upf", "smf", "amf", "extdn")
CORE_CONTAINERS = tuple("ebarxn-" + name for name in CORE_SERVICES)

TARGET_PCI = 1        # neighbour-config.conf: cell of gNB 0xb00


SETUP_COMPLETE = re.compile(r"UE ID (?P<uid>[0-9]+) RNTI (?P<rnti>[0-9a-fA-F]{4})\) Received RRCSetupComplete")
RNTI = re.compile(r"\bRNTI (?:0x)?(?P<rnti>[0-9a-fA-F]{4})\b")
UE_TUN_IPV4 = re.compile(r"TUN Interface .*?IPv4 (?P<ip>10\.[0-9]+\.[0-9]+\.[0-9]+)")


class TrialError(RuntimeError):
    """A condition that ends the run."""


# ---------------------------------------------------------------------------------
# docker helpers
# ---------------------------------------------------------------------------------
def run(argv, *, check=True, timeout=120, env=None):
    completed = subprocess.run(argv, text=True, capture_output=True, timeout=timeout,
                               env=env if env is None else {**os.environ, **env})
    if check and completed.returncode != 0:
        raise TrialError(f"command failed ({completed.returncode}): {' '.join(argv[:6])} :: "
                         + (completed.stderr or completed.stdout or "")[-400:])
    return completed


def docker_logs(container, since=None):
    argv = ["docker", "logs"] + (["--since", since] if since else []) + [container]
    completed = subprocess.run(argv, text=True, capture_output=True, timeout=180)
    return (completed.stdout or "") + (completed.stderr or "")


def container_state(container):
    completed = subprocess.run(["docker", "inspect", "-f", "{{.State.Status}}|{{.State.ExitCode}}",
                                container], text=True, capture_output=True, timeout=30)
    if completed.returncode != 0:
        return None, None
    status, _, code = completed.stdout.strip().partition("|")
    try:
        return status, int(code)
    except ValueError:
        return status, None


def all_running(containers):
    return all(container_state(name)[0] == "running" for name in containers)


def wait_until(description, predicate, timeout, interval=0.5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if predicate():
                return True
        except Exception:  # noqa: BLE001 - a probe that throws is simply "not yet"
            pass
        time.sleep(interval)
    raise TrialError(f"timeout after {timeout:.0f}s waiting for: {description}")


def wait_log(container, pattern, timeout, interval=0.5):
    compiled = re.compile(pattern)
    return wait_until(f"{container} log matches {pattern!r}",
                      lambda: bool(compiled.search(docker_logs(container))), timeout, interval)


# ---------------------------------------------------------------------------------
# telnet transport (one CI client per CU-CP; the CI server serves one client)
# ---------------------------------------------------------------------------------
class XnTelnet:
    """CI telnet client of one CU-CP container, through `docker exec`."""

    SHIM = (
        "exec 3<>/dev/tcp/127.0.0.1/9090\n"
        "while IFS= read -r c; do printf '%s\\r\\n' \"$c\" >&3; done\n"
        "exec 3>&-; exec 3<&-\n"
    )

    def __init__(self, container):
        self.container = container
        self.proc = None

    def open(self):
        self.proc = subprocess.Popen(["docker", "exec", "-i", self.container, "bash", "-c", self.SHIM],
                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        time.sleep(0.5)
        if self.proc.poll() is not None:
            raise TrialError(f"{self.container} telnet transport exited immediately")
        return self

    def send(self, command):
        if self.proc is None or self.proc.poll() is not None or self.proc.stdin is None:
            raise TrialError(f"{self.container} telnet transport is not open")
        self.proc.stdin.write(("ci " + command + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def close(self):
        if self.proc is None:
            return
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc = None


# The telnet reply that shows `ci trigger_xn_ho` was taken.  Two wordings are accepted:
#   "queued"                : enqueue-only (ci_post_trigger + ITTI), printed by the evaluated build
#   "preparation requested" : direct call
XN_TRIGGER_ACCEPTED = (
    "Xn handover queued for RRC UE ID",
    "Xn handover preparation requested for RRC UE ID",
)


def one_shot_ci(container, command, drain_seconds=4):
    """Open the container's CI telnet line, send one command, drain the reply, close."""
    shim = (
        "set -e\n"
        "exec 3<>/dev/tcp/127.0.0.1/9090\n"
        'printf "%s\\r\\n" "$1" >&3\n'
        f"end=$((SECONDS + {int(drain_seconds)}))\n"
        'while (( SECONDS < end )) && IFS= read -r -t 1 line <&3; do printf "%s\\n" "$line"; done\n'
        "exit 0\n"
    )
    completed = subprocess.run(["docker", "exec", container, "bash", "-c", shim, "--", command],
                               text=True, capture_output=True, timeout=drain_seconds + 20)
    return (completed.stdout or "") + (completed.stderr or "")


# ---------------------------------------------------------------------------------
# private material
# ---------------------------------------------------------------------------------
def subscriber_records(manifest_path):
    """The one subscriber of the manifest, in the shape redact_sensitive() expects. The manifest must be mode 0600
    and hold exactly one subscriber, as ue_config_fixture.py requires."""
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise TrialError(f"private subscriber manifest missing: {manifest_path}")
    if manifest_path.stat().st_mode & 0o077:
        raise TrialError("private subscriber manifest must be mode 0600")
    raw = json.loads(manifest_path.read_text())
    records = raw.get("subscribers") if isinstance(raw, dict) else None
    if not isinstance(records, list) or len(records) != 1:
        raise TrialError("the Xn topology carries exactly one subscriber")
    return [{name: str(records[0].get(name, "")) for name in ("imsi", "key", "opc")}]


SECOND_FRONTEND = re.compile(r"^\s*rfsimulator\s*=\s*\((?P<body>.*?)\)\s*;\s*$",
                             re.MULTILINE | re.DOTALL)


def write_private(path, text, mode=0o600):
    """Atomic write of a private file with the given mode."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.unlink(missing_ok=True)
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        os.chmod(path, mode)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return path


def redact(text, records, run_id):
    return redact_sensitive(text, records, str(run_id or ""))
