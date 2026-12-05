#!/bin/bash
# Clone the upstream repositories (source only) into $EBAR_S2_ROOT/src, check out in each the upstream commit listed in
# UPSTREAM.tsv, and make the worktrees ocudu-mc and oai-mc with the two patches applied.
set -u
B="$(cd "$(dirname "$0")" && pwd)"; P="$(dirname "$B")"
W=${EBAR_S2_ROOT:?set EBAR_S2_ROOT}
mkdir -p $W/src $W/logs
cd $W/src
field() { awk -F'\t' -v d="$1" -v c="$2" 'NR > 1 && $5 == d {print $c}' $B/UPSTREAM.tsv; }
clone() { # directory
  d=$1; url=$(field $d 1); br=$(field $d 2); when=$(field $d 3); id=$(field $d 4)
  since=$(date -u -d "@$(( $(date -d "$when" +%s) - 30 * 86400 ))" +%Y-%m-%d)
  [ -d "$d/.git" ] || git clone --branch "$br" --shallow-since="$since" "$url" "$d" || exit 1
  # the listed commit lies inside the shallow history; if not, fetch the whole branch
  git -C $d rev-parse --verify -q "$id^{commit}" >/dev/null || git -C $d fetch --unshallow origin "$br" || exit 1
  c=$(git -C $d rev-parse --verify "$id^{commit}") || { echo "$d: commit $id not found"; exit 1; }
  echo "$url $br $(git -C $d log -1 --format=%cd --date=iso "$c")" >> $W/logs/clone_record.txt
  eval "C_$d=$c"
}
clone ocudu
clone srsRAN_4G
clone oai
[ -d ocudu-mc ] || { git -C ocudu worktree add -b ebar-mc ../ocudu-mc $C_ocudu && git -C ocudu-mc apply $P/ocudu-ebar-mc.patch; }
[ -d oai-mc ] || { git -C oai worktree add -b ebar-mc ../oai-mc $C_oai && git -C oai-mc apply $P/oai-nrue-ebar-mc.patch; }
git -C ocudu-mc diff --shortstat; git -C oai-mc diff --shortstat
du -sh $W/src/*
