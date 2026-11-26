# AgentLedger - Latest Handoff

**Date:** 2026-11-26
**Phase:** Technical-lead takeover complete; records reconciled with the code. Cross-platform validation and the next evidence feature are pending.

## Product purpose

AgentLedger preserves durable engineering context so a new AI orchestrator can safely continue software development after context limits, usage limits, session resets, or provider/model changes.

## Owner-approved decisions

1. Hybrid product: reusable Agent Skills-compatible skill plus optional CLI.
2. Hybrid context maintenance: AI-maintained semantic knowledge plus CLI-collected repository evidence.
3. Formalize product and architecture before implementation.
4. Dogfood AgentLedger on its own development with separate project records.
5. Chat-only operation is baseline; filesystem, shell, Git, and CLI are optional enhancements.

See `decisions/DECISION_REGISTER.md`. These five decisions are unchanged. Do not treat review recommendations, proposals, or interim technical-lead selections (AL-TL001 to AL-TL007) as owner-approved decisions.

## Current implementation state (verified 2026-11-26)

Verified independently by the new technical lead: Python 3.13, Git 2.43, Linux, commit `bed733d`, `python3 -m unittest discover -s tests` runs 38 tests, all passing, 1 skipped by default (the 30,000-file output-bound test; it passes with `AGENTLEDGER_SLOW_TESTS=1`).

- `agentledger/snapshot.py` (collector 0.2.0): read-only Git workspace observation. Bounded output (64 KiB, 50 paths per worktree), repository-relative paths, linked-worktree status, local-only commit counts, no index mutation, repo-local fsmonitor disabled. **Content hashing is on by default** (SHA-256 of changed/untracked files, `--no-hash` to disable; see AL-TL006). The standalone script `scripts/agentledger-snapshot.py` only prints to stdout.
- `agentledger/store.py` and `agentledger/cli.py` (`python -m agentledger`): local task and evidence store. Commands: `task new|prompt|dispatch|verdict|show|list`, `snapshot`, `report import`, `verify`, `export`. Records live outside the working tree under `<git-common-dir>/agentledger/` (override `--store` or `AGENTLEDGER_HOME`); see AL-TL007 and `docs/QUICKSTART.md`.
- `agentledger/verify.py`: mechanical verification of an imported executor report against baseline and end snapshots. It issues no verdict; it computes a `mechanical_ceiling` (`unable_to_verify`, `needs_changes`, `no_objections_with_unknowns`, `no_mechanical_objections`). Content hashes let it tell whether an already-dirty file really changed. A reviewer verdict is recorded separately and cannot come from an executor named in dispatch or report.
- `skills/agentledger/`: `resume`, `delegate`, `verify` procedures; templates for task, executor prompt boilerplate, executor report. No state-card template yet.
- Tests: `test_snapshot.py` (19), `test_store.py` (6), `test_verify.py` (12), `test_entrypoints.py` (1).

Python is an interim technical-lead choice (AL-TL001), not a final language decision.

## Corrections made at takeover

The previous handoff, README and dogfooding status described a collector-only state (15 tests, no store, no hashing). The code was already further along. They were rewritten to match. AL-TL004 (no content hashes) was superseded by AL-TL006, and AL-TL006/AL-TL007 were recorded retroactively because the code existed without a record. Neither is owner-approved.

## Outstanding risks

- Windows/macOS, older Git, very large real repositories, and concurrent executor races are not validated by the new technical lead. The gap assessment mentions an earlier Windows run (Python 3.15, Git 2.56); that is reported, not re-observed.
- Collection is sequential, so concurrent modification can make sections reflect different moments. The store assumes a single writer per task.
- Operation-in-progress detection (merge, rebase, cherry-pick, revert) is not implemented; a snapshot taken mid-rebase is not flagged as such.
- Snapshots, prompts, reports and exports can contain sensitive paths, branch names and content hashes. Nothing is scanned for secrets.
- The skill is not self-contained (collector and CLI live outside `skills/agentledger/`); no state-card template; retry/interruption records are thin.
- Report parsing in `verify.py` is heuristic (headings and `created:`/`modified:` lines); an executor that formats differently yields `unable_to_verify`, which is safe but unhelpful.
- No real cross-model handoff has been performed, so the core claim of the product is untested.

## Open owner decisions

DEC-01 canonical storage location, DEC-02 persistence model, DEC-03 sync, DEC-05 recovery-artifact authorization, DEC-06 secret scanning, DEC-09 approval workflow per tier, DEC-10 retention. Details in `architecture/WORKSPACE_OBSERVATION_DECISION_PROPOSALS.md`. None blocks the next steps below.

## Next recommended work

1. Merge this reconciliation after owner review.
2. Validate the full test suite and a store round trip on the owner's Windows environment, then macOS and an older Git.
3. Implement operation-in-progress detection (contract domain 5).
4. Run one real dogfooding handoff per `dogfooding/VALIDATION_PLAN.md` and record the result honestly, including failures.

Do not expand into a Rust CLI or hosted service without evidence that the interim approach is inadequate.
