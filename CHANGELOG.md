# Changelog

Version 1 is defined in `project-history/architecture/V1_DEFINITION_PROPOSAL.md` (AL-D010); all eight criteria were met at 1.0.0 (2026-12-01).

## 1.1.0 - 2026-12-05

Handing work over: a new orchestrator can pick up a task from the records, and diffs no longer depend on the chat. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `task note TASK-ID --kind KIND`: store a decision, review or free-form note verbatim (`notes/note-NNNN.md`, provenance reported).
- `diff TASK-ID [--base REF] [--max-bytes N] [--force]`: store the working tree diff against a base exactly as Git prints it, new and binary files included, ignored files left out (`diffs/diff-NNNN.patch`, provenance observed). It never writes to the repository.
- `task handoff TASK-ID [--out FILE] [--full] [--no-diff] [--max-diff-chars N]`: print one paste-able markdown packet with the next safe action, notes, prompts, reports, the latest verification, command runs and the latest diff, for a replacement orchestrator.
- `task verdict` warns when it is recorded without a prompt, an imported report, a verification or a diff made after the latest report, or (for `needs_changes` and `rejected`) a review note; `--strict` refuses the verdict when any warning applies.
- `task show` lists diffs and notes.
- Skill: new template `ORCHESTRATOR_AGENTS.md` (roles, the first thing to do in a new session, reviewing a report and a diff, the human in the loop, what to do when cut off); the resume, verify and delegate procedures and the executor prompt boilerplate use the new commands.

### Fixed

- Test isolation: the diff and handoff tests no longer share a temporary directory when the test files run in parallel.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The store stays local (`.git/agentledger`, not pushed); `task handoff` and `task export` are how it travels.

## 1.0.1 - 2026-12-03

Fixes from the first field trial of 1.0.0 (`project-history/dogfooding/RECORD_017_FIELD_TRIAL_1.md`). No change to the snapshot file format (schema stays 0.2.0).

### Fixed

- `verify`: a report line that cites a run is matched against the recorded command with quote characters ignored, so a command written with different quoting is no longer reported as contradicted. The contradiction message now says how to write the line (start it with the command, quotes aside, one command per line).
- `verify`: command or test claims in the report that cite no recorded run now lower the ceiling to `no_objections_with_unknowns` and are counted as `command_claims_unrecorded`; before, they only stayed unverified.
- `task dispatch --prompt N` refuses a prompt number that is not recorded for the task (record it with `task prompt` first, or leave out `--prompt`).
- `task verdict`: without `--actor`, the reviewer is also recorded as the actor.
- `task show`: the unknowns list now includes unverified claim counts (non-file claims, unrecorded command claims, failed, missing and stale or unknown required checks).
- Tests: the Git helper in `tests/test_store.py` no longer passes on the caller's `GIT_CONFIG_*` variables, which made two tests fail in shells that define them (seen on Windows with Git 2.56).
- CI: the test workflow runs on every pull request and push (no path filters), because the `main` ruleset requires all checks.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`).

## 1.0.0 - 2026-12-01

### Included

- Read-only Git workspace snapshots with content hashes, linked worktrees and operation-in-progress detection.
- A local task and evidence store outside the working tree: tasks, append-only events, verbatim prompts (with `--expect-sha256`), dispatch states, snapshots, imported reports, verdicts, zip export.
- `run`: records a command's exit code, output and workspace state as observed evidence.
- `verify`: compares a report with snapshots and recorded runs, and checks required checks (`task new --check`); it computes a ceiling and issues no verdict.
- `task show --workspace`: shows whether each recorded run is still current (`unchanged`, `CHANGED`, `unknown`). `task show` also lists the dispatch state of each prompt, so a retry prompt does not hide an earlier one.
- A self-contained skill with references and templates (state card, interruption record).
- Installable package with the `agentledger` command and `--version`, no dependencies.
- Git before 2.36 is supported (tested from 2.25.1); CI runs Linux, Windows and macOS on Python 3.10 and 3.13 and builds Git 2.25.1 for an extra job.

### Known limits

See `docs/LIMITS.md`. In short: command evidence is not tamper-proof and does not prove test adequacy; verification is mechanical and most non-file claims stay unverified; not a secret scanner; no sync; Python 3.14 and later, Git 2.22 to 2.25 and very large Windows repositories are not tested.

### Owner decisions still open

DEC-09 (approval workflow per capability tier) and DEC-10 (retention and pruning). Neither changes what the tool claims today.
