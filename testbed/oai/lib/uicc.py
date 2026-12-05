#!/usr/bin/env python3
"""Parsing of private UE (UICC) configuration files and redaction of their key values."""

from __future__ import annotations

import re
from pathlib import Path


UICC_FIELD = {
    name: re.compile(rf"^[ \t]*{name}[ \t]*=[ \t]*\"?([^\";\s]+)", re.MULTILINE)
    for name in ("imsi", "key", "opc")
}
HEX32 = re.compile(r"^[0-9a-fA-F]{32}$")
IMSI = re.compile(r"^[0-9]{14,15}$")


def parse_uicc_text(text: str) -> dict[str, str]:
    record: dict[str, str] = {}
    for name, pattern in UICC_FIELD.items():
        match = pattern.search(text)
        if match is None:
            raise ValueError(f"UICC is missing {name}")
        record[name] = match.group(1)
    if not IMSI.fullmatch(record["imsi"]):
        raise ValueError("UICC IMSI is malformed")
    if not HEX32.fullmatch(record["key"]) or not HEX32.fullmatch(record["opc"]):
        raise ValueError("UICC K/OPc must be 128-bit hexadecimal values")
    return record


def load_private_uicc(directory: Path, n: int) -> list[dict[str, str]]:
    paths = sorted(directory.glob("ue[0-9][0-9][0-9].conf"))
    expected = [directory / f"ue{index:03d}.conf" for index in range(1, n + 1)]
    if paths != expected:
        raise ValueError(f"expected exactly {n} consecutively named private UICC files")
    records: list[dict[str, str]] = []
    for path in paths:
        if path.stat().st_mode & 0o077:
            raise ValueError(f"private UICC permissions must be 0600: {path.name}")
        records.append(parse_uicc_text(path.read_text(encoding="utf-8")))
    for field in ("imsi", "key", "opc"):
        if len({record[field].lower() for record in records}) != n:
            raise ValueError(f"all {field} values must be unique")
    return records


def redact_sensitive(text: str, records: list[dict[str, str]], run_id: str = "") -> tuple[str, int]:
    tokens = [record[field] for record in records for field in ("key", "opc")]
    if run_id:
        tokens.append(run_id)
    hits = 0
    for token in sorted(set(tokens), key=len, reverse=True):
        if not token:
            continue
        pattern = re.compile(re.escape(token), re.IGNORECASE)
        text, count = pattern.subn("[REDACTED_SECURITY_VALUE]", text)
        hits += count
    return text, hits
