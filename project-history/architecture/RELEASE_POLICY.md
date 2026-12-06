# Release policy

Date: 2026-12-06. Status: decided (AL-D015). Requested by the owner after four releases in five days (1.0.0 on 2026-12-01, 1.0.1 on 2026-12-03, 1.1.0 on 2026-12-05, 1.1.1 on 2026-12-06).

## Decision (owner, 2026-12-06)

Frequent releases are fine while the tool is at an early stage and its users are the people building it. The trigger rules and the cadence limit below are NOT in force now; they are the policy to adopt when outside users depend on the tool (the first issue or pull request from someone who is not the owner, or the first installation reported by someone else). What is adopted now is the part that makes a release cheap: the `Unreleased` changelog section, the one-task release change, and the release record in a single pull request.

## Why

Each release costs several cycles: a version-bump task (prompt, Codex run, verification, pull request, CI), a tag, a GitHub release page, a fresh-install check, a record and a decision register row. When every merged fix becomes a release, that cost is paid again and again, and users see a version number that changes faster than the tool does.

## The rule (for when outside users exist)

Merging is continuous. Releasing is not. `main` is always in a releasable state, but a version is cut only when a trigger below applies.

## Triggers

1. **Patch release** (1.1.x), only for a defect that makes the tool wrongly lose, corrupt or misreport records for a current user in normal use, or that blocks install. Done promptly. A rare or cosmetic defect, a missing warning or a documentation gap is not a trigger: it waits.
2. **Minor release** (1.x.0), when a themed batch is complete: new commands or options, or a visible change in what a command prints or decides, with its documentation and tests. Example: the handover set (note, diff, handoff, verdict guard) was one minor release.
3. **Major release** (x.0.0), only for a breaking change: a store or snapshot file format that old tools cannot read, or a removed or renamed command. Needs a decision record first.
4. **Cadence limit**: at most one release in seven days, except trigger 1.
5. **Never a trigger**: documentation, project records, tests, CI and internal refactors. They merge and wait in the changelog.

## How the changelog carries the waiting work

CHANGELOG.md has an `Unreleased` section at the top. Every pull request that changes behaviour adds its line there, in the same pull request. A release then only renames the section to the version and date, so release preparation is one small change instead of a writing task.

## Making a release cheaper

- One task does the whole release change: the version in `agentledger/snapshot.py`, the expected version in `tests/test_snapshot.py`, and the rename of `Unreleased` in the changelog.
- The technical lead writes the release record, the decision register row and the handoff line in one pull request after the fresh-install check, so there is no follow-up pull request.
- The release page notes are the changelog section, copied as it is.

## Who decides

The owner decides every release. The technical lead recommends, and names the trigger that applies (or says that none does and the change should wait).

## Applied to what is open today

- The per-task write lock and the two-executor recipe (AL-FIX-006) fix a rare race that only shows when two writers touch the same task at the same instant. No trigger applies. It merges and waits in `Unreleased`.
- The earliest next release is 1.2.0, on or after 2026-12-13, when the lock fix, the lane recipe and whatever the two-lane pilot justifies (see `MULTI_EXECUTOR_FEASIBILITY.md`) are ready as one theme.
- Hindsight: 1.1.1 followed 1.1.0 by one day. Its fixes came from a real trial, but under this policy only the parts that made reports wrongly verifiable would have qualified as a patch; the rest would have waited for 1.2.0.
