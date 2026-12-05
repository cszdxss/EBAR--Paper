#!/bin/bash
# Build the image ${EBAR_S2_CORE_IMAGE:-second-stack-core:latest} (Open5GS v2.7.6 from source; the subscriber is added at container start).
B="$(cd "$(dirname "$0")" && pwd)"
W=${EBAR_S2_ROOT:?set EBAR_S2_ROOT}
mkdir -p $W/open5gs_ctx $W/logs
cp $W/src/ocudu/docker/open5gs/open5gs-5gc.yml $W/src/ocudu/docker/open5gs/add_users.py $W/src/ocudu/docker/open5gs/setup_tun.py $W/open5gs_ctx/
cp $B/Dockerfile.core $B/mc_entrypoint.sh $W/open5gs_ctx/
sed -i 's/\r$//' $W/open5gs_ctx/mc_entrypoint.sh; chmod +x $W/open5gs_ctx/mc_entrypoint.sh
docker pull ubuntu:22.04
cd $W/open5gs_ctx && nice -n 10 docker build -f Dockerfile.core -t ${EBAR_S2_CORE_IMAGE:-second-stack-core:latest} . > $W/logs/build-open5gs.log 2>&1
echo "exit=$?"; tail -3 $W/logs/build-open5gs.log
docker images ${EBAR_S2_CORE_IMAGE:-second-stack-core:latest} --format '{{.ID}} {{.Size}}'
