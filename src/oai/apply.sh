#!/bin/sh
# Fetch OpenAirInterface tag 2026.w35 and apply ebar.patch, optionally followed by one control patch.
#
#   sh apply.sh [VARIANT]
#
#   VARIANT   no-requalification | source-complete-only | deadline-15s | bookings-by-f1-id |
#             no-request-check | permit-at-timeout | cuup-original-answer   (variants/VARIANT.patch;
#             without it the tree is the evaluated build)
#   EBAR_OAI  destination, default <this directory>/tree; must not exist yet
#   OAI_URL   upstream repository, default https://gitlab.eurecom.fr/oai/openairinterface5g.git
#
# The patches stay uncommitted in a shallow clone; `git -C "$EBAR_OAI" diff` shows every change, new files included.
# Needs git and network access.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
dest=${EBAR_OAI:-$here/tree}
url=${OAI_URL:-https://gitlab.eurecom.fr/oai/openairinterface5g.git}
tag=2026.w35
variant=${1:-}

if [ -n "$variant" ] && [ ! -f "$here/variants/$variant.patch" ]; then
  echo "unknown variant '$variant'; one of:" >&2
  for p in "$here"/variants/*.patch; do echo "  $(basename "$p" .patch)" >&2; done
  exit 2
fi
if [ -e "$dest" ]; then
  echo "$dest already exists; remove it or set EBAR_OAI to another directory" >&2
  exit 2
fi

# no line-ending conversion: some files of the patch keep CRLF line endings
git -c core.autocrlf=false -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" "$url" "$dest"
git -C "$dest" config core.autocrlf false

cd "$dest"
git apply --whitespace=nowarn -p1 "$here/ebar.patch"
echo "applied ebar.patch to OpenAirInterface $tag in $dest"
if [ -n "$variant" ]; then
  git apply --whitespace=nowarn -p1 "$here/variants/$variant.patch"
  echo "applied variants/$variant.patch"
fi
# build.sh reads the variant name from here to choose the default image tag
printf '%s\n' "$variant" > .git/ebar-variant
git add -N .
git diff --shortstat
