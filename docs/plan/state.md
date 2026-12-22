# State of LIBR (December 2026)

What exists, what is missing, and what waits on the governance proposal. Code references are to `staging`.

## 1. Built (v2)

`core/libr` holds about 5,600 lines of Go plus 3,500 lines of tests. It is shared by the desktop app, the mobile app, the DB node and `librctl`.

| Area | What works | Where |
|---|---|---|
| Signed objects | Posts, votes, moderator sets and removal certificates; canonical encoding; Ed25519 | `proto` |
| Moderator set | Founder-signed genesis; n = 3f+1, threshold 2f+1; the `PrevHash` and `TallyHash` fields exist, but hand-off returns `ErrHandoffNotImplemented` | `proto/modset.go` |
| Moderation | Vote service; one logged vote per post; reports; human review queue; LLM and keyword policies | `moderator`, `cmd/librctl`, `core/mod_client/policy.go` |
| Storage | DB nodes store only certified posts and fail closed; K = 4 replicas; 15-minute buckets; index nodes; tombstones; rate limits | `dbnode`, `core/db` |
| Client | Submit, feed, get, report and delete; feed hides tombstoned posts; retry over a fresh relayed connection | `forum` |
| Networking | libp2p, NAT-first, circuit relays, Kademlia, seed servers | `p2p`, `wire`, `seeds`, `services/relay`, `services/librserver` |
| Apps | Desktop (Wails) and Android over one `app` package; pending posts resumed; desktop can contribute storage | `app`, `core/mod_client`, `mobile-app` |
| Testing | In-process relayed testnets; docker e2e with faults; experiment scripts and raw results | `internal/testnet`, `testbed`, `experiments` |
| Release | v2.0.0-beta.1 (campus test); CI on every module | `.github/workflows` |

## 2. Known gaps (from `docs/v2-limits.md` and open issues)

| Gap | Issue |
|---|---|
| No moderator-set hand-off, so no rotation, elections or revocation | #70 |
| No re-replication when DB nodes leave | #85 |
| Index keys are predictable (Sybil grinding measured) | none yet |
| Store receipts are checked, then dropped | none yet |
| Removal reaches only the reported certificate's replicas | none yet |
| Free identities: no quota | none yet |
| Feed paging beyond 1,000 posts per bucket | #72 |
| Per-request byte counters | #75 |
| Trust in a genesis file comes from where it was downloaded | none yet |
| No public network yet (`seeds.json` empty) | #78 |

## 3. The unified protocol: what is needed

Profiles: P0 is LIBR today. P1 adds hand-off with no chain. P2 adds the Ethereum profile, and P3 the economics. R-numbers refer to the governance review.

| Item | Profile | Waits on the reply? |
|---|---|---|
| Community parameters in the genesis: q_mod (default 2f+1), τ_pend, allowed kinds | P0 | No |
| Index keys salted per epoch (from the previous set's hash in P1, the beacon in P2) | P1 | No |
| Moderator-set hand-off: 2f+1 of set e sign set e+1; revocation; snapshot chain | P1 | Partly: the election rules |
| Elections and a bounded constitution (tiers, safe region, change budget) | P1 | Yes |
| Replica certificates in place of dropped receipts; per-statement thresholds | P1 | Mostly no (R5) |
| Handover and re-replication | P1 | No (#85) |
| Removal as accumulating evidence; status = approved ∧ ¬removed | P0/P1 | No (mostly built) |
| Open messages as a per-community option | P1 | No (R2) |
| Quotas and grants; pluggable source per community | P1 | Yes (R13) |
| Registry, stake, beacon, on-chain constitution, fraud proofs | P2 | Yes |
| Storage pay, endorsements, exit | P3 | Yes |

## 4. Rewrite or evolve?

**Evolve.** A from-scratch v3 would cost more than it buys:

- **The core is small and already layered.** Objects, storage, client and app are separate packages, so new parts slot in beside them.
- **The hard parts are done and tested.** That covers relayed NAT networking, the testnets, the docker e2e, the apps, the mobile bridge and release CI.
- **The designed future already has hooks.** The v2 objects have the `PrevHash`, `TallyHash` and threshold fields, and the hand-off stub.
- **What changes is additive.** Hand-off, replica certificates, quotas, kinds, parameters and the chain module are each additive. They replace a few rules (receipts, index keys), not the architecture.

**What should be new is the wire version, not the codebase.** v3 objects get new version fields and `/libr/3/...` protocol IDs, which breaks v2 compatibility once, at cutover. Two parts may need deeper rework, as WPs rather than a rewrite:

- `forum`, the largest package, if replica certificates change the write path;
- `proto/modset.go`, for the snapshot chain.
