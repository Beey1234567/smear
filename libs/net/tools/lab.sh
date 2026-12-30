#!/bin/bash
# A small network inside one machine: a name space "bbsrv" that holds the servers, with a delay on its way out.
# Usage: lab.sh up FILES_DIR WORK_DIR [DELAY_MS] [RATE]   e.g. lab.sh up media work 20 100mbit
#        lab.sh delay DELAY_MS [RATE]
#        lab.sh down WORK_DIR
# nginx serves FILES_DIR at http://10.77.0.1:8080/ and https://media.test:8443/ (10.77.0.1), with a certificate
# from an authority made here for the test: WORK_DIR/ca.pem.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
shape() {
  sudo ip netns exec bbsrv tc qdisc del dev bbs root 2>/dev/null || true
  if [ -n "${2:-}" ]; then
    sudo ip netns exec bbsrv tc qdisc add dev bbs root netem delay "${1}ms" rate "$2" limit 200000
  elif [ "$1" != 0 ]; then
    sudo ip netns exec bbsrv tc qdisc add dev bbs root netem delay "${1}ms" limit 200000
  fi
}
case $1 in
up)
  files=$(realpath "$2"); mkdir -p "$3"; work=$(realpath "$3")
  sudo ip netns add bbsrv
  sudo ip link add bbc type veth peer name bbs
  sudo ip link set bbs netns bbsrv
  sudo ip addr add 10.77.0.2/24 dev bbc
  sudo ip link set bbc up
  # Where a firewall is on, the servers may still call back here.
  sudo ufw allow in on bbc from 10.77.0.1 >/dev/null 2>&1 || true
  sudo ip netns exec bbsrv ip addr add 10.77.0.1/24 dev bbs
  sudo ip netns exec bbsrv ip link set bbs up
  sudo ip netns exec bbsrv ip link set lo up
  shape "${4:-20}" "${5:-}"
  grep -q media.test /etc/hosts || echo "10.77.0.1 media.test other.test" | sudo tee -a /etc/hosts >/dev/null
  [ -f "$work/ca.pem" ] || "$here/certs.sh" "$work"
  mkdir -p "$work/tmp" "$work/logs"
  sed -e "s|@FILES@|$files|g" -e "s|@WORK@|$work|g" -e "s|@USER@|$(id -un)|g" "$here/nginx.conf" > "$work/nginx.conf"
  sudo ip netns exec bbsrv nginx -c "$work/nginx.conf" -p "$work"
  ;;
delay) shape "$2" "${3:-}" ;;
down)
  work=$(realpath "$2")
  sudo ip netns exec bbsrv nginx -c "$work/nginx.conf" -p "$work" -s stop || true
  sudo ip netns del bbsrv
  ;;
esac
