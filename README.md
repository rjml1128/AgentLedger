# AgentLedger

AgentLedger keeps durable engineering records, outside the chat, so that when an AI session ends, a different AI (or you) can pick the work up without guessing.

It is a small Python command line tool with no dependencies, plus a skill (a folder of instructions) that tells an AI orchestrator how to use it. You describe a task, send it to a coding agent, and AgentLedger records what was asked, what was sent, what the agent said it did, and what really happened in the Git workspace. It then checks the agent's report against that evidence. It never decides for you whether the work is good.

## Why

If you work with AI coding agents, you probably hit these:

- The session runs out of context or usage and the next one starts from nothing.
- An agent says "done, all tests pass" and you cannot tell whether that is true.
- You delegate to a cheaper or local model, and have no record of what it was actually told or what it changed.
- Nobody knows whether a task was ever sent, or whether the results you see are still current.

AgentLedger answers those with plain files: every record says whether it was **observed** by the tool, **reported** by someone, **derived** by the tool, or is **unknown**.

## What you get

- **Workspace snapshots**: a read-only picture of the Git state (changed files with content hashes, branches, linked worktrees, merges in progress).
- **A task store**: tasks, append-only events, the exact prompt that was sent (optionally checked against a hash), dispatch states, snapshots, imported reports, verdicts, and a zip export. It lives inside the repository's `.git` directory, never in your working tree.
- **Recorded command runs**: `agentledger run TASK -- COMMAND` runs a command, and records its exit code, output and what it did to the workspace.
- **Mechanical verification**: `agentledger verify TASK` compares a report with the snapshots and the recorded runs, checks the task's required checks, and prints a ceiling such as `needs_changes` or `no_mechanical_objections`. A ceiling is not a verdict.
- **Freshness**: `task show --workspace` tells you whether each recorded run still matches the current files.
- **A skill** (`skills/agentledger/`): resume, delegate and verify procedures, command and evidence references, and templates (task, executor prompt and report, state card, interruption record), written so an AI that has only that folder can work.

## Install

You need Python 3.10 or later and Git (2.25 or later is tested; 2.22 is the hard minimum). There are no Python dependencies.

```bash
git clone https://github.com/rjml1128/AgentLedger.git
cd AgentLedger
python -m pip install .
agentledger --version
```

If the shell says `agentledger` is not found (on Windows the pip `Scripts` folder is often not on `PATH`), use `python -m agentledger` instead; it behaves the same and works from any folder.

For the setup the project recommends (Claude Desktop as orchestrator with the GitHub connector; Codex and Antigravity as executors with full local access), see [docs/RECOMMENDED_SETUP.md](docs/RECOMMENDED_SETUP.md).

`python -m agentledger` works from a checkout without installing, which is also the way to use it on a machine that cannot reach PyPI (`python -m pip install .` needs to download the build tool `setuptools`; offline, use `python -m pip install --no-build-isolation .` with setuptools already installed, or run from the checkout). To use the skill, copy the `skills/agentledger/` folder to where your AI tool reads skills.

## A five-minute tour

Run these inside any Git repository:

```bash
agentledger task new --title "Fix parser" --objective "Handle the empty-input case" --allowed src/ tests/ --check "python -m unittest"
agentledger task prompt TASK-0001 --file prompt.md           # store the exact prompt you send
agentledger task dispatch TASK-0001 --state attempted --prompt 1 --executor worker-1
# ... the agent works; it records its test runs with:
agentledger run TASK-0001 --actor worker-1 -- python -m unittest
agentledger snapshot --task TASK-0001 --label end
agentledger diff TASK-0001                                   # store what changed, new files included (--base main if committed)
agentledger report import TASK-0001 --file report.md --executor worker-1
agentledger verify TASK-0001                                 # claims vs evidence; prints a ceiling
agentledger task verdict TASK-0001 --verdict accepted --reviewer you --note "checked the diff"
agentledger task show TASK-0001 --workspace                  # everything, with provenance labels
agentledger task handoff TASK-0001 --out handoff.md          # a paste-able packet for whoever continues the work
```

The full list of commands is in [docs/QUICKSTART.md](docs/QUICKSTART.md), and the skill's own reference is `skills/agentledger/references/CLI.md`.

## Know the limits

- Command evidence is **not tamper-proof**: the records are plain files, and a passing run does not show that the tests were good enough.
- `verify` is **mechanical**: it compares claims with recorded evidence. Most statements in a prose report stay unverified.
- Dispatch state `attempted` never proves that an agent received a prompt.
- AgentLedger is **not a secret scanner**. Prompts, reports and exports can contain sensitive text; nothing is published or synced for you.
- It was built and tested by using it on itself, with a small number of AI models. It is validated on Linux, Windows and macOS with Python 3.10 and 3.13, and on Git 2.25.1 (Linux).

Read [docs/LIMITS.md](docs/LIMITS.md) before relying on a record.

## Status

This is version 1 of an interim implementation in Python's standard library. See [CHANGELOG.md](CHANGELOG.md) for what is included and what is not.

## How this project was built

AgentLedger was developed using itself: an AI orchestrator wrote exact prompts, weaker coding agents carried them out, and the orchestrator verified the results from the records. The decisions, handoffs, test records and design documents from that work are kept in [project-history/](project-history/README.md). You do not need to read them to use the tool.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE).
