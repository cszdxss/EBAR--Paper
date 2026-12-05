#!/bin/bash
# The stock OAI entrypoint prints nr-ue.conf, including K and OPc.  This
# entrypoint deliberately never prints the file or expanded argument vector.
set -euo pipefail

config_file=/opt/oai-nr-ue/etc/nr-ue.conf
[[ -r "$config_file" ]] || { printf 'NR UE private configuration is missing\n' >&2; exit 255; }

binary="${1:-/oai-build/nr-uesoftmodem}"
shift || true
args=("$binary" "$@" -O "$config_file")
if [[ -n "${USE_ADDITIONAL_OPTIONS:-}" ]]; then
  read -r -a additional <<<"$USE_ADDITIONAL_OPTIONS"
  args+=("${additional[@]}")
fi
export OAI_GDBSTACKS=1
exec "${args[@]}"
