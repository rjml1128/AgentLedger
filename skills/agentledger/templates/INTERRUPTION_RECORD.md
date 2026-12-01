# Interruption record

Write this when work stops before a report exists, or when a retry is pending after a report that failed, was contradicted by the records, or left work unfinished, and read it before continuing. Append a new one instead of editing an old one.

- Task id and title:
- Interrupted at (date and time) and why, if known:
- Who or what was interrupted (executor, orchestrator, tool):
- Prompts sent and prepared (each ledger prompt number, its SHA-256 and its own dispatch entry):
- Dispatch state and its evidence:
- Last recorded run (id, command, exit code) and whether the workspace changed since:
- Work present in the workspace [observed]:
  - inside the allowed paths:
  - outside the allowed paths:
  - untracked files:
- Git operation in progress (merge, rebase, none, unknown):
- What is known to be done / not done [observed or reported]:
- What is unknown:
- Retry rule: do not resend the prompt until the dispatch state is established. If it is uncertain, ask the owner first.
- Preserve: list the files and branches that must not be deleted or reverted:
- Next safe action:
