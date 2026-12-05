#!/bin/bash
# Everything from scratch: sources and patches, ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest}, binaries, ${EBAR_S2_CORE_IMAGE:-second-stack-core:latest}; then pull mongo:7.0.
# Run it while no measurement is in progress (the compilation loads all cores).
set -u
B="$(cd "$(dirname "$0")" && pwd)"
: "${EBAR_S2_ROOT:?set EBAR_S2_ROOT}"
bash $B/01_clone.sh
docker image inspect ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} >/dev/null 2>&1 || bash $B/02_build_image.sh
bash $B/05_build_ocudu_and_5gc.sh mc
docker pull mongo:7.0
ls $EBAR_S2_ROOT/build/ocudu-mc/apps/cu/ocu $EBAR_S2_ROOT/build/ocudu-mc/apps/du/odu $EBAR_S2_ROOT/build/ocudu-mc/apps/gnb/gnb $EBAR_S2_ROOT/build/oai-mc/nr-uesoftmodem
