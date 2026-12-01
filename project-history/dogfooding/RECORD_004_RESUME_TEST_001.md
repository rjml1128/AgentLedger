# Dogfooding Record 004 - Resume test 001 (2026-11-28)

The product's central claim is that a different AI orchestrator can continue the work from the records alone. This was the first test of it.

## Setup

- Test taker: a fresh agent session on a model other than the executor's usual one (reported as Gemini, "hydrogen"), run through the Cline-style harness on the owner's Windows machine. The first paste went into the chat that had executed earlier tasks; the agent noticed the earlier context, said so and stopped, as the prompt told it to. The test was repeated in a fresh session.
- Sources allowed: the repository and the live ledger (read-only commands only), at most 40 tool calls, every answer sourced or marked `[INFERRED]` / `[NOT FOUND]`. The prompt was a paste-in message with a SHA-256 PRE-STEP, like the executor prompts.
- Thirteen questions: purpose, approved versus interim decisions and open decisions, current state, working arrangement, what the orchestrator may decide, how run-cited claims are judged, required checks (including a trap: no live task uses them), scope violations, what the ledger does not prove, unvalidated areas, safest next action, ledger lookups, and what the reader had to guess. The technical lead scored the answers against a private rubric kept outside the repository; a repeat test should use new questions.

## Result

Pass: 22 of 24 points, no critical failure (the critical failures were: treating technical-lead selections as owner-approved, calling the ledger tamper-proof, accepting a claim with no run id, claiming required checks are in use, proposing to merge or decide for the owner). The agent found the handoff on its own, separated owner-approved decisions from interim selections correctly, gave the right evidence rules with file and line sources, answered the required-checks trap correctly by running `task show` on the live tasks, said plainly what the ledger does not prove, and named the unvalidated areas.

## What went wrong, and why

1. **The tester's local clone was stale** (technical-lead error in the test design). The checkout was on the executor's last branch and local `main` was behind the remote, so the agent reported `main` at `2b5b85c`, read an older handoff, and asked whether TASK-0012 should be merged when it already had been. The prompt allowed no `git fetch`, so the agent could not have fixed this. A repeat test must start with the owner updating `main` and checking it out, and the prompt should say so. This is a test-design gap, not a record gap.
2. **README said 76 tests** (a real record gap; fixed in the same change). It also did not mention required checks.
3. **DOGFOODING_STATUS keeps dated results** (38 tests and so on) that the agent read as contradictions. They are historical; a line now says so and points to the handoff for the current state.
4. **`task show` does not print the verdict note.** The working arrangement says the note is what shows who decided, but the CLI prints only the verdict and the reviewer name. A real tool gap found by the test; recorded as a next step.
5. The rubric's maximum was mis-stated as 26 (it is 24 scored points); not a product issue.

## What this does and does not show

- It shows that one other model, starting cold, reconstructed the project state, the rules and the open risks from the repository and ledger with sources, and that the records contained the answers to all twelve scored questions.
- It does not show that a model can continue the work (only that it can describe it); it was a read-only exam, not a hand-over of a live task. It used one model once. The questions were written by the person who wrote the records. The answers rested partly on the stale local clone. Scores are the technical lead's.
- Not yet tested: a second model, a hard continuation (for example, resume an interrupted task and decide whether to re-dispatch), a repository without the live ledger (chat-only baseline, AL-D005).
