#!/bin/bash
# The second-stack test bed: Open5GS (mc-5gc, mc-mongo), OCUDU CU (mc-cu) and DU with two cells PCI 1, 2 (mc-du),
# optionally a second OCUDU gNB with cell PCI 3 as the Xn source (mc-gnbx), the ZMQ cell broker (mc-broker) and the
# OAI UE (mc-ue). "mc" in container, file and switch names marks the code of the second stack.
#   testbed.sh up <TAG> <switch 0|1> [dl gains, e.g. -24,-30,-12]   GNBX=1 adds the source gNB; CS1=a,b sets CORESET#1
#                                           (coreset1_rb_start=a, coreset1_l_crb=b in du.yml and gnbx.yml)
#   testbed.sh attach <TAG> [timeout s]     wait for the UE's PDU session, then echo requests every 20 ms to the UPF
#   testbed.sh cu <TAG> "<command>"         command to the CU of run TAG (e.g. "ho 1 0x4602 2 00101 7")
#   testbed.sh gnbx <TAG> "<command>"       command to the source gNB of run TAG
#   testbed.sh gain <g0,g1[,g2]>            downlink gains of the broker (dB)
#   testbed.sh down                         graceful stop (loggers flush), then remove the containers
# Binaries and sources: $EBAR_S2_ROOT/{build,src}. Working files of a run: $EBAR_STACK_ROOT/s2_work/<TAG>/ (private:
# it holds the Open5GS environment and the UE configuration with the test subscriber's values).
# Subscriber: $EBAR_S2_ROOT/subscriber.env with UE_IMSI, UE_K, UE_OPC.
HERE="$(cd "$(dirname "$0")" && pwd)"; CFG=$HERE/configs
S2=${EBAR_S2_ROOT:?set EBAR_S2_ROOT}
WORK=${EBAR_STACK_ROOT:?set EBAR_STACK_ROOT}/s2_work
NET=mc-net
IMG=${EBAR_S2_BUILD_IMAGE:-second-stack-build:latest}; CORE_IMG=${EBAR_S2_CORE_IMAGE:-second-stack-core:latest}
ALL="mc-ue mc-broker mc-gnbx mc-du mc-cu mc-5gc mc-mongo"
rundir() { [ -n "$1" ] && [ -d "$WORK/$1" ] || { echo "no run directory for tag '$1'" >&2; exit 2; }; echo "$WORK/$1"; }
case "$1" in
up)
  TAG=$2; NH=${3:?switch 0|1}; GAINS=${4:--12,-24}
  R=$WORK/$TAG; mkdir -p $R; chmod 700 $WORK $R
  cp $CFG/*.yml $CFG/zmq_cell_broker.py $R/; sed -i 's/\r$//' $R/*
  [ -f $S2/subscriber.env ] || { echo "missing $S2/subscriber.env" >&2; exit 2; }
  ( set -a; . <(tr -d '\r' < $S2/subscriber.env)
    : "${UE_IMSI:?}" "${UE_K:?}" "${UE_OPC:?}"
    umask 077
    envsubst '${UE_IMSI} ${UE_K} ${UE_OPC}' < $CFG/ue.conf.template | tr -d '\r' > $R/ue.conf
    envsubst '${UE_IMSI} ${UE_K} ${UE_OPC}' < $CFG/open5gs.env.template | tr -d '\r' > $R/open5gs.env ) || exit 2
  sed -i "s/\${DCI01}/${DCI01:-true}/; s/\${MCSTAB}/${MCSTAB:-qam256}/" $R/du.yml $R/gnbx.yml
  if [ -n "$CS1" ]; then
    for y in $R/du.yml $R/gnbx.yml; do
      awk -v a="${CS1%%,*}" -v b="${CS1##*,}" '/^      #CS1$/ {print "      coreset1_rb_start: " a; print "      coreset1_l_crb: " b; next} {print}' $y > $y.tmp && mv $y.tmp $y
    done
  fi
  : > $R/cu_cmds.txt; : > $R/gnbx_cmds.txt
  echo "$TAG switch=$NH gains=$GAINS gnbx=${GNBX:-0} cs1=${CS1:-} $(date -u +%Y-%m-%dT%H:%M:%SZ)" > $R/run_info.txt
  docker network inspect $NET >/dev/null 2>&1 || docker network create --subnet 10.77.0.0/24 $NET >/dev/null
  docker network inspect mc-f1 >/dev/null 2>&1 || docker network create --subnet 10.78.0.0/24 mc-f1 >/dev/null
  docker run -d --name mc-mongo --network $NET --ip 10.77.0.10 mongo:7.0 >/dev/null
  docker run -d --name mc-5gc --network $NET --ip 10.77.0.2 --privileged --env-file $R/open5gs.env \
     "$CORE_IMG" 5gc -c open5gs-5gc.yml >/dev/null
  for i in $(seq 1 60); do docker logs mc-5gc 2>&1 | grep -q "NGAP Server\|ngap_server\|AMF.*started\|amf.*ready" && break; sleep 2; done
  sleep 5
  COMMON="--network $NET --privileged -v $S2/src:/src:ro -v $S2/build:/build:ro -v $R:/mc -w /mc"
  CUCFG=cu.yml; CTX="tcp://10.77.0.4:2000,tcp://10.77.0.4:2010"; CRX="tcp://*:2001,tcp://*:2011"; ACT="0,1"; ULG="0,0"
  if [ -n "$GNBX" ]; then CUCFG=cu_xn.yml; CTX="$CTX,tcp://10.77.0.7:2020"; CRX="$CRX,tcp://*:2021"; ACT="0,1,2"; ULG="0,0,0"; fi
  docker run -d --name mc-cu $COMMON --ip 10.77.0.3 -e EBAR_MC_NH_INTRA_CU=$NH $IMG \
     bash -c "sleep 2; tail -n0 -F /mc/cu_cmds.txt | stdbuf -oL /build/ocudu-mc/apps/cu/ocu -c /mc/$CUCFG > /mc/cu_stdout.log 2>&1" >/dev/null
  docker network connect --ip 10.78.0.3 mc-f1 mc-cu
  sleep 4
  docker run -d --name mc-du $COMMON --ip 10.77.0.4 $IMG \
     bash -c "sleep 2; stdbuf -oL /build/ocudu-mc/apps/du/odu -c /mc/du.yml > /mc/du_stdout.log 2>&1" >/dev/null
  docker network connect --ip 10.78.0.4 mc-f1 mc-du
  sleep 4
  if [ -n "$GNBX" ]; then
    docker run -d --name mc-gnbx $COMMON --ip 10.77.0.7 $IMG \
       bash -c "tail -n0 -F /mc/gnbx_cmds.txt | stdbuf -oL /build/ocudu-mc/apps/gnb/gnb -c /mc/gnbx.yml > /mc/gnbx_stdout.log 2>&1" >/dev/null
    sleep 6
  fi
  docker run -d --name mc-broker $COMMON --ip 10.77.0.5 $IMG \
     bash -c "python3 -u /mc/zmq_cell_broker.py --cell-tx $CTX --cell-rx-bind $CRX --ue-rx-bind tcp://*:4556 --ue-tx tcp://10.77.0.6:4557 --dl-gain-db=$GAINS --ul-gain-db=$ULG --start-active $ACT > /mc/broker.log 2>&1" >/dev/null
  sleep 2
  docker run -d --name mc-ue $COMMON --ip 10.77.0.6 $IMG \
     bash -c "cd /mc && LD_LIBRARY_PATH=/build/oai-mc stdbuf -oL /build/oai-mc/nr-uesoftmodem -O /mc/ue.conf --log_config.global_log_options level,nocolor,time > /mc/ue_stdout.log 2>&1" >/dev/null
  n=$(docker ps --filter name=^mc- --format '{{.Names}}' | wc -l)
  echo "up: $n containers running"
  [ "$n" -eq $([ -n "$GNBX" ] && echo 7 || echo 6) ]
  ;;
attach)
  R=$(rundir "$2") || exit 2; TO=${3:-180}
  for i in $(seq 1 $((TO / 2))); do
    IP=$(docker exec mc-ue ip -4 -o addr show oaitun_ue1 2>/dev/null | awk '{print $4}')
    [ -n "$IP" ] && break; sleep 2
  done
  [ -z "$IP" ] && { echo "no PDU session after ${TO} s"; exit 1; }
  echo "PDU session up after about $((2 * (i - 1))) s"
  docker exec -d mc-ue bash -c "ping -D -i 0.02 -I oaitun_ue1 10.45.0.1 > /mc/ping.log 2>&1"
  sleep 3
  grep -q "bytes from" $R/ping.log 2>/dev/null || { echo "no echo reply"; exit 1; }
  echo "echo replies received"
  ;;
cu)
  R=$(rundir "$2") || exit 2; echo "$3" >> $R/cu_cmds.txt; echo "to CU ($2): $3" ;;
gnbx)
  R=$(rundir "$2") || exit 2; echo "$3" >> $R/gnbx_cmds.txt; echo "to source gNB ($2): $3" ;;
gain)
  docker exec mc-broker python3 -c "import zmq,json,sys;s=zmq.Context().socket(zmq.REQ);s.setsockopt(zmq.RCVTIMEO,5000);s.connect('tcp://127.0.0.1:5600');s.send_string(json.dumps({'dl_gain_db':[float(x) for x in sys.argv[1].split(',')]}));print(s.recv_string())" "$2" ;;
down)
  # graceful stop first so that the asynchronous OCUDU loggers flush (signals only inside these containers)
  docker exec mc-ue sh -c 'kill -INT $(pidof nr-uesoftmodem)' >/dev/null 2>&1
  for c in mc-gnbx:gnb mc-du:odu mc-cu:ocu; do
    docker exec ${c%%:*} sh -c "kill -INT \$(pidof ${c##*:})" >/dev/null 2>&1
  done
  sleep 6
  for c in $ALL; do docker rm -f $c >/dev/null 2>&1; done
  left=$(docker ps -a --format '{{.Names}}' | grep -E '^mc-(ue|broker|gnbx|du|cu|5gc|mongo)$')
  [ -z "$left" ] && echo "down" || { echo "left: $left"; exit 1; } ;;
*)
  sed -n '2,14p' "$0"; exit 2 ;;
esac
