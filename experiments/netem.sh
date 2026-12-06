#!/usr/bin/env bash
# netem.sh PROJECT PROFILE [SERVICE...]: shape egress on every interface (except lo)
# of the project's containers (or only SERVICEs) from a helper that shares each
# container's network namespace, so neither sudo nor tc inside the images is needed.
# Each host delays its own egress, so a direct round trip pays the delay twice and a
# relayed one four times.
#   lan     no shaping
#   wan     25 ms ± 5 ms per egress (≈ 50 ms direct RTT, ≈ 100 ms relayed)
#   lossy   wan + 1 % loss
#   mobile  60 ms ± 20 ms + 2 % loss (used for the client only, on top of wan elsewhere)
set -euo pipefail
proj=$1 profile=$2; shift 2
case $profile in
  lan) args="" ;;
  wan) args="delay 25ms 5ms distribution normal" ;;
  lossy) args="delay 25ms 5ms distribution normal loss 1%" ;;
  mobile) args="delay 60ms 20ms distribution normal loss 2%" ;;
  ms:*) args="delay ${profile#ms:}ms 5ms distribution normal" ;;
  *) echo "unknown profile $profile" >&2; exit 2 ;;
esac
docker image inspect libr-tc >/dev/null 2>&1 ||
  printf 'FROM alpine:3.20\nRUN apk add --no-cache iproute2\n' | docker build -q -t libr-tc - >/dev/null
if [ $# -gt 0 ]; then ids=$(for s in "$@"; do docker compose -p "$proj" ps -q "$s"; done)
else ids=$(docker ps -q --filter "label=com.docker.compose.project=$proj"); fi
for c in $ids; do
  docker run --rm --net "container:$c" --cap-add NET_ADMIN libr-tc sh -c '
    for i in $(ls /sys/class/net | grep -v "^lo$"); do
      tc qdisc del dev $i root 2>/dev/null || true
      [ -z "$1" ] || tc qdisc add dev $i root netem $1
    done' _ "$args"
done
