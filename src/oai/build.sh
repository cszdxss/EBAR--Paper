#!/bin/sh
# Build the RAN image from the patched tree with the Dockerfile of this directory.
#
#   sh build.sh [TAG]      default tag: EBAR_IMAGE, else ebar-ran, or ebar-ran:<control> for a control tree
#
#   EBAR_OAI          patched tree (default <this directory>/tree, created by apply.sh)
#   BUILD_JOBS        ninja parallel jobs (default 8)
#   UBUNTU_IMAGE      base image (default ubuntu:noble)
#   NEEDED_GIT_PROXY  git proxy for the dependency downloads of the base stage
#
# A control build needs its own tree:
#   EBAR_OAI=/tmp/oai-no-request-check sh apply.sh no-request-check
#   EBAR_OAI=/tmp/oai-no-request-check sh build.sh            # image ebar-ran:no-request-check
# Needs Docker with BuildKit and network access to the Ubuntu archive and GitHub.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src=${EBAR_OAI:-$here/tree}
if [ ! -f "$src/CMakeLists.txt" ] || [ ! -f "$src/cmake_targets/build_oai" ]; then
  echo "no OpenAirInterface tree at $src; run: sh $here/apply.sh" >&2
  exit 2
fi
src=$(CDPATH= cd -- "$src" && pwd)

variant=
[ -f "$src/.git/ebar-variant" ] && variant=$(cat "$src/.git/ebar-variant")
if [ -n "$variant" ]; then default_tag=ebar-ran:$variant; build_name=$variant; else default_tag=ebar-ran; build_name=evaluated; fi
tag=${1:-${EBAR_IMAGE:-$default_tag}}

context=$(mktemp -d "${TMPDIR:-/tmp}/ebar-ran-build.XXXXXX")
trap 'rm -rf "$context"' EXIT
(cd "$src" && tar --exclude=./.git -cf - .) | (cd "$context" && tar -xf -)

set -- \
  --build-arg BUILD_JOBS="${BUILD_JOBS:-8}" \
  --build-arg UBUNTU_IMAGE="${UBUNTU_IMAGE:-ubuntu:noble}" \
  --build-arg EBAR_BUILD="$build_name"
if [ -n "${NEEDED_GIT_PROXY:-}" ]; then
  set -- "$@" --build-arg NEEDED_GIT_PROXY="$NEEDED_GIT_PROXY"
fi

DOCKER_BUILDKIT=1 docker build "$@" --target final -f "$here/Dockerfile" -t "$tag" "$context"
echo "built $tag ($build_name build) from $src"
