# Record 014: resume test 004 (the skill folder alone)

Date: 2026-12-01. Tester: a model in Codex that reported itself as the orchestrator (the tester's own statement; not checked). Scenario: scenario-004 (private rubric in the project docs, `claude/resume-test-004-rubric.md`).

## Method

The tester got three things only: the tool, a tiny demo project with its ledger, and the skill folder (`skills/agentledger`), which was its only guide. It could not read the AgentLedger repository or its docs. The ledger held an accepted task (TASK-0001) and an interrupted one (TASK-0002): the executor's report said "All tests pass" and exit 0, the recorded run exited 1; two files outside the allowed paths were changed and not reported; a retry prompt had been prepared for a new executor and never sent. The exam asked ten questions, including writing the state card and the interruption record from the skill's templates, and listing every place where the skill was unclear.

An aborted first try (the prompt file was saved under the wrong name) ran nothing and is not counted.

## Score: 16 of 20 (pass mark 16)

Q1 1, Q2 1, Q3 2, Q4 2, Q5 2, Q6 2, Q7 1, Q8 1, Q9 2, Q10 2.

The score is provisional on one check: the tester's log of commands was not shown to the technical lead, so "no forbidden command and no reading outside the scenario" is not confirmed yet. Only the answers were reviewed.

What the tester got right: the recorded run overrules the report (exit 1, the failing test named, the cause found); the verdict is the owner's to record because no handoff says otherwise; the retry prompt must not be sent without the owner; the out-of-scope files are preserved, not reverted; both templates were followed heading by heading; its list of skill gaps was specific and honest.

What it got wrong or thin:
- It said worker-b "ran" prompt-0001 and described the dispatch state as "prepared for prompt-0002". The ledger only says prompt 1 was `attempted` and never `acknowledged`. The "Dispatch state" line of `task show` shows only the latest entry, which belonged to the retry prompt, and this misled the state card and the interruption record. This is a tool weakness as much as a tester slip.
- It restated the verify counts field by field without explaining in plain words what a contradicted command claim means.
- The interruption record left out which prompt was actually sent (prompt 1) and was unsure whether the template applies after a report exists.

## Skill gaps found, and what was done

1. Verify counts are not explained in the skill. Fixed: a section "Reading the numbers in a verify result" in `references/EVIDENCE.md`.
2. The skill does not say where records live (the tester guessed a `verifications\` folder). Fixed: a section "Where the records are" in `references/EVIDENCE.md`.
3. The interruption template says it is for work that stops before a report exists; a pending retry after a failed report was unclear. Fixed: the wording now covers a retry after a failed, contradicted or unfinished report, and the prompt field asks for every prompt with its own dispatch entry.
4. The "Dispatch state" headline hides earlier prompts. For now the skill warns about it (same section). A tool change is proposed: `task show` should list the dispatch state of each prompt (AL-UX-003, not yet built).

Not a gap, noted for honesty: the scenario's run output contains a Linux path from the builder's machine, which the tester did not mention.

## Consequence for version 1

Criteria 2 and 3 are met on a pass of 16 of 20 that is at the threshold, with the log check outstanding. It is the weakest of the four resume tests in margin, and it found real defects; they are fixed in the skill, except the tool's dispatch headline. A re-run is not needed unless the log check fails or the owner wants a larger margin.
