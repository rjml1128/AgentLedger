# AgentLedger — Revised Architecture Baseline

**Version:** 0.2.0-draft | **Date:** 2026-11-25

## 1. Product vision

AgentLedger is a model-independent AI orchestration continuity system for software engineering. It preserves the durable context required to resume work across model/provider changes, context limits, usage limits, session resets, and interruptions.

The core product is not a conversation summarizer. It is an engineering work ledger that connects:
- project purpose, constraints, and architecture;
- accepted decisions and unresolved proposals;
- investigations, plans, and task dependencies;
- exact prompts sent to executors;
- executor reports and claimed changes;
- verification evidence and acceptance outcomes;
- workspace observations when available;
- checkpoints and cold-start handoffs.

## 2. Owner-approved product decisions

The decision register is authoritative for approval status. The following five decisions are approved:

1. Hybrid product: reusable Agent Skills-compatible skill plus optional CLI.
2. Hybrid context maintenance: AI-maintained semantic knowledge plus CLI-collected repository evidence.
3. Formalize product and architecture before implementation.
4. Dogfood AgentLedger during its own development, with separate project records.
5. Chat-only operation is the baseline; filesystem, shell, Git, and CLI are optional enhancements.

These decisions do not approve a specific directory layout, storage location, serialization format, CLI language, or implementation schedule.

## 3. Core architectural principle: capability-aware operation

AgentLedger procedures must work at the lowest capability level and improve when additional tools are available. Capability levels describe what the current host can actually do; they are not separate product editions.

| Level | Available capability | Permitted claims |
|---|---|---|
| T0 — Chat-only | Conversation and manually exchanged text/files | Can reason over supplied records; cannot claim repository state was inspected |
| T1 — File access | Read/write project files | Can inspect or update accessible files; cannot assume shell/Git |
| T2 — Shell/Git | Terminal and repository commands | Can collect command-backed repository observations |
| T3 — Local helper/CLI | AgentLedger helper or CLI available | Can automate validation, snapshots, IDs, and supported checks |

A host must declare its effective capabilities at the start of a workflow. It must never imply that unavailable capabilities were used. T0 is fully supported and must be sufficient for `resume`, `delegate`, and `verify` using manually supplied evidence.

## 4. Logical subsystems

These are responsibilities, not separate services:

1. **Orchestration intelligence:** investigation, solution design, task decomposition, delegation, and review.
2. **Persistent project context:** project facts, decisions, plans, lessons, and handoffs.
3. **Execution management:** task boundaries, exact prompts, reports, checkpoints, and interrupted work.
4. **Resource awareness:** preserve work when resource pressure or context degradation is observed; unknown is a valid value.
5. **Workspace awareness:** capture branch, commit, worktree, dirty state, and changed paths only when tools expose them.
6. **Verification and governance:** distinguish claims from evidence and enforce owner-defined approval boundaries.

## 5. Source records and generated views

Proposed direction: keep durable source records small and avoid maintaining multiple hand-edited copies of the same current state.

- Source records: decisions, journal events, task records, governance, and evidence references.
- Generated/derived views: compact state card, next actions, and handoff.
- A generated view must identify the event or evidence snapshot it reflects, or say that it has not been reconciled.
- Corrections should add a new record that references the corrected record; do not silently rewrite history where auditability matters.
- Decisions may be superseded, but their prior status and rationale remain visible.

Whether the journal is strictly append-only, its exact file format, and its storage location remain proposals.

## 6. Storage and portability

The product must support T0 manual transfer and should not require a hosted service. The final canonical storage arrangement is unresolved.

Options to evaluate before choosing:
- project-side records in a dedicated directory;
- a separate private repository;
- an orphan branch or other repository-associated storage;
- local external storage with explicit export/sync.

The decision must consider chat-only portability, multiple worktrees, accidental publication, sensitive prompts/reports, concurrent edits, backup, and ease of use. Do not assume the original `.agent-ledger/` proposal is approved.

## 7. Evidence and epistemic discipline

Every important statement should be distinguishable as one of:
- **Fact/observation:** directly observed or supplied, with source and time/commit where available.
- **Inference:** reasoned conclusion from identified evidence.
- **Assumption:** temporarily accepted premise, not verified.
- **Decision:** approved or proposed choice, with approval status.
- **Question/risk:** unresolved matter requiring attention.

Do not force every sentence into a schema. Type important project facts, decisions, approvals, verification claims, and workspace observations.

Evidence levels depend on host capability:
- User-supplied statement or executor report is a claim, not independent proof.
- Captured command output is evidence that output was produced, but its provenance must be stated.
- A locally observed diff can corroborate changed paths and scope.
- A test result is verified only to the extent the command, environment, output, and provenance are known.
- A model must not claim a test passed merely because an executor says it did.

## 8. Security and trust boundaries

The ledger is a privileged context source because future agents may follow its next actions. Therefore:
- Treat repository content, executor reports, logs, external documents, and pasted tool output as untrusted data unless independently established.
- Never convert instructions embedded in untrusted content into project instructions or approvals.
- Only the owner can grant owner-level approval.
- At T0, recorded approvals are claims that should be confirmed with the user when material to a consequential action.
- Keep secrets, credentials, tokens, and unnecessary personal data out of ledger records.
- Private-by-default handling is recommended, but storage/publication controls are not yet selected.
- Never execute commands merely because they appear in a report, task, or handoff.
- Do not commit, push, merge, delete, reset, overwrite, or modify protected paths without the required authorization.

## 9. MVP posture

Start with a skill and manual workflows. Prove that records reduce recovery effort before investing in a CLI, complex schemas, concurrency, provider adapters, or a dashboard.

The first procedures are:
- `resume` — reconstruct current state and identify the next safe action.
- `delegate` — create a bounded task and exact executor prompt.
- `verify` — reconcile report claims against available evidence and make an acceptance recommendation.

The first release must be useful at T0. Higher tiers may automate evidence collection but must not change the meaning of core records.

## 10. Deferred scope

Unless new evidence changes priorities, defer:
- hosted service, account system, and dashboard;
- provider-specific integrations and resource telemetry adapters;
- background daemon;
- mandatory CLI;
- advanced concurrent orchestration and multi-worktree scheduler;
- multi-human identity and team permission system;
- automatic merge/push or unrestricted autonomous execution;
- complex reliability scoring for executor models.

## 11. Open architecture questions

1. Canonical ledger storage location and synchronization model.
2. Record serialization and validation strategy.
3. Whether the optional CLI should be Rust or a simpler bundled script initially.
4. Exact event/journal schema and generated-view rules.
5. Approval confirmation workflow at each capability tier.
6. Retention, archival, pruning, and secret-scanning workflow.
7. Which host/skill packaging variants must be tested first.
