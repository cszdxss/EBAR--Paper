#!/bin/bash
# Build the image ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} (build and run dependencies of OCUDU and the OAI UE).
B="$(cd "$(dirname "$0")" && pwd)"
W=${EBAR_S2_ROOT:?set EBAR_S2_ROOT}
mkdir -p $W/logs
cp $B/Dockerfile.build $W/Dockerfile.build
cd $W/src
docker pull ubuntu:24.04
nice -n 10 docker build -f $W/Dockerfile.build -t ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} . > $W/logs/build_image.log 2>&1
echo "exit=$?"
docker images ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} --format '{{.ID}} {{.Size}}'
