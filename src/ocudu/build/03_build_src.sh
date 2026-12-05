#!/bin/bash
# Build OCUDU (ocu, odu, gnb) and the OAI nrUE inside ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} into $EBAR_S2_ROOT/build.
#   03_build_src.sh [ocudu|oai|all] [buildtag]     buildtag "mc" builds the patched worktrees ocudu-mc / oai-mc
W=${EBAR_S2_ROOT:?set EBAR_S2_ROOT}
WHAT=${1:-all}; TAG=${2:-mc}
mkdir -p $W/build $W/logs
if [ "$WHAT" = ocudu ] || [ "$WHAT" = all ]; then
  echo "OCUDU build start"
  docker run --rm --name s2-build-ocudu -v $W/src/$( [ $TAG = up ] && echo ocudu || echo ocudu-$TAG ):/src/ocudu -v $W/build:/build ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} bash -c "
    mkdir -p /build/ocudu-$TAG && cd /build/ocudu-$TAG &&
    cmake /src/ocudu -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DENABLE_UHD=OFF -DENABLE_DPDK=OFF -DENABLE_ZEROMQ=ON -DENABLE_WERROR=OFF -DMARCH=native -DENABLE_PLUGINS=OFF >/build/cmake-ocudu-$TAG.log 2>&1 &&
    nice -n 10 ninja -j6 ocu odu gnb" > $W/logs/build-ocudu-$TAG.log 2>&1
  echo "OCUDU exit=$?"; tail -3 $W/logs/build-ocudu-$TAG.log
fi
if [ "$WHAT" = oai ] || [ "$WHAT" = all ]; then
  echo "OAI build start"
  docker run --rm --name s2-build-oai -v $W/src/$( [ $TAG = up ] && echo oai || echo oai-$TAG ):/src/oai -v $W/build:/build ${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest} bash -c "
    mkdir -p /build/oai-$TAG && cd /build/oai-$TAG &&
    cmake /src/oai -GNinja -DCMAKE_BUILD_TYPE=RelWithDebInfo -DOAI_ZMQ=ON >/build/cmake-oai-$TAG.log 2>&1 &&
    nice -n 10 ninja -j6 nr-uesoftmodem oai_zmqdevif ldpc params_libconfig" > $W/logs/build-oai-$TAG.log 2>&1
  echo "OAI exit=$?"; tail -3 $W/logs/build-oai-$TAG.log
fi
