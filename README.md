# AgentLedger

AgentLedger preserves durable engineering context so a different AI orchestrator can safely continue software work after context loss, session resets, usage limits, or model/provider changes.

## Current implementation

- `agentledger.snapshot`: bounded, read-only Git workspace observation (`0.2.0`), with SHA-256 content hashes of changed files by default.
- `agentledger.store`, `agentledger.cli` (`python -m agentledger`): local task and evidence store: tasks, append-only events, verbatim prompts, snapshots, imported reports, verdicts, zip export.
- `agentledger.verify`: mechanical comparison of an executor report against baseline and end snapshots, of report lines that cite a recorded run (`[run-NNNN]`) against that run, and of required checks declared with `task new --check` against the recorded runs. It computes a ceiling and issues no verdict.
- `agentledger.runs` (`python -m agentledger run TASK-ID -- COMMAND`): runs a command and records its exit code, output and workspace state as observed evidence.
- `scripts/agentledger-snapshot.py`, `scripts/agentledger.py`: command-line entry points.
- `skills/agentledger/`: `resume`, `delegate`, `verify` procedures and task, executor-prompt and executor-report templates.
- `tests/`: unit and scratch-repository integration tests (one slow test is opt-in; the current count is in `handoffs/LATEST_HANDOFF.md`).

The implementation is an interim Python 3 standard-library one, not a final CLI language decision.

## Install

From a checkout of this repository, in a virtual environment or your user site:

```bash
python -m pip install .
agentledger --version
```

This installs the `agentledger` command (no dependencies, Python 3.10+ and Git required); `python -m agentledger` works too. The version comes from `agentledger/snapshot.py` (`VERSION`) and is shown by `agentledger --version`. The skill folder `skills/agentledger/` is not part of the installed package: copy it from the checkout to where your AI tool reads skills. CI builds and installs the package on Linux, Windows and macOS (Python 3.13) and smoke-tests the installed copy. Not published to PyPI, and not yet tested with older Python or pip versions or with an editable install.

## Quick start

Requires Python 3.10+ and Git. CI (`.github/workflows/tests.yml`) runs the suite on Linux with Python 3.10 and 3.13, Windows and macOS with Python 3.13, all with Git 2.56; all four passed on 2026-11-28. Windows also passed a store round trip in an executor run (AL-VAL-001, reported rather than observed by the technical lead). The oldest Git tested is 2.25.1 (CI builds it from a pinned source commit, AL-GIT-001); the code needs `git branch --show-current` (Git 2.22), so anything older cannot work, and releases between 2.22 and 2.25 are untested. On Git before 2.36 (no `worktree list -z`), a linked-worktree path that contains a newline is rejoined from several lines by a heuristic. CI does not cover the default store location on Windows or a cross-platform store round trip.

```bash
python -m unittest discover -s tests -v
python scripts/run_tests.py            # same tests, one process per test file in parallel (much faster on Windows)
python scripts/agentledger-snapshot.py --pretty
python -m agentledger --help
```

Set `AGENTLEDGER_SLOW_TESTS=1` to include the 30,000-file output-bound test.

See [docs/QUICKSTART.md](docs/QUICKSTART.md) for task store commands (`task new`, `task prompt`, `task dispatch`, `snapshot`, `report import`, `verify`, `task verdict`, `export`, `task show`, `task list`).

Run commands inside a Git repository. The standalone snapshot script prints JSON to stdout and saves nothing. The store commands write records, but only into the store directory (see below), never into the working tree.

## Output and privacy defaults

- Snapshot output is capped at 64 KiB and lists at most 50 changed paths per worktree. Counts remain complete; omitted details are marked as truncated. `--full` includes all changed paths and bypasses the paste-size cap.
- Absolute repository and worktree paths are omitted by default. Changed paths are repository-relative and branch names remain visible. `--include-absolute-paths` opts in.
- Content hashes are on by default (changed and untracked files, at most 2,000 per worktree, files over 20 MiB skipped). `--no-hash` disables them. A hash does not reveal content but can confirm a guess about it.
- The task store lives in `<git-common-dir>/agentledger/` by default, outside the working tree. Override with `--store PATH` or `AGENTLEDGER_HOME`. It assumes one writer per task. Stored prompts, reports, snapshots and exports can contain sensitive paths, branch names and content; review before sharing. The collector and store are not secret scanners.
- Nothing is published, synced or pushed automatically.

## Evidence boundaries

The collector records status for linked worktrees in the same Git common directory and counts commits reachable from local branches but from no locally available `refs/remotes/*` ref. Remote-tracking refs may be stale; no network fetch is performed.

It does not inventory ignored files, recursively inspect submodules, capture stash contents, fingerprint the full tree, identify who made a change, or act as a backup/recovery artifact. Collection is sequential, so concurrent changes can produce observations from slightly different moments. Content hashes let verification detect a change inside a file that was already dirty at baseline, within the hashing limits above. Each worktree reports `operation_in_progress` (`none`, `in_progress`, `conflicts_only` or `unknown`, with merge, cherry_pick, revert, bisect, rebase, am or sequencer), read from Git state files; `verify` caps its ceiling at `no_objections_with_unknowns` when the baseline or end snapshot is not `none`.

The skill is not yet self-contained: the collector and CLI live outside the skill directory, and the state-card template and richer retry/interruption records are missing. These are known gaps.

## Decision status

The five owner-approved decisions remain AL-D001 to AL-D005 in `decisions/DECISION_REGISTER.md`. Python, stdout delivery for the standalone collector, redaction defaults, output limits, content hashing (AL-TL006) and the local task store (AL-TL007) are interim technical-lead selections, not additional owner-approved decisions. AL-TL006 and AL-TL007 were recorded retroactively on 2026-11-26 after the code was found to be ahead of the records.
