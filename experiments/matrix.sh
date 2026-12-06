#!/usr/bin/env bash
# matrix.sh: every testbed run the paper reports (E1 latency, E2a moderator faults,
# E2b DB churn). Images are built once.
set -uo pipefail
cd "$(dirname "$0")"
first=1
go() { if [ $first = 1 ]; then first=0; env "$@" ./run.sh; else env SKIP_BUILD=1 "$@" ./run.sh; fi; }
for m in 4 7 10; do for p in lan wan lossy; do
  go MODS=$m DBS=10 PROFILE=$p N=40 READS=10 RUN=e1-m$m-$p
done; done
for k in 1 2 3; do
  go MODS=7 DBS=10 PROFILE=wan N=15 READS=0 DOWN_MODS=$k RUN=e2a-m7-down$k
done
for s in 1 2 3; do
  go MODS=4 DBS=16 PROFILE=lan N=60 CHURN="2 4 6 8 10 12 13" SEED=$s RUN=e2b-churn-s$s
done
