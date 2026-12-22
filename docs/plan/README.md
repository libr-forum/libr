# How we build LIBR v3

LIBR v3 is one protocol: certified storage, quotas and signed moderation labels, governed on Ethereum for public communities and by a signed file for private ones. This folder holds the plan. The plan changes only through pull requests.

| File | What |
|---|---|
| `README.md` | How we work (this file) |
| `state.md` | What v2 does today, its known gaps, and what v3 keeps, rewrites and adds |
| `v3.md` | The implementation plan: work packages, order, owners. Reviewed in its own draft PR |

## 1. Flow

1. **Plan PR.** `docs/plan/v3.md` opens as a draft PR to `staging`. We discuss it in review comments, change it in the same PR, and merge it when both maintainers approve.
2. **Issues.** After the merge, every work package (WP) in `v3.md` becomes one issue, from the *Work package* template. Each phase gets a milestone and one tracking issue, and the WP issues are its sub-issues.
3. **Build.** Each of us picks WPs from the board and works on them independently, one branch and one PR per WP.
4. **Integrate.** A phase ends when its WPs are merged, the docker e2e (`testbed/e2e.sh`) passes, and `docs/v2-limits.md` (renamed `docs/limits.md`) is updated.
5. **Release.** `staging` → `main` PR, a tag, and release notes, per `docs/RELEASE.md`.

## 2. Work packages

A WP is the unit we split work by. Each one has:

- **One owner.** That person writes it; the other reviews.
- **A goal, and its scope** (what is in, what is not).
- **Interfaces.** The types, wire messages or functions other WPs depend on.
- **Depends on.** The WPs that must merge first.
- **Done when.** Tests that prove it, plus spec and limits updates.

Size: one PR, ideally under about 600 changed lines excluding tests. Split anything bigger.

**Interfaces first.** When two WPs meet at an interface, the interface lands first as its own small PR: the type in `core/libr/proto`, the spec section, and a stub or a fake. Both sides then build in parallel against it.

**Lanes.** To avoid stepping on each other, each of us has suggested areas. They go into `CODEOWNERS` as the packages land:

| Area | Packages | Suggested owner |
|---|---|---|
| Objects, snapshots, placement | `keys`, `msg`, `snapshot`, `place` | @lakshyajain-0291 |
| Storage, client and networking | `storage`, `client`, `p2p`, `wire`, `core/db` | @lakshyajain-0291 |
| Apps and tools | `app`, `core/mod_client`, `mobile-app`, `cmd/librctl` | @lakshyajain-0291 |
| Contracts, simulations, audits | `contracts/`, `experiments/v3-sim/`, `audit` | @Aradhya2708 |
| Spec and moderation | `docs/spec`, `moderator` | shared |

Each WP in `v3.md` names a suggested owner. Either of us can still take any WP; the other reviews.

## 3. Branches and PRs

- Branch from `staging`: `feat/wp-<n>-<short-name>`, `fix/...` or `docs/...`.
- PR to `staging`, linked to its issue (`Fixes #n`).
- Merge needs one approval from the other maintainer, plus green CI. Squash merge.
- **No long-lived v3 branch.** `staging` stays runnable. Protocol changes add new object versions and `/libr/3/...` protocol IDs next to v2, behind `app.Config` switches, until the cutover WP removes v2.
- Commit messages use the conventional format (`CONTRIBUTING.md`).

## 4. Spec and decisions

- **`docs/spec/*.md`** holds the implementation notes: objects, wire messages, rules for nodes, moderators and readers, as built. Each WP updates them in the same PR as the code. A part that is designed but not built is marked *proposed*.
- **`docs/spec/protocol.tex`** is the formal spec: the protocol rules, stated precisely. It is written once the design is stable (`v3.md`, D18).
- **`docs/decisions/NNNN-title.md`** records each choice in a few lines: context, decision, consequences. Examples: the label quorum, open and moderated storage, the BLS library.
- **`docs/limits.md`** lists abuse limits and known gaps. A WP that closes or opens a gap updates it.

## 5. Done means

- [ ] `go test -race ./...` passes in every module touched; frontend and mobile checks where touched.
- [ ] New behaviour has a test, and a network test (`internal/testnet`) if it crosses peers.
- [ ] Spec, limits and decisions updated.
- [ ] The issue's *Done when* list is met.

## 6. Labels, milestones, board

- **Labels.**
  - `v3`;
  - areas: `area/proto`, `area/moderation`, `area/storage`, `area/network`, `area/apps`, `area/chain`, `area/economics`;
  - status: `spec`, `blocked`.
- **Milestones.** One per phase in `v3.md`.
- **Board.** GitHub project "LIBR v3" with columns Todo, In progress, In review, Done.

## 7. Staying in sync

- **Async update.** A short weekly comment on the phase tracking issue: done, next, blocked.
- **Blockers.** A blocked WP gets the `blocked` label and a comment naming what blocks it.
- **Disagreements.** Settle them in the PR. If we can't, write a decision record and decide there.
