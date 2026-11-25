# AgentLedger Dogfooding Status

**Status:** Snapshot collector 0.2.0 implemented and locally tested; not yet validated on the owner's Windows environment or used for a real cross-model handoff.

## Current implementation

- `agentledger.snapshot`: read-only Git workspace observation.
- `scripts/agentledger-snapshot.py`: CLI entry point.
- `tests/test_snapshot.py`: porcelain parser, Git integration, safety, branch/worktree, path, and output-cap tests.
- `skills/agentledger/`: initial `resume`, `delegate`, and `verify` procedures.

## Collector 0.2.0 changes

- Correct staged/unstaged/untracked classification.
- Per-branch and repository-level local-only commit counts, qualified against locally available remote-tracking refs.
- Status collection for linked worktrees in the same Git common directory.
- Git invocation wrapper disables optional index locks and `core.fsmonitor`; diff-stat commands that refreshed the index were removed.
- NUL-delimited porcelain v2 parsing preserves rename source paths and unusual filenames.
- Default output is capped at 64 KiB, with at most 50 changed paths per worktree; `--full` opts out.
- Absolute repository/worktree paths are omitted by default; relative changed paths and branch names remain visible.
- Snapshot ID, Git version, root commit identity, and explicit collection limitations are included.

## Validation performed

Environment: Python 3.13.5, Git 2.47.3, Linux.

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile agentledger/snapshot.py scripts/agentledger-snapshot.py tests/test_snapshot.py
python3 scripts/agentledger-snapshot.py --help
python3 scripts/agentledger-snapshot.py /tmp
```

The unit/integration suite contains 15 tests and passed in the recorded run. The non-repository CLI probe exited 2, emitted no stdout, and returned a JSON error on stderr. The suite includes a 30,000-untracked-file fixture and verifies that the default serialized output remains within 64 KiB.

## Important limits and outstanding validation

- Windows/macOS and older Git versions have not been tested.
- Very large real repositories and concurrent executor races have not been tested.
- Collection is sequential and cannot guarantee a single atomic view while files are changing.
- Other clones and worktrees outside the current Git common directory are invisible.
- Ignored files, recursive submodule state, stash contents, file-content hashes, and full-tree fingerprints are not captured.
- Path-level evidence cannot detect a content-only change inside a path that was already dirty at baseline.
- Relative filenames and branch names can still disclose sensitive project information; inspect before sharing.
- Snapshot output is not a backup or recovery artifact and does not attribute changes to an actor.
- The skill packaging, report/prompt/state-card templates, and richer retry/interruption record structure remain incomplete.

The five owner-approved decisions remain unchanged. See `decisions/DECISION_REGISTER.md` and `IMPLEMENTATION_REPORT_002.md` for the authorization record, interim technical-lead selections, reproduced review findings, and exact test results.
