# Procedure: resume

1. Read project context, governance, decision register, current state, active task, latest run/checkpoint, and latest handoff if available.
2. Identify the project objective and current priority.
3. Separate:
   - approved decisions;
   - proposed or open design choices;
   - observed workspace facts;
   - executor/user-reported facts;
   - derived conclusions;
   - unknown or stale information.
4. Reconcile timestamps, record sequence, task/run IDs, commit IDs, and workspace observations. Do not assume the newest timestamp alone proves causality.
5. If a local snapshot is available, compare it with the last recorded snapshot. Describe drift without attributing it to a person or agent unless evidence supports attribution.
6. Identify dispatched, executing, interrupted, awaiting-report, and unverified work. With the CLI, use `task list`, `task show TASK-ID` and `task show TASK-ID --workspace` (it shows whether each recorded run is stale). If dispatch status is uncertain, ask before redispatch. If you cannot read the ledger (another computer, a chat without a shell), ask the owner to run `agentledger task handoff TASK-ID --out handoff.md` for every open task and paste it: it holds the latest prompt, report, diff, verification and the notes (reviews, owner decisions, open gates, what was not verified). For work that stopped without a report, fill in `templates/INTERRUPTION_RECORD.md` and preserve the partial work.
7. State the next safe action and the evidence needed to proceed.
8. Ask at most one question, and only if a missing fact materially changes the next action.

## Required output

- Project and objective
- Approved decisions relevant to current work
- Active task/run and last confirmed progress
- Workspace state and observation freshness
- Unverified claims, conflicts, and unknowns
- Safest next action

Write the result as `templates/STATE_CARD.md`.
