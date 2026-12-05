#!/bin/bash
# Derived from OCUDU docker/open5gs/open5gs_entrypoint.sh: no webui, no local mongod (external MONGODB_IP).
export UE_GATEWAY_IP="${UE_IP_BASE}.1"
export UE_IP_RANGE="${UE_IP_BASE}.0/24"
export INSTALL_ARCH=x86_64-linux-gnu
envsubst < open5gs-5gc.yml.in > open5gs-5gc.yml
for IP in {2..22}; do
  ip link add name lo$IP type dummy; ip ad ad 127.0.0.$IP/24 dev lo$IP; ip link set lo$IP up
done
while ! ( nc -z $MONGODB_IP 27017 ); do echo waiting for mongodb; sleep 1; done
python3 setup_tun.py --ip_range ${UE_IP_RANGE} || exit 1
python3 add_users.py --mongodb ${MONGODB_IP} --subscriber_data ${SUBSCRIBER_DB} || exit 1
exec stdbuf -o L "$@"
