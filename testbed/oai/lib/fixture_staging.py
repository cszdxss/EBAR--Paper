#!/usr/bin/env python3
"""Staging of the compose fixture for one run, and the location of the UE configuration generator."""
from pathlib import Path
import filecmp
import shutil
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import testbed_env as env              # noqa: E402

SUPPORT_SCRIPT = env.SCRIPTS / "ue_config_fixture.py"


def stage_fixture(compose_path, exec_root):
    """Copy the fixture directory into the execution scratch (a native Linux path) and compare each copy with its
    source. Returns the staged compose file and the names of the staged files.

    The sidecar files are bind-mounted by relative path, so the directory has to be self-contained.
    """
    compose_path = Path(compose_path)
    staged_dir = Path(exec_root) / "fixture" / compose_path.parent.name
    staged_dir.mkdir(parents=True, exist_ok=True)
    names = []
    for path in sorted(compose_path.parent.iterdir()):
        if not path.is_file():
            continue
        destination = staged_dir / path.name
        shutil.copyfile(path, destination)
        if path.name.endswith(".sh"):
            destination.chmod(0o755)
        if not filecmp.cmp(path, destination, shallow=False):
            raise env.TrialError(f"staging corrupted {path.name}")
        names.append(path.name)
    return staged_dir / compose_path.name, names
