# AgentLedger — Latest Handoff

**Date:** 2026-11-25  
**Phase:** Snapshot collector hardening complete in the working package; cross-platform validation and next workflow implementation pending.

## Product purpose

AgentLedger preserves durable engineering context so a new AI orchestrator can safely continue software development after context limits, usage limits, session resets, or provider/model changes.

## Owner-approved decisions

1. Hybrid product: reusable Agent Skills-compatible skill plus optional CLI.
2. Hybrid context maintenance: AI-maintained semantic knowledge plus CLI-collected repository evidence.
3. Formalize product and architecture before implementation.
4. Dogfood AgentLedger on its own development with separate project records.
5. Chat-only operation is baseline; filesystem, shell, Git, and CLI are optional enhancements.

See `decisions/DECISION_REGISTER.md`. These five decisions are unchanged. Do not treat review recommendations or interim technical-lead selections as owner-approved decisions.

## Current implementation state

Snapshot collector 0.2.0 is implemented in `agentledger/snapshot.py` with 15 passing tests on Python 3.13.5 / Git 2.47.3 / Linux. It fixes staged/unstaged counts, local-only commit counts, linked-worktree status, index non-mutation, NUL path parsing, bounded output, and repo-local fsmonitor execution. See `IMPLEMENTATION_REPORT_002.md` for the reproduction matrix and commands.

The default collector output is stdout-only, bounded to 64 KiB, uses repository-relative paths, and omits absolute paths. Python is an interim technical-lead choice, not a final language decision. No content hashes or full-tree fingerprint are collected.

## Outstanding risks

- Windows/macOS, older Git, huge real repositories, and concurrent executor races remain untested.
- Concurrent modifications may make sequential sections reflect different moments.
- Path-level comparison cannot detect content-only changes inside a file already dirty at baseline.
- Skill self-containment, report/executor-prompt/state-card templates, and retry/interruption record structure remain incomplete.
- Canonical ledger storage and persistence remain open; snapshots are not automatically saved.

## Next recommended work

Validate the collector on the owner's Windows environment and then implement the smallest baseline-versus-end changed-path comparison plus consistent executor report template. Do not expand into a Rust CLI or hosted service without evidence that the interim approach is inadequate.
