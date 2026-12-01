# Changelog

Not yet released. This is the draft for the first release (version 1, defined in `project-history/architecture/V1_DEFINITION_PROPOSAL.md`, AL-D010). All eight criteria are met as of 2026-12-01. The package version in `agentledger/snapshot.py` is still `0.2.0`; changing it, tagging and publishing are the owner's release decision (see `project-history/architecture/RELEASE_CHECKLIST.md`).

## Included in the release candidate

- Read-only Git workspace snapshots with content hashes, linked worktrees and operation-in-progress detection.
- A local task and evidence store outside the working tree: tasks, append-only events, verbatim prompts (with `--expect-sha256`), dispatch states, snapshots, imported reports, verdicts, zip export.
- `run`: records a command's exit code, output and workspace state as observed evidence.
- `verify`: compares a report with snapshots and recorded runs, and checks required checks (`task new --check`); it computes a ceiling and issues no verdict.
- `task show --workspace`: shows whether each recorded run is still current (`unchanged`, `CHANGED`, `unknown`). `task show` also lists the dispatch state of each prompt, so a retry prompt does not hide an earlier one.
- A self-contained skill with references and templates (state card, interruption record).
- Installable package with the `agentledger` command and `--version`, no dependencies.
- Git before 2.36 is supported (tested from 2.25.1); CI runs Linux, Windows and macOS on Python 3.10 and 3.13 and builds Git 2.25.1 for an extra job; documentation-only changes skip CI.

## Known limits

See `docs/LIMITS.md`. In short: command evidence is not tamper-proof and does not prove test adequacy; verification is mechanical and most non-file claims stay unverified; not a secret scanner; no sync; Python 3.14 and later, Git 2.22 to 2.25 and very large Windows repositories are not tested.

## Owner decisions still open

DEC-09 (approval workflow per capability tier) and DEC-10 (retention and pruning). Neither changes what the tool claims today.
