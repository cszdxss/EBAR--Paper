"""Output directory and account-code access of the failure-entry benchmark."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oai_core  # noqa: E402,F401


def out_dir(study, create=True):
    d = Path(os.environ.get('EBAR_HOST_WORK', '/tmp/ebar_host_tests')) / 'work' / study
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d
