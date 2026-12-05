# RAN image of OpenAirInterface 2026.w35 with the EBAR patch, for the RFsim test bed.
#
# The build context is the patched source tree ($EBAR_OAI, created by apply.sh); build.sh runs
#   DOCKER_BUILDKIT=1 docker build --target final -f Dockerfile -t ebar-ran <context>
# (tag ebar-ran:<control> for a tree with a control patch, or the tag given to build.sh)
# BuildKit is needed for the TARGETARCH argument of the base stage.
#
# Stages
#   ran-base   the instructions of upstream docker/Dockerfile.base.ubuntu at tag 2026.w35
#   ran-build  configures /oai-build with the CMake options of the build tree of the evaluated images and
#              builds the three softmodems and the modules loaded at run time
#   final      ran-base plus the sources in /oai-ran and the runtime files in /oai-build, the paths that the
#              test-bed compose files use, and the five switches that the evaluated images set in their ENV
#
# Build arguments
#   UBUNTU_IMAGE      base image (default ubuntu:noble, as upstream)
#   BUILD_JOBS        ninja parallel jobs (default 8)
#   NEEDED_GIT_PROXY  optional git proxy, as upstream
#   EBAR_BUILD        name written into the image label (default evaluated)

#---------------------------------------------------------------------
# Stage 1: OAI build base (upstream docker/Dockerfile.base.ubuntu)
#---------------------------------------------------------------------

ARG UBUNTU_IMAGE=ubuntu:noble
FROM ${UBUNTU_IMAGE} AS ran-base

ARG NEEDED_GIT_PROXY
ARG TARGETARCH
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Europe/Paris
ENV BUILD_UHD_FROM_SOURCE=True
ENV UHD_VERSION=4.8.0.0

#install developers pkg/repo
RUN apt-get update && \
    apt-get upgrade --yes && \
    apt-get install --yes \
       #gcc needed for build_oai
       build-essential \
       ccache \
       psmisc \
       git \
       xxd \
       libpcre2-dev \
       python3-dev \
       bison \
       flex \
       m4 \
       # libzstd-dev for ClickHouse C++ library
       libzstd-dev \
       # python3-pip for conf template generation
       python3-pip \
       wget \
       flatbuffers-compiler \
       libflatbuffers-dev \
       libnanomsg-dev \
       libzmq3-dev && \
    # --break-system-packages allows externally managed environment in pip
    pip3 install --ignore-installed pyyaml --break-system-packages

# Add "Tini - A tiny but valid init for containers", https://github.com/krallin/tini
# it will be copied into target containers, to print exit numbers and handle signals properly
ENV TINI_VERSION=v0.19.0
RUN wget https://github.com/krallin/tini/releases/download/${TINI_VERSION}/tini-${TARGETARCH} -O /tini && chmod +x /tini

ENV YQ_VERSION=v4.2.0
RUN wget https://github.com/mikefarah/yq/releases/download/${YQ_VERSION}/yq_linux_${TARGETARCH} -O /usr/local/bin/yq &&\
    chmod +x /usr/local/bin/yq

# In some network environments, GIT proxy is required
RUN /bin/bash -c "if [[ -v NEEDED_GIT_PROXY ]]; then git config --global http.proxy $NEEDED_GIT_PROXY; fi"

# Copying only the needed files to create ran-base
WORKDIR /oai-ran/cmake_targets/tools
COPY cmake_targets/tools/build_helper \
     cmake_targets/tools/uhd-4.5plus-tdd-patch.diff \
     ./

WORKDIR /oai-ran/cmake_targets
COPY cmake_targets/build_oai .

WORKDIR /oai-ran
COPY oaienv .

#run build_oai -I to get the builder image
RUN /bin/sh oaienv && \
    cd cmake_targets && \
    mkdir -p log && \
    ./build_oai -I -w USRP -w BLADERF --install-optional-packages

#---------------------------------------------------------------------
# Stage 2: configure and build the patched tree
#---------------------------------------------------------------------

FROM ran-base AS ran-build
ARG BUILD_JOBS=8
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN rm -rf /oai-ran
WORKDIR /oai-ran
COPY . /oai-ran/
RUN chmod 0755 /oai-ran/docker/scripts/*.sh

# CMake options of the build tree of the evaluated images: the four set explicitly
#   ENABLE_EBAR_PHASE_A0=ON         compiles the Phase A0 code: the Path Switch test hooks and the retention of
#                                   the {NH, NCC} of a Path Switch Request Acknowledge (OAI_EBAR_PHASE_A0_ENABLE=1
#                                   turns them on at run time)
#   ENABLE_TELNETSRV=ON, ENABLE_TESTS=ON
#   EBAR_MOD_TUPLE_QUOTA=16         F1 modification copies per source tuple (source default 4)
# and the OAI defaults for the rest, written out here:
#   ENABLE_EBAR_PHASE_B_TARGET_H1=OFF, OAI_EBAR_XN_ROLLBACK=OFF (Xn ride rollback compiled out)
#   OAI_SIMU, OAI_RF_EMULATOR, OAI_VRTSIM=ON, OAI_USRP=OFF, T_TRACER=ON
#   AVX2=ON, AVX512=OFF, GFNI=OFF    (detected on the build host of the evaluated images)
#   CMAKE_BUILD_TYPE unset           OAI then builds RelWithDebInfo (-O2 -g)
# ENABLE_TESTS makes CMake fetch googletest and google benchmark at configure time.
RUN cmake -S /oai-ran -B /oai-build -GNinja \
      -DENABLE_EBAR_PHASE_A0=ON \
      -DENABLE_EBAR_PHASE_B_TARGET_H1=OFF \
      -DOAI_EBAR_XN_ROLLBACK=OFF \
      -DEBAR_MOD_TUPLE_QUOTA=16 \
      -DENABLE_TELNETSRV=ON \
      -DENABLE_TESTS=ON \
      -DOAI_SIMU=ON \
      -DOAI_RF_EMULATOR=ON \
      -DOAI_VRTSIM=ON \
      -DOAI_USRP=OFF \
      -DT_TRACER=ON \
      -DAVX2=ON \
      -DAVX512=OFF \
      -DGFNI=OFF \
      -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

# The softmodems of the test bed and the modules they load at run time
RUN ninja -C /oai-build -j"${BUILD_JOBS}" \
      nr-softmodem nr-cuup nr-uesoftmodem \
      params_libconfig rfsimulator telnetsrv telnetsrv_ci telnetsrv_5Gue ldpc dfts

#---------------------------------------------------------------------
# Stage 3: runtime image
#---------------------------------------------------------------------

FROM ran-base AS final
ARG UBUNTU_IMAGE
ARG EBAR_BUILD=evaluated
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

COPY --from=ran-build /oai-ran /oai-ran
COPY --from=ran-build \
     /oai-build/nr-softmodem \
     /oai-build/nr-cuup \
     /oai-build/nr-uesoftmodem \
     /oai-build/CMakeCache.txt \
     /oai-build/
COPY --from=ran-build /oai-build/*.so /oai-build/

ENV LD_LIBRARY_PATH=/oai-build

RUN for binary in nr-softmodem nr-cuup nr-uesoftmodem; do \
      test -x "/oai-build/${binary}" || { echo "missing /oai-build/${binary}"; exit 1; }; \
      if ldd "/oai-build/${binary}" | grep -q 'not found'; then \
        echo "unresolved library in ${binary}"; ldd "/oai-build/${binary}"; exit 1; \
      fi; \
    done && \
    for module in libparams_libconfig.so librfsimulator.so libtelnetsrv.so libtelnetsrv_ci.so \
                  libtelnetsrv_5Gue.so libdfts.so libldpc.so; do \
      test -r "/oai-build/${module}" || { echo "missing /oai-build/${module}"; exit 1; }; \
    done && \
    test -x /oai-ran/docker/scripts/gnb_entrypoint.sh

# Switches set in the ENV of every evaluated image (each is off when unset; the code reads 1 as on).
# The account's switches, those of the Xn takeover and of the collection of failures, OAI_EBAR_RS_AGEING and the
# test switches are not set here; the test bed sets them per run (src/oai/README.md lists them).
ENV OAI_EBAR_E1_SINGLE=1 \
    OAI_EBAR_R_RELEASE_STATE=1 \
    OAI_EBAR_R_T7_FIX=1 \
    OAI_EBAR_R_SC_INSTANCE=1 \
    OAI_EBAR_R_RS_AGE_FLOOR=1

LABEL org.opencontainers.image.title="ebar-ran" \
      org.opencontainers.image.description="OpenAirInterface 2026.w35 RAN with the EBAR patch (${EBAR_BUILD}), for the RFsim test bed" \
      org.opencontainers.image.base.name="${UBUNTU_IMAGE}"

WORKDIR /oai-build
CMD ["/bin/bash"]
