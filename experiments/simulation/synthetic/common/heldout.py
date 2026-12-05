"""Paths shared by the held-out study scripts.

HELDOUT      experiments/simulation/synthetic/ (stored inputs and results; never written by a rerun)
EXECUTOR     common/executor/: the synthetic executor, bridge and trace generator
out_dir(s)   where a rerun of study s writes: $EBAR_HELDOUT_OUT/<s>, default <s>/rerun/
core_dir(s)  the account code, copied from ../../account_code by common/oai_core.py into <out_dir(s)>/core/
"""
import json
import os
import sys
from pathlib import Path

HELDOUT = Path(__file__).resolve().parents[1]
EXECUTOR = HELDOUT / 'common' / 'executor'
sys.path.insert(0, str(HELDOUT / 'common'))
import oai_core  # noqa: E402

_cores = {}


def out_dir(study, create=True):
    base = os.environ.get('EBAR_HELDOUT_OUT')
    d = (Path(base) / study) if base else (HELDOUT / study / 'rerun')
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


def core_dir(study):
    """Copy the account code once per process into <out_dir(study)>/core/."""
    if study not in _cores:
        _cores[study] = oai_core.materialize(out_dir(study) / 'core')
    return _cores[study]


def load_plan(study):
    """study_plan.json: seeds, plan and the recorded metadata that the analysis steps print."""
    return json.loads((HELDOUT / study / 'study_plan.json').read_text())
