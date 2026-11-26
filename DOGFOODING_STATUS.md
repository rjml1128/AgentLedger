# AgentLedger Dogfooding Status

**Date:** 2026-11-26
**Status:** Collector 0.2.0, task store, and mechanical verifier implemented and locally tested on Linux. Not yet validated by the technical lead on Windows or macOS, and not yet used for a real cross-model handoff.

## Current implementation

- `agentledger.snapshot`: read-only Git workspace observation with SHA-256 content hashes by default (AL-TL006).
- `agentledger.store`, `agentledger.cli`: local task and evidence store outside the working tree (AL-TL007).
- `agentledger.verify`: mechanical report-versus-snapshot verification; computes a ceiling, issues no verdict.
- `scripts/agentledger-snapshot.py`, `scripts/agentledger.py`: entry points.
- `skills/agentledger/`: `resume`, `delegate`, `verify` procedures; task, executor-prompt and executor-report templates.

## Collector 0.2.0 properties

- Correct staged/unstaged/untracked classification; NUL-delimited porcelain v2 parsing keeps rename sources and unusual filenames.
- Per-branch and repository-level local-only commit counts, qualified against locally available remote-tracking refs.
- Status for linked worktrees in the same Git common directory.
- Git invocations disable optional index locks and `core.fsmonitor`; no command refreshes the index.
- Default output capped at 64 KiB with at most 50 changed paths per worktree; `--full` opts out.
- Absolute paths omitted by default.
- Content hashes: changed/untracked files, at most 2,000 per worktree, files over 20 MiB skipped, `--no-hash` to disable.

## Validation performed

Technical-lead run on 2026-11-26. Environment: Python 3.13.18, Git 2.43.0, Linux, commit `bed733d`.

```bash
python3 -m unittest discover -s tests
AGENTLEDGER_SLOW_TESTS=1 python3 -m unittest tests.test_snapshot -v
python3 -m agentledger --help
```

Results: 38 tests ran, all passed, 1 skipped by default (the 30,000-untracked-file bounded-output test). With `AGENTLEDGER_SLOW_TESTS=1` the 19 snapshot tests all passed, including that one. Per file: `test_snapshot` 19, `test_store` 6, `test_verify` 12, `test_entrypoints` 1.

Earlier records reported 15 tests (collector hardening run) and, in the gap assessment, 16 passed and 1 skipped on Windows with Python 3.15 and Git 2.56. Those runs predate the store and verifier and have not been re-observed by the current technical lead.

## Important limits and outstanding validation

- Windows and macOS: not validated by the current technical lead. Older Git: not tested.
- Very large real repositories, thousands of branches, many worktrees, and concurrent executor races: not tested.
- Collection is sequential and not atomic. The store assumes a single writer per task.
- No operation-in-progress detection (merge, rebase, cherry-pick, revert).
- Other clones and worktrees outside the current Git common directory are invisible. Ignored files, submodule internals, stash contents and full-tree fingerprints are not captured.
- Relative filenames, branch names, prompts, reports and content hashes can disclose sensitive information; inspect before sharing. Snapshots are not backups and do not attribute changes to an actor.
- Report parsing in `verify` is heuristic; unrecognized formats yield `unable_to_verify`.
- No real cross-model recovery test has been run, so no continuity claim is made.

The five owner-approved decisions remain unchanged. See `decisions/DECISION_REGISTER.md` and `IMPLEMENTATION_REPORT_002.md` (historical record of the collector hardening, not updated).
