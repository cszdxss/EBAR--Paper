#!/usr/bin/env python3
"""Create the private local inputs of the RFsim fixture.

The fixture runs two UEs, so two test subscribers are needed. This script
draws two fresh random subscribers (MCC 208, MNC 99, random 10-digit MSIN,
random 128-bit K and OPc) and writes, under fixture/.local/ unless
--local-dir is given:

  nrue1.uicc.conf    UE 1 configuration (bound as XN_UICC_CONFIG), mode 0600
  nrue2.uicc.conf    UE 2 configuration (bound as XN_UICC2_CONFIG), mode 0600
  fixture.env        every variable that compose.yaml uses, mode 0600
  trial/gate_input/  run directory (XN_TRIAL_DIR); packet captures land here

The provision service reads both UE files and adds the two subscribers to the
Open5GS database, so the core and the UEs always share the same credentials.
Values are never printed. Existing files are never overwritten: delete the
whole .local directory to start again.

With --runner-private DIR it writes, instead of the files above, the subscriber
files that the driver in ../driver reads (DIR is its EBAR_PRIVATE; default
$EBAR_PRIVATE or ~/ebar-private), each mode 0600 in 0700 directories:

  subscriber.json                     {"subscribers": [UE 1 imsi, key, opc]}
  uicc_pair/configs/uicc/ue001.conf   UE 1 configuration
  uicc_pair/configs/uicc/ue002.conf   UE 2 configuration

The driver derives each run's UE configurations and compose variables
from these files.

With --compose FILE the variables are checked against another compose file of
the same topology. Variables that FILE uses with a default (${NAME:-default}) and that
this script does not set keep that default; variables without a default must
be set by this script.

Linux only (the paths are passed to Docker as bind-mount sources).

    python3 configure.py
    docker compose --env-file .local/fixture.env -f RFX/compose.yaml config --quiet
    python3 configure.py --check     # only compare compose.yaml with the env keys
    python3 configure.py --runner-private "$EBAR_PRIVATE"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPOSE = HERE / "RFX" / "compose.yaml"
TEMPLATE = HERE / "nrue.uicc.conf.template"
CONF_DIR = HERE / "conf"
CONF_FILES = (
    "gnb-cucp.sa.e1-ho-n2.conf",
    "gnb-cuup.sa.f1.conf",
    "gnb-du.sa.band78.106prb.rfsim.conf",
    "neighbour-config.conf",
)
UE_FILES = ("nrue1.uicc.conf", "nrue2.uicc.conf")
ENV_FILE = "fixture.env"
RUNNER_PRIVATE = Path(os.environ.get("EBAR_PRIVATE") or Path.home() / "ebar-private")
RUNNER_MANIFEST = "subscriber.json"
RUNNER_UICC_DIR = Path("uicc_pair") / "configs" / "uicc"
RUNNER_UE_FILES = ("ue001.conf", "ue002.conf")
MCC = "208"
MNC = "99"
DEFAULT_IMAGE = "ebar-ran"
DEFAULT_CAPTURE_IMAGE = "nicolaka/netshoot:v0.14"

# ${NAME} or ${NAME:-default} or ${NAME-default}; "$${" is an escaped dollar.
VARIABLE = re.compile(r"(?<!\$)\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?-)([^}]*))?\}")
PLACEHOLDER = re.compile(r"__[A-Z]+__")


def compose_variables(path: Path) -> dict[str, str | None]:
    """Variables used in the compose file, mapped to their default (None = required)."""
    found: dict[str, str | None] = {}
    for match in VARIABLE.finditer(path.read_text(encoding="utf-8")):
        name, default = match.group(1), match.group(3)
        if name not in found or default is None:
            found[name] = default
    return found


def new_subscribers(count: int) -> list[dict[str, str]]:
    """Distinct random subscribers in the PLMN that the AMF and the gNBs serve."""
    subscribers: list[dict[str, str]] = []
    seen: set[str] = set()
    while len(subscribers) < count:
        imsi = MCC + MNC + f"{secrets.randbelow(10 ** 10):010d}"
        key = secrets.token_hex(16)
        opc = secrets.token_hex(16)
        values = {imsi, key, opc}
        if len(values) != 3 or values & seen:
            continue
        seen |= values
        subscribers.append({"IMSI": imsi, "KEY": key, "OPC": opc})
    return subscribers


def render(template: str, values: dict[str, str]) -> str:
    text = template
    for name, value in values.items():
        token = f"__{name}__"
        if text.count(token) != 1:
            raise SystemExit(f"{TEMPLATE.name}: {token} must appear exactly once")
        text = text.replace(token, value)
    if PLACEHOLDER.search(text):
        raise SystemExit(f"{TEMPLATE.name}: unreplaced placeholder left")
    return text


def write_private(path: Path, text: str) -> None:
    """Create a new file with mode 0600; fail if it already exists."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        if hasattr(os, "fchmod"):
            os.fchmod(handle.fileno(), 0o600)
        handle.write(text)


def env_line(name: str, value: str) -> str:
    if "'" in value or "\n" in value or "\r" in value:
        raise SystemExit(f"unsupported character in the value of {name}")
    return f"{name}='{value}'\n"


def write_runner_private(root: Path) -> int:
    """Subscriber files of the driver (../lib/ebar_paths.py)."""
    root = root.expanduser().resolve()
    repo = HERE.parents[2]
    if root == repo or repo in root.parents:
        raise SystemExit(f"{root} is inside the repository; keep the private files outside it")
    uicc = root / RUNNER_UICC_DIR
    paths = [root / RUNNER_MANIFEST] + [uicc / name for name in RUNNER_UE_FILES]
    existing = [str(path) for path in paths if path.exists()]
    if existing:
        raise SystemExit("refusing to overwrite existing private files: " + ", ".join(existing))
    for directory in (root, root / "uicc_pair", root / "uicc_pair" / "configs", uicc):
        if not directory.is_dir():
            directory.mkdir(mode=0o700, parents=True)
            directory.chmod(0o700)
    template = TEMPLATE.read_text(encoding="utf-8")
    subscribers = new_subscribers(len(RUNNER_UE_FILES))
    for name, subscriber in zip(RUNNER_UE_FILES, subscribers):
        write_private(uicc / name, render(template, subscriber))
    first = {"imsi": subscribers[0]["IMSI"], "key": subscribers[0]["KEY"], "opc": subscribers[0]["OPC"]}
    write_private(root / RUNNER_MANIFEST, json.dumps({"subscribers": [first]}) + "\n")
    loose = [path.name for path in paths if path.stat().st_mode & 0o077]
    if loose:
        print("warning: this filesystem does not keep mode 0600 for " + ", ".join(loose)
              + "; use a directory on a Linux filesystem", file=sys.stderr)
    print(f"Wrote {RUNNER_MANIFEST} and {RUNNER_UICC_DIR.as_posix()}/{', '.join(RUNNER_UE_FILES)} "
          f"under {root} (values not printed).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", default=DEFAULT_IMAGE,
                        help=f"RAN image for the OAI services (default {DEFAULT_IMAGE})")
    parser.add_argument("--capture-image", default=DEFAULT_CAPTURE_IMAGE,
                        help=f"image of the optional capture services (default {DEFAULT_CAPTURE_IMAGE})")
    parser.add_argument("--local-dir", type=Path, default=HERE / ".local",
                        help="output directory for the private files (default fixture/.local)")
    parser.add_argument("--trial-dir", type=Path, default=None,
                        help="run directory mounted as XN_TRIAL_DIR (default <local-dir>/trial)")
    parser.add_argument("--compose", type=Path, default=COMPOSE,
                        help="compose file whose variables are set (default fixture/RFX/compose.yaml)")
    parser.add_argument("--check", action="store_true",
                        help="only check that this script sets every compose variable; write nothing")
    parser.add_argument("--runner-private", type=Path, nargs="?", const=RUNNER_PRIVATE, default=None,
                        metavar="DIR",
                        help="write the subscriber files of the driver into DIR instead "
                             f"(default {RUNNER_PRIVATE})")
    args = parser.parse_args(argv)

    local = args.local_dir.expanduser().resolve()
    trial = (args.trial_dir.expanduser().resolve() if args.trial_dir else local / "trial")
    ue_paths = [local / name for name in UE_FILES]
    env_path = local / ENV_FILE

    env = {
        "XN_OAI_IMAGE": args.image,
        "XN_CAPTURE_IMAGE": args.capture_image,
        "XN_OAI_CONF_DIR": str(CONF_DIR),
        "XN_UICC_CONFIG": str(ue_paths[0]),
        "XN_UICC2_CONFIG": str(ue_paths[1]),
        "XN_TRIAL_DIR": str(trial),
        # The target CU-CP accepts the test path-switch command only with this
        # 64-character lower-case hex token.
        "XN_PHASE_A0_RUN_ID": secrets.token_hex(32),
    }

    compose = args.compose.expanduser().resolve()
    used = compose_variables(compose)
    missing = sorted(name for name, default in used.items() if default is None and name not in env)
    if missing:
        raise SystemExit(f"{compose.name} uses variables this script does not set: " + ", ".join(missing))
    if args.check:
        for name in sorted(used):
            default = used[name]
            print(f"{name}: " + ("required" if default is None else f"default {default}")
                  + (", set" if name in env else ", not set (compose default used)"))
        unset = sorted(set(used) - set(env))
        if unset:
            print(f"OK: all {len(used) - len(unset)} required or image variables are set by configure.py; "
                  f"{len(unset)} optional variables keep their compose defaults")
        else:
            print(f"OK: all {len(used)} compose variables are set by configure.py")
        return 0

    if os.name != "posix":
        raise SystemExit("run configure.py on Linux; the paths become Docker bind-mount sources")
    if args.runner_private is not None:
        return write_runner_private(args.runner_private)
    absent = [name for name in CONF_FILES if not (CONF_DIR / name).is_file()]
    if absent:
        raise SystemExit("missing OAI configuration files in conf/: " + ", ".join(absent))
    existing = [str(path) for path in (*ue_paths, env_path) if path.exists()]
    if existing:
        raise SystemExit("refusing to overwrite existing private files: " + ", ".join(existing))

    local.mkdir(mode=0o700, parents=True, exist_ok=True)
    local.chmod(0o700)
    template = TEMPLATE.read_text(encoding="utf-8")
    for path, subscriber in zip(ue_paths, new_subscribers(len(ue_paths))):
        write_private(path, render(template, subscriber))
    (trial / "gate_input").mkdir(mode=0o755, parents=True, exist_ok=True)
    write_private(env_path, "".join(env_line(name, value) for name, value in env.items()))

    loose = [path.name for path in (*ue_paths, env_path) if path.stat().st_mode & 0o077]
    if loose:
        print("warning: this filesystem does not keep mode 0600 for " + ", ".join(loose)
              + "; keep the directory private or use --local-dir on a Linux filesystem",
              file=sys.stderr)
    print(f"Wrote {', '.join(UE_FILES)} and {ENV_FILE} under {local} (values not printed).")
    print(f"Run directory: {trial}")
    print(f"Use: docker compose --env-file {env_path} -f {compose} config --quiet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
