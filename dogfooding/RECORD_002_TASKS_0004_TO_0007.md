# Dogfooding Record 002 - TASK-0004 to TASK-0007 (2026-11-26 to 2026-11-27)

**Status:** written by the technical lead from the task store output the owner pasted, the executor's final reports, and the technical lead's own review runs. Reported means said by the executor; observed means seen by the technical lead.
**Provenance note:** the raw store files are not committed (they contain local paths and executor output).

## What happened

| Task | Change | Commit / merge | Ceiling | Claims |
|---|---|---|---|---|
| TASK-0004 (AL-OP-001) | `operation_in_progress` in snapshots | `1370483` / `1e95fba` | `no_mechanical_objections` | 21 unverified |
| TASK-0005 (AL-VER-001) | `verify` caps its ceiling for snapshots taken mid-operation | `d17a13c` / `d6f9f59` | `no_mechanical_objections` | 3 files corroborated, 21 unverified |
| TASK-0006 (AL-CMD-001) | `run` command: command runs recorded as observed evidence | `a342128` / `b1da501` | `no_mechanical_objections` | 5 files corroborated, 22 unverified |
| TASK-0007 (AL-CMD-002) | `verify` checks report lines citing `[run-NNNN]` | `d17576f` / `2253e68` | `no_mechanical_objections` | 7 files corroborated, 2 command lines corroborated, 8 unverified |

All four were accepted by the technical lead after an independent review (branch checked out, suite re-run, diff read). Verdicts were recorded through the store: TASK-0004 by the owner running the command, TASK-0005 to TASK-0007 by the executor Cline on the technical lead's instruction with `--reviewer technical-lead --actor cline`.

## What the tool caught or improved

- **First mechanical check of executor command claims (TASK-0007).** Cline ran the full suite through `agentledger run` (`run-0001`, exit 0) and cited it twice in the report; `verify` corroborated both lines, on the same workspace state as the end snapshot. Before TASK-0006 such lines were never checked.
- **A flaw in the technical lead's own test surfaced on Windows (TASK-0007).** The test assumed a `.exe` program name is always written without its suffix; with `python.exe` the test failed on Windows. Cline made the smallest fix in the new code (also accept the `.exe` spelling), reported it as a deviation, and the technical lead checked it directly.
- **The prompt as the ledger records it.** From TASK-0005 the stored prompt hash equals the hash the technical lead issued (TASK-0006: the issued file plus one trailing newline; TASK-0007: exactly equal). From TASK-0006 the prompt arrives in the chat message and the executor writes it to a file, compares a normalized SHA-256 and stops on a mismatch; both hashes matched.
- **Review before merge is not yet reliable.** PR #6 (TASK-0005) was merged before the technical lead had reviewed it. The review of the merged code found nothing wrong, and TASK-0005's verdict note says the review came after the merge. PRs #8 and #9 were reviewed first.
- **The technical lead omitted a step once.** The first AL-VER-001 prompt gave the executor a file to read but not the message to start it; the owner pointed this out and the prompt format changed to a single paste-in message.

## Gaps that remain

1. **Evidence is about what ran, not whether it was enough.** A recorded `exit 0` supports "this command ran and succeeded on this workspace state"; it does not say the tests cover the change. 8 to 22 non-file claims per task are still unverified, because executors cite a run only for the suite and not for other commands.
2. **Run evidence is not tamper-proof.** The store is plain files; an executor with write access could alter a record. The tool says so; it detects honest mistakes (stale, wrong command, wrong exit code), not forgery.
3. **Windows suite time is growing.** Executor-reported: 49 tests 79 s, 54 tests 90 s, 64 tests 118 s, 76 tests 165 s, against about 10 s on Linux. The cause is not investigated; the new tests take snapshots, which are slow on Windows.
4. **Dispatch states.** From TASK-0005 the prompt required the executor to record `prepared` and `attempted` before any edit. Whether the timestamps in the store confirm that order was not independently checked.
5. **Actor attribution.** New events carry the actor passed to `--actor`. Verdict events say `cline` although the decision is the technical lead's; the note says so. The tool compares names, not identities.
6. **Not yet exercised.** A real cross-model resume test from the records alone; macOS and an older Git; the default-store location on Windows.

## Verdict on the idea so far

Better than at Record 001: command claims can now be checked, and the review cycle (prompt hash, stored prompt, run evidence, verification, verdict) is complete for four tasks in a row. Still unproven: the core claim that a different orchestrator can continue from the records alone.
