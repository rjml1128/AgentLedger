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

All three cycles are fully recorded in the live store (task show, 2026-11-26): prompt, executor report (executor OpenCode), baseline and end snapshots, one verification, and a verdict `accepted` by `Claude`. At export time TASK-0002 looked incomplete; the live store shows it was not. Verification ceilings: TASK-0001 `unable_to_verify`; TASK-0002 `no_objections_with_unknowns` (8 corroborated, 0 contradicted, 4 `ambiguous_preexisting`, 4 `scope_unknown`, 25 unverified non-file claims); TASK-0003 `no_mechanical_objections` (5 corroborated, 0 scope violations, 0 ambiguous, 32 unverified non-file claims).

## What the tool caught

- **The verifier failed on a real report.** OpenCode's TASK-0001 report used plain-text headings, not Markdown. `verify` returned `unable_to_verify` ("report has no parsable Files section"). The reviewer reconciled manually (9 reported files equal 9 observed changed paths, all in scope) and recorded `accepted`. This failure is the stated reason for M3: the M3 prompt quotes that report as its parser test fixture. The tool improved itself from its own use.
- **Pre-existing dirty files confused scope checking, then did not.** The TASK-0001 verification listed four untracked architecture files as scope violations although they were untracked at baseline and untouched by the executor. After M3 added content hashes, TASK-0002 (whose baseline predates hashing) classed them `ambiguous_preexisting` instead of violations, and TASK-0003 (baseline with hashes, same four files untracked at baseline and end) reported 0 scope violations and 0 ambiguous. That is the unchanged-untracked case, now observed working on Windows (derived by the tool from the owner's live store).
- **Windows encoding is real.** PowerShell redirection produced UTF-16 files in the exported working set. M3.1 added UTF-8/UTF-16 report tolerance; AL-VAL-001 confirmed a UTF-16 report imports and parses.

## Gaps that remain

The ledger is in better shape than the first draft of this record said. What is still weak:

1. **Most acceptance rests on unverified claims.** Verification checks file claims against snapshots, but it cannot check "tests passed" or "ran command X": TASK-0002 had 25 unverified non-file claims and TASK-0003 had 32, and both were accepted. The verifier is honest about this (it says `unknown`), but the reviewer has to weigh those claims by hand. A command-evidence mechanism was explicitly left out of scope in the M3 and M3.1 prompts.
2. **Actor attribution is unconfirmed.** Events in the exported TASK-0001 and TASK-0002 records show `actor: unknown`. `task show` does not display actors, so whether later events carry one is not confirmed.
3. **Dispatch states were recorded after the fact.** "Acknowledged" appears with two history entries on each task; for TASK-0001 the note says it was recorded after completion. The state machine was not used as the work happened.
4. **The TASK-0001 verdict was manual,** because its verification ceiling was `unable_to_verify`. That is what M3 fixed; the later verdicts rest on tool output with unknowns listed.
5. **The M3.1 executor report file** also sits outside the store (in the owner's temp folder) in addition to the imported copy; harmless, but the imported copy is the record.
6. **An orphaned experiment** remained uncommitted in a working copy (a half-finished change to `tests/test_store.py` that no longer compiled). It was discarded after review; M3.1's entrypoint test superseded it.

## Windows evidence

The executor's M2 report states 21 tests passing in 62.7 s on Python 3.15.0 and Git 2.56.0.windows.2; a later run shows 36 tests in 47 s. AL-VAL-001 (see `DOGFOODING_STATUS.md`) ran all 38 in 57 s. The suite is much slower on Windows than Linux (about 57 s against 3.5 s); the cause is not investigated.

## Verdict on the idea so far

Not yet proven. One real executor claim was checked mechanically and the check failed usefully, which improved the tool. No cross-model handoff has been tested: the same orchestrator family wrote the prompts, and no one resumed from the records alone. The next dogfooding steps are: record every task completely (prompt, actor, dispatch, report, verification, reviewer verdict), then run a resume test from the state records only, following `VALIDATION_PLAN.md`.

## Corrections

- 2026-11-26 (1): an earlier draft said TASK-0002 had no prompt and that its exact prompt was never in the store. That was true of the exported copy only; the live store held both prompts (sha256 verified against the saved files in AL-LEDGER-001).
- 2026-11-26 (2): an earlier draft also said TASK-0002 was never closed and TASK-0003's completeness was unknown. The owner's `task show` output shows both are complete (report, verification, verdict). The "Gaps" section was rewritten around what really remains, and the "unchanged-untracked path" case was marked observed rather than untested.
