# AgentLedger — Workspace Observation Implementation Gap Assessment

**Version:** 0.1.0-draft  
**Status:** Proposed, pending owner approval  
**Date:** 2026-11-25  
**Applies to:** AgentLedger project, `C:\Users\eajii\Desktop\AgentLedger`  
**Implementation baseline:** Snapshot collector 0.2.0 (`agentledger/snapshot.py`, 447 lines)  
**Test baseline:** `tests/test_snapshot.py` (292 lines, 17 tests: 16 passed, 1 skipped on Windows)

> **Update 2026-11-26 (technical-lead takeover):** the baseline above is outdated. At commit `bed733d`, `snapshot.py` is 535 lines, `tests/test_snapshot.py` has 19 tests, and the project also contains a task store (`store.py`), mechanical verifier (`verify.py`) and CLI (`cli.py`) with 19 more tests (38 in total; all pass on Linux, Python 3.13, Git 2.43). Content hashing (AL-TL006) and a local store (AL-TL007) exist, so the "no content hash" and "no persistence" rows below are partly out of date: a store persists tasks, snapshots and reports outside the working tree, but canonical storage (DEC-01 to DEC-03) is still undecided. Operation-in-progress detection is still not implemented. The rest of this document is unchanged.

This document identifies what the current 0.2.0 implementation already does, partially does, and does not do relative to the Workspace Observation and Evidence Contract specification.

**Separation of concerns:**
- **Contract gaps** — requirements in the specification that have no corresponding design or code.
- **Collector implementation gaps** — requirements designed but not fully implemented in `agentledger/snapshot.py`.
- **Executor-reporting gaps** — task and execution events that require executor/orchestrator reporting, not Git observation.
- **Storage/synchronization gaps** — persistence, location, and sync mechanisms not yet defined.
- **Recovery-artifact gaps** — patch/archive/WIP commit mechanisms not yet defined.
- **Skill and packaging gaps** — skill self-containment, templates, packaging not yet complete.
- **Platform-validation gaps** — macOS, older Git, Windows, large repositories, concurrency not yet validated.

No implementation work is performed by this document. It recommends a sequence but does not implement it.

---

## 1. Contract Gaps

These are requirements in the specification that have no corresponding design or code anywhere in the project.

| Contract section | Requirement | Status | Evidence |
|------------------|-------------|--------|----------|
| §5 (four record categories) | Category C (recovery artifacts) boundary and authorization | No design or code | README: "Default observations are stdout-only. No snapshot is automatically persisted" |
| §5 (four record categories) | Category D (handoff packages) boundary and references | No design or code | LATEST_HANDOFF.md exists but is a single Markdown file, not a structured package format |
| §7 (evidence provenance model) | Four classifications (`observed`/`reported`/`derived`/`unknown`) | No code; specified only in this contract | No evidence envelope fields in collector output |
| §8 (common evidence metadata) | Source, time, scope, freshness, reproducibility, attribution fields | Partially — collector has `collected_at`, `time_source`; missing `source_id`, `source_version`, `freshness_notes`, `reproducible`, `actor_attribution`, `source_references` | Collector output lacks most evidence metadata fields |
| §9 (task and execution event model) | Task lifecycle, executor assignment, prompt dispatch, verification verdicts | No code; procedures exist in `skills/agentledger/procedures/` but no data model | `skills/agentledger/templates/TASK.md` exists as a template, not a schema |
| §10 (common evidence metadata) | Common evidence envelope | No code | Collector output is ad-hoc JSON, not an envelope |
| §11 (freshness/staleness/consistency) | Staleness states, freshness requirements at resume, reconciliation | No code | Handoff references staleness conceptually but no machine-readable staleness field |
| §12 (lifecycle and reconciliation) | Capture points at task start, before Git operations, after completion, after interruption, on status request, at resume | No code; procedures describe steps but no automation | `skills/agentledger/procedures/` documents steps manually |
| §13 (recovery-artifact boundary) | Patch/archive/WIP commit authorization boundaries | No code; GOVERNANCE.md §4 defines protected operations | No recovery artifact creation mechanism exists |
| §14 (handoff-package boundary) | Handoff package structure and references | No code; `handoffs/LATEST_HANDOFF.md` is a single Markdown file | No structured handoff package format |
| §16 (storage and synchronization) | Three-plane storage proposal, trade-offs | No code; storage location unresolved | DECISION_REGISTER.md open questions list storage location as unresolved |
| §17 (privacy and security) | Path redaction by default, no secret scanner claim, manual review | Partially — collector redacts absolute paths by default; README states "not a secret scanner" | No automated secret scanning; manual review required |
| §18 (failure and partial-collection handling) | Collector unavailable, Git unavailable, bare repo, inaccessible worktree, partial collection, truncation, concurrent changes, stale observations | Partially — collector handles non-repository, bare repo, inaccessible worktree, truncation; stale observations documented but not machine-readable | Collector returns errors for non-repository and bare repo; limitations list documents staleness |

---

## 2. Collector Implementation Gaps

These are requirements designed in the specification but not fully implemented in `agentledger/snapshot.py`.

| Domain | Requirement | Current implementation | Gap |
|--------|-------------|----------------------|-----|
| Domain 1 (Repository identity) | Repository root, common dir, branch, HEAD, remote names, git version | Implemented | None |
| Domain 1 | Remote URLs not collected (privacy) | Implemented (names only) | None — intentional design choice |
| Domain 1 | Absolute paths redacted by default | Implemented (`--include-absolute-paths` opts in) | None |
| Domain 2 (Worktrees) | Worktrees in same Git common directory | Implemented | None |
| Domain 2 | Per-worktree branch and HEAD | Implemented | None |
| Domain 2 | Per-worktree dirty state | Implemented | None |
| Domain 2 | Missing/inaccessible worktrees | Implemented (`status_collected = false`) | None |
| Domain 2 | Worktree inventory truncation (cap at 50) | Implemented | None |
| Domain 2 | Current worktree always included | Implemented | None |
| Domain 2 | Separate clones not visible | Documented limitation only | No code (documented limitation) |
| Domain 2 | Worktrees outside common directory not visible | Documented limitation only | No code (documented limitation) |
| Domain 3 (Branch/commit) | Local branches with HEAD commits | Implemented | None |
| Domain 3 | Configured upstream tracking ref | Implemented | None |
| Domain 3 | Ahead/behind vs upstream | Implemented | None |
| Domain 3 | Gone upstream detected | Implemented | None |
| Domain 3 | Branches with no upstream | Implemented | None |
| Domain 3 | Local-only commits per branch | Implemented | None |
| Domain 3 | Repository-level local-only commits count | Implemented | None |
| Domain 3 | Remote-tracking ref staleness | Documented limitation (no fetch) | No code — intentional (no network) |
| Domain 3 | Current server state not observable | Documented limitation | No code — intentional (no network) |
| Domain 4 (Working tree) | Staged/unstaged/untracked changes | Implemented | None |
| Domain 4 | Renamed/copied files with source/destination | Implemented (NUL-delimited parsing) | None |
| Domain 4 | Deleted files | Implemented (via XY column) | None |
| Domain 4 | Unmerged conflicts | Parser supports record type `u` | None |
| Domain 4 | Ignored files parsed but excluded from counts | Implemented (parsed, excluded) | None |
| Domain 4 | Ignored-file inventory | Not collected (documented limitation) | No code — intentional |
| Domain 5 (Operation-in-progress) | Merge/rebase/cherry-pick/revert detection | Implemented after this baseline (AL-OP-001, `1e95fba`) | `snapshot.py` now reports `operation_in_progress` per worktree from `MERGE_HEAD`, `rebase-merge`, `rebase-apply`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `BISECT_START` and `sequencer`; `conflicts_only` covers unmerged paths with no operation. |
| Domain 5 | Unmerged conflicts | Parser supports record type `u` | None |
| Domain 6 (Stash) | Stash count | Implemented | None |
| Domain 6 | Stash contents | Not captured (count only) | No code — documented limitation |
| Domain 7 (Completeness/freshness) | Collection timestamp with time source | Implemented | None |
| Domain 7 | Per-worktree and per-domain errors | Implemented | None |
| Domain 7 | Truncation indicators | Implemented | None |
| Domain 7 | Explicit limitations list | Implemented (11 items) | None |
| Domain 7 | Sequential collection not atomic | Documented limitation | No code — design constraint |

**Additional collector code-quality observations:**
- `snapshot.py` is 447 lines, single file, Python standard library only.
- `_decode` uses `value.decode("utf-8", errors="surrogateescape")` for cross-platform byte preservation (fixed from `os.fsdecode` which raised `UnicodeDecodeError` on Windows for non-UTF-8 bytes).
- Every Git invocation uses `--no-optional-locks`, `-c core.fsmonitor=false`, `GIT_OPTIONAL_LOCKS=0`.
- No `git diff --stat` calls (removed per P0 Finding 4).
- `_bounded_payload` enforces 64 KiB default cap with graceful degradation.
- `VERSION = "0.2.0"`, `SCHEMA_VERSION = "0.2.0"`; `__init__.py` imports `VERSION` as `__version__` (single source of truth).

---

## 3. Executor-Reporting Gaps

These are task and execution events that require executor/orchestrator/human reporting, not Git observation. No code exists for any of these.

| Event | Required fields | Current status | Evidence |
|-------|----------------|---------------|----------|
| Task created | Task ID, objective, scope, acceptance criteria, constraints | No code; `skills/agentledger/templates/TASK.md` is a template | Template exists, no schema or validation |
| Executor assigned | Executor ID, capability profile, assignment time | No code | None |
| Prompt dispatched | Prompt text or durable reference, dispatch time, dispatch state | No code; `skills/agentledger/procedures/delegate.md` step 5 says "Preserve the exact prompt actually sent" | Procedure documented, no implementation |
| Executor started | Start time, executor confirmation | No code | None |
| Progress report | Files touched, commands run, intermediate findings | No code | None |
| Command/test report | Command, exit code, output reference, test results | No code | None |
| Interruption | Interruption time, partial work, last known state | No code | None |
| Completion report | Files changed, deviations, limitations, unfinished work | No code | None |
| Verification verdict | Verdict (`accepted`/`rejected`/`needs_changes`/`unable_to_verify`), evidence reference | No code; `skills/agentledger/procedures/verify.md` step 7 defines verdicts | Procedure documented, no implementation |
| Abandonment | Reason, last known state | No code | None |

**Key finding:** Git cannot establish any of these events. They require executor, orchestrator, human, or trusted integration reporting. A dirty worktree must never be interpreted as proof of executor activity.

---

## 4. Storage/Synchronization Gaps

| Requirement | Current status | Evidence |
|-------------|---------------|----------|
| Canonical storage location | Unresolved | DECISION_REGISTER.md open questions; BASELINE.md §6 |
| Persistence model | Unresolved (AL-TL002 interim: stdout-only) | DECISION_REGISTER.md; IMPLEMENTATION_REPORT_002.md §3 |
| Storage synchronization | Unresolved (AL-P002 proposed, not approved) | DECISION_REGISTER.md |
| Local observations persistence | Not implemented (stdout-only) | README §Output and privacy defaults |
| Durable knowledge persistence | Not implemented | No ledger storage exists |
| Portable digest/transport | Not implemented | No exchange format defined |
| Three-plane storage evaluation | Not implemented | Candidate only in specification §16 |

---

## 5. Recovery-Artifact Gaps

| Requirement | Current status | Evidence |
|-------------|---------------|----------|
| Patch creation mechanism | Not implemented | No code |
| Archive creation mechanism | Not implemented | No code |
| Preserved file snapshot mechanism | Not implemented | No code |
| Authorized WIP commit mechanism | Not implemented (and prohibited without explicit authorization) | GOVERNANCE.md §4 |
| Push mechanism | Not implemented (and prohibited without explicit authorization) | GOVERNANCE.md §4 |
| Automatic commit/push/reset/checkout/rebase/destructive recovery | Prohibited | GOVERNANCE.md §4 |

---

## 6. Skill and Packaging Gaps

| Requirement | Current status | Evidence |
|-------------|---------------|----------|
| Skill self-containment (collector inside skill directory) | Not implemented — collector script is outside `skills/agentledger/` | README §Decision status: "its collector script remains outside the skill directory" |
| Report templates | Incomplete | README: "record storage/report templates are incomplete" |
| Executor-prompt templates | Incomplete | README: "report, executor-prompt, and state-card templates ... remain incomplete" |
| State-card templates | Incomplete | README: "report, executor-prompt, and state-card templates ... remain incomplete" |
| Skill packaging (Agent Skills format) | Proposed, not approved (AL-P001) | DECISION_REGISTER.md |
| CLI implementation (optional) | Deferred; Python interim (AL-TL001) | DECISION_REGISTER.md |

---

## 7. Platform-Validation Gaps

| Platform/condition | Current status | Evidence |
|-------------------|---------------|----------|
| Windows | Partially tested — 17 tests pass on Python 3.15.0 / Git 2.56.0.windows.2; non-UTF-8 filenames skipped; tab/newline filenames parser-tested only | DOGFOODING_STATUS.md §6; investigation report |
| macOS | Not tested | IMPLEMENTATION_REPORT_002.md §6 |
| Older Git releases | Not tested; collector uses `git worktree list --porcelain -z` and `git status --porcelain=v2 -z` | IMPLEMENTATION_REPORT_002.md §6 |
| Very large repositories | Output bounding verified (30,000-file probe); performance on very large tracked trees untested | IMPLEMENTATION_REPORT_002.md §6 |
| Thousands of branches | Not tested | IMPLEMENTATION_REPORT_002.md §6 |
| Many worktrees | Not tested | IMPLEMENTATION_REPORT_002.md §6 |
| Concurrent executor races | Not tested; sequential collection documented limitation | IMPLEMENTATION_REPORT_002.md §6 |

---

## 8. Recommended Implementation Sequence

This sequence is a recommendation, not an implementation plan. It does not authorize any implementation work.

| Phase | Focus | Prerequisites | Owner decision needed? |
|-------|-------|---------------|----------------------|
| 1 | Platform validation: Windows, macOS, older Git | None | No (validation only) |
| 2 | Evidence provenance envelope: add evidence metadata fields to collector output | Contract specification baseline approved | No (technical-lead recommendation) |
| 3 | Operation-in-progress detection: merge/rebase/cherry-pick/revert | Contract specification domain 5 | No (technical-lead recommendation) |
| 4 | Executor reporting schema: task events, prompts, test results, verdicts | Contract specification §9; DEC-04 technical-lead decision (T0-compatible format) | No (technical-lead decision) |
| 5 | Storage location and persistence model | Contract specification §16 | Yes (DEC-01, DEC-02) |
| 6 | Storage synchronization mechanism | Contract specification §16 | Yes (DEC-03) |
| 7 | Recovery artifact authorization and mechanism | Contract specification §13 | Yes (DEC-05) |
| 8 | Skill self-containment: move collector into skill directory, complete templates | Contract specification §6 (skill gaps) | No (technical-lead recommendation) |
| 9 | Secret scanning integration decision | Contract specification §17 | Yes (DEC-06) |
| 10 | T0 workflow validation: manual records only | Contract specification §15 | No (validation only) |
| 11 | Dogfooding validation: actual continuity workflow | Contract specification §15, §20; MVP_SPEC.md §6 | No (validation only; no implementation changes) |

---

## 9. Gap Severity Summary

| Severity | Count | Areas |
|----------|-------|-------|
| Critical | 4 | No executor/task-state observation; no recovery artifact mechanism; canonical storage unresolved; no operation-in-progress detection |
| High | 6 | Cross-platform validation (macOS); older Git; no content hash/fingerprint; stash contents not captured; skill not self-contained; executor reporting format |
| Medium | 4 | Remote URL not collected; upstream vs remote-tracking ref distinction; sequential collection not atomic; no operation-in-progress indicators |
| Low | 3 | Output truncation edge cases; non-UTF-8 filenames on Windows; tab/newline filenames on Windows |

---

**End of document.** This document assesses gaps and recommends a sequence but does not implement any changes. No existing project files were modified.