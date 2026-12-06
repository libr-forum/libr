#!/usr/bin/env bash
# run.sh: one LIBR testbed experiment run on the real binaries.
#   MODS=4 DBS=8 PROFILE=wan N=30 READS=10 DOWN_MODS=0 CHURN="" RUN=e1-m4-wan ./run.sh
# DOWN_MODS=k stops mod1..modk before posting. CHURN="2 4 6" posts first, then stops
# that many NAT-only DB nodes cumulatively and re-fetches every post after each step.
# Results land in results/$RUN/ (bench.jsonl, trace.jsonl, check-*.jsonl, meta.json).
# SKIP_BUILD=1 reuses images.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=..
MODS=${MODS:-4} DBS=${DBS:-8} PROFILE=${PROFILE:-lan} N=${N:-30} READS=${READS:-10}
DOWN_MODS=${DOWN_MODS:-0} CHURN=${CHURN:-} RUN=${RUN:-m$MODS-d$DBS-$PROFILE}
F=$(( (MODS - 1) / 3 ))
[ $((3 * F + 1)) -eq "$MODS" ] || { echo "MODS must be 3f+1"; exit 2; }
PROJ=libr-exp OUT=out RES=results/$RUN
P="docker compose -p $PROJ --project-directory . -f $OUT/compose.json --env-file $OUT/env"

if [ -z "${SKIP_BUILD:-}" ]; then
  docker build -q -t libr-ctl -f $ROOT/core/libr/cmd/librctl/Dockerfile $ROOT/core/libr >/dev/null
  docker build -q -t libr-db -f $ROOT/core/db/Dockerfile $ROOT >/dev/null
  docker build -q -t libr-relay -f $ROOT/services/relay/Dockerfile $ROOT >/dev/null
  docker build -q -t libr-seed $ROOT/services/librserver >/dev/null
fi

docker compose -p $PROJ down -v --remove-orphans >/dev/null 2>&1 || true
rm -rf $OUT $RES && mkdir -p $OUT/keys $OUT/communities $RES
ctl() { docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/$OUT:/out" libr-ctl "$@"; }
names="founder relay-a relay-b $(seq -f 'db%g' 1 "$DBS") $(seq -f 'mod%g' 1 "$MODS")"
for n in $names; do ctl keygen -out /out/keys/$n.key -libp2p > $OUT/keys/$n.id; done
pid() { cut -d' ' -f1 $OUT/keys/$1.id; }
pub() { cut -d' ' -f2 $OUT/keys/$1.id; }
modpubs=$(for i in $(seq 1 "$MODS"); do pub mod$i; done | paste -sd,)
ctl genesis -community general -f $F -founders /out/keys/founder.key -mods "$modpubs" > $OUT/communities/general.json
python3 gen.py "$MODS" "$DBS" > $OUT/compose.json
cat > $OUT/env <<ENV
HOST_USER=$(id -u):$(id -g)
RELAY_A_KEY=$(cut -d' ' -f3 $OUT/keys/relay-a.id)
RELAY_B_KEY=$(cut -d' ' -f3 $OUT/keys/relay-b.id)
RELAYS=/dns4/relay-a/tcp/4001/p2p/$(pid relay-a),/dns4/relay-b/tcp/4001/p2p/$(pid relay-b)
BOOT=/dns4/db1/tcp/4001/p2p/$(pid db1),/dns4/db2/tcp/4001/p2p/$(pid db2)
ENV

[ -n "${KEEP:-}" ] || trap '$P down -v --remove-orphans >/dev/null 2>&1' EXIT
$P up -d seed relay-a relay-b db1 db2 >/dev/null 2>&1
sleep 3
$P up -d >/dev/null 2>&1
if [ "$PROFILE" = het ]; then
  # wan everywhere, then moderators slower in steps: mod i adds 40*((i-1)%5) ms per hop
  # on top of 25 ms (25..185 ms), like desktops on different home links.
  ./netem.sh $PROJ wan
  for i in $(seq 1 "$MODS"); do ./netem.sh $PROJ "ms:$((25 + 40 * ((i - 1) % 5)))" mod$i; done
else
  ./netem.sh $PROJ "$PROFILE"
fi
echo "[$RUN] settling"
sleep 40
for i in $(seq 1 "$DOWN_MODS"); do $P stop mod$i >/dev/null 2>&1; done

cat > $RES/meta.json <<META
{"run":"$RUN","mods":$MODS,"f":$F,"dbs":$DBS,"profile":"$PROFILE","n":$N,"reads":$READS,
 "down_mods":$DOWN_MODS,"churn":"$CHURN","commit":"$(git rev-parse --short HEAD)$(git diff --quiet || echo -dirty)",
 "date":"$(date -u +%FT%TZ)","host_cpus":$(nproc)}
META
x() { $P exec -T client /librctl "$@"; }
reads=$READS; [ -z "$CHURN" ] || reads=0
x client bench -community general -n "$N" -reads "$reads" -trace /out/trace.jsonl -timeout 30m > $RES/bench.jsonl || true
# Which DB nodes hold each post (for the churn model).
holders() {
  for i in $(seq 1 "$DBS"); do
    d=$OUT/dbdata$i; rm -rf "$d"; docker cp -q "$($P ps -q db$i)":/data "$d" 2>/dev/null || continue
    python3 -c "import sqlite3,sys
for (h,) in sqlite3.connect(sys.argv[1]).execute('select hash from certs'): print(sys.argv[2], h if isinstance(h,str) else h.hex())" "$d/db.sqlite" db$i
  done > $RES/holders.txt
}
if [ -n "$CHURN" ]; then
  holders
  nat_dbs=$(seq -f 'db%g' 3 "$DBS" | shuf --random-source=<(yes "${SEED:-1}"))
  down=0
  cp $RES/bench.jsonl $OUT/bench.jsonl
  x client check -in /out/bench.jsonl -timeout 30m > $RES/check-0.jsonl || true
  for k in $CHURN; do
    for d in $(echo "$nat_dbs" | sed -n "$((down + 1)),${k}p"); do $P stop "$d" >/dev/null 2>&1; echo "$d" >> $RES/stopped.txt; done
    down=$k
    x client check -in /out/bench.jsonl -timeout 30m > $RES/check-$k.jsonl || true
    x client feed -community general -since 2h -timeout 10m > $RES/feed-$k.txt 2>&1 || true
  done
fi
cp $OUT/trace.jsonl $RES/ 2>/dev/null || true
echo "[$RUN] done: $(grep -c '"tag":"post' $RES/bench.jsonl || true) posts, $(grep -c '"err"' $RES/bench.jsonl || true) errors"
