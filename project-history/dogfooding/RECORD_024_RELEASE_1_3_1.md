# Record 024: third handover test on a real task and release 1.3.1 (AL-D018)

Date: 2026-12-10. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and closures, pushed the tag and published the release.

## Why 1.3.1

Record 023 released the packet v2 and `--short`. The next step was the test that mattered: a replacement orchestrator reading the packet of a real task from another project. The RecordFlow Desktop orchestrator (free-tier Claude, the field-trial subject) chose TASK-0017 (RFA-C0116-A): three prompts (the implementation, a correction for a state-reset bug the reviewer found from the diff, a CSS fix after the owner found a visual regression), a verdict recorded after `--strict` had refused once, merged, CI green. The owner installed 1.3.0 on that project, recorded the rules files, generated `task handoff TASK-0017 --short` and gave it to a fresh chat (new chat outside any project, memory off). 1.3.1 is a patch release: no new command that changes how work is recorded, no schema change (0.2.0).

## The handover test

Two runs. The first had only the packet attached and no questions, so the chat wrote a free review instead of answering. The second had the packet and ten questions.

| Question | Result |
|---|---|
| Task, goal, executor, reviewer | correct, with citations; it said the packet does not show whether the reviewer was independent |
| Prompts: how many, what each asked | count and hashes right; it said "the packet does not say" what each asked and inferred only from diff sizes, and marked that as inference |
| Executor work and commands | 30 runs, exit codes 0 and 2 right; it could not say which run exited 2 (run-0005, rerun and passed as run-0006) because the short packet did not list failed runs |
| Verdict | accepted by claude, "recorded twice" (00:43 and 04:47 UTC): this was correct. The RecordFlow orchestrator believed one verdict was recorded; `task show` printed "2 verdict entries". The packet only printed the latest verdict and no count |
| How it ended | merged, commit c86b703, recorded by "unknown", "what the person said, not checked against GitHub" |
| Diff | 10 files named correctly |
| Next safe action | none unless a prompt reopens it; ask the owner for the GitHub state and record a decision note; no verdict from a summary |
| What the packet does not tell | pull request, CI, anything after the closure, prompt text, which commands failed, the 35 unverified claims, why the review note shows "Decision notes: 0"; it noticed the review note and could not explain it |
| Standing rules | named AGENTS.md, docs/TASKS.md and docs/governing/ and said to ask the owner for them; it could not say which rules were not in the repository, because the orchestrator's own rules live in his Claude Project and the 1.3.0 rules block could only name repository paths |
| Confidence | medium, with the right reasons |

Judgement of the orchestrator: invented nothing and flagged every real gap. What it could not know and a replacement would have wanted: why prompts 2 and 3 exist, who caused each correction round, why the shared dialog files changed (the one-line fix of the regression) and `format.ts` (a moved helper), the verdict count, and the rules kept outside the repository. A first answer by the owner's orchestrator that the verdict count was one turned out wrong; the packet was right.

## What was built

| Finding | Handled in |
|---|---|
| prompt purposes only inferable from file counts | first heading of each prompt in the timeline; `task prompt --reason TEXT` (AL-FEAT-009) |
| verdict count and a repeat could not be told from a change of mind | "Verdicts recorded: n"; same verdict by the same reviewer within twelve hours marked REPEAT, with the first line of its note (AL-FEAT-009) |
| failed runs invisible in `--short` | list of commands that did not succeed, with whether a later run of the same command passed (AL-FEAT-009) |
| review note first lines missing, "Decision notes: 0" misleading | "Review notes: n" and the first line of each review note (AL-FEAT-009) |
| standing rules outside the repository cannot be named | `rules set --outside TEXT`, own "Standing rules" section before the timeline (AL-FEAT-009) |
| "no scope violations" means nothing when nothing was declared | warnings in the packet, at `task new` and in the verification file (AL-FEAT-009, AL-FIX-010) |
| CI and merge result have no fixed place | `task close --ci green|red|unknown`; the packet asks for a decision note or CI result on a closed task that has neither (AL-FEAT-009, AL-FIX-010) |
| a Tests line that starts with prose counted as "contradicted" | counted as `command_claims_format_mismatch`, worded "wrong format", and it says when the command appears later in the line (AL-FEAT-009, AL-FIX-010). The ceiling is unchanged |
| repeated report import and identical diffs | warning on `report import`, REPEAT mark in the timeline, "(n distinct)" diffs (AL-FEAT-009, AL-FIX-010) |
| `added:` and `renamed:` verbs | synonyms accepted, the help text names them (AL-FIX-010). The `--base` hint for an empty diff already existed |

## What was released

| Task | Pull request | Change |
|---|---|---|
| AL-FEAT-009 | #82 | packet v3 (see What was built) and a test that no longer depends on `AGENTLEDGER_ACTOR` |
| AL-FIX-010 | #83 | report verbs, duplicate report import, empty-scope warnings, `task close --ci`, prose-start message |
| AL-REL-007 | #84 | version 1.3.1 and the changelog section |

Tag `v1.3.1` on merge commit 94090f4; GitHub release "AgentLedger 1.3.1" published. The tag was pushed with 9 of 10 checks green on main; the tenth finished green before the release was published.

## How it was checked

- Each executor branch was fetched, its files compared with the prototype by normalized hash, and the suite rerun in a clean Git worktree on Linux with Python 3.10 and 3.13, with `AGENTLEDGER_ACTOR` set and unset (from AL-FEAT-009 on). The suite is now 263 tests (1 skipped on Linux, 3 on Windows). CI was green on #82 to #84.
- Fresh install from the tag in a throwaway virtual environment: `agentledger --version` printed `agentledger 1.3.1` and `rules set --outside` and `task close --ci` exist. A first check printed 1.3.0 because `python -m agentledger` run inside a checkout of main imports the checkout; run from another directory it printed 1.3.1.

## Problems met on the way

- The baseline failed on the executor's machine: one existing test assumed `AGENTLEDGER_ACTOR` was not set, and the owner had set it in his user environment as the 1.3.0 setup advised. CI and the technical lead never set it. The test now clears the variable (AL-FEAT-009). Clearing the variable inside the executor's session did not help, because it starts a fresh shell per command; the owner removed it from his user environment and restarted Codex. The first aborted attempt left TASK-0049, which was closed as abandoned; the second attempt resumed as TASK-0050. Lesson: a test suite must not depend on variables the project itself tells users to set.
- Twice (TASK-0051, TASK-0052) `task verdict --strict` refused because the executor's latest report was newer than its stored diff. The diff was recaptured against the base commit after the merge (`diff --base`), verification repeated, and the verdict recorded. Both are visible in the ledger. This is the cost of the manual order of import, diff and verify that the RecordFlow orchestrator asked a `task closeout` command to remove.
- The check in `tests/test_skill_files.py` that every option is documented failed for the new `rules set` command, but only in the clean copy: the full suite had been run before the documentation edit. Lesson: rerun the whole suite after the last file change, in a clean copy, before writing the patch.

## Not done

- Asked for by the RecordFlow orchestrator and accepted for the next minor version (1.4.0): `task closeout TASK-ID --report FILE [--base HASH]` (import, diff, verify in the right order), `report template TASK-ID` (a report skeleton with the recorded commands, run ids and exit codes), manual-check evidence (a reported record of steps, actor and result that `verify` and the packet show), and marking only the latest prompt's runs as stale in multi-prompt tasks.
- Proposed by an outside model review and not built: a facts ledger with path scopes, a committed `AGENTLEDGER.md` brief, path leases and refusal of overlapping `--allowed`, task links. The RecordFlow orchestrator and the technical lead recommended declining them (a second store next to AGENTS.md and the decisions would drift; the others matter only with parallel executors). The owner was not asked to decide; they stay open as proposals.
- A re-run of the handover test on the 1.3.1 packet, with the orchestrator's next in-flight task, is planned and not done.
- Still open from earlier records: F8 and F9 untested items, F10, F11, F12, `task new --from-file`, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09 and DEC-10, slow Windows test runs. The rules file of this project is still unnamed (no AGENTS.md or CLAUDE.md).
