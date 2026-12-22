# State of LIBR (December 2026)

What v2 does, its known gaps, and what v3 keeps, rewrites and adds. Code references are to `staging`.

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

## 3. What v3 changes

The full design and work packages are in `v3.md`.

| Gap in v2 | Answer in v3 |
|---|---|
| No hand-off, rotation or elections | A snapshot per epoch, from contracts or a founder-signed file |
| Predictable index keys | Every placement key is salted per epoch |
| Dropped store receipts | One storage certificate per post, checked by every reader |
| No re-replication | New set members fetch and sign what they now hold |
| Removal reaches only some replicas | Labels are kept by their own node set and passed on every epoch; operators decline posts one by one |
| Free identities | Quota per epoch, with grants for new users |

## 4. Rewrite or evolve?

**Same repository, new protocol core.** An earlier version of this file said "evolve". The v3 design has since changed the message format, the certificate, placement and moderation, so those packages are rewritten. The rest carries over.

| Keep | Rewrite | New |
|---|---|---|
| `p2p`, `wire`, `seeds` | `proto` → `keys`, `msg` | `contracts/` |
| `app`, desktop and mobile apps | `proto/modset.go` → `snapshot` | `place`, `audit` |
| `internal/testnet`, `testbed`, `deploy`, CI | `dbnode` → `storage` | Light client |
| Moderator policies and review queue | `forum` → `client` | `experiments/v3-sim/` |
| `core/db` and its store (new schema) | Vote service → labels and approvals | |

That is roughly half of `core/libr`. A clean repository would cost more than it buys: relayed NAT networking, the testnets, the docker e2e, both apps, the mobile bridge and release CI already work and are tested.

v3 uses new package names and `/libr/3/...` protocol IDs next to v2, so `staging` always runs. The cutover removes v2, and compatibility breaks once.
