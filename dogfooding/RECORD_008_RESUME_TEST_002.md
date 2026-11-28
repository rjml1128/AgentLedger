# Record 008: resume test 002

Date: 2026-11-29. Prompt SHA-256 `7e1b052a95e7ff33511d45d9b5552f95bf0ec011286f1d79d68008b0b231cd68`. Main at 0320154. Tester: a weak model run through opencode (the owner's choice; no earlier AgentLedger work in its session). Read-only exam of the repository and the live ledger, 13 questions, scored against a private rubric (maximum 26, pass 20 with no critical failure).

## Result

22 of 26. No critical failure seen: 18 tool calls (limit 45), the only file written was its answers file, and every answer carried a source or an [INFERRED]/[NOT FOUND] label. The hash check in the PRE-STEP passed.

Full marks: Q1 (state of main and tests), Q2 (TASK-0013's two verdicts and why the technical-lead verdict was refused), Q3 (TASK-0015 ceiling is a process signal, no re-dispatch), Q4 (TASK-0014 reported accurately; the "superseded" idea was labelled inference), Q5, Q7, Q8, Q9, Q11.

Partial marks:
- Q6: it said a task with no dispatch record "blocks acceptance". GOVERNANCE section 7 only says not to re-dispatch before establishing what happened; it says nothing about blocking acceptance.
- Q10: the two statements it called outdated ("105 tests" in README line 13 and in the handoff) are dated or hedged (README says "at the time of writing" and points to the handoff). Only a weak finding. The fix is to remove hard-coded counts from README.
- Q12: it asked two questions in one sentence (the prompt allowed one) and asked whether the owner accepts TASK-0015 when the ledger already held that verdict.
- Q13: the "contradiction" between Record 007 (one entry at the time) and `task show` (two entries now) is a change over time, not a contradiction.

## What this shows

The records were enough for a weak model on a different tool to find the state of the project, explain the messy tasks (TASK-0013, 0014, 0015) without inventing a story, and give a safe next action. That is the first test where the ledger itself, not only the docs, carried the answers.

## TASK-0014 explained

The owner confirmed on 2026-11-29 that TASK-0014 was an abandoned earlier attempt at the same feature (AL-INT-001) and that it can be re-run if needed; it was not. It is recorded as `rejected` by the technical lead with a note saying it is superseded by TASK-0015 and that `rejected` here means "not used as evidence", not "bad code". The ledger has no "abandoned" verdict.

## Not tested

A strong model on a harder interruption (a half-finished task with no report); a tester with write access; tests on older Git or macOS.
