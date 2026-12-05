#!/usr/bin/env python3
"""Private UICC records for the second UE.

`private_records(plan_path, n)` reads `ue001.conf` ... `ue00N.conf` (mode 0600) from the `configs/uicc` directory
next to the given plan file.
"""

from __future__ import annotations

from pathlib import Path

from uicc import load_private_uicc


def private_records(plan_path: Path, n: int) -> list[dict[str, str]]:
    return load_private_uicc(plan_path.parent / "configs" / "uicc", n)
