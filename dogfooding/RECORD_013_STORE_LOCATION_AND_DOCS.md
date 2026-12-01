# Record 013: store location and Python 3.10 validation, README limits (AL-VAL-002, AL-DOC-001)

Date: 2026-12-01. Tasks: TASK-0021 (PR #36, merged, main a123b12), AL-DOC-001 (documentation change by the technical lead, no executor task).

## A correction

Record 012 and the version 1 table listed "store round trip on macOS" and "default store location on Windows" as untested. They were not: `tests/test_store.py` runs a full task cycle with the default store location, and it has passed on Windows and macOS CI since AL-CI-001. The technical lead had not checked what the existing tests covered before listing the gaps. The gaps that really were open were the default store found from a subdirectory or a linked worktree, and Python 3.10 on Windows and macOS.

## What was built (AL-VAL-002)

`tests/test_store_location.py` (3 tests): the default store resolves to the same place from the repository root, a subdirectory and a linked worktree; tasks created from all three share one numbering and leave the working tree clean; a repository path with spaces and accented letters works. The CI matrix now runs Python 3.10 on Windows and macOS as well, and a test in `tests/test_ci_workflow.py` keeps 3.10 and 3.13 on all three systems. Suite: 152 tests. Breaking `resolve_store_dir` (using `--git-dir`) fails the store tests; removing a 3.10 entry fails the matrix test. CI on the pull request: all 10 checks green, including the new tests and Python 3.10 on Windows and macOS. No bug was found.

## How the task ran

- Executor: Codex, ledger actor `codex` (the label was right this time; the prompt used a NAME variable).
- Applied from a saved prompt and patch; every file hash matched the prototype.
- One error in the prompt, the technical lead's: Step 3.3 expected 3 recorded runs, the correct number is 4 (the baseline counts). The executor stopped, the owner corrected it, the report notes it. The same counting slip was avoided in the earlier task by luck, not by method.
- Earlier lessons applied and working: the clear-blank-`GIT_CONFIG_VALUE_n` step, the rule that a report line citing a run starts with the command, and the Windows skip count (3). Verification: `no_mechanical_objections`, all 6 command claims corroborated. Verdict accepted by `technical-lead` (seq 13).
- The technical lead did not commit or push its own prototype this time, so no duplicate pull request appeared.

## AL-DOC-001

The README gained "What AgentLedger does not prove" (command evidence, run matching, mechanical verification, dispatch and hash-check limits, name-based executor rule, freshness false alarm, no secret scanning or sync, the small resume sample, what is and is not validated) and corrected statements that were out of date (skill self-contained, CI matrix, decisions AL-D006 to AL-D010). `CHANGELOG.md` is a draft for the first release; the package version stays `0.2.0` until the owner decides to release.

## Not done

Resume test 004 (a strong model, skill folder only) and the release decision.
