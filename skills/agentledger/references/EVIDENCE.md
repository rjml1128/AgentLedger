# Evidence, verification and verdicts

## Provenance labels

Every fact is one of:
- **observed**: the tool saw it itself (a Git snapshot, a recorded command run).
- **reported**: someone said it (an executor's report, the task text, a dispatch entry).
- **derived**: computed by the tool from the other two (a verification result).
- **unknown**: nobody has recorded it.

Write the label next to each claim in your own summaries. Never turn a reported fact into an observed one.

## What the records can and cannot prove

- A recorded run proves that a command exited with a code at that time on that workspace. It does not prove the tests were sufficient, and it is not tamper-proof: whoever runs the command writes the record.
- Dispatch `attempted` does not mean the executor received or started the prompt. Only `acknowledged` means the executor confirmed it. If it is uncertain, ask before sending the prompt again and never resend work only because no report arrived.
- A saved prompt proves what was recorded, not what the executor ran. Compare the hash the executor prints with the hash that was issued; a missing or different hash means the task did not run from the issued prompt.

## Verification ceilings

`verify` returns the highest conclusion the evidence supports:
- `unable_to_verify`, `needs_changes`, `no_objections_with_unknowns`, `no_mechanical_objections`.
- A claim that cites `[run-NNNN]` is checked against that run: `corroborated`, `corroborated_stale` (the workspace changed after the run), `corroborated_freshness_unknown`, or `contradicted`. A claim without a run id stays unverified, and a line in a Commands or Tests section that cites no recorded run (anything except "none") caps the ceiling at `no_objections_with_unknowns`; the count is `command_claims_unrecorded`. Run the command with `run` and cite `[run-NNNN]` to lift the cap.
- A declared required check is judged by the latest recorded run of exactly that command, from any actor: `met` (exit 0 on the final state), `failed` (ceiling `needs_changes`), `stale`, `freshness_unknown` or `missing` (each caps the ceiling at `no_objections_with_unknowns`). A met check never raises the ceiling.
- A snapshot taken during a merge, rebase or similar operation is not a clean baseline; the ceiling is capped.
- Changes outside the allowed paths are scope violations. Hand-check anything the tool marks unverified.

## Reading the numbers in a verify result

- `corroborated`, `contradicted`, `unverifiable`: the report's claims about which files changed, compared with what the baseline and end snapshots show. Corroborated: the snapshots agree. Contradicted: they disagree. Unverifiable: the snapshots cannot say (for example the path was already modified before the task started).
- `unreported`: paths that changed in the workspace and that the report does not mention.
- `scope_violations`: changed paths outside the allowed paths (or inside the excluded ones). `scope_unknown`: paths whose status cannot be told. `ambiguous_preexisting`: paths that were already modified at the baseline, so their change cannot be attributed to the task.
- `unverified_non_file_claims`: every other statement in the report (prose, "all tests pass", test counts without a run id). The tool does not check them; neither does a high ceiling.
- `command_claims_corroborated`, `_stale_or_unknown`, `_contradicted`: report lines that cite `[run-NNNN]`, checked against that run's recorded command and exit code (see the ceiling rules above).
- `checks_met`, `checks_failed`, `checks_stale_or_unknown`, `checks_missing`: the task's declared required checks, each judged by the latest recorded run of exactly that command.

## Where the records are

Under the store, each task has a folder `tasks/TASK-NNNN/` with `task.json`, `events.jsonl` (every event in order, including each dispatch entry), `prompts/`, `snapshots/`, `runs/` (`run-NNNN.json` and its `.out`), `reports/`, and `verification/` (`verification-NNNN.json` and `.md`). `task show TASK-NNNN` summarizes them.

Dispatch is recorded per prompt. The "Dispatch state" headline of `task show` is the latest dispatch entry only, and it can belong to a newer prompt than the one that was actually sent (for example a retry prompt marked `prepared` after an earlier prompt was `attempted`). Under it, "Dispatch by prompt" lists the latest state of each prompt with its executor and note. Read that list, and `events.jsonl` for the full history, before saying what happened to each prompt.

## Verdicts

- Exactly one of `accepted`, `rejected`, `needs_changes`, `unable_to_verify`.
- The executor cannot approve its own work; the tool refuses a reviewer who is an executor of the task.
- The orchestrator may recommend a verdict. Who may decide is written in the project's handoff under "Working arrangement"; if it says nothing, the owner decides.
- After recording a verdict, confirm it with `task show`: the latest verdict, its recorder and its note are printed. A refused command leaves the earlier entry in place.

## Checks the orchestrator makes on every executor task

1. The prompt hash the executor printed equals the issued hash, and the saved prompt exists in the ledger.
2. The executor recorded no verdict of its own.
3. The branch, task number and files are the expected ones; if an expected branch or file already existed, the work was not done as instructed.
4. Re-run the required checks yourself through `run` on the final state, and read the diff.
5. Compare the report with the snapshots through `verify`, then with `task show --workspace`.
6. Preserve partial or out-of-scope work. Never delete or revert it without the owner's say-so.
