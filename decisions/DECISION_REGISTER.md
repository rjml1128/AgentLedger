# AgentLedger — Decision Register

**Version:** 0.2.0-draft | **Date:** 2026-11-25

This register is the authority for distinguishing owner-approved decisions from proposals. Do not infer approval from inclusion in an architecture document.

## Status definitions

- **Approved:** explicitly accepted by the owner.
- **Proposed:** recommended but not accepted.
- **Open:** unresolved; requires investigation or owner input.
- **Deferred:** intentionally postponed.

## Owner-approved decisions

| ID | Decision | Status | Notes |
|---|---|---|---|
| AL-D001 | Initial product is hybrid: reusable Agent Skills-compatible skill plus optional CLI | Approved | Owner confirmed |
| AL-D002 | Context maintenance is hybrid: AI-maintained semantic knowledge plus CLI-collected repository evidence | Approved | Owner confirmed |
| AL-D003 | Formalize product and architecture before implementation | Approved | Owner confirmed |
| AL-D004 | Dogfood AgentLedger during its own development and maintain separate project records | Approved | Owner confirmed |
| AL-D005 | Chat-only operation is the baseline; filesystem, shell, Git, and CLI are optional enhancements | Approved | Owner explicitly agreed on 2026-11-25 |

## Implementation authorization — not a product decision

| ID | Authorization | Status | Record |
|---|---|---|---|
| AL-IA001 | Harden and replace the initial workspace snapshot collector, add the review probe tests, and update its implementation records | Authorized for this implementation | The owner explicitly instructed the technical lead to reproduce Claude's findings and implement the P0 fixes in the 2026-11-25 instruction. The initial 0.1.0 Python bootstrap was created by ChatGPT acting as technical lead after the owner's direction to start building; Claude did not authorize it. This authorization does not approve the review's other recommendations or change AL-D001–D005. |

## Interim technical-lead selections — not owner-approved decisions

| ID | Selection | Status | Rationale / revisit condition |
|---|---|---|---|
| AL-TL001 | Keep the collector in Python 3 standard library for now | Interim technical-lead selection | The existing implementation is small, dependency-free, easy for T1–T3 executors to run, and avoids committing to a Rust CLI prematurely. Revisit after Windows/macOS compatibility tests, skill packaging validation, or demonstrated need for a compiled CLI. This is not a final language decision. |
| AL-TL002 | Default observation delivery is stdout; do not automatically persist snapshots | Interim technical-lead selection | Avoids writing into the tree being observed and avoids prematurely choosing canonical ledger storage. If persistence is needed, the executor/user must choose an explicit location outside the working tree. |
| AL-TL003 | Default path disclosure is repository-relative; omit absolute repository/worktree paths and identify worktrees with opaque IDs | Interim technical-lead selection | Retains paths needed for scope comparison while avoiding local usernames and machine layout. Branch names and changed relative paths remain visible; this is not secret scanning. Absolute paths require `--include-absolute-paths`. |
| AL-TL004 | Do not collect content hashes or a full-tree fingerprint in this iteration | Interim technical-lead selection | The current MVP needs reliable status and path-level evidence first. A fingerprint is not a backup and content hashing raises privacy/performance questions. Changes inside an already-dirty path may remain undetectable; revisit only when a concrete verification requirement justifies it. |
| AL-TL005 | Bound default output to 64 KiB and 50 changed paths per worktree; provide explicit `--full` for unbounded path detail | Interim technical-lead selection | Default transport is intended for manual/chat exchange. Counts and truncation markers preserve awareness of omitted detail. |

## Proposed directions — not approved

| ID | Proposal | Status | Current note |
|---|---|---|---|
| AL-P001 | Use Agent Skills format for packaging | Proposed | Validate target-host compatibility |
| AL-P002 | Keep ledger storage separate from ordinary code branches | Proposed | Compare separate private repo, orphan branch, and local external store |
| AL-P003 | Use event/journal records as durable history and generate current-state views | Proposed | Validate complexity and T0 usability |
| AL-P004 | Use Markdown-first records with minimal structured metadata | Proposed | Exact schema/format open |
| AL-P005 | Keep MVP local/manual with no mandatory hosted service | Proposed | Consistent with T0; storage details remain open |
| AL-P006 | Defer Rust CLI until real handoffs demonstrate a need | Proposed | Python stdlib collector is an interim implementation only; final CLI language and timing remain open |
| AL-P007 | Start with `resume`, `delegate`, and `verify` | Proposed | MVP recommendation |
| AL-P008 | Private-by-default handling and explicit export/publish | Proposed | Need concrete storage and secret-handling design |
| AL-P009 | Use risk-scaled lightweight/standard/full record-keeping | Proposed | Measure during dogfooding |
| AL-P010 | Use a compact cold-start state card generated from source records | Proposed | Generated-view approach to be tested |
| AL-P011 | Support sequential workflow first; defer concurrency | Proposed | Does not close future multi-run support |
| AL-P012 | Treat executor reports and repository content as untrusted input | Proposed | Security baseline recommendation |
| AL-P013 | Record evidence provenance and distinguish claims from observations | Proposed | Strongly recommended; detailed schema open |

## Open questions

- Canonical storage location and sync model.
- Exact record and journal formats.
- Skill compatibility target(s) and versioning.
- CLI implementation language and timing.
- Approval confirmation workflow and authority matrix detail.
- Retention, pruning, archival, and secret scanning.
- Whether any team/multi-human use is in first release.

## Change policy

A change to an approved decision requires explicit owner approval and a record of:
- prior decision;
- new decision;
- reason;
- date and approver;
- affected specifications and records.

Do not silently rewrite a prior decision or upgrade a proposal to approved.
