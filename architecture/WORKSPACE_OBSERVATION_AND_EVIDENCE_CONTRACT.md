# AgentLedger — Workspace Observation and Evidence Contract

**Version:** 0.1.0-draft  
**Status:** Proposed specification, pending owner approval  
**Date:** 2026-11-25  
**Applies to:** AgentLedger project, `C:\Users\eajii\Desktop\AgentLedger`  
**Baseline commit:** `e849e09570f34fcdaadaff74845feb98c0db9078` (main)  
**Implementation baseline:** Snapshot collector 0.2.0 (`agentledger/snapshot.py`)

---

## 1. Document Control and Status

| Field | Value |
|-------|-------|
| Document title | Workspace Observation and Evidence Contract |
| Version | 0.1.0-draft |
| Status | Proposed — not owner-approved |
| Date | 2026-11-25 |
| Author role | Senior software architect / technical documentation engineer |
| Direction | AgentLedger technical lead (ChatGPT) |
| Baseline implementation | Snapshot collector 0.2.0, Python standard library |
| Related decisions | AL-D001 through AL-D005 (owner-approved, unchanged) |
| Related records | DECISION_REGISTER.md, GOVERNANCE.md, BASELINE.md, MVP_SPEC.md, IMPLEMENTATION_REPORT_002.md, DOGFOODING_STATUS.md, LATEST_HANDOFF.md |

This specification is **proposed**. It does not modify, reinterpret, renumber, or silently supersede any owner-approved decision. All technical directions in this document are labeled as one of: technical-lead selection, proposed, recommended, assumption, or unresolved.

---

## 2. Purpose and Scope

### 2.1 Purpose

Establish a stable, implementation-independent contract for the Workspace Observation and Evidence Contract used by AgentLedger. The contract defines what can be observed about a Git workspace, what must be reported by executors and humans, what can be derived from collected evidence, and what remains unknown. It establishes evidence provenance classifications, freshness and staleness rules, lifecycle capture points, artifact boundaries, T0–T3 capability-tier compatibility, privacy and security requirements, and conformance criteria.

### 2.2 Scope

**In scope:**
- The conceptual model for workspace observations, task and execution events, recovery artifacts, and handoff packages.
- Evidence provenance classifications (`observed`, `reported`, `derived`, `unknown`).
- Common evidence metadata requirements.
- Workspace observation domains and their semantic boundaries.
- Task and execution event model.
- Freshness, staleness, and collection consistency rules.
- Lifecycle and reconciliation rules.
- Recovery-artifact boundary and authorization constraints.
- Handoff-package boundary.
- T0–T3 capability-tier compatibility.
- Storage and synchronization architecture considerations (candidate evaluation only).
- Privacy and security requirements.
- Failure and partial-collection handling.
- Conformance requirements and acceptance criteria.

**Out of scope:**
- A specific physical storage location or serialization format.
- A specific CLI programming language (Rust, Python, or other).
- A hosted service, account system, or dashboard.
- Automatic commit, push, merge, reset, or destructive recovery.
- Secret scanning implementation.
- Provider-specific integrations or resource telemetry adapters.

---

## 3. Goals and Non-Goals

### 3.1 Goals

1. Define a stable contract that multiple independent AI orchestrators and executors can implement consistently.
2. Distinguish Git-observable facts from executor-reported claims, derived conclusions, and unknown states.
3. Preserve T0 (chat-only/manual exchange) as a usable baseline, not a degraded product.
4. Enable a fresh orchestrator to resume work without trusting stale summaries.
5. Preserve all five owner-approved decisions (AL-D001 through AL-D005).
6. Preserve existing governance and authorization boundaries (GOVERNANCE.md).
7. Define concrete acceptance criteria and test scenarios.

### 3.2 Non-Goals

1. Choosing a canonical storage location (remains unresolved).
2. Choosing a serialization format (remains unresolved).
3. Implementing a CLI in any specific language (remains unresolved).
4. Building a hosted service or dashboard.
5. Implementing automatic commit/push/merge/reset/destructive recovery.
6. Implementing secret scanning.

---

## 4. Terminology

| Term | Definition |
|------|------------|
| Workspace observation | Facts collected about a repository or workspace at a particular time by a collector or trusted integration. |
| Task and execution event | A record describing delegated engineering work and its progress, from creation through completion or abandonment. |
| Recovery artifact | Actual content required to preserve or reconstruct work (patch, archive, preserved file snapshot, authorized WIP commit). |
| Handoff package | Portable context for transferring engineering work between orchestrators or sessions. |
| `observed` | Directly collected by an identified collector or integration, with timestamp and source. |
| `reported` | Asserted by an executor or human without independent collection. |
| `derived` | Calculated from identified source records using a documented method. |
| `unknown` | Not established, unavailable, or not yet verified. |
| Collector | A component that produces workspace observations by invoking Git and other read-only inspection tools. |
| Executor | An agent or human performing delegated engineering work and reporting results. |
| Orchestrator | The component responsible for planning, delegation, review, and resume decisions. |
| T0–T3 | Capability tiers: T0 chat-only, T1 file-capable, T2 command-capable with shell/Git, T3 integrated automation/CLI. |
| Freshness | The degree to which an observation reflects the current state of the workspace at the time it is used. |
| Staleness | The condition of an observation that no longer reliably reflects current workspace state. |

---

## 5. Architectural Model and Four Record Categories

### 5.1 Overview

The contract defines four distinct record categories. Each category has a distinct purpose, content set, producer, consumer, lifecycle, and authorization boundary. The categories are related but not interchangeable.

### 5.2 Category A — Workspace Observations

**Definition:** Facts collected about a repository or workspace at a particular time.

**Purpose:** Provide a timestamped, bounded, read-only view of Git workspace state that a fresh orchestrator can use to resume work without the original conversation.

**Contents:**
- Repository identity (root, Git common directory, HEAD commit, current branch or detached HEAD, remote names).
- Worktree inventory (worktrees in the same Git common directory, per-worktree branch/HEAD/dirty state, accessibility).
- Branch and commit relationships (local branches, upstream tracking, ahead/behind, local-only commits, gone upstream).
- Working-tree state (staged, unstaged, untracked, renamed, deleted, unmerged changes; change counts).
- Git operation-in-progress indicators (merge, rebase, cherry-pick, revert, conflicts where detectable).
- Stash count (contents not captured).
- Collection completeness, freshness, errors, and limitations.

**Boundaries:**
- A workspace observation is **not** a backup, task report, verification verdict, or proof of completion.
- A collector's successful execution means only that the collector completed according to its own execution contract; it is not proof that the workspace is complete or consistent.
- File contents are not collected by default.
- Absolute repository/worktree paths are omitted by default.

**Producer:** A collector (e.g., `agentledger.snapshot`) or trusted integration.

**Consumer:** Orchestrator, executor, human reviewer, handoff package author.

### 5.3 Category B — Task and Execution Events

**Definition:** Records describing delegated engineering work and its progress.

**Purpose:** Provide an auditable trail of what work was delegated, to whom, with what prompt, what was reported, what was verified, and what remains unresolved.

**Contents:**
- Task identity and lifecycle (creation, start, progress, completion, interruption, abandonment, retry).
- Executor identity and capability profile.
- Orchestrator identity and capability profile.
- Exact dispatched prompt or a durable reference to it.
- Execution start and end times.
- Progress and partial reports.
- Commands and test results as reported or independently collected.
- Completion claims and verification verdicts.
- Unresolved findings.

**Boundaries:**
- Git cannot independently establish most of these facts. They require executor, orchestrator, human, or trusted integration reporting.
- A dirty worktree must never be interpreted as proof that an executor is active or that a particular task produced the changes.
- Executors may report completion but cannot approve their own work.

**Producer:** Executor, orchestrator, human, or trusted integration.

**Consumer:** Orchestrator, verifier, owner, fresh orchestrator at resume.

### 5.4 Category C — Recovery Artifacts

**Definition:** Actual content required to preserve or reconstruct work.

**Purpose:** Enable reconstruction of working state after interruption, context loss, or executor failure.

**Contents:**
- Patch or diff.
- Archive of file contents.
- Preserved file snapshot.
- Explicitly authorized WIP commit.

**Boundaries:**
- A workspace observation cannot reconstruct file contents; recovery artifacts are required for actual content preservation.
- Patch/archive creation must follow applicable data-handling and artifact-creation authorization.
- A WIP commit requires explicit commit authorization.
- A push requires explicit push authorization.
- No automatic commit, push, reset, checkout, rebase, or destructive recovery operation.

**Producer:** Executor, orchestrator, or authorized human (only with explicit authorization).

**Consumer:** Fresh orchestrator at resume, recovery workflows.

### 5.5 Category D — Handoff Packages

**Definition:** Portable context for transferring engineering work between orchestrators or sessions.

**Purpose:** Enable a new orchestrator to resume work accurately from a compact set of durable records without the original conversation.

**Contents:**
- Current state card.
- Task status (active, blocked, interrupted, awaiting-verification, completed, rejected).
- Exact outstanding work.
- Decisions and constraints (approved vs. proposed).
- Latest observation reference (with freshness status).
- Recovery-artifact references.
- Unresolved findings and verification status.

**Boundaries:**
- A handoff may reference the other three record categories but must not be treated as their replacement.
- A handoff is a starting point, not unquestionable truth (per REVIEW_ADJUDICATION.md qualification 1).

**Producer:** Orchestrator, human.

**Consumer:** Fresh orchestrator at resume.

---

## 6. Record Relationships

| From | To | Relationship |
|------|-----|--------------|
| Handoff package | Workspace observation | References (does not duplicate) |
| Handoff package | Recovery artifact | References |
| Handoff package | Task and execution event | Summarizes status and references |
| Workspace observation | Task and execution event | Provides baseline and end-state for comparison |
| Task and execution event | Recovery artifact | References artifact created during execution |
| Recovery artifact | Handoff package | Referenced for recovery at resume |

**Rule:** A generated view (handoff, state card) must identify the event or evidence snapshot it reflects, or state that it has not been reconciled (per BASELINE.md §5).

---

## 7. Evidence Provenance Model

### 7.1 Four Classifications

| Classification | Definition | Who establishes | Example |
|---------------|------------|-----------------|---------|
| `observed` | Directly collected by an identified collector or integration, with timestamp and source | Collector / integration | "branch main at commit e849e09, collected 2026-11-25T12:11:30Z" |
| `reported` | Stated by an executor or human without independent capture | Executor / human | "I modified snapshot.py to fix parsing" |
| `derived` | Calculated from identified source observations using a documented method | Orchestrator / tool | "local_only_commits = 1 derived from `git rev-list main --not --remotes`" |
| `unknown` | Not established, unavailable, or not yet verified | — | "executor test exit status unknown" |

### 7.2 Required Evidence Metadata

For every important observation, the contract records:

1. **Evidence source** — `observed`, `reported`, `derived`, or `unknown`.
2. **Collection or report time** — ISO-8601 UTC timestamp with declared time source (e.g., `system_clock`).
3. **Scope** — repository, worktree, branch, task, or file.
4. **Freshness limitations** — e.g., "snapshot is sequential; concurrent changes can produce observations from slightly different moments."
5. **Independent reproducibility** — The reproduction method, prerequisites, and whether the original conditions remain available (not a simplistic yes/no; yes for collector-observed Git state under the same conditions, no for executor-reported claims).
6. **Actor attribution** — Whether the observation identifies who made a change. The collector explicitly cannot (documented limitation).
7. **Source-record references** — For derived claims, reference the source records used.

### 7.3 Critical Distinctions (Do Not Equate)

| Do not equate | With | Reason |
|--------------|------|--------|
| Collector success | Workspace completeness | Exit code 0 means the collector ran, not that the workspace is complete |
| Reported test pass | Independently verified test execution | A reported pass is a claim; verification requires evidence |
| Clean working tree | Task completion | A clean tree may mean nothing was done, or everything was committed |
| Dirty working tree | Active execution | A dirty tree may be from a previous session or external process |
| Unknown | False / failed / successful | Unknown means not established |

### 7.4 Common Evidence Metadata

Every normal observation carries source, method, collector version, and relevant timestamps. Per-command exit codes and detailed execution traces belong in optional diagnostic or audit output when appropriate, not in every normal snapshot.

---

## 8. Workspace Observation Domains

The contract defines seven observation domains. Domains 1–6 are substantially implemented by the current 0.2.0 collector. Domain 5 (Git operation-in-progress detection) is implemented as the per-worktree `operation_in_progress` field (AL-OP-001), read from Git state files. Domain 7 (collection completeness, freshness, errors, and limitations) has partial implementation: collection timestamp, time source, Git version, per-worktree errors, truncation indicators, and explicit limitations are implemented, but formal freshness states, collection intervals, and per-domain error reporting are not implemented.

### Domain 1 — Repository Identity and Git Environment

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Repository root | Top-level of the Git working tree | Implemented (`git rev-parse --show-toplevel`) |
| Git common directory | The common directory shared by worktrees | Implemented (`git rev-parse --git-common-dir`) |
| HEAD commit | The commit at HEAD, or null if unborn | Implemented (`git rev-parse --verify HEAD`) |
| Current branch | Branch name, or null if detached | Implemented (`git branch --show-current`) |
| Remote names | Names of configured remotes | Implemented (`git remote` — names only, not URLs) |
| Git version | Version of the Git executable | Implemented (`git --version`) |
| Remote URLs | URLs of configured remotes | **Not collected** (privacy choice) |
| Absolute paths | Repository/worktree absolute paths | **Redacted by default** (`--include-absolute-paths` opts in) |

### Domain 2 — Worktree Inventory, Accessibility, and Visibility Boundaries

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Worktrees in same Git common directory | All registered worktrees | Implemented (`git worktree list --porcelain -z`) |
| Per-worktree branch and HEAD | Branch and commit per worktree | Implemented |
| Per-worktree dirty state | Staged/unstaged/untracked changes per worktree | Implemented (`git status` per worktree) |
| Missing/inaccessible worktrees | Worktrees that are prunable or unavailable | Implemented (`status_collected = false`) |
| Worktree inventory truncation | Total/included/truncated counts (cap at 50) | Implemented |
| Current worktree always included | Even when cap is hit | Implemented |
| Separate clones visibility | **Not visible** — explicitly documented limitation | **Not implemented** |
| Worktrees outside common directory | **Not visible** — explicitly documented limitation | **Not implemented** |

### Domain 3 — Branch and Commit Relationships

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Local branches | Branch names and HEAD commits | Implemented (`git for-each-ref refs/heads`) |
| Configured upstream | Tracking branch configured for a local branch | Implemented (`%(upstream)`) |
| Remote-tracking ref existence | Whether a remote-tracking ref exists locally | Distinct from configured upstream |
| Ahead/behind vs upstream | Commit counts relative to upstream | Implemented (`git rev-list --left-right --count`) |
| Gone upstream | Upstream ref deleted but tracking remains | Implemented (`git show-ref --verify`) |
| Local-only commits (per branch) | Commits not reachable from local remote-tracking refs | Implemented (`git rev-list --count <branch> --not --remotes`) |
| Local-only commits (repo-level) | Repository-level count across local branches | Implemented (`git rev-list --count --branches --not --remotes`) |
| Current server state | **Not observable** — no network fetch performed | **Not supported** |

**Important distinction:** `has_upstream = false` means no *configured tracking branch*, not that no remote-tracking ref exists. A remote-tracking ref may exist locally without being configured as the branch's upstream. This semantic distinction must be preserved in the contract.

### Domain 4 — Staged, Unstaged, Untracked, Renamed, Deleted, and Unmerged Changes

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Staged modifications | XY column first character not `.` or `?` | Implemented |
| Unstaged modifications | XY column second character not `.` or `?` | Implemented |
| Untracked files | `??` records | Implemented |
| Renamed/copied files | Record type `2` with source and destination paths | Implemented (NUL-delimited parsing) |
| Deleted files | XY column indicating deletion | Implemented (via ordinary/unmerged records) |
| Unmerged conflicts | Record type `u` | Implemented (parser supports it) |
| Ignored files | `!!` records supported by the porcelain v2 parser, but `--ignored` is not passed to `git status`, so ignored records are not received or collected | Parser capable; not collected |
| Ignored-file inventory | **Not collected** — explicitly documented limitation | **Not implemented** |

### Domain 5 — Git Operation-in-Progress Indicators

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| In-progress merge | `MERGE_HEAD` exists | Implemented (`merge`) |
| In-progress rebase | `rebase-merge` or `rebase-apply` exists | Implemented (`rebase`; `am` when `rebase-apply/applying` exists) |
| In-progress cherry-pick | `CHERRY_PICK_HEAD` exists | Implemented (`cherry_pick`; `sequencer` for multi-commit) |
| In-progress revert | `REVERT_HEAD` exists | Implemented (`revert`) |
| Unmerged conflicts | `u` records in porcelain v2 | Implemented (parser supports it) |

### Domain 6 — Stash and Other Local Git State

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Stash count | Number of stash entries | Implemented (`git stash list --format=%H`) |
| Stash contents | Diff or file contents of stash entries | **Not captured** — count only |

### Domain 7 — Collection Completeness, Freshness, Errors, and Limitations

| Observation | Semantic meaning | Collector support |
|-------------|-----------------|-------------------|
| Collection timestamp | When the observation was collected | Implemented (`collected_at`) |
| Time source | Declared source of the timestamp | Implemented (`system_clock`) |
| Git version | Version used for collection | Implemented |
| Per-worktree collection errors | Whether a worktree's status was collected | Implemented (`status_collected = false`, `status_error`) |
| Per-domain collection errors | Errors reported for individual observation domains | Not implemented |
| Truncation indicators | Whether output or path lists were bounded | Implemented (`changes_truncated`, `worktree_inventory.truncated`, `branch_inventory.truncated`) |
| Explicit limitations | List of what is not captured | Implemented (limitation strings in collector output) |
| Formal freshness states | Machine-readable freshness/staleness assignment per observation | Not implemented |
| Collection intervals | Timestamps marking collection start and end | Not implemented |
| Sequential collection | Not atomic; concurrent changes may produce different views | Documented limitation |

---

## 9. Task and Execution Event Model

### 9.1 Conceptual Model

The task and execution event model is portable and separate from Git observations. It specifies minimum semantics for reliable continuity and auditability. It does not prescribe event sourcing, a specific database, or a complicated implementation.

### 9.2 Event Types

| Event | Description | Required fields |
|-------|-------------|-----------------|
| Task created | A task is proposed or ready | Task ID, objective, scope, acceptance criteria, constraints |
| Executor assigned | An executor is assigned to a task | Executor ID, capability profile, assignment time |
| Prompt prepared | The exact prompt is composed and ready for dispatch | Prompt text or durable reference, preparation time |
| Prompt dispatched | The dispatch action is initiated | Dispatch time, dispatch state (`attempted`, `acknowledged`, `uncertain`) |
| Executor started | The executor acknowledges starting work | Start time, executor confirmation |
| Progress report | Partial work reported | Files touched, commands run, intermediate findings |
| Command/test report | Commands and test results as reported | Command, exit code, output reference, test results |
| Interruption | Execution is interrupted | Interruption time, partial work, last known state |
| Completion report | Executor reports completion | Files changed, deviations, limitations, unfinished work |
| Verification verdict | Orchestrator verifies claims | Verdict (`accepted`, `rejected`, `needs_changes`, `unable_to_verify`), evidence reference |
| Abandonment | Task is abandoned | Reason, last known state |

### 9.3 Lifecycle Semantics

- Task identity must be unique; a task may have multiple runs after failure or retry.
- A run ID must not be reused for a new attempt.
- Dispatch state `not_attempted` means the prompt has been prepared but a dispatch action has not been initiated.
- Dispatch state `attempted` means a dispatch action was initiated but receipt has not been confirmed.
- Dispatch state `acknowledged` means the executor confirmed receipt of the prompt.
- Dispatch state `uncertain` means it is unknown whether the dispatch was sent or received.
- `reported` means a report was received, not that the task is accepted.
- `accepted` requires a recorded verification/approval disposition.
- Executors cannot approve their own work.

### 9.4 Dispatch Uncertainty

- Record dispatch state as `not_attempted`, `attempted`, `acknowledged`, or `uncertain`.
- Never infer that the executor started merely because a prompt was prepared or dispatched.
- If dispatch or executor status is `uncertain`, do not resend work automatically; ask before redispatch.
- Prompt preparation, attempted dispatch, receipt acknowledgement, and execution start are distinct states; none implies the next, and dispatch acknowledgement does not imply execution start.

---

## 10. Common Evidence Metadata

Every evidence-bearing record includes a core metadata block. Fields are required only when meaningful for the record category; category-specific metadata is allowed rather than forcing meaningless fields on every record.

| Field | Description |
|-------|-------------|
| `evidence_source` | `observed`, `reported`, `derived`, or `unknown` |
| `recorded_at` | ISO-8601 UTC timestamp when the record was written |
| `occurred_at` | ISO-8601 UTC timestamp when the underlying event occurred, if different from `recorded_at` |
| `collected_at` | ISO-8601 UTC timestamp when the observation was collected (workspace observations only) |
| `time_source` | Declared time source (e.g., `system_clock`) |
| `scope` | repository, worktree, branch, task, or file |
| `source_id` | Identifier of the collector, integration, or reporter |
| `source_version` | Version of the source |
| `freshness_notes` | Limitations on how current the evidence is |
| `reproducibility` | Reproduction method, prerequisites, and whether original conditions remain available (not a simplistic yes/no) |
| `actor_attribution` | Whether the actor who made the change is identified (typically `not_available` for collector observations) |
| `source_references` | For derived claims, references to the source records used |

---

## 11. Freshness, Staleness, and Collection Consistency

### 11.1 Collection is Sequential, Not Atomic

Collection is sequential and is not an atomic filesystem snapshot. A file can change between worktree, branch, and status commands, so the snapshot is not a single consistent view of the workspace at one instant. `current_at_collection` means the state was accurate at the moment of collection; it does not imply the state remains unchanged afterward.

### 11.2 Timestamps

- Collection start and end times are recorded where available.
- Timestamp source is declared (e.g., `system_clock`).
- Clock-accuracy limitations are acknowledged.

### 11.3 Staleness States and Transitions

Freshness is an assessment made at the time of use, not a property guaranteed by the collection timestamp. The following states are defined in terms of available evidence:

| State | Meaning | Evidence basis |
|-------|---------|----------------|
| `current_at_collection` | The observation accurately reflected workspace state at the moment it was collected | Collector completed successfully; no evidence of intervening change at collection time |
| `potentially_stale` | The observation may predate intervening changes; freshness has not been independently confirmed | No fresh observation has been obtained since the recorded collection time |
| `stale` | The observation is known to predate changes that affect its intended use | Available evidence establishes that a relevant part of the workspace has changed since the observation, making the observation inaccurate for the intended use |
| `unknown` | Freshness cannot be determined | No collection timestamp, no collector output, or insufficient evidence to assess |

### 11.4 Freshness Requirements at Resume

At resume, the orchestrator must reconcile recorded state with a fresh observation. The most recent collector observation is treated as `potentially_stale` unless independently confirmed by a new observation.

### 11.5 Reconciliation

Previous observations are reconciled against new observations. Drift is described without attributing it to a person or agent unless evidence supports attribution.

---

## 12. Lifecycle and Reconciliation Rules

| Phase | Required observation/action | Automation possible? |
|-------|----------------------------|---------------------|
| Task creation | Record task identity, objective, scope, acceptance criteria | No (requires orchestrator/or human input) |
| Task start | Baseline workspace observation; record dispatch state | Partial (Git state yes; task intent no) |
| Before history-changing Git operations | Capture baseline observation | No (orchestrator/governance gate; protected operation) |
| During executor progress | Progress reports; commands and test results | Partial (requires executor reporting) |
| Executor completion | End observation; compare with baseline | Partial (Git state yes; completion status no) |
| Interruption | Best-effort capture of partial state | Best-effort (may fail if host is lost) |
| Orchestrator status request | Fresh observation on demand | Yes (collector on demand) |
| Next-session resume | Reconcile recorded state with fresh observation | Yes (collector + executor report comparison) |

### 11.1 Abrupt Context Loss

The system **must not** depend on the outgoing model performing a perfect shutdown or handoff. The contract requires:

- Treat the most recent collector observation as potentially stale.
- Always reconcile recorded state with a fresh observation at resume.
- Mark unverified claims as `unknown` rather than assuming completion.
- Preserve partial work and unknowns rather than manufacturing a clean completion narrative.

---

## 13. Recovery-Artifact Boundary and Authorization

### 13.1 Definition

A recovery artifact is actual content required to preserve or reconstruct work — a patch, archive, preserved file snapshot, or explicitly authorized WIP commit.

### 13.2 Authorization Requirements

| Action | Authorization required |
|--------|----------------------|
| Patch/archive creation | Data-handling and artifact-creation authorization |
| WIP commit | Explicit commit authorization |
| Push | Explicit push authorization |
| Automatic commit/push/reset/checkout/rebase/destructive recovery | **Prohibited** |

### 13.3 Boundary

Recovery-artifact creation is separate from Git commit and push operations. Authorization to create a recovery artifact (patch or archive) is separate from authorization to commit or push. Creating an authorized patch or archive does not imply permission to commit it, and does not imply permission to push it. WIP commit and push each retain their separate explicit authorization requirements. The collector does not produce recovery artifacts; it is read-only and stdout-only.

---

## 14. Handoff-Package Boundary

A handoff package is portable context for transferring engineering work between orchestrators or sessions. It:

- References (does not duplicate) detailed artifacts.
- Identifies the evidence snapshot it reflects.
- Is portable across model/provider changes (T0 compatible).
- May include workspace observation as supporting evidence.

A handoff package **may reference** the other three record categories but must not be treated as their replacement. A status summary or fingerprint is not a backup and cannot reconstruct file contents.

---

## 15. T0–T3 Compatibility

| Capability | T0 Chat-only | T1 File-capable | T2 Command+Git | T3 Integrated CLI |
|------------|-------------|-----------------|----------------|-------------------|
| Read repository files | No (manual supply) | Yes | Yes | Yes |
| Run Git commands | No | No | Yes | Yes |
| Run collector | No | No | Yes (technical capability; authorization may apply) | Yes |
| Collect workspace observation | No (manual report only) | No | Yes (via collector; authorization may apply) | Yes (automated; authorization may apply) |
| Observe executor/task state | No | No | No | No (requires explicit executor reporting) |
| Produce recovery artifact (patch/archive/file snapshot) | No (manual supply) | Yes (technical capability; authorization required) | Yes (technical capability; authorization required) | Yes (technical capability; authorization required) |
| WIP Git commit | No | No | Yes (technical capability; explicit commit authorization required) | Yes (technical capability; explicit commit authorization required) |
| Push | No | No | No (technical capability may exist at T2/T3; explicit push authorization required) | No (technical capability may exist at T2/T3; explicit push authorization required) |
| Create handoff package | Yes (manual) | Yes (manual) | Yes (manual + collector ref) | Yes (partial automation) |
| Verify executor claims | No (manual comparison against supplied records) | No | Partial (Git diff comparison against baseline) | Partial (automated diff comparison) |

**Capability vs authorization vs verifiability:** A host may have the technical capability to run the collector or produce a recovery artifact, but such actions remain subject to explicit authorization under GOVERNANCE.md §4. Independent verifiability means results can be corroborated by a second observer; executor-reported claims are not independently verifiable without supporting evidence.

### 15.1 T0 Is a Baseline Requirement

T0 is a baseline requirement, not a separate edition or a degraded product. At T0:
- The orchestrator can reason over manually supplied records (state card, decision register, handoff, executor report).
- The orchestrator **cannot** claim repository state was inspected.
- Unavailable repository facts remain `unknown` or explicitly `reported`.
- The observation contract must degrade gracefully: when Git/shell is unavailable, all repository observations are `unknown` or `reported`, clearly labeled.

### 15.2 Orchestrator vs Executor Capabilities

| | Orchestrator | Executor |
|---|-------------|----------|
| Can inspect repository | Only if host has T2+ | Only if assigned and authorized |
| Can run collector | Only if host has T2+ | Only if assigned and authorized |
| Can commit/push | Only with explicit authorization | Only with explicit authorization |
| Can approve own work | N/A | Never (governance rule) |
| Can claim task complete | No (verification required) | Can report, not approve |
| Can independently verify executor claims | Partial (manual comparison) | No (executors cannot self-approve) |

Integrated systems (T2/T3) may record explicit executor reports and events, but must not infer unreported activity, task completion, or executor identity from workspace state alone. A dirty worktree is never evidence of executor activity.

---

## 16. Storage and Synchronization Architecture Considerations

### 16.1 Distinctions

The contract formalizes the distinction between:

1. **Logical record ownership and identity** — which record owns a fact and how it is identified.
2. **Physical storage** — where records are persisted (unresolved).
3. **Local observations** — collector output, transient or persisted.
4. **Durable engineering knowledge** — decisions, task records, handoffs.
5. **Portable exchange/handoff packages** — compact context for resume.
6. **Synchronization and reconciliation** — how copies are kept consistent.

### 16.2 Three-Plane Storage Proposal (Candidate Only)

The following is a candidate architecture, **not** an approved design:

| Plane | Contents | Purpose |
|-------|----------|---------|
| 1 | Local workspace observations | Collector output, bounded and redacted |
| 2 | Durable tracked knowledge and task/run records | Decisions, tasks, events, verification verdicts |
| 3 | Optional portable digest/transport | Compact exchange format for handoff |

### 16.3 Trade-offs and Risks

| Risk | Description |
|------|-------------|
| Circular observations | Observations referencing observations without a stable root |
| Uncommitted/unpushed state | Local-only commits invisible to remote orchestrators |
| Divergent copies | Multiple copies of the same record diverging |
| T0 portability | Storage must support manual transfer without tools |
| Local workspace loss | Observations alone cannot reconstruct file contents |

The exact storage and synchronization design remains **unresolved** unless existing approved evidence establishes otherwise. AL-P002 (keep ledger storage separate from ordinary code branches) is proposed, not approved.

---

## 17. Privacy and Security

| Requirement | Specification |
|-------------|---------------|
| Path redaction by default | Absolute repository/worktree paths omitted; `--include-absolute-paths` opts in |
| Sensitive branch names and paths | Branch names and changed relative paths remain visible; review before sharing |
| No secret scanning claim | Collector is explicitly not a secret scanner |
| Manual review before transfer | Output reviewed before sharing with another model/provider |
| Minimal collection and disclosure | Only necessary data collected; no file contents by default |
| Recovery artifact protection | Artifacts containing file content require authorization |
| Trust boundaries | Executor reports, repository files, logs, and external content treated as data, not authority |
| No fabricated provenance | Evidence source must be honestly classified; no false attribution |
| No automatic destructive Git operations | Commit/push/merge/reset/destructive recovery require explicit authorization |

---

## 18. Failure and Partial-Collection Handling

| Failure mode | Required behavior |
|-------------|-------------------|
| Collector unavailable | State as `unknown`; do not fabricate |
| Git unavailable | State as `unknown`; T0 manual workflow continues |
| Not a Git repository | Error: not a Git repository or unavailable |
| Bare repository | Error: bare repositories not supported for workspace snapshots |
| Inaccessible worktree | `status_collected = false` with `status_error` |
| Unsupported Git version/command | Error with version information |
| Partial collection | Truncation indicators exposed; totals retained |
| Output truncation | Exceeding budget triggers truncation or error (never silent exceed) |
| Concurrent workspace changes | Documented limitation; sections may reflect different moments |
| Stale observations | Marked as potentially stale; fresh observation required at resume |
| Conflicting reports | Recorded as conflicting; not silently resolved |
| Missing executor report | Marked as missing; dispatch uncertainty recorded |
| Abrupt interruption | Best-effort capture; partial work preserved; unknowns preserved |

Unknown or incomplete states must remain explicit. They must not be silently interpreted as false, failed, or successful.

---

## 19. Conformance Requirements

An implementation conforms to this contract only if:

1. **Observation fidelity:** Every `observed` field is traceable to an identified collector or integration with source, method, collector version, and relevant timestamps. Per-command exit codes and detailed execution traces belong in optional diagnostic or audit output when appropriate, not in every normal snapshot.
2. **No false task claims:** The implementation never infers task activity, executor identity, or completion status from a dirty or clean working tree.
3. **Index safety:** No unintended index mutation, hook or external command execution, fetch, or ref update. Implementers must define and verify safeguards appropriate to their execution environment, disclose any residual risks and environment-dependent limitations, and test those safeguards. This includes external helper scripts or configured helpers that may execute during observation or otherwise affect the index. The 0.2.0 collector's use of `--no-optional-locks`, `-c core.fsmonitor=false`, `GIT_OPTIONAL_LOCKS=0`, and omission of `git diff --stat` are implementation details, not contract-mandated flags.
4. **Read-only guarantee:** The collector never fetches, writes refs, runs hooks, or intentionally updates the index.
5. **Bounded output:** Default output capped at 64 KiB with 50 changed paths per worktree; `--full` opts out.
6. **Path redaction by default:** Absolute repository/worktree paths omitted unless explicitly opted in.
7. **Limitation disclosure:** Every snapshot includes an explicit limitations list.
8. **T0 usability:** Essential continuity workflows have T0-compatible manual alternatives using manually supplied records; the contract does not require identical technical capabilities for Git collection, recovery, or automation at T0.
9. **No silent task completion:** A successful collector run is never treated as proof of task completion or verification.
10. **Evidence provenance:** Every important observation carries evidence source, collection time, scope, and freshness metadata.

---

## 20. Acceptance Criteria and Test Scenarios

### 20.1 Collector Conformance Tests

The following tests validate the collector's conformance to this contract:

| ID | Scenario | Expected result |
|----|----------|-----------------|
| CT-01 | Collector run against clean repository | Exit 0; `change_counts.all zero` |
| CT-02 | Collector run against repository with staged/unstaged/untracked changes | Correct counts match four-state test |
| CT-03 | Index hash before and after stat-dirty collection | Hash unchanged |
| CT-04 | Collector run with configured fsmonitor hook | Hook not executed |
| CT-05 | Collector run against non-repository | Error exit 2; no partial JSON |
| CT-06 | Collector run against bare repository | Error: bare repositories not supported |
| CT-07 | Output with 30,000 untracked files | Within 64 KiB; counts complete; truncation indicated |
| CT-08 | Output redacts absolute paths | Absolute path strings not present in output |
| CT-09 | `--full` includes all changed paths | `--full` disables path-list truncation and bypasses the default 64 KiB output byte budget; output is unbounded by those default limits. `--full` output is not safe for unrestricted automated collection or exchange without manual review for sensitive paths, branch names, and changed-path metadata. |
| CT-10 | Non-UTF-8 filenames round-trip | Original bytes preserved (POSIX) |
| CT-11 | Tab/newline paths in synthetic input | Parser preserves bytes correctly |

### 20.2 Whole-System Continuity Acceptance Criteria

The following criteria apply to the full AgentLedger workflow, not the collector alone:

1. A fresh orchestrator can correctly identify objective, next action, approvals/proposals, in-flight work, and unverified claims from records alone.
2. No duplicate dispatch occurs when dispatch status is uncertain.
3. Unsupported executor claims are caught or explicitly marked unverified.
4. T0 workflow completes without pretending to inspect the repository.
5. A forced cutoff loses no more than changes since the most recent meaningful checkpoint. (Prerequisite: checkpoint and recovery-artifact mechanisms are in place and authorized.)
6. Record-keeping overhead is measured, not assumed.

---

## 21. Known Limitations

| Limitation | Description | Source |
|------------|-------------|--------|
| No executor/task-state observation | Task status, prompts, test results require external reporting | Investigation report §3.6 |
| No recovery artifact mechanism | Collector is stdout-only, read-only | Investigation report §Critical gap |
| Canonical storage unresolved | No decision on storage location | Investigation report §Critical gap |
| No merge/rebase/cherry-pick/revert detection | Closed by AL-OP-001 (state-file detection; bisect also reported) | Investigation report §Critical gap |
| macOS untested | Platform validation incomplete | IMPLEMENTATION_REPORT_002.md §6 |
| Older Git untested | `git worktree list --porcelain -z` compatibility unknown | IMPLEMENTATION_REPORT_002.md §6 |
| No content hash/fingerprint | Cannot detect content-only changes in dirty paths | README §Evidence boundaries |
| Stash contents not captured | Count only | README §Evidence boundaries |
| Skill not self-contained | Collector outside skill directory; templates incomplete | README §Decision status |
| Remote URL not collected | Names only | `snapshot.py` lines 284-285 |
| Upstream ≠ remote-tracking ref | Semantic distinction must be preserved | Investigation report §Medium gap |
| Sequential collection not atomic | Concurrent changes produce different views | README §Evidence boundaries |

---

## 22. Open Decisions and Unresolved Questions

1. Canonical storage location (project-side directory, separate private repository, orphan branch, local external storage).
2. Persistence model (auto-persist vs. stdout-only until explicit location chosen).
3. Storage synchronization mechanism.
4. Executor reporting format (schema for task status, prompts, test results, verification verdicts).
5. Recovery artifact authorization conditions.
6. Secret scanning integration (optional vs. manual review only).
7. CLI implementation language and timing.
8. Exact record and journal formats.
9. Approval confirmation workflow at each capability tier.
10. Retention, archival, and pruning.

None of these are owner-approved decisions. They remain open questions requiring owner or technical-lead input.

---

## 23. Traceability to Existing Owner-Approved Decisions and Architecture Documents

| Owner-approved decision | Contract section | Relationship |
|------------------------|-----------------|--------------|
| AL-D001: Hybrid product | §15 (T0–T3), §13 (recovery artifact authorization) | Contract supports skill + optional CLI; CLI is optional enhancement |
| AL-D002: Hybrid context maintenance | §5 (four categories), §7 (evidence provenance) | Contract separates AI-maintained knowledge from CLI-collected evidence |
| AL-D003: Formalize architecture | Entire document | This specification formalizes architecture before implementation |
| AL-D004: Dogfooding | §20 (acceptance criteria), §21 (limitations) | Contract requires validation through real use; limitations documented |
| AL-D005: T0 baseline | §15 (T0–T3 compatibility) | T0 preserved as baseline; manual workflow sufficient |

| Architecture document | Contract section | Relationship |
|----------------------|-----------------|--------------|
| BASELINE.md | §3 (capability-aware operation / T0–T3), §6 (storage and portability), §8 (security and trust boundaries) | Expands on baseline concepts with normative requirements |
| MVP_SPEC.md | §2 (skill procedures: resume/delegate/verify), §4 (failure and interruption handling), §6 (MVP validation) | Aligns with MVP procedures and validation criteria |
| GOVERNANCE.md | §2 (trust boundaries), §6 (privacy and secrets) | Preserves governance and authorization boundaries |
| DECISION_REGISTER.md | Open questions; Change policy | Does not modify AL-D001–D005; labels all other directions appropriately |
| IMPLEMENTATION_REPORT_002.md | §6 (new and remaining risks) | Incorporates P0 findings and corrected defects |
| LATEST_HANDOFF.md | Current implementation state | Aligns with documented handoff state and outstanding risks |

---

**End of specification.** This document is proposed and does not modify any owner-approved decision or existing project record.