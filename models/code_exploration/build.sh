#!/bin/bash
# Builds the explorers from the module sources of the patched OpenAirInterface tree.
#
#   bash build.sh
#
# Environment:
#   OAI_TREE  the patched tree (default: ../../src/oai/tree, where src/oai/apply.sh puts it)
#   EBAR_PKG  the package root, for experiments/host_tests/harness/mutate.py (default: ../..)
#   WORK      build directory (default: ./build)
#
# Copies the module files into WORK/src and builds:
#   explore_room             the account core with moves and re-planning, unmodified modules
#   explore_room_XRB         the same with the Xn rollback compiled in (configuration F06)
#   explore_room_selfcheck   the same with the serialization checked on every state reached
#   explore_room_<arm>       one per removal arm: arms of the account core (make_arms.py, arms.json), of
#                            re-planning (make_room_arms.py, arms_room.json) and of the collection clause and the
#                            re-arm's admission check (make_collect_arms.py, arms_collect.json)
#   explore_room_COLtest     the account core compiled with its own test arm of the collection clause
#   e1_explore, rs_explore, pt_explore, and a coverage build of each of the four explorers.
# Writes arms.json, arms_room.json and arms_collect.json next to this script.  Reads the tree and the package, writes only WORK and the
# two json files.
set -eu
W=$(cd "$(dirname "$0")" && pwd)
TREE=${OAI_TREE:-$W/../../src/oai/tree}
PKG=${EBAR_PKG:-$W/../..}
S=${WORK:-$W/build}
NR=$TREE/openair2/RRC/NR
[ -f $NR/nr_ebar_room.c ] || { echo "no patched tree at $TREE (set OAI_TREE)" >&2; exit 2; }
mkdir -p $S/src $S/bin
S=$(cd $S && pwd)
for f in nr_ebar_deadline.c nr_ebar_deadline.h nr_ebar_room.c nr_ebar_room.h nr_ebar_sc_exchange.h \
         nr_ebar_deadline_rollback_gate.h nr_ebar_e1_evidence.c nr_ebar_e1_evidence.h nr_ebar_release_state.h; do
  cp $NR/$f $S/src/
done
cp $W/explore_room.c $W/e1_explore.c $W/rs_explore.c $W/pt_explore.c $W/make_arms.py $W/make_room_arms.py \
   $W/make_collect_arms.py $S/
python3 $S/make_arms.py $S/src $S/arms $PKG/experiments/host_tests/harness/mutate.py > /dev/null
python3 $S/make_room_arms.py $S/src $S/arms_room > /dev/null
cp $S/arms/arms.json $W/arms.json
cp $S/arms_room/arms_room.json $W/arms_room.json
python3 $S/make_collect_arms.py $S/src $S/arms_collect > /dev/null
cp $S/arms_collect/arms_collect.json $W/arms_collect.json

# -DEBAR_PARTB: the harness serializes the core's collection field, and --b1 / --b2 are available
CFLAGS="-std=gnu11 -O2 -g -Wall -Wno-unused-function -DEBAR_PARTB"
gcc $CFLAGS -I$S/src -o $S/bin/explore_room $S/explore_room.c $S/src/nr_ebar_deadline.c $S/src/nr_ebar_room.c
gcc $CFLAGS -DSELFCHECK -I$S/src -o $S/bin/explore_room_selfcheck $S/explore_room.c $S/src/nr_ebar_deadline.c \
    $S/src/nr_ebar_room.c
gcc $CFLAGS -DEBAR_PARTB_TEST_ARMS -I$S/src -o $S/bin/explore_room_COLtest $S/explore_room.c $S/src/nr_ebar_deadline.c \
    $S/src/nr_ebar_room.c
# arms of the account core: one copy of the core per arm (base and XRB are the unmodified core)
for d in $S/arms/*/; do
  arm=$(basename $d)
  [ $arm = base ] && continue
  macros=$(python3 -c "import json;print(' '.join(json.load(open('$S/arms/arms.json'))['$arm']['macros']))")
  gcc $CFLAGS $macros -I$d -I$S/src -o $S/bin/explore_room_$arm $S/explore_room.c $d/nr_ebar_deadline.c \
      $S/src/nr_ebar_room.c
done
# arms of re-planning: one copy of the module per arm
for d in $S/arms_room/*/; do
  arm=$(basename $d)
  gcc $CFLAGS -I$S/src -o $S/bin/explore_room_$arm $S/explore_room.c $S/src/nr_ebar_deadline.c $d/nr_ebar_room.c
done
# arms of the collection clause and of the re-arm's admission check: one copy of the core per arm
for d in $S/arms_collect/*/; do
  arm=$(basename $d)
  gcc $CFLAGS -I$S/src -o $S/bin/explore_room_$arm $S/explore_room.c $d/nr_ebar_deadline.c $S/src/nr_ebar_room.c
done

# E1 evidence, release table, target-context table
CF="-std=gnu11 -O2 -g -Wall"
gcc $CF -I$S/src -o $S/bin/e1_explore $S/e1_explore.c $S/src/nr_ebar_e1_evidence.c
gcc $CF -I$S/src -o $S/bin/rs_explore $S/rs_explore.c
gcc $CF -I$S/src -o $S/bin/pt_explore $S/pt_explore.c $S/src/nr_ebar_deadline.c

# coverage builds of the unmodified modules (gcov); the account core with the Xn rollback compiled in, so that its
# lines can be reached.  Each is compiled inside its own directory with relative names, so that the .gcov files
# carry no absolute paths.
mkdir -p $S/cov $S/cov_e1 $S/cov_rs $S/cov_pt
cp $S/src/nr_ebar_deadline.c $S/src/nr_ebar_room.c $S/src/*.h $S/explore_room.c $S/cov/
cp $S/src/nr_ebar_e1_evidence.c $S/src/nr_ebar_e1_evidence.h $S/e1_explore.c $S/cov_e1/
cp $S/src/nr_ebar_release_state.h $S/rs_explore.c $S/cov_rs/
cp $S/src/nr_ebar_release_state.h $S/src/nr_ebar_deadline.h $S/src/nr_ebar_deadline.c $S/pt_explore.c $S/cov_pt/
( cd $S/cov && gcc -std=gnu11 -O0 --coverage -DOAI_EBAR_XN_ROLLBACK -DEBAR_PARTB -I. -o explore_room_cov explore_room.c \
    nr_ebar_deadline.c nr_ebar_room.c )
( cd $S/cov_e1 && gcc -std=gnu11 -O0 --coverage -I. -o e1_explore_cov e1_explore.c nr_ebar_e1_evidence.c )
( cd $S/cov_rs && gcc -std=gnu11 -O0 --coverage -I. -o rs_explore_cov rs_explore.c )
( cd $S/cov_pt && gcc -std=gnu11 -O0 --coverage -I. -o pt_explore_cov pt_explore.c nr_ebar_deadline.c )
echo "built in $S"
