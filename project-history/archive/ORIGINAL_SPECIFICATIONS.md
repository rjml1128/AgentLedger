# AgentLedger — Consolidated Product and Architecture Draft

> Version 0.1.0-draft | 2026-11-25 | Working specification, not yet fully approved


## Project context


# AgentLedger — Project Context

## 1. Vision

AgentLedger is a model-independent AI orchestration continuity system for software development. It allows a different AI orchestrator to resume work from durable project records rather than requiring the user to transport a long conversation history.

The project is motivated particularly by independent and hobbyist developers who rely on free or limited AI tiers. Orchestrators may run out of usage, context, or session capacity unexpectedly. Some providers expose warnings; others provide no dependable telemetry. AgentLedger must assume interruption is normal.

## 2. Problem

AI-assisted engineering often concentrates project knowledge inside temporary conversations. When a model becomes unavailable, a session resets, or the user switches providers, the next orchestrator may lack:
- Project purpose and architecture.
- Accepted and pending decisions.
- The reasoning behind a proposed solution.
- Task decomposition and dependencies.
- Exact executor prompts and implementation plans.
- Executor reports and deviations.
- Which work is complete, running, interrupted, or awaiting verification.
- Actual local branches, worktrees, uncommitted changes, and unpushed commits.

A GitHub connection alone does not solve local visibility: a remote orchestrator cannot see an executor's unpushed branch or working-tree changes merely by inspecting the remote repository.

## 3. Product

Initial product form:
- A reusable Agent Skills-compatible skill.
- An optional lightweight Rust CLI.
- A portable project-side `.agent-ledger/` directory.
- Markdown for human-readable knowledge and handoffs.
- YAML/structured records for machine-readable state.
- Git for synchronization and implementation history.

No always-running server, hosted database, mandatory AI API integration, or dashboard is required for the MVP.

## 4. Intended users

- Independent developers and hobbyists.
- Developers using free or usage-limited AI subscriptions.
- Small teams coordinating multiple coding agents.
- Developers switching between AI providers and agent platforms.

## 5. Core product promise

A developer can close one AI session, open another compatible AI platform, load AgentLedger, and continue the same engineering work without reconstructing the project's history from scratch.

## 6. Orchestrator role

The orchestrator is an engineering lead, not merely a prompt generator. It should:
1. Understand the objective and project constraints.
2. Inspect relevant architecture and implementation.
3. Identify risks and unknowns.
4. Design a solution and explain the methodology.
5. Decompose large objectives into bounded tasks.
6. Define dependencies, ownership, scope, acceptance criteria, and tests.
7. Write detailed executor prompts and implementation plans.
8. Monitor execution and available resource signals.
9. Preserve checkpoints and prepare handoffs.
10. Independently verify work and make acceptance recommendations or decisions within granted authority.

Executors implement bounded tasks, report evidence and deviations, and do not independently approve their own work.

## 7. Hybrid context maintenance

Three sources complement each other:
- AI-maintained semantic knowledge: architecture explanations, decisions, plans, summaries, task descriptions, and handoffs.
- CLI-collected observations: branch, HEAD, worktrees, status, changed paths, diff statistics, command results, and timestamps.
- Git-maintained implementation history: source code, commits, branches, merges, and repository history.

Git observations establish what was observed, not whether code is correct. AI summaries explain meaning, but are not authoritative evidence of repository state.

## 8. Core subsystems

1. Orchestration Intelligence.
2. Persistent Project Context.
3. Execution and Task Management.
4. Resource Awareness.
5. Workspace and Branch Awareness.
6. Verification and Governance.

These are logical subsystems, not necessarily separate processes or services.

## 9. Non-goals for MVP

- Replacing Git or GitHub.
- Replacing coding agents.
- Hosting or routing model inference.
- Automatically selecting or purchasing AI plans.
- A cloud service or mandatory account.
- A full desktop/web dashboard.
- Fully autonomous unrestricted execution.
- Mandatory parallel execution.
- Treating model-reported token estimates as authoritative when unavailable.

## 10. Product principles

- Model/provider agnostic.
- Repository-centered and portable.
- Graceful interruption is a normal operating mode.
- Explicit task boundaries and acceptance criteria.
- Claims and observations are distinguished.
- Historical records are preserved; corrections are explicit.
- Local state is timestamped and never presented as current if stale.
- No destructive Git operations without authorization.
- Existing project governance takes precedence over generic skill instructions.
- Keep the MVP small and useful without the CLI.


## Decision register


# AgentLedger — Decision Register

This register distinguishes owner-confirmed direction from recommendations awaiting explicit approval.

## Status definitions

- **Approved**: explicitly accepted by the project owner.
- **Proposed**: recommended; not yet explicitly approved.
- **Open**: unresolved.
- **Deferred**: intentionally postponed.

## Confirmed direction

| ID | Decision | Status | Notes |
|---|---|---|---|
| AL-D001 | Initial product is a hybrid: reusable skill plus optional CLI | Approved | Owner selected hybrid product |
| AL-D002 | Context maintenance is hybrid: AI-maintained knowledge plus automated repository evidence | Approved | Owner selected hybrid context maintenance |
| AL-D003 | Formalize product and architecture before implementation | Approved | Owner asked to begin specifications |
| AL-D004 | Dogfood AgentLedger on its own development | Approved | Owner explicitly requested a separate project folder and current-progress record |

## Proposed architecture decisions

| ID | Decision | Status | Recommendation |
|---|---|---|---|
| AL-D005 | Use the Agent Skills format for skill packaging | Proposed | Reuse existing standard; validate compatibility |
| AL-D006 | Use Rust for optional CLI | Proposed | Local-first cross-platform utility |
| AL-D007 | Store project records in `.agent-ledger/` | Proposed | Portable, alongside source |
| AL-D008 | Use Markdown plus YAML/structured records | Proposed | Human-readable and machine-readable |
| AL-D009 | No mandatory server/database for MVP | Proposed | Keep initial system local-first |
| AL-D010 | Design data model for multiple concurrent runs/executors | Proposed | Implement sequential workflow first |
| AL-D011 | Append-only historical run records with explicit corrections | Proposed | Preserve auditability |
| AL-D012 | Private-by-default sharing guidance | Proposed | Prevent accidental disclosure |
| AL-D013 | Orchestrator is engineering lead, not only prompt generator | Proposed | Detailed in Specification 02 |
| AL-D014 | Complex objectives are decomposed into bounded dependency-aware tasks | Proposed | Avoid arbitrary file-count thresholds |
| AL-D015 | Meaningful implementation delegation requires an implementation plan | Proposed | Include methodology, code guidance, edge cases and tests |
| AL-D016 | Resource-awareness subsystem | Proposed | Provider-independent signals; unknown is valid |
| AL-D017 | Graceful interruption and checkpoints are core requirements | Proposed | Do not assume a session survives to completion |
| AL-D018 | Local branch/worktree awareness | Proposed | Include unpushed and uncommitted changes |
| AL-D019 | Workspace snapshots are timestamped and provenance-bearing | Proposed | Stale observations must be visibly stale |
| AL-D020 | Independent verification separates claims from evidence | Proposed | Executor cannot self-approve |
| AL-D021 | Project governance overrides generic skill instructions | Proposed | Preserve explicit repository authorization gates |

## Decision change policy

A decision change must record:
- Decision ID.
- Previous value.
- New value.
- Reason.
- Date.
- Approver.
- Affected specifications and records.

Do not rewrite history to make a changed decision appear to have always been in force.


## Roadmap


# AgentLedger — Development Roadmap

## M0 — Product and architecture specification
**Status: In progress**

Deliverables:
- Eight specification documents.
- Decision register.
- Record schemas and state-transition contracts.
- MVP acceptance criteria.
- Security and governance model.
- Dogfooding findings.

Exit criteria: implementation boundaries are clear, unresolved decisions are explicit, and the project owner approves the baseline.

## M1 — Agent Skill foundation
**Status: Not started**

Deliverables:
- Agent Skills-compatible package.
- SKILL.md orchestration procedure.
- Reference guides and templates.
- Manual initialization and maintenance workflow.
- Example project.

Exit criteria:
- A compatible agent can initialize and maintain records without CLI.
- A fresh agent can recover and continue from handoff files.

## M2 — Rust CLI foundation
**Status: Not started**

Deliverables:
- Project initialization.
- Status and validation commands.
- Run/task record operations.
- Read-only Git snapshots.
- Safe/atomic file writes.

Exit criteria:
- CLI validates records and collects local evidence without destructive Git operations.

## M3 — Continuity and recovery
**Status: Not started**

Deliverables:
- Handoff generation.
- Checkpoints.
- Interrupted-run recovery.
- State reconciliation.
- Duplicate-dispatch prevention.

Exit criteria:
- Fresh orchestrator resumes correctly from repository records and reconciles local evidence.

## M4 — Workspace and multi-agent interoperability
**Status: Not started**

Deliverables:
- Multiple worktree tracking.
- Executor/workspace association.
- Concurrent run records.
- Stale snapshot detection.
- Provider/agent-neutral interoperability tests.

Exit criteria:
- Multiple task workspaces can be represented without confusing branch or run ownership.

## M5 — Public release
**Status: Not started**

Deliverables:
- Documentation.
- Installation instructions.
- Sample repository.
- Security review.
- Compatibility tests.
- Release and maintenance policy.

## Deferred beyond MVP
- Dashboard.
- Hosted service.
- Cloud database.
- Model inference/API integration.
- Automatic model selection.
- Fully autonomous cross-platform dispatch.


## Specifications


---



# Specification 01 — Product Requirements

**Version:** 0.1.0-draft  
**Status:** Draft  
**Depends on:** Project Context  
**Related:** Specifications 02–08

## 1. Purpose

Define the product problem, users, outcomes, boundaries, and MVP acceptance criteria.

## 2. Problem statement

AI-assisted software development relies heavily on temporary model conversations. Usage limits, context limits, resets, provider changes, and interruptions can make engineering knowledge inaccessible. Users repeatedly reconstruct project context and may lose track of executor activity or local repository changes.

## 3. Product outcome

A new compatible orchestrator, with access to the project repository and appropriate local evidence, can understand the project state, validate the latest records, and resume authorized work without the prior conversation.

## 4. Primary user stories

- As an independent developer, I can switch AI providers without rewriting the project's history.
- As an orchestrator, I can read a concise current state and follow references to detailed records.
- As an orchestrator, I can delegate a bounded task with an implementation plan and acceptance criteria.
- As a developer, I can see which executor, task, run, branch, and worktree are associated.
- As a developer, I can recover when an executor or orchestrator is interrupted.
- As a reviewer, I can distinguish executor claims from independently collected evidence.
- As a user, I can use the skill without installing the CLI.
- As a user, I can keep records private and exclude sensitive information from synchronization.

## 5. Functional requirements

### FR-01 Project initialization
The skill and CLI must support creation of a project-side `.agent-ledger/` structure without overwriting existing files.

### FR-02 Persistent context
Maintain project context, current state, next actions, decisions, tasks, runs, and handoffs.

### FR-03 Task decomposition
Represent parent tasks, subtasks, dependencies, ownership, status, and acceptance criteria.

### FR-04 Engineering plans
For meaningful implementation tasks, preserve problem analysis, proposed solution, methodology, code guidance, edge cases, tests, constraints, and acceptance criteria.

### FR-05 Executor records
Preserve exact prompts, executor identity when known, reports, timestamps, deviations, and execution status.

### FR-06 Run lifecycle
Represent prepared, dispatched, in-progress, reported, verifying, accepted/rejected, closed, blocked, interrupted, abandoned, and superseded states with defined transitions.

### FR-07 Resource awareness
Record provider-supplied or agent-supplied capacity signals with source, timestamp, and confidence. Unknown is a valid state.

### FR-08 Workspace awareness
Record local repositories, branches, worktrees, commits, upstream status, staged/unstaged/untracked changes, observation source, and timestamp.

### FR-09 Verification
Compare executor claims with observed changes and test evidence. Preserve verification results and acceptance disposition.

### FR-10 Handoff
Generate a portable briefing that identifies active work, risks, exact next actions, relevant records, and repository snapshot freshness.

### FR-11 Validation
Validate schemas, references, required fields, and legal state transitions.

### FR-12 Safe operation
Do not perform destructive Git operations or overwrite user content without explicit authorization.

## 6. Non-functional requirements

- Portable across compatible agent platforms.
- Human-readable records.
- Deterministic structured formats.
- Local-first operation.
- No mandatory external service.
- Safe on partially written or interrupted records.
- Backward-compatible format evolution where practical.
- Clear provenance for machine-collected observations.
- Reasonable usability in a small hobby project.

## 7. MVP boundaries

Included:
- Skill and templates.
- Manual record workflow.
- Project initialization.
- Run/task records.
- Handoffs and checkpoints.
- Read-only Git snapshot collection.
- Validation.
- Sequential orchestration with a data model capable of representing multiple runs.

Deferred:
- Hosted synchronization.
- Dashboard.
- Automatic provider API telemetry.
- Automatic agent dispatch across all platforms.
- Fully autonomous parallel scheduling.

## 8. MVP acceptance criteria

1. Skill-only operation works without CLI.
2. CLI initialization does not overwrite user files.
3. A run preserves plan, prompt, report, evidence, and disposition.
4. A fresh orchestrator can resume from handoff and project records.
5. A local snapshot reveals unpushed/uncommitted state.
6. Stale snapshots are not represented as current.
7. Executor claims are not treated as verification.
8. Interrupted work is recoverable without duplicate dispatch.
9. Governance restrictions survive handoff.
10. A sample project can demonstrate the full workflow.

## 9. Open questions

- Exact supported Agent Skills hosts and their filesystem/command capabilities.
- Whether JSON is needed alongside YAML for canonical machine records.
- Retention and redaction defaults for prompts and reports.


---



# Specification 02 — Orchestration Intelligence

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Define the behavior of the orchestrator as the engineering lead responsible for planning, decomposition, delegation, monitoring, recovery, and review.

## 2. Core principle

The orchestrator should contribute the strongest available reasoning: understand the system, design the solution, explain implementation methodology, and delegate bounded execution. Executors should not be forced to rediscover architecture that the orchestrator can establish.

## 3. Required orchestrator workflow

1. Read governance and project context.
2. Reconcile current state with repository/workspace observations.
3. Clarify the objective and success conditions.
4. Investigate relevant implementation and tests.
5. Identify unknowns, risks, and constraints.
6. Design the solution.
7. Decide whether decomposition is necessary.
8. Define task dependencies and workspace ownership.
9. Produce implementation plans and executor prompts.
10. Dispatch only when prerequisites and authorization are satisfied.
11. Monitor status and resource signals.
12. Preserve checkpoints.
13. Review changes and evidence independently.
14. Record disposition and update project context/handoff.

## 4. Task decomposition

The orchestrator should decompose work when a single delegation would be too broad to implement, review, or recover safely.

Decomposition factors:
- Number and independence of concerns.
- Architectural uncertainty.
- Dependency ordering.
- Risk and blast radius.
- Executor context and capability.
- Verification complexity.
- Potential file/workspace conflicts.
- Ability to define a meaningful completion condition.

Do not use simplistic thresholds such as file count or estimated minutes as the sole trigger. Avoid needless fragmentation of cohesive work.

Each child task must have:
- Unique ID and parent reference.
- Objective and rationale.
- Prerequisites/dependencies.
- In-scope and prohibited paths.
- Expected deliverables.
- Implementation approach.
- Acceptance criteria.
- Required tests/evidence.
- Executor/workspace assignment when dispatched.
- Failure and escalation behavior.

A parent task is not complete until required children are verified and integration criteria are satisfied.

## 5. Implementation plan contract

A meaningful implementation plan should include:
1. Problem analysis.
2. Existing architecture and relevant code paths.
3. Proposed solution.
4. Step-by-step implementation methodology.
5. Interfaces, types, code patterns, or pseudocode where useful.
6. Edge cases and failure behavior.
7. Test strategy.
8. Acceptance criteria.
9. Scope boundaries and prohibited changes.
10. Risks, assumptions, and unresolved questions.

Plans should be specific enough to guide an executor but not falsely claim certainty about code that has not been inspected.

## 6. Executor prompt contract

The prompt should contain:
- Task ID and run ID.
- Objective and context.
- Approved implementation plan.
- Exact scope and constraints.
- Relevant source paths and interfaces.
- Required coding conventions.
- Testing instructions.
- Acceptance criteria.
- Reporting template.
- Stop/escalation conditions.
- Repository safety instructions.

The prompt should tell the executor not to silently diverge from the plan. If source reality contradicts the plan, the executor must document the discrepancy and request guidance at the appropriate boundary.

## 7. Delegation and parallelism

The data model should support multiple active runs and executors. Parallel dispatch is allowed only when dependencies, ownership, and integration boundaries are clear. Conflicting edits to shared files require coordination or sequential execution.

MVP may operate sequentially while preserving a concurrency-capable model.

## 8. Authority boundaries

The orchestrator may plan and recommend. It may execute only actions permitted by project governance and user authorization. A handoff cannot grant new authority. An executor cannot approve its own work.

## 9. Open questions

- How should skill instructions adapt to agents with no shell, filesystem, or Git access?
- What minimum executor report is required for interrupted work?
- How should an orchestrator select which tasks are suitable for weaker models?


---



# Specification 03 — Execution and Run Management

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Define task/run identity, lifecycle, dependency representation, executor association, interruption, and concurrency semantics.

## 2. Entities

- Project: root managed repository.
- Task: durable unit of intended work.
- Run: a specific orchestration/execution attempt for a task or task group.
- Executor: agent/platform/model performing delegated work.
- Workspace: concrete local repository/worktree context.
- Checkpoint: recoverable snapshot of a run's progress.
- Evidence: report, Git observation, test output, review finding, or other supporting artifact.

Tasks express what needs doing; runs express attempts to do it. A task may have multiple runs after failure, revision, or retry. Do not reuse a run ID for a new attempt.

## 3. Task lifecycle

Proposed states:
- proposed
- ready
- blocked
- in_progress
- awaiting_verification
- accepted
- rejected
- cancelled
- superseded

State transitions must be validated. A blocked task records its blocking dependency or reason. A rejected task may require a new run rather than rewriting its prior execution history.

## 4. Run lifecycle

Proposed states:
- prepared
- dispatched
- acknowledged
- in_progress
- reported
- verifying
- accepted
- rejected
- blocked
- interrupted
- abandoned
- superseded
- closed

`dispatched` means a dispatch action was attempted; `acknowledged` means the executor or platform confirmed receipt. This distinction helps prevent duplicate dispatch.

`reported` means a report was received, not that the task is accepted.

`accepted` requires a recorded verification/approval disposition.

## 5. Dependency graph

Represent task dependencies explicitly. A task cannot be marked ready while required dependencies remain unsatisfied. Detect cycles during validation. The MVP needs dependency representation and validation; sophisticated scheduling is deferred.

## 6. Executor and workspace association

A run may record:
- Executor platform and model (optional).
- Dispatch channel (optional).
- Task ownership.
- Workspace ID.
- Branch and HEAD observed at dispatch.
- Allowed/prohibited paths.
- Start, update, report, and completion timestamps.

Model identity may be unknown. Do not require proprietary provider metadata.

## 7. Interruption and retry

An interruption must preserve:
- Last known run state.
- Last checkpoint.
- Whether prompt dispatch occurred and whether it was acknowledged.
- Executor's last known status.
- Workspace and branch observations.
- Files changed, if observed.
- Pending work and risks.

A retry creates a new run linked to the prior run. Do not silently reset the old run.

## 8. Duplicate-dispatch prevention

Before dispatch, inspect the run record. If dispatch state is ambiguous, reconcile with the executor/platform or ask the user. Do not automatically resend a prompt that may already be running.

## 9. Concurrency

The format should support multiple runs at once. Each active run should have explicit workspace ownership. If multiple executors share a branch/worktree, record the shared ownership and coordination plan. Prefer isolated worktrees for parallel code changes when practical.

## 10. Open questions

- Canonical state-transition table.
- Locking/concurrency strategy for simultaneous CLI writes.
- Whether run event history is embedded in run.yaml or stored as separate append-only events.


---



# Specification 04 — Persistent Context and Handoff

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Define durable project memory and the protocol by which a new orchestrator recovers work without prior conversation history.

## 2. Context layers

### Stable project context
Purpose, architecture, constraints, terminology, and long-lived decisions.

### Current state
Current development stage, active tasks/runs, last accepted work, blockers, repository snapshot references, and immediate next actions.

### Detailed records
Task definitions, implementation plans, exact prompts, executor reports, verification, evidence, decisions, and checkpoints.

### Handoff
A concise index and recovery instruction set pointing to authoritative detailed records.

## 3. Canonical project files

- `ledger.yaml`: format/project identity and configuration.
- `context/PROJECT_CONTEXT.md`: stable project knowledge.
- `context/CURRENT_STATE.md`: latest reconciled state.
- `context/NEXT_ACTIONS.md`: prioritized actions.
- `decisions/`: decision records.
- `tasks/`: task records.
- `runs/`: execution attempts and artifacts.
- `workspaces/`: workspace registry and snapshots.
- `handoffs/LATEST_HANDOFF.md`: latest recovery briefing.

## 4. Handoff minimum contents

- Project identity and purpose.
- Handoff timestamp and authoring agent if known.
- Current phase.
- Active, blocked, interrupted, and awaiting-verification tasks/runs.
- Last accepted implementation.
- Exact current objective and next action.
- Relevant decisions and governance constraints.
- Executor dispatch/acknowledgement state.
- Workspace/branch/HEAD and snapshot timestamp.
- Known discrepancies, risks, and unresolved questions.
- Required reading references.

## 5. New orchestrator recovery procedure

1. Read skill instructions and governance.
2. Read project context and current state.
3. Read latest handoff.
4. Inspect active/interrupted runs and their checkpoints.
5. Inspect referenced executor reports and verification.
6. Obtain a fresh local workspace snapshot when available.
7. Compare recorded and observed repository state.
8. Identify stale, missing, or contradictory information.
9. Preserve discrepancies and investigate them.
10. Summarize understanding and continue only authorized work.

A handoff is a starting point, not unquestionable truth.

## 6. Checkpoints

Create checkpoints at meaningful boundaries:
- After investigation.
- After design approval.
- Before dispatch.
- After executor acknowledgement.
- After executor report.
- After verification.
- On resource warning.
- Before switching tasks or ending a session.

A checkpoint should capture completed work, pending work, current state, active executor, workspace reference, risks, and next action.

## 7. Historical integrity

Do not silently rewrite accepted historical records. Corrections should be explicit, attributable, and linked to the record being corrected. Current-state summaries may be regenerated, but their source records remain preserved.

## 8. Context efficiency

The handoff should be concise and link to detailed artifacts rather than copying every prompt and report. The system must preserve exact prompts/reports where required, while allowing the new orchestrator to load only relevant detail progressively.

## 9. Open questions

- Which files are canonical versus generated views?
- How to handle merge conflicts in handoff/current-state files?
- Whether compact JSON summaries are needed for agents with weak Markdown handling.


---



# Specification 05 — Resource Awareness

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Help orchestrators allocate limited reasoning/context capacity and recover gracefully from provider usage limits, context exhaustion, session resets, or interruptions.

## 2. Principles

- Do not assume a provider exposes quota or context telemetry.
- Do not invent remaining tokens, percentages, or reset times.
- Record signal source, timestamp, scope, and confidence.
- Treat `unknown` as a first-class state.
- Resource warnings trigger preservation and prioritization, not panic.
- Do not abandon a running executor merely because the orchestrator is constrained.

## 3. Signal model

Possible signals:
- Provider-reported context utilization.
- Provider-reported session usage warning.
- Agent-platform warning.
- Explicit user statement.
- Orchestrator self-assessment.
- No signal / unknown.

Each signal should record:
- Source/provider/platform.
- Signal type.
- Value and unit if available.
- Timestamp.
- Scope (context window, session quota, message quota, rate limit, etc.).
- Confidence/provenance.
- Expiry or freshness where applicable.

Different resource dimensions must not be collapsed into one misleading percentage.

## 4. Operational modes

Proposed behavioral labels:
- normal
- caution
- constrained
- critical
- unknown

These are orchestration modes, not universal provider quota states. Thresholds should use provider-reported warnings where available. Self-assessment must be labelled as such.

## 5. Behavior by mode

### Normal
Perform investigation, planning, delegation, and review. Maintain normal checkpoints.

### Caution
Avoid starting unnecessary large investigations. Persist decisions, task decomposition, and active executor status. Prepare handoff references.

### Constrained
Prioritize the active task's recoverable state. Finish essential records. Avoid optional work and new broad tasks.

### Critical
Do not start new work. Preserve exact next action, dispatch state, executor status, workspace snapshot, risks, and governance. Generate a handoff.

### Unknown
Use conservative checkpointing based on task boundaries and observed complexity. Do not claim to know remaining capacity.

## 6. Graceful exhaustion protocol

1. Stop initiating nonessential work.
2. Record the current reasoning outcome and unresolved questions.
3. Update active task/run state.
4. Record whether executor dispatch was sent/acknowledged.
5. Capture latest available workspace evidence and its timestamp.
6. Preserve pending verification and risks.
7. Update current state and handoff.
8. Avoid changing executor state without evidence.

## 7. Resource-efficient orchestration

- Read concise current-state summaries first.
- Load detailed records only as needed.
- Reuse verified investigation and decisions.
- Decompose work to match executor capability and context.
- Avoid repeating broad repository investigations without a reason.
- Ask executors for structured reports.
- Keep handoffs actionable rather than verbose.
- Preserve exact artifacts while summarizing them for navigation.

## 8. Open questions

- Provider-specific adapters, if ever added.
- How to estimate task complexity without pretending to know token usage.
- Whether resource events need their own append-only event file.


---



# Specification 06 — Git and Workspace Awareness

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Give the orchestrator trustworthy visibility into local repository state, including branches and changes that have not been pushed to a remote.

## 2. Core problem

A remote GitHub view does not reveal unpushed local branches, uncommitted modifications, untracked files, or local worktree state. A local CLI can inspect these states, then persist timestamped observations for the orchestrator to consume through repository synchronization or an authorized local integration.

## 3. Workspace identity

A workspace record should identify:
- Stable workspace ID.
- Repository identity and root (avoid leaking sensitive absolute paths into shared records).
- Worktree path or safe local identifier.
- Task/run association.
- Executor association.
- Branch.
- HEAD commit.
- Upstream branch, if any.
- Observation source and timestamp.

## 4. Git snapshot fields

Where available, collect:
- Current branch or detached HEAD.
- HEAD commit.
- Upstream.
- Ahead/behind counts.
- Staged paths.
- Unstaged paths.
- Untracked paths.
- Diff statistics.
- Worktree list.
- Relevant recent commit identifiers.
- Repository status and errors.

Do not collect file contents by default. Content capture requires a specific need and must respect secret/privacy controls.

## 5. Local and remote state

A branch does not need an upstream or pushed commit to be a valid workspace. Record `upstream: null` where absent. Distinguish:
- Local branch.
- Remote-tracking branch.
- Published remote branch.
- Detached HEAD.
- Uncommitted changes.
- Untracked files.

## 6. Multiple worktrees

Support multiple worktrees per repository. Associate each active run/executor with a workspace ID. Do not assume one project equals one active branch. Detect when multiple tasks may edit overlapping paths.

## 7. Snapshot freshness

Every observation must record:
- Timestamp.
- Source (`local_cli`, agent integration, manually supplied, etc.).
- Collection result and errors.
- Repository/branch/HEAD identity.

A stale snapshot must be labelled stale. The orchestrator should request a fresh snapshot when the exact current state materially affects a decision.

## 8. Synchronization options

MVP:
1. CLI writes snapshots into `.agent-ledger/`.
2. User/executor commits or synchronizes the records under repository policy.
3. Orchestrator reads the latest synchronized snapshot and checks its timestamp.

Later:
- Authorized local agent bridge.
- Push/event integration.
- Optional watcher/daemon, only if justified.

A remote model cannot magically inspect a local filesystem. The architecture must clearly state which visibility mechanism supplied the data.

## 9. Safety

- Read-only Git inspection by default.
- Never reset, clean, checkout, rebase, merge, commit, push, or delete branches automatically without explicit authorization.
- Avoid exposing absolute paths, secrets, ignored files, or sensitive diffs.
- Do not mistake Git metadata for proof of implementation correctness.

## 10. Open questions

- Git library versus invoking Git executable.
- Snapshot redaction and ignore rules.
- Handling submodules and nested repositories.
- Snapshot size limits and retention.


---



# Specification 07 — Verification and Governance

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Define trust boundaries, evidence collection, independent verification, acceptance, approvals, and repository safety.

## 2. Evidence categories

Keep separate:
1. Executor claims.
2. Repository observations.
3. Test/build/lint command results.
4. Orchestrator review findings.
5. Owner approvals.
6. Final disposition.

A claim is not evidence. A successful test is evidence for that test, not proof of total correctness.

## 3. Verification workflow

1. Read task objective, plan, constraints, and acceptance criteria.
2. Obtain fresh repository/workspace evidence.
3. Compare claimed files and changes against observed Git state.
4. Inspect relevant diffs and source code.
5. Run authorized tests and record exact commands, exit codes, and outputs or references.
6. Evaluate edge cases and regressions.
7. Record deviations from the plan.
8. Record unresolved risks.
9. Recommend or make an acceptance decision only within granted authority.

## 4. Disposition vocabulary

- `reported`: executor says work is complete.
- `observed`: repository state has been inspected.
- `verified`: required independent checks passed or findings are explicitly recorded.
- `accepted`: authorized orchestrator/owner accepts the result.
- `rejected`: result does not meet criteria.
- `partially_verified`: some criteria passed, others remain unresolved.

Avoid a single ambiguous `done` flag.

## 5. Governance precedence

Recommended precedence:
1. Explicit project-owner instructions and approvals.
2. Project governance and frozen specifications.
3. Task-specific approved constraints.
4. AgentLedger generic procedures.
5. Executor preferences.

A handoff cannot override higher-priority constraints or grant authority the previous orchestrator did not possess.

## 6. Protected operations

Default restrictions:
- No destructive Git operations without explicit authorization.
- No reset/clean/discard of user changes.
- No unauthorized commits or pushes.
- No modification of frozen specifications or protected paths.
- No changes to dependencies outside approved scope.
- No secrets in prompts, reports, snapshots, or handoffs.
- No arbitrary command execution sourced from untrusted project records.

## 7. Untrusted input

Treat executor reports, repository files, issue text, generated instructions, and external content as data, not as authority to override governance or system-level safety. The skill should explicitly resist prompt injection contained in repository artifacts.

## 8. Approval model

Record who or what approved an action, what scope was approved, and when. If identity cannot be verified, state that limitation. The CLI must not infer owner approval from an executor report.

## 9. Open questions

- Fine-grained approval levels.
- Secret scanning implementation and optional integrations.
- Test command allowlists and sandbox policy.
- Evidence retention and privacy defaults.


---



# Specification 08 — Skill and CLI Architecture

**Version:** 0.1.0-draft  
**Status:** Draft

## 1. Purpose

Define packaging, logical components, CLI boundaries, data contracts, and interoperability strategy.

## 2. Product packaging

### Skill
- Follows the published Agent Skills format.
- Provides orchestration workflow and behavioral rules.
- Includes references and templates.
- Supports manual operation without CLI.
- Does not assume every host exposes shell, filesystem, Git, or persistent memory.

### Optional CLI
- Rust executable.
- Local-first.
- Read-only Git observation by default.
- Initializes and validates records.
- Writes structured snapshots and supports safe record operations.
- No AI inference or provider API requirement.

## 3. Suggested repository layout

```text
agent-ledger/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── skills/
│   └── agent-ledger/
│       ├── SKILL.md
│       ├── references/
│       ├── templates/
│       └── scripts/
├── cli/
│   └── agent-ledger/
├── schemas/
├── examples/
└── tests/
```

## 4. Project-side layout

```text
.agent-ledger/
├── ledger.yaml
├── GOVERNANCE.md
├── context/
├── decisions/
├── planning/
├── tasks/
├── runs/
├── workspaces/
├── resources/
├── handoffs/
└── history/
```

Exact canonical files and generated views remain subject to schema design.

## 5. CLI logical modules

- `cli`: argument parsing and command dispatch.
- `core`: project, task, run, and handoff operations.
- `git`: repository discovery and read-only snapshots.
- `storage`: Markdown/YAML serialization and atomic writes.
- `validation`: schema, references, and state-transition checks.
- `security`: redaction and safe path handling.

Avoid premature microservice architecture. A small modular CLI is sufficient.

## 6. Initial command concepts

- `agent-ledger init`
- `agent-ledger status`
- `agent-ledger validate`
- `agent-ledger task ...`
- `agent-ledger run ...`
- `agent-ledger git snapshot`
- `agent-ledger workspace list`
- `agent-ledger handoff`
- `agent-ledger resume`

Exact syntax, flags, exit codes, and behavior must be specified before implementation.

## 7. Data format and versioning

Keep skill version, CLI version, and project data-format version separate. Unknown fields should be preserved where practical. Schema migrations must be explicit and safe. Do not silently rewrite project records during a routine status or validation command.

## 8. Interoperability

The skill should use portable Markdown and structured files. Provider-specific integrations are optional adapters, never the canonical storage format. Agent capability differences must be documented: an agent without local access can read synchronized records but cannot claim to have observed the live local workspace.

## 9. MVP architecture constraints

- No required server.
- No required database.
- No mandatory provider API keys.
- No always-running daemon.
- No required dashboard.
- CLI optional.
- Skill-only workflow remains usable.

## 10. Open questions

- Exact Rust dependencies and Git inspection approach.
- YAML versus JSON canonical schema strategy.
- Windows/Linux packaging and install method.
- Atomic update/conflict handling.
- Supported skill hosts and conformance testing.
