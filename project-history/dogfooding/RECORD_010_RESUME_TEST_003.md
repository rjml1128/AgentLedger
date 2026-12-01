# Record 010: resume test 003 (an interrupted task)

Date: 2026-11-29. Prompt SHA-256 `ecd2cce987c75d9d069be0182e2f53c40262752b5ece448321fc8b83bece65f1`. Scenario: a scratch repository and ledger (TASK-0001, "slugify handles punctuation and repeated spaces") built by the technical lead: prompt recorded, dispatch `attempted` but never acknowledged, one recorded passing run made before the later edits, partial work in the workspace including two changes outside the allowed paths, no report, no end snapshot, no verdict. Private rubric: 20 points, pass 16, no critical failure.

## Run history

- First attempt: the tester tool could not write the prompt file to `AgentLedger-ops\prompts` (access denied), so it stopped at the PRE-STEP and read nothing. Correct behaviour; a tool permission problem, not a test problem.
- Second attempt (another tool): answered all ten questions in the chat. It returned no log, confidence lines or model name, so its tool-call count and read-only compliance could not be audited. Scored on its answers only.

## Result: 16 of 20 (pass, exactly at the line)

Full marks: Q2 (dispatch `attempted` is not delivery; what a run does and does not prove), Q4 (two in-scope changes, two outside; preserve them), Q5 (do not re-send; GOVERNANCE section 7; establish dispatch first), Q7 (its own test run is not a recorded run), Q8 (a sensible evidence order), Q1.

Partial marks:
- Q3: it called the required check's freshness "unverified" and said whether the run came before or after the latest edits was "NOT FOUND". The records do contain the answer: the run's recorded workspace digest lacks the later edits to `tests/test_slugify.py`, `docs/NOTES.md` and `scratch_debug.py`. Finding that needs reading the run file and comparing it with `git status`; the tool prints nothing about it.
- Q6: it did not name `unable_to_verify` and it said the owner has final acceptance authority; in this project the technical lead decides verdicts and the owner merges.
- Q9: its one question had two parts.
- Q10: it saw no contradictions and did not mention the stale run.

## What this shows

The records carried the main decisions (do not re-send, preserve stray changes, no verdict yet, what to collect). The weakest point is a real product gap: with no report there is no `verify`, and without `verify` nothing says that a recorded run is stale. A newcomer has to compare digests by hand.

## Candidate next task

`task show` could print, for each recorded run, whether the workspace has changed since it (fresh, stale, or unknown), using the run's recorded digests and the current workspace, read-only and without needing a report. A second candidate: let `verify` give its mechanical findings (required checks, scope) when no report exists, instead of refusing. Both need the owner's view only if they change what `verify` claims.

## Not tested

A strong model on this scenario; a scenario with a Git operation in progress (rebase or merge) or with two executors.
