# Procedure: verify

1. Read the task acceptance criteria, exact dispatched prompt, baseline observation, executor report, end observation, and available diffs/evidence.
2. Compare claimed files and scope against observed changes when repository access exists.
3. Classify each material claim as observed, reported, derived, or unknown.
4. Distinguish command execution from test adequacy. A captured exit code supports that a command ran; it does not prove the tests were sufficient.
5. Check acceptance criteria, regressions, security implications, compatibility, and governance compliance.
6. Identify missing, contradictory, stale, or unattributed evidence.
7. Return exactly one verdict: `accepted`, `rejected`, `needs_changes`, or `unable_to_verify`.
8. The executor cannot approve its own work. The orchestrator recommends; the owner retains final acceptance authority unless explicitly delegated.
