# Dogfooding Record 001 - M1 to M3.1 (2026-11-26)

**Status:** Retrospective, written by the technical lead from the previous orchestration session's exported working files. Event times below are as stored (UTC) or from commit metadata (+0800).
**Provenance:** the task store records and prompts are data from that session; claims in them are reported, not independently verified, unless stated. The raw files contain local paths and executor output and are deliberately not committed.

## What happened

AgentLedger was used to build AgentLedger. A previous technical-lead session issued exact prompts to an executor named OpenCode, and the task store recorded each cycle.

| Cycle | Task | Result | Commit |
|---|---|---|---|
| M1 | (before the store existed) | Task store: task, snapshot, prompt, dispatch, report recording | `6761e01` |
| M2 | TASK-0001 | Mechanical verify and executor self-approval guard | `6426826` |
| M3 | TASK-0002 | Tolerant report parser, snapshot content hashes, hash-aware verify, export | `80c43e8` |
| M3.1 | TASK-0003 | Real-process entrypoint smoke test, report encoding tolerance (UTF-8, UTF-16) | `b205130` |

Cycle 1 (TASK-0001) is the only fully recorded one: baseline snapshot, exact prompt (10,507 bytes), dispatch history, two end snapshots, imported report (7,018 bytes, executor OpenCode), one verification, one verdict.

## What the tool caught

- **The verifier failed on a real report.** OpenCode's TASK-0001 report used plain-text headings, not Markdown. `verify` returned `unable_to_verify` ("report has no parsable Files section"). The reviewer reconciled manually (9 reported files equal 9 observed changed paths, all in scope) and recorded `accepted`. This failure is the stated reason for M3: the M3 prompt quotes that report as its parser test fixture. The tool improved itself from its own use.
- **Pre-existing dirty files confused scope checking.** The same verification listed four untracked architecture files as scope violations although they were untracked at baseline and not touched by the executor. M3 added content hashes to resolve this. It was not re-tested for the unchanged-untracked case on Windows (AL-VAL-001 tested the changed-dirty case).
- **Windows encoding is real.** PowerShell redirection produced UTF-16 files in the exported working set. M3.1 added UTF-8/UTF-16 report tolerance; AL-VAL-001 confirmed a UTF-16 report imports and parses.

## Gaps in the ledger itself

These are failures of the process, not of the code, and they are the main lesson of this record.

1. **TASK-0002 was incomplete at export time.** The exported store showed dispatch `attempted`, three snapshots, and no prompt, report, verification or verdict, although the work was committed. **Correction (2026-11-26):** the live store has since been checked (AL-LEDGER-001) and already holds `prompt-0001.md` for TASK-0002 (sha256 `7b4a74d8...36c2`, 8,076 bytes), identical to the saved prompt file. The prompt was recorded after the export, so the earlier statement that it existed only outside the store was true of the export, not of the live store. Whether TASK-0002 has a report, verification or verdict in the live store is not yet confirmed.
2. **Every event has `actor: unknown`.** The `--actor` option was not used, so the records cannot say who did what.
3. **Dispatch "acknowledged" was recorded twice for TASK-0001, after the fact** ("recorded after completion"), which is accurate but shows the state machine was not used as the work happened.
4. **The verdict was manual.** With a verification ceiling of `unable_to_verify`, acceptance rested on the reviewer's reconciliation note, not on tool output.
5. **TASK-0003 (M3.1):** the live store holds `prompt-0001.md` (sha256 `363cbcb4...9124`, 4,125 bytes), identical to the saved prompt file. The executor's final report file exists on the owner's machine, but it has not been imported into the store. Report, verification and verdict status in the store is not yet confirmed.
6. **An orphaned experiment** remained uncommitted in a working copy (a half-finished change to `tests/test_store.py` that no longer compiled). It was discarded after review; it had been superseded by M3.1's entrypoint test.

## Windows evidence

The executor's M2 report states 21 tests passing in 62.7 s on Python 3.15.0 and Git 2.56.0.windows.2; a later run shows 36 tests in 47 s. AL-VAL-001 (see `DOGFOODING_STATUS.md`) ran all 38 in 57 s. The suite is much slower on Windows than Linux (about 57 s against 3.5 s); the cause is not investigated.

## Verdict on the idea so far

Not yet proven. One real executor claim was checked mechanically and the check failed usefully, which improved the tool. No cross-model handoff has been tested: the same orchestrator family wrote the prompts, and no one resumed from the records alone. The next dogfooding steps are: record every task completely (prompt, actor, dispatch, report, verification, reviewer verdict), then run a resume test from the state records only, following `VALIDATION_PLAN.md`.

## Corrections

- 2026-11-26: gap 1 originally said TASK-0002 had no prompt and that its exact prompt was never in the store. That was true of the exported copy only. The live store already had both the TASK-0002 and TASK-0003 prompts (verified by sha256 against the saved files in AL-LEDGER-001). Gaps 1 and 5 were rewritten; the unrecorded actor, the manual verdict and the missing close-out of reports and verdicts remain open until the live store is inspected.
