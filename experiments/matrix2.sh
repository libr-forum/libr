#!/usr/bin/env bash
# matrix2.sh: runs added after review (repetitions, heterogeneous moderators, more DB
# nodes, churn with replica sets) on the code with final votes. Images are rebuilt once.
set -uo pipefail
cd "$(dirname "$0")"
first=1
go() { if [ $first = 1 ]; then first=0; env "$@" ./run.sh; else env SKIP_BUILD=1 "$@" ./run.sh; fi; }
for rep in 1 2 3; do for m in 4 7 10; do for p in lan wan lossy; do
  go MODS=$m DBS=10 PROFILE=$p N=40 READS=10 RUN=e1-m$m-$p-r$rep
done; done; done
for m in 4 7 10; do go MODS=$m DBS=10 PROFILE=het N=40 READS=10 RUN=e1-m$m-het; done
for d in 30 50; do go MODS=4 DBS=$d PROFILE=wan N=40 READS=10 RUN=e1-m4-wan-d$d; done
for k in 1 2 3; do go MODS=7 DBS=10 PROFILE=wan N=15 READS=0 DOWN_MODS=$k RUN=e2a-m7-down$k-v2; done
for s in 1 2 3; do go MODS=4 DBS=16 PROFILE=lan N=60 CHURN="2 4 6 8 10 12 13" SEED=$s RUN=e2b-churn-v2-s$s; done
