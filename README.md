# AgentLedger

AgentLedger preserves durable engineering context so a different AI orchestrator can safely continue software work after context loss, session resets, usage limits, or model/provider changes.

## Current implementation

- `agentledger.snapshot`: bounded, read-only Git workspace observation (`0.2.0`).
- `scripts/agentledger-snapshot.py`: command-line entry point.
- `skills/agentledger/`: initial `resume`, `delegate`, and `verify` procedures.
- `tests/`: unit and scratch-repository integration tests.

The collector is an interim Python 3 standard-library implementation, not a final CLI language decision.

## Quick start

Requires Python 3.10+ and Git. Git compatibility on Windows/macOS and older Git releases has not yet been validated.

```bash
python -m unittest discover -s tests -v
python scripts/agentledger-snapshot.py
python scripts/agentledger-snapshot.py --pretty
python -m agentledger --help
python scripts/agentledger.py --help
```

See [docs/QUICKSTART.md](docs/QUICKSTART.md) for task store commands (`task new`, `task prompt`, `task dispatch`, `snapshot`, `report import`, `task show`, `task list`).

Run the snapshot command inside a Git repository. It prints JSON to stdout; it does not save an observation file, fetch remotes, or intentionally modify the index, refs, configuration, or working tree.

## Output and privacy defaults

- Default output is capped at 64 KiB and lists at most 50 changed paths per worktree. Counts remain complete; omitted details are marked as truncated.
- `--full` includes all changed paths and bypasses the paste-size output cap.
- Absolute repository and worktree paths are omitted by default. Changed paths are repository-relative and branch names remain visible.
- `--include-absolute-paths` opts into absolute local paths. Review output before sharing it; the collector is not a secret scanner.
- Default observations are stdout-only. No snapshot is automatically persisted in the working tree or Git common directory.

## Evidence boundaries

The collector records status for linked worktrees in the same Git common directory and counts commits reachable from local branches but from no locally available `refs/remotes/*` ref. Remote-tracking refs may be stale; no network fetch is performed.

It does not inventory ignored files, recursively inspect submodules, capture stash contents, hash file contents, fingerprint the full tree, identify who made a change, or act as a backup/recovery artifact. Collection is sequential, so concurrent changes can produce observations from slightly different moments. A pre-existing dirty file can change internally without a new path-level signal.

The skill is not yet self-contained: its collector script remains outside the skill directory, and record storage/report templates are incomplete. These are known follow-up gaps, not silently treated as solved by this collector hardening.

## Decision status

The five owner-approved decisions remain AL-D001–AL-D005 in `decisions/DECISION_REGISTER.md`. Python, stdout delivery, redaction defaults, output limits, and the decision not to hash file contents are interim technical-lead selections—not additional owner-approved decisions.
