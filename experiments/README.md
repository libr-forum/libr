# Experiments behind the LIBR paper

Every number in the paper is a macro that `analyze.py` generates from the runs in
`results/`; each macro carries an `% EV:` comment naming its run.

| Script | What it does |
|---|---|
| `run.sh` | One testbed run on the real binaries in Docker (relays, DB nodes, moderators, a benchmark client on isolated networks); see its header for the knobs. |
| `gen.py` | Writes the compose file for a run. |
| `netem.sh` | Network profiles: `lan`, `wan` (+25±5 ms per hop), `lossy` (wan + 1% loss), `het` (per-moderator delays). |
| `matrix.sh`, `matrix2.sh` | The run matrices of the paper (latency, liveness, churn). |
| `analyze.py` | Results -> `results.tex` macros, figures and tables (`LIBR_PAPER_OUT` sets the output directory). |

In-process attack experiments (eclipse, removal under churn) live in
`core/libr/forum/*_exp_test.go`: `LIBR_EXP=1 LIBR_EXP_OUT=results/inproc go test -run TestExp ./forum`
from `core/libr`. Their outputs are in `results/inproc/`.

`results/code-state.{txt,patch}` record the base commit (`edb5756`) and the changes the first
run matrix (`matrix.sh`) used; `results/code-state-v2.{txt,patch}` those of the repeated runs
(`matrix2.sh`: `-r1..3`, `-v2`, `het`, `d30`, `d50`). The patches are plain diffs with
`=== new file:` sections for new files; the code they describe is committed in this tag.
