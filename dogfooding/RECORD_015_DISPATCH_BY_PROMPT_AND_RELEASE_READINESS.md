# Record 015: dispatch state per prompt, version 1 readiness (AL-UX-003)

Date: 2026-12-01. Task: TASK-0022 (PR #40, main 8c888a5). Executor: Codex (ledger actor `codex`). Verdict accepted by `technical-lead` (seq 13).

## Why

Resume test 004 (Record 014) showed that the "Dispatch state" line of `task show` shows only the newest dispatch entry. In the test scenario that entry belonged to a retry prompt, marked `prepared`, and hid that the first prompt had been `attempted`; the tester described the first prompt as having "run". The tool now prints, under that line, the latest state of every prompt with its executor and note. The headline is unchanged; entries without a prompt number are listed last; nothing is added when a task has no dispatch entry; the JSON output carries `dispatch.by_prompt`.

## How it ran

Applied from a saved prompt and patch; all five files matched the lead's prototype by normalized hash; 156 tests (152 before, 4 new). The new tests fail when the per-prompt grouping is replaced by one bucket. Verification: `no_mechanical_objections`, 6 of 6 command claims corroborated. CI on the pull request: green. The executor's report had no deviations. The earlier lessons held: the blank `GIT_CONFIG_VALUE_n` variables were cleared by the prompt's own step, report lines start with the command, and the run count in the prompt (4) was right this time.

The technical lead discarded its local prototype instead of committing it, because a stop hook that demands pushes had caused a duplicate pull request earlier (Record 012).

## Version 1 readiness

All eight criteria of AL-D010 are met on 2026-12-01: core commands on three operating systems (Python 3.10 and 3.13), four resume tests passed (the last on the skill folder alone), self-contained skill, installable package with a version number, stale-evidence view, limits stated in the README and changelog, validation gaps tested or stated, owner decisions made except DEC-09 and DEC-10 which are stated as open. The release itself (version number, tag, publishing) is the owner's decision; `architecture/RELEASE_CHECKLIST.md` lists the options and the steps.

Margins to keep in mind: resume test 004 passed with 17 of 20 and found real gaps; the tester model is a single sample; CI covers current Git on three systems and Git 2.25.1 on Linux only.
