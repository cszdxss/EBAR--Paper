#!/bin/bash
# Runs the explorations after build.sh, one after the other.
#
#   bash run.sh [all | GROUP... | LABEL...]      (default all)
#
# Groups (rule rows: every rule of the evaluated build on, the environment of the configuration; control rows: one
# rule, correction or check removed, named by what they remove):
#   account           the account core with moves and re-planning, healthy and faulty environments, profiles S and R
#   off               configurations with re-planning switched off (label suffix _off)
#   selfcheck         the self-check build (the serialization round-trips on every state reached)
#   replan            removal arms of re-planning (RA*), margin 0 (RM0) and the commit after a gap (GAP*)
#   arms              removal arms of the account core's rules and of the move rule
#   window            configurations with a re-establishment window (RE)
#   window_controls   the same with re-planning off (_off) or with a removal (REA1, REA2, REA3)
#   xn                the outgoing Xn handover that takes the refresh over (XT)
#   xn_controls       its controls (XTA), and F05, F05s, F06 with the takeover off (_noxn)
#   collect           the collection of a refresh that failed before authorization and the second offer (CO)
#   collect_controls  its controls (COA, and CO*_off with the collection off)
#   e1rs              the E1 evidence module, the release table, the handover target-context table
# A LABEL selects one run, e.g. `bash run.sh RN01 F04 RA2_c1n XT01 E1_nb1_dup2 PT_age0_h4`.
#
# Environment: WORK, the build directory of build.sh (default ./build); OUT, where results/ and traces/ are written
# (default: this directory).
#
# Each explore_room line gives the search, the store bound in MB and the program:
#   bfs   breadth-first search; a violation gets a shortest trace;
#   lay1  time-layered search (--layered 1), two time layers in memory;
#   lay2  time-layered search (--layered 2), one time layer in memory, the next one read from a file in /tmp.
# The store bound (--max-mb) bounds the bytes of the stored states; the per-state records come on top (a search
# with a 10,000 MB store needs about 12 GB of memory).  A time-layered search writes the parent of every state to
# /tmp (10 bytes per state), so that a violation gets a trace.  The bound decides the outcome only for the rows that
# stop at it (README.md lists them); for every other row it only has to be large enough.
# Appends the RESULT line of each run, its ROOMB, ROOM and LAYERS or LEVELS lines to results/RESULTS.txt (`all`
# starts it afresh) and writes traces/<label>.trace; then `python3 tabulate.py` writes the tables.
set -u
W=$(cd "$(dirname "$0")" && pwd)
S=$(cd "${WORK:-$W/build}" && pwd)
B=$S/bin
O=$(mkdir -p "${OUT:-$W}" && cd "${OUT:-$W}" && pwd)
R=$O/results; T=$O/traces
mkdir -p $R $T
what=${*:-all}
[ "$what" = all ] && rm -f $R/RESULTS.txt
sel() { # group label: true if this run is selected
  [ "$what" = all ] && return 0
  local x; for x in $what; do [ "$x" = "$1" -o "$x" = "$2" ] && return 0; done; return 1
}
x() { # group search bound program label options...
  local g=$1 mode=$2 mb=$3 p=$4 label=$5; shift 5
  sel $g $label || return 0
  local lay=""; [ $mode = lay1 ] && lay="--layered 1"; [ $mode = lay2 ] && lay="--layered 2"
  ( cd /tmp && $B/$p --label $label $lay --max-mb $mb --max-states 1200000000 --trace $T/$label.trace "$@" ) \
    | grep -E '^(RESULT|ROOM|LAYERS|LEVELS)' | tee -a $R/RESULTS.txt
}
other() { # group label program args...
  local g=$1 name=$2; shift 2
  sel $g $name || return 0
  ( ulimit -v 6400000; "$@" > $T/$name.trace )
  head -1 $T/$name.trace | tee -a $R/RESULTS.txt
}


# --- the account with moves and re-planning: RN healthy, RF faulty, R profile R, B healthy, F faulty, MV the UE's own move; F12 has isolation, reopening and retirement off; P01 drives the account module alone
x account lay1 3100 explore_room RN01 --room 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room RN01d --room 1 --ues 2 --K 1 --rides 1 --offer-max 1 --due-list 2,3,4 --complete 1 --b2 1
x account lay1 3100 explore_room RN02 --room 1 --ues 2 --K 1 --rides 3 --offer-max 1 --complete 1 --b2 1 --b1 1
x account lay1 3100 explore_room RN03 --room 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room RN04 --room 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN05 --room 1 --moves 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN06 --room 1 --moves 1 --ues 2 --K 1 --rides 0 --offer-max 1 --due-list 2,3,4 --complete 1 --b2 1
x account lay1 3100 explore_room RN07 --room 1 --ues 2 --K 2 --rides 1 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room RN08 --room 1 --ues 2 --ord 1 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN09 --room 1 --moves 1 --mv-max 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN10 --room 1 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN11 --room 1 --ues 3 --ord 1 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay2 14000 explore_room RN12 --room 1 --moves 1 --mv-max 1 --ues 3 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room RN13 --room 1 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RN14 --room 1 --ues 1 --ord 2 --K 1 --rides 0 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room RN15 --room 1 --ues 2 --ord 2 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room RF01 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x account lay1 3100 explore_room RF02 --room 1 --ues 2 --K 1 --fault 2 --rides 1 --dup 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RF03 --room 1 --ues 2 --K 2 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RF04 --room 1 --ues 1 --ord 1 --K 1 --fault 0x10 --rides 1 --dup 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room RF05 --room 1 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room RF06 --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room RF07 --room 1 --moves 1 --mv-max 1 --ues 2 --K 2 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room RF08 --room 1 --ues 1 --ord 2 --K 1 --fault 0x10 --rides 0 --dup 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room R05 --room 1 --profile R --ues 2 --K 1 --rides 0 --offer-max 0 --due-list 50,900,1700 --complete 1 --b2 1
x account lay1 3100 explore_room R06 --room 1 --profile R --ues 1 --ord 1 --K 1 --rides 1 --offer-max 0 --due-list 50,900 --complete 1 --b2 1
x account lay1 3100 explore_room R07 --room 1 --profile R --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --due-list 50,900 --b2 1
x account lay2 10000 explore_room B03 --room 1 --ues 2 --refreshes 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay2 3100 explore_room B03s --room 1 --ues 2 --refreshes 2 --K 1 --rides 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room B03t --room 1 --ues 2 --refreshes 2 --K 1 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room B04 --room 1 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room B05s --room 1 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room B05t --room 1 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x account lay1 3100 explore_room B06 --room 1 --ues 3 --ord 1 --K 2 --rides 0 --offer-max 1 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room B07 --room 1 --ues 4 --K 2 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room B08 --room 1 --ues 4 --K 3 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room B08s --room 1 --ues 4 --K 3 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay2 3100 explore_room F01 --room 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 2 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room F01s --room 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room F02 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x account lay2 14000 explore_room F04 --room 1 --ues 3 --K 2 --fault 1 --rides 0 --dup 2 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room F05 --room 1 --ues 2 --K 1 --fault 3 --rides 2 --dup 2 --offer-max 0 --dues 2 --b2 1 --b1 1
x account lay1 3100 explore_room F05s --room 1 --ues 2 --K 1 --fault 3 --rides 2 --dup 1 --offer-max 0 --dues 2 --b2 1 --b1 1
x account lay1 3100 explore_room F06 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1 --b1 1
x account lay1 3100 explore_room F07 --room 1 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 2 --offer-max 1 --dues 3 --b2 1
x account lay1 3100 explore_room F08 --room 1 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 2 --offer-max 0 --dues 3 --b2 1
x account lay1 3100 explore_room F09 --room 1 --ues 3 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room F09s --room 1 --ues 3 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x account lay2 14000 explore_room F10 --room 1 --ues 4 --K 3 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room F10s --room 1 --ues 4 --K 3 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x account lay2 10000 explore_room F11 --room 1 --ues 2 --refreshes 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room F11s --room 1 --ues 2 --refreshes 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x account lay1 3100 explore_room F12 --room 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 3 --iso 0 --resume 0 --retire 0 --b2 1
x account lay1 3100 explore_room R01 --room 1 --profile R --ues 2 --K 1 --rides 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room R01t --room 1 --profile R --ues 2 --K 1 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay1 3100 explore_room R02t --room 1 --profile R --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x account lay1 3100 explore_room R03t --room 1 --profile R --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room R04t --room 1 --profile R --ues 1 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x account lay1 3100 explore_room P01 --room 1 --ues 1 --refreshes 2 --K 1 --rides 0 --offer-max 0 --dupmat 1 --b2 1
x account lay1 3100 explore_room MV00d --room 1 --moves 1 --ues 1 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x account lay1 3100 explore_room MV01 --room 1 --moves 1 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room MV02 --room 1 --moves 1 --ues 1 --K 2 --rides 1 --offer-max 1 --complete 1 --b2 1
x account lay1 3100 explore_room MV03 --room 1 --moves 1 --ues 1 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 1 --dues 3 --b2 1
x account lay1 3100 explore_room MV04 --room 1 --moves 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x account lay2 10000 explore_room MV05 --room 1 --moves 1 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 2 --offer-max 1 --dues 3 --b2 1
x account lay1 3100 explore_room MV06 --room 1 --moves 1 --ues 1 --refreshes 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room MV07b --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay2 10000 explore_room MV08 --room 1 --moves 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay1 3100 explore_room MV08s --room 1 --moves 1 --mv-max 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x account lay2 10000 explore_room MV09 --room 1 --moves 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 2 --b2 1
x account lay2 10000 explore_room MV10 --room 1 --moves 1 --ues 2 --K 2 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x account lay2 10000 explore_room MV11 --room 1 --moves 1 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room MV11s --room 1 --moves 1 --mv-max 1 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x account lay2 10000 explore_room MV12 --room 1 --moves 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x account lay1 3100 explore_room MV12s --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 3 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x account lay1 3100 explore_room MVB2f --room 1 --moves 1 --ues 1 --K 2 --fault 1 --rides 0 --dup 1 --offer-max 1 --b2 1

# --- configurations with re-planning switched off
x off lay1 3100 explore_room RN01_off --room 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x off lay1 3100 explore_room RN01d_off --room 0 --ues 2 --K 1 --rides 1 --offer-max 1 --due-list 2,3,4 --complete 1 --b2 1
x off lay1 3100 explore_room RN02_off --room 0 --ues 2 --K 1 --rides 3 --offer-max 1 --complete 1 --b2 1 --b1 1
x off lay1 3100 explore_room RN03_off --room 0 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x off lay1 3100 explore_room RN04_off --room 0 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN05_off --room 0 --moves 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN06_off --room 0 --moves 1 --ues 2 --K 1 --rides 0 --offer-max 1 --due-list 2,3,4 --complete 1 --b2 1
x off lay1 3100 explore_room RN07_off --room 0 --ues 2 --K 2 --rides 1 --offer-max 1 --complete 1 --b2 1
x off lay1 3100 explore_room RN08_off --room 0 --ues 2 --ord 1 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN09_off --room 0 --moves 1 --mv-max 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN10_off --room 0 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN11_off --room 0 --ues 3 --ord 1 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x off lay2 3100 explore_room RN12_off --room 0 --moves 1 --mv-max 1 --ues 3 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x off lay1 3100 explore_room RN13_off --room 0 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RN14_off --room 0 --ues 1 --ord 2 --K 1 --rides 0 --offer-max 1 --complete 1 --b2 1
x off lay1 3100 explore_room RN15_off --room 0 --ues 2 --ord 2 --K 2 --rides 0 --offer-max 0 --dues 2 --complete 1 --b2 1
x off lay1 3100 explore_room RF01_off --room 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x off lay1 3100 explore_room RF02_off --room 0 --ues 2 --K 1 --fault 2 --rides 1 --dup 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RF03_off --room 0 --ues 2 --K 2 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RF04_off --room 0 --ues 1 --ord 1 --K 1 --fault 0x10 --rides 1 --dup 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room RF05_off --room 0 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x off lay1 3100 explore_room RF06_off --room 0 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x off lay1 3100 explore_room RF07_off --room 0 --moves 1 --mv-max 1 --ues 2 --K 2 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --complete 1 --b2 1
x off lay1 3100 explore_room RF08_off --room 0 --ues 1 --ord 2 --K 1 --fault 0x10 --rides 0 --dup 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x off lay1 3100 explore_room R05_off --room 0 --profile R --ues 2 --K 1 --rides 0 --offer-max 0 --due-list 50,900,1700 --complete 1 --b2 1
x off lay1 3100 explore_room R06_off --room 0 --profile R --ues 1 --ord 1 --K 1 --rides 1 --offer-max 0 --due-list 50,900 --complete 1 --b2 1
x off lay1 3100 explore_room R07_off --room 0 --profile R --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --due-list 50,900 --b2 1
x off lay1 3100 explore_room F07_off --room 0 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 2 --offer-max 1 --dues 3 --b2 1
x off lay1 3100 explore_room MV11s_off --room 0 --moves 1 --mv-max 1 --ues 2 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1

# --- self-check build
x selfcheck lay1 3100 explore_room_selfcheck SC1 --room 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x selfcheck lay1 3100 explore_room_selfcheck SC2 --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x selfcheck lay1 3100 explore_room_selfcheck SC3 --reest 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x selfcheck lay1 3100 explore_room_selfcheck SC4 --b2 1 --reoffer 1 --refreshes 2 --hold 1 --room 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1

# --- removal arms of re-planning on the configurations c1-c14 (suffix n: the invariants of re-planning not checked, --checks 0x1fff), margin 0, the commit after a gap
x replan bfs 3100 explore_room GAPa2_c1n --room 1 --room-arm GAPa --room-gap 2 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa2_c4n --room 1 --room-arm GAPa --room-gap 2 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room GAPa2_c7n --room 1 --room-arm GAPa --room-gap 2 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa3_c1n --room 1 --room-arm GAPa --room-gap 3 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa3_c4n --room 1 --room-arm GAPa --room-gap 3 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room GAPa3_c7n --room 1 --room-arm GAPa --room-gap 3 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa4_c1n --room 1 --room-arm GAPa --room-gap 4 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa4_c4n --room 1 --room-arm GAPa --room-gap 4 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room GAPa4_c7n --room 1 --room-arm GAPa --room-gap 4 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c1 --room 1 --room-arm GAPa --room-gap 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c1n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c2 --room 1 --room-arm GAPa --room-gap 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c2n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c3 --room 1 --room-arm GAPa --room-gap 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c3n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c4 --room 1 --room-arm GAPa --room-gap 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room GAPa_c4n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room GAPa_c6 --room 1 --room-arm GAPa --room-gap 1 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c6n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c7 --room 1 --room-arm GAPa --room-gap 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room GAPa_c7n --room 1 --room-arm GAPa --room-gap 1 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room GAPb_c1 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan lay1 3100 explore_room GAPb_c2 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan lay1 3100 explore_room GAPb_c3 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room GAPb_c4 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan lay1 3100 explore_room GAPb_c6 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room GAPb_c7 --room 1 --room-arm GAPb --room-gap 1 --room-gapchk 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c1 --room 1 --room-arm RA1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan lay2 3100 explore_room_RA1 RA1_c10 --room 1 --room-arm RA1 --ues 3 --K 2 --rides 1 --offer-max 1 --dues 2 --complete 1 --b2 1
x replan lay2 3100 explore_room_RA1 RA1_c10n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 1 --dues 2 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c11 --room 1 --room-arm RA1 --ues 2 --ord 1 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c11n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --ord 1 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c12 --room 1 --room-arm RA1 --ues 3 --ord 1 --K 2 --rides 0 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c12n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --ord 1 --K 2 --rides 0 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c13 --room 1 --room-arm RA1 --ues 2 --ord 2 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c13n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --ord 2 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c14 --room 1 --room-arm RA1 --ues 3 --K 2 --C 1 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c14n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --K 2 --C 1 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c1n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c2 --room 1 --room-arm RA1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c2n --room 1 --room-arm RA1 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c3 --room 1 --room-arm RA1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c3n --room 1 --room-arm RA1 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c4 --room 1 --room-arm RA1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c4n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c5 --room 1 --room-arm RA1 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c5n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c6 --room 1 --room-arm RA1 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c6n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c7 --room 1 --room-arm RA1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c7n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c8 --room 1 --room-arm RA1 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1 RA1_c8n --room 1 --room-arm RA1 --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan lay2 3100 explore_room_RA1 RA1_c9 --room 1 --room-arm RA1 --ues 3 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan lay2 3100 explore_room_RA1 RA1_c9n --room 1 --room-arm RA1 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan lay2 3100 explore_room RA1base_c10 --room 1 --ues 3 --K 2 --rides 1 --offer-max 1 --dues 2 --complete 1 --b2 1
x replan bfs 3100 explore_room RA1base_c11 --room 1 --ues 2 --ord 1 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room RA1base_c12 --room 1 --ues 3 --ord 1 --K 2 --rides 0 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room RA1base_c13 --room 1 --ues 2 --ord 2 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room RA1base_c14 --room 1 --ues 3 --K 2 --C 1 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan lay2 3100 explore_room RA1base_c9 --room 1 --ues 3 --K 2 --rides 1 --offer-max 0 --due-list 2,3,4 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c1 --room 1 --room-arm RA1f --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c1n --room 1 --room-arm RA1f --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c2 --room 1 --room-arm RA1f --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c2n --room 1 --room-arm RA1f --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c3 --room 1 --room-arm RA1f --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c3n --room 1 --room-arm RA1f --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c4 --room 1 --room-arm RA1f --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c4n --room 1 --room-arm RA1f --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c5 --room 1 --room-arm RA1f --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c5n --room 1 --room-arm RA1f --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c6 --room 1 --room-arm RA1f --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c6n --room 1 --room-arm RA1f --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c7 --room 1 --room-arm RA1f --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c7n --room 1 --room-arm RA1f --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c8 --room 1 --room-arm RA1f --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA1f RA1f_c8n --room 1 --room-arm RA1f --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c1 --room 1 --room-arm RA2 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c1n --room 1 --room-arm RA2 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c2 --room 1 --room-arm RA2 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c2n --room 1 --room-arm RA2 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c3 --room 1 --room-arm RA2 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c3n --room 1 --room-arm RA2 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c4 --room 1 --room-arm RA2 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c4n --room 1 --room-arm RA2 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c5 --room 1 --room-arm RA2 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c5n --room 1 --room-arm RA2 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c6 --room 1 --room-arm RA2 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c6n --room 1 --room-arm RA2 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c7 --room 1 --room-arm RA2 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c7n --room 1 --room-arm RA2 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c8 --room 1 --room-arm RA2 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA2 RA2_c8n --room 1 --room-arm RA2 --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c1 --room 1 --room-arm RA3 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c1n --room 1 --room-arm RA3 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c2 --room 1 --room-arm RA3 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c2n --room 1 --room-arm RA3 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c3 --room 1 --room-arm RA3 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c3n --room 1 --room-arm RA3 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c4 --room 1 --room-arm RA3 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c4n --room 1 --room-arm RA3 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c5 --room 1 --room-arm RA3 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c5n --room 1 --room-arm RA3 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c6 --room 1 --room-arm RA3 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c6n --room 1 --room-arm RA3 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c7 --room 1 --room-arm RA3 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c7n --room 1 --room-arm RA3 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c8 --room 1 --room-arm RA3 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA3 RA3_c8n --room 1 --room-arm RA3 --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c1 --room 1 --room-arm RA4 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c1n --room 1 --room-arm RA4 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c2 --room 1 --room-arm RA4 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c2n --room 1 --room-arm RA4 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c3 --room 1 --room-arm RA4 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c3n --room 1 --room-arm RA4 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c4 --room 1 --room-arm RA4 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c4n --room 1 --room-arm RA4 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c5 --room 1 --room-arm RA4 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c5n --room 1 --room-arm RA4 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c6 --room 1 --room-arm RA4 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c6n --room 1 --room-arm RA4 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c7 --room 1 --room-arm RA4 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c7n --room 1 --room-arm RA4 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c8 --room 1 --room-arm RA4 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4 RA4_c8n --room 1 --room-arm RA4 --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c1 --room 1 --room-arm RA4b --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c1n --room 1 --room-arm RA4b --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c2 --room 1 --room-arm RA4b --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c2n --room 1 --room-arm RA4b --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c3 --room 1 --room-arm RA4b --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c3n --room 1 --room-arm RA4b --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c4 --room 1 --room-arm RA4b --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c4n --room 1 --room-arm RA4b --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c5 --room 1 --room-arm RA4b --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c5n --room 1 --room-arm RA4b --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c6 --room 1 --room-arm RA4b --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c6n --room 1 --room-arm RA4b --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c7 --room 1 --room-arm RA4b --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c7n --room 1 --room-arm RA4b --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c8 --room 1 --room-arm RA4b --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA4b RA4b_c8n --room 1 --room-arm RA4b --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c1 --room 1 --room-arm RA5 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c1n --room 1 --room-arm RA5 --checks 0x1fff --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c2 --room 1 --room-arm RA5 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c2n --room 1 --room-arm RA5 --checks 0x1fff --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c3 --room 1 --room-arm RA5 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c3n --room 1 --room-arm RA5 --checks 0x1fff --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c4 --room 1 --room-arm RA5 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c4n --room 1 --room-arm RA5 --checks 0x1fff --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c5 --room 1 --room-arm RA5 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c5n --room 1 --room-arm RA5 --checks 0x1fff --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c6 --room 1 --room-arm RA5 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c6n --room 1 --room-arm RA5 --checks 0x1fff --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c7 --room 1 --room-arm RA5 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c7n --room 1 --room-arm RA5 --checks 0x1fff --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c8 --room 1 --room-arm RA5 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan bfs 3100 explore_room_RA5 RA5_c8n --room 1 --room-arm RA5 --checks 0x1fff --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c1 --room 1 --room-margin 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c2 --room 1 --room-margin 0 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c3 --room 1 --room-margin 0 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c4 --room 1 --room-margin 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x replan lay1 3100 explore_room RM0_c5 --room 1 --room-margin 0 --ues 3 --K 2 --rides 1 --offer-max 0 --dues 1 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c6 --room 1 --room-margin 0 --ues 3 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c7 --room 1 --room-margin 0 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x replan lay1 3100 explore_room RM0_c8 --room 1 --room-margin 0 --ues 2 --K 1 --C 1 --rides 1 --offer-max 1 --dues 3 --complete 1 --b2 1

# --- removal arms of the account core's rules (explore_room_<arm>, built by make_arms.py) and of the move rule (--mv-arm 1: a move admitted without the envelope condition; --mv-arm 2: the dedicated refresh started while the move is pending)
x arms bfs 3100 explore_room_A1 A1 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x arms bfs 3100 explore_room_A1 A1nf --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --checks 0xffef --b2 1
x arms bfs 3100 explore_room_A1c A1c --room 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x arms bfs 3100 explore_room_A1c A1cnf --room 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --checks 0xffef --b2 1
x arms bfs 3100 explore_room_N1 N1 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x arms bfs 3100 explore_room_N1 N1bs --room 1 --ues 3 --K 2 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 1 --b2 1
x arms bfs 3100 explore_room_A2 A2 --room 1 --ues 2 --K 1 --rides 0 --dup 2 --offer-max 0 --dues 3 --b2 1
x arms bfs 3100 explore_room_A3 A3 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 2 --offer-max 0 --dues 3 --b2 1
x arms bfs 3100 explore_room X1 --room 1 --ues 2 --K 2 --fault 1 --rides 0 --offer-max 0 --dues 3 --iso 0 --resume 0 --retire 0 --complete 1 --b2 1
x arms bfs 3100 explore_room_X2 X2 --room 1 --ues 2 --K 2 --fault 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x arms bfs 3100 explore_room_PTO PTO --room 1 --ues 1 --ord 1 --K 1 --fault 0x10 --rides 0 --offer-max 1 --dues 3 --b2 1
x arms bfs 3100 explore_room_PTO PTOnf --room 1 --ues 1 --ord 1 --K 1 --fault 0x10 --rides 0 --offer-max 1 --dues 3 --checks 0xffef --b2 1
x arms bfs 3100 explore_room_N2 N2 --room 1 --ues 2 --ord 1 --K 1 --fault 0x11 --rides 0 --offer-max 0 --dues 3 --b2 1
x arms bfs 3100 explore_room_N2 N2b --room 1 --ues 3 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x arms bfs 3100 explore_room_N2 N2bs --room 1 --ues 3 --ord 1 --K 2 --fault 0x11 --rides 0 --dup 1 --offer-max 0 --dues 1 --b2 1
x arms bfs 3100 explore_room MVA1 --room 1 --moves 1 --mv-arm 1 --ues 1 --K 2 --rides 0 --offer-max 1 --complete 1 --b2 1
x arms lay1 3100 explore_room MVA1k1 --room 1 --moves 1 --mv-arm 1 --ues 1 --K 1 --rides 0 --offer-max 1 --complete 1 --b2 1
x arms lay1 3100 explore_room MVA2 --room 1 --moves 1 --mv-arm 2 --ues 1 --K 2 --rides 0 --offer-max 1 --complete 1 --b2 1
x arms lay1 3100 explore_room MVA2k1 --room 1 --moves 1 --mv-arm 2 --ues 1 --K 1 --rides 0 --offer-max 1 --complete 1 --b2 1
x arms bfs 3100 explore_room MVA2f --room 1 --moves 1 --mv-arm 2 --ues 1 --K 2 --fault 1 --rides 0 --dup 1 --offer-max 1 --b2 1
x arms lay1 3100 explore_room MVA2fk1 --room 1 --moves 1 --mv-arm 2 --ues 1 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 1 --b2 1

# --- configurations with a re-establishment window (--reest 1)
x window lay1 3100 explore_room RE01 --reest 1 --room 1 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window lay1 3100 explore_room RE02 --reest 1 --room 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window lay1 3100 explore_room RE03 --reest 1 --room 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window lay1 3100 explore_room RE04 --reest 1 --room 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window lay1 3100 explore_room RE05 --reest 1 --room 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window lay1 3100 explore_room RE06 --reest 1 --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x window lay1 3100 explore_room RE07 --reest 1 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x window lay2 10000 explore_room RE08 --reest 1 --room 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x window lay1 3100 explore_room RE09 --reest 1 --room 1 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 1 --dues 3 --b2 1
x window lay2 14000 explore_room RE10 --reest 1 --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x window lay1 3100 explore_room RE11 --reest 1 --room 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --rwait-max 3 --b2 1
x window lay1 3100 explore_room RE12 --reest 1 --room 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --rs-max 2 --rwait-max 2 --b2 1

# --- the same with re-planning off, without the qualification check at the issue (REA1, --issue-check 0), with a pending re-establishment not blocking the issue (REA2, --re-noblock 1), or both (REA3)
x window_controls lay1 3100 explore_room RE01_off --reest 1 --room 0 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE02_off --reest 1 --room 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE03_off --reest 1 --room 0 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE04_off --reest 1 --room 0 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE05_off --reest 1 --room 0 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE06_off --reest 1 --room 0 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls lay1 3100 explore_room RE07_off --reest 1 --room 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x window_controls lay2 3100 explore_room RE08_off --reest 1 --room 0 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls lay1 3100 explore_room RE09_off --reest 1 --room 0 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 1 --dues 3 --b2 1
x window_controls lay1 3100 explore_room RE10_off --reest 1 --room 0 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls lay1 3100 explore_room RE11_off --reest 1 --room 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --rwait-max 3 --b2 1
x window_controls lay1 3100 explore_room RE12_off --reest 1 --room 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --rs-max 2 --rwait-max 2 --b2 1
x window_controls bfs 3100 explore_room REA1_01 --reest 1 --room 1 --issue-check 0 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_02 --reest 1 --room 1 --issue-check 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_03 --reest 1 --room 1 --issue-check 0 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_04 --reest 1 --room 1 --issue-check 0 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_05 --reest 1 --room 1 --issue-check 0 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_06 --reest 1 --room 1 --issue-check 0 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA1_07 --reest 1 --room 1 --issue-check 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x window_controls bfs 3100 explore_room REA1_08 --reest 1 --room 1 --issue-check 0 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls bfs 3100 explore_room REA1_09 --reest 1 --room 1 --issue-check 0 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 1 --dues 3 --b2 1
x window_controls lay2 3100 explore_room REA1_10 --reest 1 --room 1 --issue-check 0 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls lay1 3100 explore_room REA1_11 --reest 1 --room 1 --issue-check 0 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --rwait-max 3 --b2 1
x window_controls lay1 3100 explore_room REA1_12 --reest 1 --room 1 --issue-check 0 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --rs-max 2 --rwait-max 2 --b2 1
x window_controls bfs 3100 explore_room REA2_01 --reest 1 --room 1 --re-noblock 1 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_02 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_03 --reest 1 --room 1 --re-noblock 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_04 --reest 1 --room 1 --re-noblock 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_05 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_06 --reest 1 --room 1 --re-noblock 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA2_07 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x window_controls lay2 3100 explore_room REA2_08 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls bfs 3100 explore_room REA2_09 --reest 1 --room 1 --re-noblock 1 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 1 --dues 3 --b2 1
x window_controls lay1 3100 explore_room REA2_10 --reest 1 --room 1 --re-noblock 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls bfs 3100 explore_room REA2_11 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --rwait-max 3 --b2 1
x window_controls lay2 3100 explore_room REA2_12 --reest 1 --room 1 --re-noblock 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --rs-max 2 --rwait-max 2 --b2 1
x window_controls bfs 3100 explore_room REA3_01 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_02 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_03 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 1 --ord 1 --K 1 --rides 1 --offer-max 1 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_04 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --ord 1 --K 1 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_05 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 2 --rides 1 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_06 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --moves 1 --mv-max 1 --ues 2 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1 --b2 1
x window_controls bfs 3100 explore_room REA3_07 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --b2 1
x window_controls bfs 3100 explore_room REA3_08 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 1 --fault 3 --rides 1 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls bfs 3100 explore_room REA3_09 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 1 --ord 1 --K 1 --fault 0x11 --rides 1 --dup 1 --offer-max 1 --dues 3 --b2 1
x window_controls bfs 3100 explore_room REA3_10 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 2 --b2 1
x window_controls bfs 3100 explore_room REA3_11 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3 --rwait-max 3 --b2 1
x window_controls bfs 3100 explore_room REA3_12 --reest 1 --room 1 --issue-check 0 --re-noblock 1 --ues 2 --K 1 --rides 1 --offer-max 1 --complete 1 --rs-max 2 --rwait-max 2 --b2 1

# --- the outgoing Xn handover that takes the refresh over (--b1 1); --late-tick 1 and 2 let the tick run one or two steps late
x xn lay1 3100 explore_room XT01 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay2 10000 explore_room XT03 --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 3 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay1 3100 explore_room XT04 --b1 1 --room 1 --ues 2 --K 2 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay1 3100 explore_room XT05 --b1 1 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn lay1 3100 explore_room XT06 --b1 1 --room 1 --moves 1 --mv-max 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 2 --b2 1
x xn lay2 10000 explore_room XT07 --b1 1 --room 1 --reest 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 2 --b2 1
x xn bfs 3100 explore_room XT08 --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn bfs 3100 explore_room XT09 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 3 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn bfs 3100 explore_room XT10 --b1 1 --room 1 --moves 1 --mv-max 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn bfs 3100 explore_room XT11 --reest 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn bfs 3100 explore_room XT12 --late-tick 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn bfs 3100 explore_room XT13 --late-tick 1 --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay1 3100 explore_room XT14 --late-tick 2 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay1 3100 explore_room XT15 --late-tick 2 --checks 0x3bfffff --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn lay1 3100 explore_room XT16 --late-tick 2 --checks 0x3bfffff --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1

# --- its controls: --b1-arm, the REARMnoadm core, the --fN-fix switches (0: that correction off; --present 1: every one off), and the takeover switched off (no --b1) in F05, F05s, F06 (_noxn)
x xn_controls bfs 3100 explore_room XTA10 --f5-fix 0 --reest 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA11 --f13-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA12 --f7-fix 0 --late-tick 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA12b --f7-fix 0 --late-tick 1 --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA13 --present 1 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA1_01 --b1 1 --b1-arm 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA1_02 --b1 1 --b1-arm 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA1_05 --b1 1 --b1-arm 1 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn_controls bfs 3100 explore_room XTA2_01 --b1 1 --b1-arm 2 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA2_02 --b1 1 --b1-arm 2 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA2_05 --b1 1 --b1-arm 2 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn_controls bfs 3100 explore_room XTA3_01 --b1 1 --b1-arm 3 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA3_02 --b1 1 --b1-arm 3 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA3_05 --b1 1 --b1-arm 3 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn_controls bfs 3100 explore_room_REARMnoadm XTA4_01 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room_REARMnoadm XTA4_02 --b1 1 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room_REARMnoadm XTA4_05 --b1 1 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn_controls bfs 3100 explore_room XTA5_01 --b1 1 --b1-arm 5 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls lay2 10000 explore_room XTA5_02 --b1 1 --b1-arm 5 --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA5_05 --b1 1 --b1-arm 5 --room 1 --ues 2 --K 1 --rides 2 --offer-max 1 --complete 1 --b2 1
x xn_controls bfs 3100 explore_room XTA6 --f1-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA7 --f2-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA7f --f2-fix 2 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 3 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA7m --f2-fix 2 --b1 1 --room 1 --moves 1 --mv-max 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA8 --f9-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA9 --f4-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3 --b2 1
x xn_controls bfs 3100 explore_room XTA9c --f4-fix 0 --b1 1 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x xn_controls bfs 3100 explore_room F05_noxn --room 1 --ues 2 --K 1 --fault 3 --rides 2 --dup 2 --offer-max 0 --dues 2 --b2 1
x xn_controls bfs 3100 explore_room F05s_noxn --room 1 --ues 2 --K 1 --fault 3 --rides 2 --dup 1 --offer-max 0 --dues 2 --b2 1
x xn_controls bfs 3100 explore_room F06_noxn --room 1 --ues 2 --K 1 --fault 1 --rides 2 --dup 2 --offer-max 0 --dues 3 --b2 1

# --- the collection of a refresh that failed before authorization and the second offer on its NH (--b2 1 --reoffer 1)
x collect lay1 3100 explore_room CO01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect lay1 3100 explore_room CO02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect lay1 3100 explore_room CO03 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 2 --complete 1
x collect lay1 3100 explore_room CO04 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 1
x collect lay1 3100 explore_room CO05 --b2 1 --reoffer 1 --room 1 --refreshes 2 --reest 1 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect lay2 10000 explore_room CO06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect bfs 3100 explore_room CO07 --b2 1 --room 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 3

# --- its controls: the collection clause's arms (COL* cores), --reoffer-arm 1, the --fN-fix switches, the collection off (--b2 0)
x collect_controls lay1 3100 explore_room CO01_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls lay1 3100 explore_room CO02_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls lay1 3100 explore_room CO03_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 2 --K 1 --rides 1 --offer-max 0 --dues 2 --complete 1
x collect_controls lay1 3100 explore_room CO04_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 1
x collect_controls lay1 3100 explore_room CO05_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --reest 1 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls lay1 3100 explore_room CO06_off --b2 0 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLauth COA1_01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room_COLauth COA1_02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLauth COA1_06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLheld COA2_01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room_COLheld COA2_02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLheld COA2_06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLrel COA3_01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room_COLrel COA3_02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLrel COA3_06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLconf COA4_01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room_COLconf COA4_02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLconf COA4_06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLtest COA5_01 --b2 1 --reoffer 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room_COLtest COA5_02 --b2 1 --reoffer 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room_COLtest COA5_06 --b2 1 --reoffer 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room COA6_01 --b2 1 --reoffer 1 --reoffer-arm 1 --room 1 --refreshes 2 --hold 1 --ues 1 --K 1 --rides 0 --offer-max 0 --dues 3 --complete 1
x collect_controls bfs 3100 explore_room COA6_02 --b2 1 --reoffer 1 --reoffer-arm 1 --room 1 --refreshes 2 --ues 1 --K 1 --fault 1 --rides 1 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room COA6_06 --b2 1 --reoffer 1 --reoffer-arm 1 --room 1 --refreshes 2 --b1 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room COA7 --f12-fix 0 --b1 1 --b2 1 --reoffer 1 --refreshes 2 --room 1 --ues 1 --K 1 --fault 1 --rides 2 --dup 1 --offer-max 0 --dues 3
x collect_controls bfs 3100 explore_room COA8 --f3-fix 0 --b2 1 --room 1 --ues 2 --K 1 --fault 1 --rides 0 --dup 1 --offer-max 0 --dues 3

# --- E1 evidence: 1 to 3 DRBs, duplicate scope 0, 1, 2
for nb in 1 2 3; do for d in 0 1 2; do other e1rs E1_nb${nb}_dup${d} $B/e1_explore $nb $d 40000000; done; done
# release table: no ageing (max age 0, the default of the build) and ageing (2); answers ordered per DU id (1) or
# arbitrarily delayed (0); two commands exhaustively, three bounded at 14 million states; no duplicates; RS4 stops
# the search
for a in 0 2; do for o in 1 0; do
  other e1rs RS_age${a}_ord${o}_cmds2 $B/rs_explore $a 2 0 30000000 $o 1
  other e1rs RS_age${a}_ord${o}_cmds3 $B/rs_explore $a 3 0 14000000 $o 1
done; done
other e1rs RS_age0_cmds3_latedup $B/rs_explore 0 3 1 14000000 1 0   # late duplicate Completes allowed (not on SCTP)
# target-context table: ageing 0/2, horizon 4 and 6; removal rows: the target recorded only when its setup is answered
for a in 0 2; do for h in 4 6; do other e1rs PT_age${a}_h${h} $B/pt_explore $a $h; done; done
other e1rs PT_removal_nopending $B/pt_explore 0 4 1
other e1rs PT_removal_nopending_pt1 $B/pt_explore 0 4 1 1
echo done
