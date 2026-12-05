# Procedure: verify

1. Read the task acceptance criteria, exact dispatched prompt, baseline observation, executor report, end observation, and available diffs/evidence.
2. Compare claimed files and scope against observed changes when repository access exists.
3. Classify each material claim as observed, reported, derived, or unknown.
4. Distinguish command execution from test adequacy. A captured exit code supports that a command ran; it does not prove the tests were sufficient. Report lines that cite `[run-NNNN]` are checked by `verify` against the recorded run (command, exit code, and whether the workspace changed afterwards); lines without a run id stay unverified, and the reviewer re-runs the tests through `agentledger run` so the observation is recorded.
5. Check acceptance criteria, regressions, security implications, compatibility, and governance compliance.
6. Identify missing, contradictory, stale, or unattributed evidence.
7. Return exactly one verdict: `accepted`, `rejected`, `needs_changes`, or `unable_to_verify`.
8. Before the verdict, have the prompt, the report, the diff (`agentledger diff TASK-ID`) and the verification in front of you; `task verdict` warns when the ledger lacks one of them and `--strict` refuses. Record why a task is not accepted as a note (`task note TASK-ID --kind review`) and what you did not check as another (`--kind unverified`), so a replacement orchestrator does not accept the same mistake.
9. The executor cannot approve its own work. The orchestrator recommends; the owner retains final acceptance authority unless it is explicitly delegated. The handoff's "Working arrangement" says who holds it. See `references/EVIDENCE.md`.
