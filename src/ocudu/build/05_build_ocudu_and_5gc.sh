#!/bin/bash
# Patched OCUDU and OAI UE binaries, then the Open5GS image.
B="$(cd "$(dirname "$0")" && pwd)"
bash $B/03_build_src.sh ocudu ${1:-mc}; bash $B/03_build_src.sh oai ${1:-mc}
bash $B/04_build_open5gs.sh
