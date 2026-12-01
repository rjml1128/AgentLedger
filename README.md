# AgentLedger

AgentLedger preserves durable engineering context so a different AI orchestrator can safely continue software work after context loss, session resets, usage limits, or model/provider changes.

## Current implementation

- `agentledger.snapshot`: bounded, read-only Git workspace observation (`0.2.0`), with SHA-256 content hashes of changed files by default.
- `agentledger.store`, `agentledger.cli` (`python -m agentledger`): local task and evidence store: tasks, append-only events, verbatim prompts, snapshots, imported reports, verdicts, zip export.
- `agentledger.verify`: mechanical comparison of an executor report against baseline and end snapshots, of report lines that cite a recorded run (`[run-NNNN]`) against that run, and of required checks declared with `task new --check` against the recorded runs. It computes a ceiling and issues no verdict.
- `agentledger.runs` (`python -m agentledger run TASK-ID -- COMMAND`): runs a command and records its exit code, output and workspace state as observed evidence.
- `scripts/agentledger-snapshot.py`, `scripts/agentledger.py`: command-line entry points.
- `skills/agentledger/`: a self-contained skill: `resume`, `delegate` and `verify` procedures, CLI and evidence references, and templates for tasks, executor prompts, executor reports, a state card and an interruption record.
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

Requires Python 3.10+ and Git. CI (`.github/workflows/tests.yml`) runs the suite on Linux, Windows and macOS, each with Python 3.10 and 3.13 and the Git that the runner image provides. The tests include a full task round trip with the default store location, and the default store found from a subdirectory, a linked worktree and a path with spaces and accented letters (`tests/test_store.py`, `tests/test_store_location.py`). The oldest Git tested is 2.25.1 (CI builds it from a pinned source commit, AL-GIT-001); the code needs `git branch --show-current` (Git 2.22), so anything older cannot work, and releases between 2.22 and 2.25 are untested. On Git before 2.36 (no `worktree list -z`), a linked-worktree path that contains a newline is rejoined from several lines by a heuristic.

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

The skill folder carries its own references and templates (AL-SKILL-001); the CLI is installed with the package, not inside the skill folder.

## What AgentLedger does not prove

Read this before relying on a record.

- **Command evidence is not tamper-proof.** The store is plain files. A recorded run shows what ran and how it ended; it does not show that the tests were sufficient, and anyone with write access can edit the store.
- **A line in a report is matched to a run only if it starts with the exact recorded command and ends with `[run-NNNN]`.** Report lines without a run id stay unverified; most non-file claims in a report are unverified.
- **`verify` is mechanical.** It compares a report with snapshots and recorded runs and computes a ceiling (`unable_to_verify`, `needs_changes`, `no_objections_with_unknowns`, `no_mechanical_objections`). It never decides whether the work is good. Only a recorded verdict does that, and a verdict can overrule the ceiling; the note should say why.
- **Dispatch state `attempted` never proves delivery.** And "hash check: passed" on a prompt describes what was recorded, not what the executor ran.
- **The executor-cannot-approve rule compares names.** It stops an executor named in a dispatch or a report from recording a verdict; it cannot stop someone who uses another name.
- **Freshness.** `task show --workspace` can show `CHANGED` for runs made on uncommitted files after a commit, although the contents are identical. It never shows `unchanged` when something changed.
- **Not a secret scanner, no sync, one writer per task.** Prompts, reports, snapshots and exports can contain sensitive paths, branch names and content. Nothing is published or pushed automatically; moving a record to another machine is a manual export.
- **Cross-model resume is shown on a small sample:** three resume tests (22 of 24, 22 of 26, 16 of 20 points), two of them by weaker models. They show that a new orchestrator can resume from the records, not that every one will.
- **Validated on:** Linux, Windows and macOS, Python 3.10 and 3.13, current Git on all three and Git 2.25.1 on Linux. Not validated: Python 3.14 or later in CI, Git between 2.22 and 2.25, very large repositories on Windows, concurrent executors.

## Decision status

The owner-approved decisions are AL-D001 to AL-D010 in `decisions/DECISION_REGISTER.md` (AL-D006 to AL-D009: store under the Git common directory with auto-save, no sync, recovery artifacts per case, not a secret scanner; AL-D010: the definition of version 1). Still open: approval workflow per capability tier (DEC-09) and retention and pruning (DEC-10); neither changes what the tool does today. Python, stdout delivery for the standalone collector, redaction defaults, output limits, content hashing (AL-TL006) and the local task store (AL-TL007) are interim technical-lead selections, not additional owner-approved decisions. AL-TL006 and AL-TL007 were recorded retroactively on 2026-11-26 after the code was found to be ahead of the records.
