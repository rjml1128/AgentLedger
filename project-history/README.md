# Project history

AgentLedger was built by using itself. An AI orchestrator (the "technical lead") wrote exact prompts, weaker coding agents carried them out, and the orchestrator verified each result from the recorded evidence before the project owner merged it. These folders are the working records of that process, kept because they show how the tool behaved on real work and why some decisions were made. **You do not need any of this to use AgentLedger.** The contributor rules are in [../CONTRIBUTING.md](../CONTRIBUTING.md).

| Folder or file | What it is |
|---|---|
| `dogfooding/` | Numbered records of each stage: what was built, how the task ran, what went wrong, what was learned, and the four resume tests. |
| `decisions/` | The decision register: owner-approved decisions and interim technical selections. |
| `handoffs/` | The latest handoff written for the next orchestrator. It is a snapshot of the situation on its date, not a description of the current code. |
| `architecture/` | Design documents, including the version 1 definition and the release checklist. |
| `archive/` | The original specification the project started from. |
| `reports/` | Early reports (an implementation report, a pre-commit validation, an architecture review adjudication, a dogfooding status). |
| `GOVERNANCE.md` | The working rules used during development. |

Two things to know when reading them:

- **Paths.** These documents were written when the folders sat at the repository root. A path such as `decisions/DECISION_REGISTER.md` or `handoffs/LATEST_HANDOFF.md` inside them now lives under `project-history/`.
- **Names.** "Owner" is the person who decides and merges; "technical lead" is the orchestrating AI; "executor" is the coding agent that carries out a prompt (Cline, Codex and OpenCode appear). Some records mention the owner's local folders and tools; they are kept as written.

They are history, not documentation: statements in older records may have been superseded by later ones. The README and `docs/` describe the current tool.

## Executor labels

Records and ledger entries that name the executor `cline` refer to work done in the Antigravity IDE, where the Cline extension runs; the label was kept for continuity. Work labeled `codex` was done in Codex.
