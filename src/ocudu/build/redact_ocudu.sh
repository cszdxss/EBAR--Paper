#!/bin/bash
# Replaces the key values in OCUDU's debug lines by <redacted> in the ocudu-mc worktree (part of ocudu-ebar-mc.patch).
cd ${EBAR_S2_ROOT}/src/ocudu-mc
FILES=$(grep -rlE 'K_(int|enc): \{\}|32, "K_gnb"' lib include apps --include=*.cpp --include=*.h | grep -v '^lib/asn1')
for f in $FILES; do
  sed -i -E '/K_(int|enc): \{\}/ s/\{\}", *[A-Za-z0-9_.>-]+\)/<redacted>")/' "$f"
  sed -i -E 's/debug\((.*), 32, "K_gnb"\)/debug("K_gnb <redacted>")/' "$f"
done
echo "remaining:"
grep -rnE 'K_(int|enc): \{\}|32, "K_gnb"|Key: \{\}|K_gNB: \{\}' lib include apps --include=*.cpp --include=*.h | grep -v '^lib/asn1'
git diff --stat | tail -3
