#!/usr/bin/env python3
"""Source tree of the host tests: the patched OpenAirInterface tree in EBAR_OAI (default <package>/src/oai/tree).

build_tree(name, dest) returns (tree, provenance) and ignores both arguments.
"""
import os
from pathlib import Path

PKG = Path(__file__).resolve().parents[3]


def oai_src():
    p = Path(os.environ.get("EBAR_OAI") or (PKG / "src" / "oai" / "tree")).resolve()
    if not (p / "openair2/RRC/NR/nr_ebar_deadline.c").is_file():
        raise SystemExit(f"EBAR_OAI={p} does not contain openair2/RRC/NR/nr_ebar_deadline.c (run src/oai/apply.sh first)")
    return p


def build_tree(build, dest=None):
    return oai_src(), {"build": "evaluated", "source": "EBAR_OAI"}


if __name__ == "__main__":
    print(build_tree("evaluated")[0])
