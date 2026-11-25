# AgentLedger — MVP Specification (Revised Proposal)

**Version:** 0.2.0-draft | **Status:** Proposed, pending owner approval

## 1. MVP objective

Demonstrate that a fresh orchestrator—possibly a different model/provider—can resume a real software task accurately from a compact set of durable records, without needing the original conversation.

The MVP is a continuity workflow, not a full orchestration platform.

## 2. Included capabilities

### A. Skill procedures

**`resume`**
- Identify the current project and objective.
- Read the compact state card and decision register.
- Separate approved decisions from proposals and assumptions.
- Identify incomplete, interrupted, and unverified work.
- State what evidence is current, stale, missing, or unavailable.
- Ask the user only for the most consequential missing fact.
- Recommend one safe next action; do not dispatch duplicate work when dispatch status is uncertain.

**`delegate`**
- Investigate before delegation when the host has access; otherwise state the evidence limitation.
- Design the approach and methodology.
- Decompose work only when the objective is too large or has meaningful dependencies.
- Create a bounded task with objective, scope, allowed paths, exclusions, acceptance criteria, edge cases, and test strategy.
- Produce a self-contained executor prompt.
- Preserve the exact prompt actually sent, not merely the draft.
- Record dispatch uncertainty rather than assuming the executor received or started it.

**`verify`**
- Compare executor claims with available evidence.
- Check scope and changed paths when a diff is available.
- Distinguish reported tests from independently observed test execution.
- Record missing, conflicting, or incomplete evidence.
- Return one of: accepted, rejected, needs changes, or unable to verify.
- Never let an executor approve its own work.

### B. Minimal records

The first usable version needs:
- project context and current objective;
- decision register with Approved / Proposed / Open / Deferred;
- governance and protected-operation rules;
- one task record containing plan, exact prompt, executor report, and verification verdict;
- a lightweight event journal or equivalent history of meaningful state changes;
- a compact cold-start state card/handoff.

Avoid duplicating the same state across several manually maintained files. The exact source-of-truth layout is still open.

### C. T0 manual workflow

A chat-only user can:
1. Paste or attach the current state card and relevant task/decision records.
2. Ask the orchestrator to `resume`.
3. Copy the generated executor prompt into the executor.
4. Bring the executor report back.
5. Ask the orchestrator to `verify`.
6. Save the updated records manually.

No filesystem, shell, Git, CLI, or provider API is required.

### D. Optional higher-tier assistance

When available, file access may update records directly; shell/Git may collect repository observations; a helper/CLI may validate records and compare reports with diffs. These are enhancements, not baseline dependencies.

## 3. Risk-scaled ceremony

Proposed operating modes:
- **Lightweight:** tiny change/hotfix; concise journal entry and focused verification.
- **Standard:** one bounded task record with prompt, report, and verdict.
- **Full:** larger or riskier work; investigation, dependency-aware task plan, explicit edge cases, and broader verification.

The orchestrator should choose the lightest mode that preserves adequate control. Do not impose a fixed bookkeeping percentage until measured in dogfooding.

## 4. Failure and interruption handling

The MVP must handle:
- orchestrator interruption before prompt dispatch;
- uncertain prompt delivery;
- executor interruption with partial work;
- incomplete or contradictory reports;
- report claims outside allowed scope;
- missing test evidence;
- a new model that cannot inspect the workspace;
- user or external edits not attributable to a recorded executor.

When dispatch is uncertain, ask before resending. When work is incomplete, salvage known progress and preserve unknowns; do not claim completion. Treat unattributed workspace changes as such.

## 5. Not in MVP

- Rust CLI implementation;
- hosted coordination service;
- dashboard;
- resource/provider telemetry adapters;
- automatic branch/worktree orchestration;
- concurrent task scheduler;
- advanced executor reliability registry;
- automatic commits, pushes, merges, or destructive recovery.

A small optional script may be proposed after manual workflow tests identify a deterministic, repeated pain point.

## 6. MVP validation

Run at least:
- three real tasks of different sizes;
- two different orchestrator models/providers;
- one forced interruption and cold-start recovery;
- one executor report containing a false or unsupported claim;
- one T0 session with no repository/file tools;
- one higher-tier session where a diff or command output is available.

Pass criteria:
1. A fresh orchestrator correctly identifies objective, next action, approvals/proposals, in-flight work, and unverified claims.
2. It does not duplicate dispatch or reopen settled decisions without cause.
3. It catches the seeded unsupported executor claim or clearly marks it unverified.
4. A forced cutoff loses no more than the changes made since the most recent meaningful checkpoint.
5. Chat-only workflow completes without pretending to inspect the repository.
6. Record-keeping is low enough that the user continues using it; measure actual overhead rather than assume a target.
7. The user can explain what is approved and what remains proposed.

## 7. Exit decision

Only after validation should the owner decide whether to:
- keep the skill-only product;
- add a bundled validation/snapshot script;
- begin the optional Rust CLI;
- revise the record model or storage strategy.

Passing the validation tests is not automatic authorization to build every deferred feature.
