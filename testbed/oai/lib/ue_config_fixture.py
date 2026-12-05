#!/usr/bin/env python3
"""Write a private nr-UE configuration (mode 0600) from a one-subscriber private manifest (mode 0600).

    python3 ue_config_fixture.py fixture --manifest SUBSCRIBER_JSON --output UE_CONF

The driver runs it through ue_frontends.materialize_ue_config().
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
from pathlib import Path


HEX32 = re.compile(r"^[0-9a-fA-F]{32}$")
IMSI = re.compile(r"^[0-9]{15}$")


def atomic_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.unlink()
    except FileNotFoundError:
        pass
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def fixture(args: argparse.Namespace) -> int:
    source = args.manifest.resolve()
    if stat.S_IMODE(source.stat().st_mode) != 0o600:
        raise ValueError("private subscriber manifest must have exact mode 0600")
    raw = json.loads(source.read_text(encoding="utf-8"))
    records = raw.get("subscribers") if isinstance(raw, dict) else None
    if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
        raise ValueError("private subscriber manifest must contain exactly one subscriber")
    record = {name: str(records[0].get(name, "")) for name in ("imsi", "key", "opc")}
    if not IMSI.fullmatch(record["imsi"]):
        raise ValueError("subscriber IMSI must be 15 decimal digits")
    if not HEX32.fullmatch(record["key"]) or not HEX32.fullmatch(record["opc"]):
        raise ValueError("subscriber K and OPc must each be 128-bit hexadecimal")
    content = f'''# Generated private input. Do not copy it anywhere else.
uicc0 = {{
  imsi = "{record["imsi"]}";
  key = "{record["key"]}";
  opc = "{record["opc"]}";
  pdu_sessions = ({{ dnn = "internet"; nssai_sst = 1; }});
}}

position0 = {{ x = 0.0; y = 0.0; z = 6377900.0; }}
thread-pool = "-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1";
rfsimulator = ({{ serveraddr = "127.0.0.1"; }});
'''
    atomic_private(args.output.resolve(), content)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("fixture")
    item.add_argument("--manifest", type=Path, required=True)
    item.add_argument("--output", type=Path, required=True)
    item.set_defaults(function=fixture)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return int(args.function(args))


if __name__ == "__main__":
    raise SystemExit(main())
