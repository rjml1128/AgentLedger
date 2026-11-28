# AgentLedger Dogfooding Status

**Date:** 2026-11-26
**Status:** Collector 0.2.0, task store, and mechanical verifier implemented and locally tested on Linux (Windows validated by an executor run, AL-VAL-001). macOS passes the suite in CI (AL-CI-001). Resume test 001 (read-only exam, one model) passed; no live cross-model hand-over yet.

## Current implementation

- `agentledger.snapshot`: read-only Git workspace observation with SHA-256 content hashes by default (AL-TL006).
- `agentledger.store`, `agentledger.cli`: local task and evidence store outside the working tree (AL-TL007).
- `agentledger.verify`: mechanical report-versus-snapshot verification, plus a check of report lines that cite `[run-NNNN]` against the recorded run; computes a ceiling, issues no verdict.
- `agentledger.runs`: `run` command that records a command's exit code, output and workspace digest under a task (AL-CMD-001).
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

Historical results below are kept as dated evidence; for the current test count and state see `handoffs/LATEST_HANDOFF.md`.

Results (commit `bed733d`, before operation detection): 38 tests ran, all passed, 1 skipped by default (the 30,000-untracked-file bounded-output test). With `AGENTLEDGER_SLOW_TESTS=1` the 19 snapshot tests all passed, including that one. Per file: `test_snapshot` 19, `test_store` 6, `test_verify` 12, `test_entrypoints` 1.

Earlier records reported 15 tests (collector hardening run) and, in the gap assessment, 16 passed and 1 skipped on Windows with Python 3.15 and Git 2.56. Those runs predate the store and verifier and have not been re-observed by the current technical lead.

### Windows validation AL-VAL-001 (2026-11-26)

Executed by the Cline coding agent on the owner's machine (Python 3.15.0, Git 2.56.0.windows.2, Windows NT 10.0.19045.0) at commit `bed733d` (the code is identical to `main`; the later merge is docs only). **Provenance: reported by the executor from its console output; the technical lead did not observe the run.**

- Test suite: 38 tests, OK, 2 skipped (the non-UTF-8 filename test, and the opt-in 30,000-file test). 57.2 s, against about 3.5 s on Linux. With `AGENTLEDGER_SLOW_TESTS=1`, `tests.test_snapshot`: 19 tests, OK, 1 skipped, 59.8 s. The cause of the slowdown is not investigated.
- Store round trip in a scratch repository whose path contains a space and which contains a non-ASCII filename: `task new`, `task prompt`, `task dispatch` (prepared, attempted), end `snapshot`, `report import`, `verify`, `task verdict`, `task show`, `task list` and `export` all worked. The export zip was created (23,332 bytes).
- Pre-existing dirty file: a file already dirty at baseline and then changed again was detected by content hash (`needs_changes`, one unreported change, one scope violation), as designed.
- UTF-16 report with BOM: imported and parsed; its claims were corroborated.
- Executor self-approval: `task verdict --reviewer worker-1` was refused (exit 2, "executor cannot approve own work") when worker-1 was the named executor.
- Working tree untouched: no `agentledger` directory appeared in the scratch repository; its status showed only the intended changes.
- Standalone collector: output contains `content_hashes`; with `--no-hash` it does not.
- Not tested: writing to the default store location on Windows (`<git-dir>/agentledger` without `--store`). The earlier TASK-0001 and TASK-0002 records came from that default location, so it has been used on Windows, but not by this run. Unchanged-and-already-untracked paths at baseline (the false scope violations in the TASK-0001 verification) were not covered by this run; they were observed working in the live store's TASK-0003 verification (0 scope violations, 0 ambiguous) - see `dogfooding/RECORD_001_M1_TO_M31.md`.
- Process note: a PowerShell `2>&1` pipe makes the run exit 1 even when every test passes, because unittest writes to stderr.
- Local `main` had no upstream branch configured, so `git pull` failed; this is a local git setting, not a product issue.

## Important limits and outstanding validation

- Windows: validated by an executor run (see AL-VAL-001 above; reported, not observed by the technical lead). macOS: passed in CI (AL-CI-001, Git 2.56, 2026-11-28; only the test suite). Older Git: not tested.
- Very large real repositories, thousands of branches, many worktrees, and concurrent executor races: not tested.
- Collection is sequential and not atomic. The store assumes a single writer per task.
- Test speed (AL-PERF-001 to 003, TASK-0008 to 0010, merged through PR #12): the Windows slowness was traced to Git process starts (about 66 ms each). `scripts/run_tests.py` runs test files in parallel and the product starts fewer Git processes. Technical-lead run at `910c0fa` (Linux): 89 tests OK, 1 skipped. Executor-reported Windows: 145.9 s sequential, about 69 to 70 s parallel (earlier 165 s for 76 tests); not observed by the technical lead. See `dogfooding/RECORD_003_TEST_SPEED.md`.
- Required checks (AL-CMD-003, TASK-0011, PR #14) and the many-branch fix (AL-PERF-004, TASK-0012, PR #15) are merged. Technical-lead run at `19c67cd` (Linux): 105 tests OK, 1 skipped; each task was reviewed before merge and its files matched the version tested before dispatch. Executor-reported Windows: 105 tests about 82 s in parallel. Required checks are not yet used on a live task. See `dogfooding/RECORD_003_TEST_SPEED.md` and `architecture/COMMAND_EVIDENCE_PROPOSAL.md` section 7.
- Operation-in-progress detection (AL-OP-001, TASK-0004, merged in `1e95fba`) reads Git state files only. AL-VER-001 (TASK-0005, merged in `d6f9f59`) makes `verify` cap its ceiling at `no_objections_with_unknowns` when the baseline or end snapshot is not `none`; snapshots without the field only warn. AL-CMD-001 (TASK-0006, `b1da501`) added the `run` command and AL-CMD-002 (TASK-0007, `2253e68`) made `verify` check report lines that cite a run (corroborated, stale, or contradicted; see `architecture/COMMAND_EVIDENCE_PROPOSAL.md`). Technical-lead run at `2253e68` (Python 3.13, Git 2.43, Linux): 76 tests OK, 1 skipped, including 11 in `tests/test_operations.py`, 5 in `tests/test_verify_operations.py`, 10 in `tests/test_runs.py` and 12 in `tests/test_verify_commands.py`. The executor reported 76 tests OK on Windows (165 s; earlier suites 79 s for 49 tests and 118 s for 64 tests, against about 10 s on Linux; cause not investigated); those Windows runs were not observed by the technical lead. Run evidence shows what ran and how it ended, not that the tests were sufficient, and it is not tamper-proof. See `dogfooding/RECORD_002_TASKS_0004_TO_0007.md`.
- Other clones and worktrees outside the current Git common directory are invisible. Ignored files, submodule internals, stash contents and full-tree fingerprints are not captured.
- Relative filenames, branch names, prompts, reports and content hashes can disclose sensitive information; inspect before sharing. Snapshots are not backups and do not attribute changes to an actor.
- Report parsing in `verify` is heuristic; unrecognized formats yield `unable_to_verify`.
- No real cross-model recovery test has been run, so no continuity claim is made.

The five owner-approved decisions remain unchanged. See `decisions/DECISION_REGISTER.md` and `IMPLEMENTATION_REPORT_002.md` (historical record of the collector hardening, not updated).
