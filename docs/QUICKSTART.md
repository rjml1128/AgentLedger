# AgentLedger Quickstart

Requires Python 3.10+ and Git. Install from a checkout with `python -m pip install .` (then run `agentledger --version`), or run without installing via `python -m agentledger` or `python scripts/agentledger.py`. The examples use `python -m agentledger`; after installing you can write `agentledger` instead. Limits and privacy notes are in [LIMITS.md](LIMITS.md).

## Store Location

- Default: `<git-common-dir>/agentledger/` (outside the Git working tree).
- Override: `--store PATH` or environment variable `AGENTLEDGER_HOME`.
- Common options on all commands: `--repo PATH` (default `.`), `--store PATH`, `--json`, `--actor NAME` (default `unknown`).

## Commands

```bash
# 1. Create a task and capture a baseline snapshot
python -m agentledger task new --title "Fix parser" --objective "Handle edge case" --allowed agentledger/

# 2. Store verbatim prompt bytes (--file or --stdin)
python -m agentledger task prompt TASK-0001 --file prompt.md
# Optional: refuse to store the prompt unless it matches the hash the orchestrator issued
# (CRLF and trailing newlines are normalized; nothing is stored on a mismatch)
python -m agentledger task prompt TASK-0001 --file prompt.md --expect-sha256 HASH

# 3. Record dispatch state (prepared | attempted | acknowledged | uncertain)
python -m agentledger task dispatch TASK-0001 --state prepared --prompt 1
python -m agentledger task dispatch TASK-0001 --state attempted --prompt 1 --executor worker-1

# 4. Capture additional snapshots (baseline | checkpoint | end)
python -m agentledger snapshot --task TASK-0001 --label end --note "After changes"

# 5. Import an executor/human report verbatim (--file or --stdin; UTF-8, UTF-8 BOM, UTF-16 LE/BE)
python -m agentledger report import TASK-0001 --file report.md --executor worker-1

# 6. Inspect task summary (with observed / reported / unknown provenance) or list tasks
python -m agentledger task show TASK-0001
# Add --workspace to compare each recorded run with the current workspace (unchanged, CHANGED, or unknown); it starts Git and writes nothing. A commit moves HEAD, so runs made before a commit then show CHANGED even if the contents are identical: it can raise a false alarm, never false comfort
python -m agentledger task show TASK-0001 --workspace
python -m agentledger task list

# 7. Mechanically verify report claims against baseline and end snapshots
#    Ceilings: unable_to_verify | needs_changes | no_objections_with_unknowns | no_mechanical_objections
python -m agentledger verify TASK-0001

# 8. Record a reviewer verdict (cannot be an executor named in dispatch/report)
python -m agentledger task verdict TASK-0001 --verdict accepted --reviewer lead

# 9. Export a task directory and SHA-256 manifest to a zip archive
python -m agentledger export TASK-0001

# 10. Collect a standalone snapshot without content hashing (--no-hash)
python scripts/agentledger-snapshot.py --no-hash
```

## Recording commands

`python -m agentledger run TASK-ID [--actor NAME] [--timeout SECONDS] [--shell] -- COMMAND [ARGS...]` runs the command in the repository, prints its output, and records what happened as observed evidence under the task: the command, exit code, timing, the output (stored up to 1 MiB, hashed in full) and a digest of the workspace before and after. Put the options before `--`. The process exit code is the command's own (124 on timeout, 127 if it could not start; 2 is also used for AgentLedger's own errors, so use `--json` when it matters). Two runs with the same `workspace_after` digest ran against the same HEAD and changed-file contents. Run tests through it, for example `python -m agentledger run TASK-0001 --actor worker-1 -- python -m unittest discover -s tests`, so a "tests passed" claim can be checked. Output may contain sensitive text. Reports cite a run by ending a line with `[run-NNNN]`; `verify` then checks the command, the exit code and whether the workspace changed after the run (stale runs lower the ceiling to `no_objections_with_unknowns`; a wrong or missing run, or a claim that contradicts the run, gives `needs_changes`).

**Required checks.** `task new ... --check "COMMAND"` (repeatable) declares a command that must have a passing recorded run. `verify` judges each one by the latest recorded run of exactly that command (any actor, so a reviewer's re-run counts): `met` (exit 0 on the final workspace state), `failed` (lowers the ceiling to `needs_changes`), `stale`, `freshness_unknown` or `missing` (each caps the ceiling at `no_objections_with_unknowns`). A met check never raises the ceiling by itself. The check text must equal the run's command (same arguments; spaces and letter case are ignored; the program may be written with or without its directory). Declaring a check needs no report line, but it is only as meaningful as the command: the tool does not judge whether that command is a sufficient test.

## Operations in progress

Each worktree in a snapshot has `operation_in_progress`: `state` is `none`, `in_progress` (a merge, rebase, cherry-pick, revert, am or bisect is paused or running; see `operations`), `conflicts_only` (unmerged paths but no operation) or `unknown`. A snapshot taken in `in_progress` or `conflicts_only` state is not a clean baseline; resolve or abort the operation first. `verify` reads this field from the baseline and end snapshots: if either is not `none`, the mechanical ceiling is at most `no_objections_with_unknowns` and the reason names the snapshot and operation. Snapshots taken before this field existed only produce a warning.

## T0 (Chat-Only) Compatibility

Every stored record (`task.json`, `events.jsonl`, `prompts/prompt-NNNN.md`, `snapshots/<label>-NNNN.json`, `reports/report-NNNN.md`) is a plain UTF-8 file that a user can paste or attach directly in a chat session without special tooling.
