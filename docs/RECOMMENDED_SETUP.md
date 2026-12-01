# Recommended setup

AgentLedger works with any AI tool that can run shell commands. This page describes the setup the project's owner recommends, and says plainly which parts have been exercised.

## Roles

- **Orchestrator: Claude Desktop**, with the GitHub connector linked to your copy of this repository. The orchestrator plans the work, writes exact prompts for the executors, reads the repository and the pull requests through the connector, and verifies what the executors report. It does not need to run the code itself; it checks the ledger records, the test runs and the continuous-integration results.
- **Executors: Codex and Antigravity**, each with full access to the local repository, the file system and the Git terminal. They carry out one prompt at a time: they apply the files, run the tests, record their runs and write a report.
- **Owner: you.** You merge pull requests and run the ledger commands that record decisions and verdicts. The orchestrator gives you the exact commands.

Codex and Antigravity are preferred over smaller agents such as Cline or OpenCode: they follow long, exact prompts more reliably and can run Git and the test suite without the workarounds weaker setups needed.

## What has been exercised

AgentLedger was built with this method. Claude was the orchestrator; Codex and Cline were the executors (see [project-history/](../project-history/README.md)). **Antigravity has not yet been used on this project**, so treat it as recommended, not proven. Nothing in the tool depends on which executor you use.

## Setup steps

1. Install AgentLedger and the skill (see the [README](../README.md)); copy `skills/agentledger/` to where Claude Desktop and each executor read skills.
2. In Claude Desktop, connect the GitHub connector and grant it your repository.
3. Give each executor full access to the working copy. Without write access to `.git` and a working Python, an executor cannot record runs or commit, and it will stop. Full access means the executor can change anything in that folder, so use a dedicated clone, not your only copy.
4. Give each executor its own name (for example `codex`, `antigravity`) and use it for `--actor` in every command, so the ledger shows who did what. A reviewer must not be an executor named in the dispatch or report.
5. Work through pull requests. The orchestrator reads them through the connector; CI is the independent check.

## Limits

The ledger records what was reported and run; it does not prove an executor did what it says. See [LIMITS.md](LIMITS.md).
