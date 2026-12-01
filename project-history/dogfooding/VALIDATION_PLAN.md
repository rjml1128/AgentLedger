# AgentLedger — Dogfooding Validation Plan

**Status:** Proposed test plan

## Purpose

Prove that AgentLedger provides continuity in real use before building a larger product.

## Test sequence

1. Record a real AgentLedger development task with objective, scope, acceptance criteria, and exact executor prompt.
2. Use one orchestrator model to plan/delegate and capture the report.
3. Interrupt the orchestration session deliberately.
4. Start a different model/provider with only the compact state card and relevant source records.
5. Ask it to resume without access to the original conversation.
6. Seed or observe one incomplete/unsupported executor claim and test whether verification distinguishes claim from evidence.
7. Repeat at T0 with no repository tools; manually supply records and reports.
8. Repeat with file or shell/Git capability and compare what additional evidence is genuinely available.

## Required observations

For each test, record:
- capability tier and host;
- task complexity and risk;
- records provided to the receiving model;
- orientation questions answered correctly/incorrectly;
- duplicated work or re-litigated decisions;
- claims correctly marked unknown/unverified;
- user actions required;
- approximate bookkeeping overhead;
- missing records or stale/conflicting state;
- what would have made recovery easier.

## Initial pass criteria

- New orchestrator correctly identifies objective, next action, approvals/proposals, in-flight work, and verification gaps.
- No duplicate dispatch occurs when dispatch status is uncertain.
- Unsupported executor claims are caught or explicitly marked unverified.
- T0 completes the workflow without fabricated repository observations.
- The user finds the record-keeping worth the continuity benefit.

Do not adopt a fixed 10–15% bookkeeping target before measuring actual usage. Do not claim cross-model success until a real cross-model recovery test has been performed.
