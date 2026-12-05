"""Locations used by the test-bed code.

  EBAR_PRIVATE  subscriber material (written by ../fixture/configure.py --runner-private).  Keep it outside the
                repository, on a native Linux filesystem.  Default: ~/ebar-private
"""
import os
from pathlib import Path

LIB = Path(__file__).resolve().parent
RADIO = LIB.parent
PRIVATE = Path(os.environ.get("EBAR_PRIVATE", str(Path.home() / "ebar-private")))

# OAI gNB configuration files bind-mounted as XN_OAI_CONF_DIR
CONF_DIR = RADIO / "fixture" / "conf"
# one-subscriber manifest for UE A: {"subscribers": [{"imsi", "key", "opc"}]}, mode 0600
SUBSCRIBER_MANIFEST = PRIVATE / "subscriber.json"
# UE B is taken from <dir of this file>/configs/uicc/ue001.conf and ue002.conf (mode 0600);
# the record whose IMSI differs from UE A is used.  The file itself is not read.
UICC_PAIR_PLAN = PRIVATE / "uicc_pair" / "campaign_plan.json"
