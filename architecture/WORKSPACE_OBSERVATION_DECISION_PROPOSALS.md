# AgentLedger — Workspace Observation Decision Proposals

**Version:** 0.1.0-draft  
**Status:** Proposed, pending owner approval  
**Date:** 2026-11-25  
**Applies to:** AgentLedger project, `C:\Users\eajii\Desktop\AgentLedger`

This document records technical-lead selections already made, new recommendations, open architectural decisions, trade-offs, and consequences for the Workspace Observation and Evidence Contract.

**No item in this document is marked owner-approved.** The five owner-approved decisions (AL-D001 through AL-D005) remain unchanged and are preserved in `decisions/DECISION_REGISTER.md`. Any item marked "requires owner input" must be decided by the project owner before it can be treated as approved.

---

## 1. Existing Technical-Lead Selections (Already Made)

These selections were recorded in `decisions/DECISION_REGISTER.md` and `IMPLEMENTATION_REPORT_002.md`. They are **not** owner-approved decisions; they are interim technical-lead selections subject to revisit.

| ID | Selection | Status | Rationale / revisit condition |
|----|-----------|--------|------------------------------|
| AL-TL001 | Keep the collector in Python 3 standard library for now | Interim technical-lead selection | Small, dependency-free, easy for T1–T3 executors to run. Revisit after Windows/macOS compatibility tests, skill packaging validation, or demonstrated need for a compiled CLI. |
| AL-TL002 | Default observation delivery is stdout; do not automatically persist snapshots | Interim technical-lead selection | Avoids writing into the tree being observed and avoids prematurely choosing canonical ledger storage. If persistence is needed, the executor/user must choose an explicit location outside the working tree. |
| AL-TL003 | Default path disclosure is repository-relative; omit absolute repository/worktree paths and identify worktrees with opaque IDs | Interim technical-lead selection | Retains paths needed for scope comparison while avoiding local usernames and machine layout. Branch names and changed relative paths remain visible; this is not secret scanning. Absolute paths require `--include-absolute-paths`. |
| AL-TL004 | Do not collect content hashes or a full-tree fingerprint in this iteration | Interim technical-lead selection | The current MVP needs reliable status and path-level evidence first. A fingerprint is not a backup and content hashing raises privacy/performance questions. Changes inside an already-dirty path may remain undetectable; revisit only when a concrete verification requirement justifies it. |
| AL-TL005 | Bound default output to 64 KiB and 50 changed paths per worktree; provide explicit `--full` for unbounded path detail | Interim technical-lead selection | Default transport is intended for manual/chat exchange. Counts and truncation markers preserve awareness of omitted detail. |

---

## 2. New Recommendations

The following recommendations arise from the Workspace Observation and Evidence Contract specification. None are owner-approved.

| ID | Recommendation | Type | Owner input required? | Rationale |
|----|---------------|------|----------------------|-----------|
| REC-01 | Define a common evidence envelope with fields: `evidence_source`, `collected_at`, `time_source`, `scope`, `source_id`, `source_version`, `freshness_notes`, `reproducible`, `actor_attribution`, `source_references` | Proposed contract requirement | No (technical-lead recommendation) | Provides consistent provenance metadata across all four record categories. |
| REC-02 | Adopt four evidence provenance classifications: `observed`, `reported`, `derived`, `unknown` | Proposed contract requirement | No (technical-lead recommendation) | Distinguishes Git-observable facts from executor-reported claims and derived conclusions. |
| REC-03 | Define seven workspace observation domains: repository identity, worktree inventory, branch/commit relationships, working-tree state, operation-in-progress indicators, stash state, collection completeness/freshness | Proposed contract requirement | No (technical-lead recommendation) | Covers all observable Git state; domain 5 (operation-in-progress) is currently a gap. |
| REC-04 | Define a portable task and execution event model with event types: task created, executor assigned, prompt dispatched, executor started, progress report, command/test report, interruption, completion report, verification verdict, abandonment | Proposed contract requirement | No (technical-lead recommendation) | Task and execution events cannot be established by Git; require executor/orchestrator/human reporting. |
| REC-05 | Define lifecycle capture points: task start (mandatory), before history-changing Git operations (mandatory), after executor completion (recommended), after interruption (best-effort), on status request (recommended), at resume (mandatory) | Proposed contract requirement | No (technical-lead recommendation) | Ensures observations are captured at points where they are most useful for resume and verification. |
| REC-06 | Define recovery-artifact boundary: patch/archive/WIP commit; requires explicit authorization; separate from Git commit/push operations | Proposed contract requirement | No (technical-lead recommendation) | Keeps recovery-artifact creation separate from protected Git operations. Authorization conditions remain unresolved (see REQ-53). |
| REC-07 | Define handoff-package boundary: references (does not duplicate) detailed artifacts; identifies evidence snapshot; portable; may reference workspace observation but is not a replacement | Proposed contract requirement | No (technical-lead recommendation) | Aligns with BASELINE.md §5 and MVP_SPEC.md §2B. |
| REC-08 | Define T0–T3 compatibility with T0 as baseline requirement; unavailable repository facts remain `unknown` or `reported` | Proposed contract requirement | No (technical-lead recommendation) | Preserves AL-D005 (T0 chat-only baseline). |
| REC-09 | Define conformance requirements: observation fidelity, no false task claims, index safety, read-only guarantee, bounded output, path redaction, limitation disclosure, T0 usability, no silent task completion, evidence provenance | Proposed contract requirement | No (technical-lead recommendation) | Provides measurable criteria for contract conformance. |
| REC-10 | Define acceptance criteria and test scenarios (CT-01 through CT-11) | Proposed contract requirement | No (technical-lead recommendation) | Provides concrete validation path for the contract. |

---

## 3. Open Architectural Decisions

The following decisions require owner or technical-lead input. They are **unresolved**.

| ID | Decision | Options | Owner input required? | Trade-offs and consequences |
|----|----------|---------|----------------------|----------------------------|
| DEC-01 | Canonical storage location for observations, ledger records, and handoff packages | Project-side directory; separate private repository; orphan branch; local external storage | **Yes** — owner decision | Project-side directory: T0 portable, but mixes records with code. Separate private repo: isolation, but requires remote access. Orphan branch: associated with repo, but F-01 (ledger stored with code branches) was accepted as a problem to compare options before locking. Local external store: isolation, but breaks T0 portability. |
| DEC-02 | Persistence model: auto-persist snapshots or stdout-only until explicit location chosen | Auto-persist; stdout-only until user chooses location | **Yes** — owner decision | Auto-persist: convenient but modifies the tree being observed and prematurely chooses storage. Stdout-only: safe but requires explicit user action for persistence. AL-TL002 currently selects stdout-only (interim, not approved). |
| DEC-03 | Storage synchronization mechanism | No sync; manual export/import; event-driven sync; periodic sync | **Yes** — owner decision | No sync: simplest, T0 portable. Manual: user-controlled but error-prone. Event-driven: timely but complex. Periodic: predictable but may miss changes. |
| DEC-04 | Executor reporting format (schema for task status, prompts, test results, verification verdicts) | Markdown-first; YAML/structured; JSON; hybrid | No — technical-lead decision | Technical lead selects a T0-compatible format: Markdown-first with manual file exchange support; must not require CLI, filesystem integration, Git access, or a particular executor. More capable executors may provide additional evidence without making it mandatory for T0. The format must preserve provenance distinctions and must not turn executor claims into independently verified facts. AL-P004 (Markdown-first) is proposed, not approved. |
| DEC-05 | Recovery artifact authorization conditions | Per-case owner authorization; standing authorization for named executors; automated within scope | **Yes** — owner decision | Per-case: safest but slowest. Standing: faster but broader trust. Automated: fastest but highest risk; requires clear scope boundaries. |
| DEC-06 | Secret scanning integration: optional integration or remain "not a secret scanner" with manual review | Optional integration; manual review only | **Yes** — owner decision | Optional integration: automated protection but complexity and false positives. Manual review: simpler but relies on reviewer diligence. AL-P012 (treat reports/content as untrusted) is proposed, not approved. |
| DEC-07 | CLI implementation language and timing | Python stdlib (interim); Rust; other | No — technical-lead decision (revisit after evidence) | Python: dependency-free, already implemented. Rust: performance and safety but deferred pending evidence. AL-TL001 currently selects Python (interim, not approved). |
| DEC-08 | Exact record and journal formats | Unspecified; to be defined after workflow testing | No — technical-lead recommendation | Deferring format decisions avoids overengineering before real dogfooding evidence. AL-P003 (event/journal records) is proposed, not approved. |
| DEC-09 | Approval confirmation workflow at each capability tier | T0: user confirmation; T1–T3: tiered authorization | **Yes** — owner decision | T0 requires explicit user confirmation for consequential actions (per GOVERNANCE.md §2). Higher tiers may have tiered authorization but must not reduce owner authority. |
| DEC-10 | Retention, archival, pruning, and secret scanning workflow | Unspecified; to be defined | **Yes** — owner decision | Retention policy affects storage costs and compliance. Pruning affects recoverability. Secret scanning affects privacy protection. |

---

## 4. Items Requiring Owner Input (Summary)

The following items **must** be decided by the project owner before they can be treated as approved:

1. **DEC-01** — Canonical storage location.
2. **DEC-02** — Persistence model.
3. **DEC-03** — Storage synchronization mechanism.
4. **DEC-05** — Recovery artifact authorization conditions.
6. **DEC-06** — Secret scanning integration.
7. **DEC-09** — Approval confirmation workflow at each capability tier.
8. **DEC-10** — Retention, archival, pruning, and secret scanning workflow.

---

## 5. Items Requiring Technical-Lead Decision (No Owner Input Required)

The following items may be decided by the technical lead without owner approval:

1. **REC-01 through REC-10** — Contract specification recommendations.
2. **DEC-04** — Executor reporting format (technical-lead decision; T0-compatible format required).
3. **DEC-07** — CLI implementation language and timing (revisit after evidence).
4. **DEC-08** — Exact record and journal formats.

---

## 6. Items Preserved Unchanged

The following owner-approved decisions are **not modified** by this document:

| ID | Decision | Status |
|----|----------|--------|
| AL-D001 | Hybrid product: reusable Agent Skills-compatible skill plus optional CLI | Approved |
| AL-D002 | Context maintenance: AI-maintained semantic knowledge plus CLI-collected repository evidence | Approved |
| AL-D003 | Formalize product and architecture before implementation | Approved |
| AL-D004 | Dogfood AgentLedger during its own development with separate project records | Approved |
| AL-D005 | Chat-only operation is the baseline; filesystem, shell, Git, and CLI are optional enhancements | Approved |

All other technical directions in this document are labeled as technical-lead selection, proposed, recommended, assumption, or unresolved. No proposal is labeled as owner-approved.

---

**End of document.** This document proposes decisions and does not modify any owner-approved decision or existing project record.