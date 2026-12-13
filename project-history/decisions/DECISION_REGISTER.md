# AgentLedger — Decision Register

**Version:** 0.3.1-draft | **Date:** 2026-11-26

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
| AL-D006 | Storage and persistence (DEC-01, DEC-02): the task store lives under `<git-common-dir>/agentledger/` and saves automatically, never inside the tracked tree | Approved | Owner approved on 2026-11-29, accepting the arrangement in use since AL-TL007 (which AL-D006 confirms; AL-TL002 stays as the default for the snapshot command alone). A separate private repository remains possible later. |
| AL-D007 | Synchronization (DEC-03): no automatic sync; the owner moves records between machines by manual export | Approved | Owner approved on 2026-11-29. An import command is not authorized; it would be a new decision. |
| AL-D008 | Recovery artifacts (DEC-05): authorized per case by the owner; each executor prompt states the Git actions allowed | Approved | Owner approved on 2026-11-29. No standing authorization for any executor. |
| AL-D009 | Secret scanning (DEC-06): AgentLedger is not a secret scanner; manual review and the existing export warnings stay; the project never claims secrets are removed | Approved | Owner approved on 2026-11-29. Optional scanner integration is not authorized. |
| AL-D010 | Version 1 is defined by `architecture/V1_DEFINITION_PROPOSAL.md` (8 criteria and the ordered task list); "version 1" means every criterion met and the release recorded as an owner decision | Approved | Owner approved on 2026-11-29 ("merged and approved"). DEC-09 and DEC-10 may stay open if the release notes say so. |
| AL-D011 | Release version 1 as `1.0.0`, as a Git tag and GitHub release (no PyPI for now); then make the repository public under the MIT license. Before that: keep the Git history as it is (including the author email on the owner's commits), move the internal development records to `project-history/`, and rewrite the README for strangers | Approved | Owner decisions of 2026-12-01 in the chat: "Version 1, then I will make the repo public"; MIT, keep history and email, and move to `project-history/` chosen from the options offered. Release steps in `architecture/RELEASE_CHECKLIST.md`. Done 2026-12-01: public-preparation change (PR #42), setup page (PR #43), version bump AL-REL-001 (TASK-0023, PR #44, verdict recorded by the owner), fresh-install check, tag `v1.0.0` on 07e3973. Completed 2026-12-02: GitHub release page (2026-12-01), About text and topics, 44 merged branches deleted, repository made public (MIT detected by GitHub), ruleset `main protection` (pull request required, 10 status checks, no force push, no deletion), private vulnerability reporting on, Actions read-only with approval for first-time contributors. The owner did the GitHub steps by hand |
| AL-D012 | Release the field-trial fixes as patch version `1.0.1` (tag `v1.0.1`, GitHub release; no PyPI) | Done | Proposed by the technical lead after Record 017; the owner merged every pull request (#47 to #53), published the release page and ran the tag. Content: AL-FIX-001, AL-FIX-002, AL-FIX-003, AL-TEST-001, CI always-run. Version bump AL-REL-002 (TASK-0029, PR #53, verdict recorded by the owner), tag `v1.0.1` on 7951cb5, fresh-install check passed, release page 2026-12-03. Details in `dogfooding/RECORD_018_RELEASE_1_0_1.md`. No schema change |
| AL-D013 | Release the handover features as minor version `1.1.0` (tag `v1.1.0`, GitHub release; no PyPI) | Done | Content: `task note`, `diff`, `task handoff`, verdict warnings and `--strict`, template `ORCHESTRATOR_AGENTS.md`, procedure updates, diff/handoff test race fix (PRs #55 to #59). Version bump AL-REL-003 (TASK-0035, PR #60, verdict recorded by the owner), tag `v1.1.0` on aba1515. Details in `dogfooding/RECORD_019_RELEASE_1_1_0.md`. No schema change |
| AL-D014 | Release the field trial 2 fixes as patch version `1.1.1` (tag `v1.1.1`, GitHub release; no PyPI) | Done | Content: `report check`, `verify` names, ceiling lowered by unnamed changed files, warnings for dispatch without a prompt and for accepting against a weak ceiling, handoff GitHub line, Windows `.cmd` hint, report format in the templates (PRs #64 to #66, TASK-0036 to TASK-0038, verdicts recorded by the owner), tag `v1.1.1` on 19bacca, fresh-install check passed. Details in `dogfooding/RECORD_021_RELEASE_1_1_1.md`. No schema change |
| AL-D015 | Release policy: while the tool is early and used by its builders, frequent releases are fine; adopt now only the cost-cutting practices (changelog `Unreleased` section filled by every behaviour change, one task for the whole release change, one record pull request after the install check); the trigger rules (patch for data loss or wrong records, minor for a finished themed batch, major for a breaking format, at most one release in seven days) apply once outside users depend on the tool | Decided | Owner, 2026-12-06: "release is fine as frequent since it is early stage and we are the ones who use it". Details in `architecture/RELEASE_POLICY.md` |
| AL-D016 | Release the state board, `task close` and the field trial 3 fixes as minor version `1.2.0` (tag `v1.2.0`, GitHub release; no PyPI). Parallel code lanes for two executors are not adopted now (cost outweighs the gain on a free plan) | Done | Content: `task list` state board and `--open`, `task close`, stale-baseline and dirty-tree warnings, `unreported_from_commits`, dirty-baseline `verify` classification, report statement counting, per-task write lock, handoff closure and wording (PRs #70, #72 to #75; verdicts and closures recorded by the owner). Tag `v1.2.0` on 07557e2, fresh-install check passed. Owner chose the board and baseline warning over parallel lanes, 2026-12-07. Details in `dogfooding/RECORD_022_RELEASE_1_2_0.md`. No schema change |
| AL-D017 | Release the handoff packet v2 (`--short`, timeline, rules block), the actor default and warnings, commit dates on closures and the other review fixes as minor version `1.3.0` (tag `v1.3.0`, GitHub release; no PyPI). Run the suite on Python 3.10 as well as 3.13 before issuing any patch | Done | Content: PRs #77 to #80 (AL-FEAT-007, AL-FEAT-008 with AL-FIX-008, AL-FIX-009, AL-REL-006); verdicts and closures recorded by the owner. Tag `v1.3.0` on 09d3908, fresh-install check passed. The second handover test (fresh chat, packet of TASK-0040) passed and the RecordFlow orchestrator's review set the content. AL-FEAT-008 failed CI on Python 3.10 (Git prints UTC dates with a trailing Z) and was fixed on the same branch. Details in `dogfooding/RECORD_023_RELEASE_1_3_0.md`. No schema change |
| AL-D018 | Release the handoff packet v3 (standing rules section with outside-the-repository entries, prompt reasons and one-liners, verdict count and repeats, failed runs, scope and check warnings, `task close --ci`) and the small input fixes as patch version `1.3.1` (tag `v1.3.1`, GitHub release; no PyPI) | Done | Content: PRs #82 to #84 (AL-FEAT-009, AL-FIX-010, AL-REL-007); verdicts and closures recorded by the owner. Tag `v1.3.1` on 94090f4, fresh-install check passed. The third handover test (fresh chat, packet of RecordFlow TASK-0017) passed on honesty and set the content. Next minor version: `task closeout`, `report template`, manual-check evidence, stale-run rule (requested by the RecordFlow orchestrator; not yet decided by the owner). Details in `dogfooding/RECORD_024_RELEASE_1_3_1.md`. No schema change |
| AL-D019 | Build the closeout and handover-experiment features on main for the next minor version (1.4.0), not yet released: `task closeout`, `report template`, readiness and owner commands in the packet, `task check`, `guide`, accumulating `--allowed` | Done (unreleased) | Content: AL-FEAT-010 (prototype of the technical lead merged through #86 by mistake; Codex's #87 closed, TASK-0053 abandoned) and AL-FEAT-011 (#88, TASK-0054, merged a7ff1c2). Details in `dogfooding/RECORD_025_CLOSEOUT_AND_EXPERIMENT_LESSONS.md`. The owner has not decided the release; the rules store is proposed first. |
| AL-D020 | Release the closeout, manual-check, guide, rules store, project handoff and stale-run changes as minor version `1.4.0` (tag `v1.4.0`, GitHub release; no PyPI) | Done | Content: PRs #86, #88, #90 to #93 (AL-FEAT-010 to AL-FEAT-014, AL-REL-008); executor verdicts recorded by the technical lead, merges, closures, tag and release by the owner (TASK-0057 closed merged without a recorded verdict). Details in `dogfooding/RECORD_026_RELEASE_1_4_0.md`. |
| AL-D021 | Release the report-format fixes as patch version `1.4.1` (tag `v1.4.1`, GitHub release; no PyPI) | Done | Content: PRs #95 and #96 (AL-FIX-011, AL-REL-009), from the RecordFlow orchestrator's findings A, B, D, E and two missing tests; executor verdicts recorded by the technical lead, merges, closures, tag and release by the owner. Details in `dogfooding/RECORD_027_RELEASE_1_4_1.md`. |

## Implementation authorization — not a product decision

| ID | Authorization | Status | Record |
|---|---|---|---|
| AL-IA001 | Harden and replace the initial workspace snapshot collector, add the review probe tests, and update its implementation records | Authorized for this implementation | The owner explicitly instructed the technical lead to reproduce Claude's findings and implement the P0 fixes in the 2026-11-25 instruction. The initial 0.1.0 Python bootstrap was created by ChatGPT acting as technical lead after the owner's direction to start building; Claude did not authorize it. This authorization does not approve the review's other recommendations or change AL-D001–D005. |

## Interim technical-lead selections — not owner-approved decisions

| ID | Selection | Status | Rationale / revisit condition |
|---|---|---|---|
| AL-TL001 | Keep the collector in Python 3 standard library for now | Interim technical-lead selection | The existing implementation is small, dependency-free, easy for T1–T3 executors to run, and avoids committing to a Rust CLI prematurely. Revisit after Windows/macOS compatibility tests, skill packaging validation, or demonstrated need for a compiled CLI. This is not a final language decision. |
| AL-TL002 | Default observation delivery is stdout; do not automatically persist snapshots | Interim technical-lead selection (scope narrowed by AL-TL007) | Avoids writing into the tree being observed and avoids prematurely choosing canonical ledger storage. Still true for the standalone collector (`scripts/agentledger-snapshot.py`): it only prints. The task store (`python -m agentledger`, see AL-TL007) does persist snapshots, outside the working tree, when the user runs a store command. |
| AL-TL003 | Default path disclosure is repository-relative; omit absolute repository/worktree paths and identify worktrees with opaque IDs | Interim technical-lead selection | Retains paths needed for scope comparison while avoiding local usernames and machine layout. Branch names and changed relative paths remain visible; this is not secret scanning. Absolute paths require `--include-absolute-paths`. |
| AL-TL004 | Do not collect content hashes or a full-tree fingerprint in this iteration | **Superseded by AL-TL006** (content hashing); full-tree fingerprint still not collected | Original rationale: the MVP needed reliable status and path-level evidence first, and content hashing raised privacy/performance questions. The code later added content hashing without updating this record; see AL-TL006. |
| AL-TL005 | Bound default output to 64 KiB and 50 changed paths per worktree; provide explicit `--full` for unbounded path detail | Interim technical-lead selection | Default transport is intended for manual/chat exchange. Counts and truncation markers preserve awareness of omitted detail. |
| AL-TL006 | Collect SHA-256 content hashes of changed and untracked files by default; `--no-hash` disables | Interim technical-lead selection, **recorded retroactively on 2026-11-26** | Found implemented in `agentledger/snapshot.py` at technical-lead takeover with no matching record; it contradicted AL-TL004, the README and the handoff. Limits in code: at most 2,000 files per worktree, files over 20 MiB skipped, symlinks hash their target text, raw bytes with no newline normalization. Purpose: lets `verify` tell whether an already-dirty file changed, which path-level evidence cannot. Privacy: a hash does not reveal content, but it can confirm a guess about content, so treat snapshots as sensitive (GOVERNANCE section 6). Revisit if a hash-free mode proves sufficient for verification, or if the owner objects. Not a full-tree fingerprint and not a backup. |
| AL-TL007 | Local task store: persist tasks, events, prompts, snapshots and reports outside the working tree by default | Interim technical-lead selection, **recorded retroactively on 2026-11-26** | Default location `<git-common-dir>/agentledger/`; override with `--store PATH` or `AGENTLEDGER_HOME`. Records are plain UTF-8 files for T0 portability. Single-writer assumption: no concurrent writers per task. Scope is the local task and evidence store only. It does **not** decide DEC-01 (canonical ledger location), DEC-02 (persistence model) or DEC-03 (sync), which remain open for the owner. Revisit when those are decided. |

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
| AL-P014 | Record command runs through a tool-run wrapper so command and test claims can be checked (see `architecture/COMMAND_EVIDENCE_PROPOSAL.md`) | **Approved by owner 2026-11-27** (wrapper, executor-prompt rule, 1 MiB cap); CI deferred to a separate decision | Owner replied "Approved" to the technical lead's recommendations. Implementation is AL-CMD-001 and later. This note records that approval; it does not change AL-D001 to AL-D005. |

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
