# AgentLedger — Independent Architecture Review 001: Adjudication

**Date:** 2026-11-25  
**Basis:** Claude's uploaded review and the owner's subsequent approval of chat-only baseline.

## Critical findings

- **F-01 Ledger stored with code branches:** Accept the underlying problem. Do not yet select orphan branch, separate private repository, or local external store. Compare options before locking storage.
- **F-02 Handoff depends on exhausted model:** Accept with modification. Preserve meaningful state changes during work and make handoff a compact view of durable records. Do not journal every conversational turn.
- **F-03 Missing host-capability model:** Accept. Owner has approved T0 chat-only as the baseline. File, shell, Git, and CLI are optional enhancements.

## Other findings

| Finding | Adjudication |
|---|---|
| F-04 Canonical vs generated state unclear | Accept |
| F-05 Proposed choices mislabeled confirmed | Accept |
| F-06 Dogfooding not empirically tested | Accept |
| F-07 MVP too broad | Accept |
| F-08 Bookkeeping burden | Accept; measure, do not adopt fixed 10–15% target |
| F-09 Threat model / prompt injection | Accept |
| F-10 Sensitive data publication | Accept |
| F-11 Executor capability matching | Accept with modification; task capability needs matter, advanced reliability registry deferred |
| F-12 Incomplete/false/conflicting reports | Accept |
| F-13 Authority matrix missing | Accept |
| F-14 Verification assumes repository access | Accept |
| F-15 Statement-level typing | Accept with modification; type important claims, not every sentence |
| F-16 Executor exhaustion/WIP salvage | Accept |
| F-17 Episodic orchestrator observability | Accept |
| F-18 Task/run state overlap | Accept |
| F-19 Model-written timestamps and IDs | Accept with modification; use tool time/IDs where available; T0 limitations remain explicit |
| F-20 Staleness undefined | Accept with modification; fingerprints are optional evidence, not a universal guarantee |
| F-21 Executor types differ | Accept |
| F-22 Out-of-band human edits | Accept |
| F-23 Resource modes unreliable | Accept |
| F-24 Weak replacement model/cold-start card | Accept |
| F-25 Investigation provenance | Accept |
| F-26 LLM-authored YAML fragility | Accept with modification; simplify formats and validate after workflow testing |
| F-27 Atomic writes do not prevent lost updates | Accept with modification; immutable events may help, but advanced concurrency is deferred |
| F-28 Skill scripts and Rust CLI duplicate | Accept |
| F-29 Repository tests execute code | Accept |
| F-30 Instruction precedence incomplete | Accept |
| F-31 Canonical specification ambiguity | Accept |
| F-32 Product category crowded | Investigate; no competitor survey has been completed |
| F-33 Brownfield/hotfix/rollback/pruning/multi-human gaps | Accept with modification; lightweight hotfix is relevant, advanced multi-human identity and retention deferred |
| F-34 Rejected alternatives/lessons learned | Accept |
| F-35 Skill version/supply chain | Accept |
| F-36 Premature implementation detail | Accept |

## Important qualifications

1. Append-only history does not mean every artifact is immutable. Preserve historical events; corrections should reference prior records; decisions may be superseded explicitly.
2. Capability tiers describe actual available tools; they must not become four separate products.
3. A deterministic report checker can compare claims with a diff only when it has repository access. It cannot prove a test ran merely from a textual assertion.
4. WIP salvage must respect governance. No automatic commits, pushes, branch changes, or destructive recovery.
5. Claude's proposed R1–R14 and lean folder layout remain recommendations, not owner-approved decisions.
6. The suggested three tasks/two models/forced interruption/misreport test is a proposed validation plan, not evidence that validation has already passed.

## Recommended next move

Stop expanding the original eight specifications. Reconcile the baseline, keep the MVP narrow, build the first skill draft, and let real dogfooding evidence determine whether additional tooling is warranted.

## Independent Implementation Review 002 — P0 disposition

**Date:** 2026-11-25. The owner instructed the technical lead to reproduce the seven P0 findings and implement corrections. The review itself is evidence, not approval.

All seven findings enumerated in the owner's instruction were reproduced against bootstrap 0.1.0 and are marked **Confirmed**: incorrect staged/unstaged counts; absent local-only commit counts; invisible dirty linked worktrees; index rewrite; lossy rename/unusual path parsing; unbounded output/absolute-path disclosure; and repository-local fsmonitor execution.

Collector 0.2.0 implements the corresponding fixes and adds 15 automated tests. The exact reproduction evidence, commands, results, interim technical-lead selections, and unverified risks are recorded in `IMPLEMENTATION_REPORT_002.md`.

No Claude recommendation is thereby approved as a product decision. AL-D001–AL-D005 remain unchanged. Python, stdout-only observation delivery, relative-path redaction, output caps, and deferral of content hashes/fingerprints are interim technical-lead selections, not owner-approved decisions. Windows/macOS, older Git, large real repositories, and concurrent executor races remain unverified.
