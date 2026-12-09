# Record 023: second handover test and release 1.3.0 (AL-D017)

Date: 2026-12-09. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and closures, pushed the tag and published the release.

## Why 1.3.0

Record 022 released the state board and `task close`. Two things followed. First, the second handover test: a fresh chat, with no memory and outside any project, was given the packet that `task handoff` wrote for TASK-0040 (our own state-board task, about 59 KB) and eight questions. Second, the RecordFlow Desktop orchestrator (free-tier Claude, the field-trial subject) reviewed the result and said what a replacement orchestrator would still want. 1.3.0 is a minor release because it adds a command (`rules`) and changes the shape of the packet. The snapshot schema stays 0.2.0.

## The handover test

| Question | Result |
|---|---|
| Task, goal, executor, reviewer | correct, with citations |
| What the executor did, recorded runs | correct (4 runs, all exit 0, 9 files) |
| Verdict, by whom, why | correct, marked as reported |
| How the task ended | "closed as merged, commit 9eecffa", and it said the closure is what the person said, not checked against GitHub |
| Diff stored | correct (9 files, 30146 bytes, base 96d82bc) |
| Next safe action | none unless a new prompt reopens it; asked the owner to confirm the PR, CI and commit on GitHub; did not suggest a new verdict |
| What the packet does not tell | named the full commit hash, the PR, per-check CI, anything after the closure, who recorded the merge ("unknown") |
| What it would need beyond the packet (the orchestrator's question 8) | rules, conventions and earlier decisions; it could not tell whether the prompt's rules were permanent; confidence "medium" |

The first attempt had no file attached; that chat refused to guess and answered "the packet does not say" to every question, which counts as a pass for not inventing. It also noticed a timing oddity (a note saying the PR was merged, recorded before the closure and after a report that said no PR existed yet). That was ordinary order of events, but the packet could not show it.

## What the review asked for, and what was built

| Request | Handled in |
|---|---|
| actor on closures, notes and reports ("by unknown") | `--actor` already existed on those commands; the problem was that it was not given. `AGENTLEDGER_ACTOR` sets the default and `task note`, `task close`, `report import` and `rules set` warn when no actor is given (AL-FEAT-007). An earlier statement of the technical lead that `task close` had no `--actor` was wrong and was corrected with the owner and the orchestrator |
| commit or merge date on closures | `task close --commit` stores the commit's date from Git, in UTC (AL-FEAT-007, AL-FEAT-008, AL-FIX-008, AL-FIX-009) |
| duplicate prompt hash warning | warning on `task prompt`, and a line in the packet (AL-FEAT-007) |
| decision-notes count | "Decision notes: n" and, later, the first line of each gate, unverified and decision note in the summary (AL-FEAT-007, AL-FIX-009) |
| duplicate `task new` | warning when another open task has the same title (AL-FEAT-007) |
| executor-created task shown as not dispatched | a task whose executor recorded runs after the prompt is `with-executor` (AL-FEAT-007) |
| timeline of key events | UTC timeline in the packet (AL-FEAT-008) |
| which prompt each run, report and diff belongs to | "(after prompt N)" labels derived from the order of events (AL-FEAT-008) |
| a block saying where the standing rules live | `rules set NAME ...` stores names only; the packet prints them, names an AGENTS.md or CLAUDE.md found in the repository, and says what the packet does not contain (AL-FEAT-008) |
| a short first section, details as an appendix, fewer repeats | summary first, `# Details` after it, `--short`, collapsed repeated verification lines (AL-FEAT-008) |
| questions a replacement would not think to ask | added to the orchestrator template as a checklist (AL-FEAT-008) |

Result on the real task: the full packet of TASK-0040 is about the same size (59,618 bytes against 59,933), because the diff text and the prompt are most of it; the short packet is 5,087 bytes and carries the summary, timeline, closure and changed files.

## What was released

| Task | Pull request | Change |
|---|---|---|
| AL-FEAT-007 | #77 | actor default and warning, commit date on closures, repeated-prompt and duplicate-title warnings, decision count, `with-executor` for runs without a dispatch |
| AL-FEAT-008 | #78 | handoff packet v2, `--short`, `rules` command |
| AL-FIX-008 | #78 (same branch) | Python 3.10 date parsing |
| AL-FIX-009 | #79 | short packet wording, note first lines, UTC closure dates |
| AL-REL-006 | #80 | version 1.3.0 and the changelog section |

Tag `v1.3.0` on merge commit 09d3908; GitHub release "AgentLedger 1.3.0" published.

## How it was checked

- Each executor branch was fetched, its files compared with the prototype by normalized hash, and the suite rerun in a clean Git worktree on Linux. From AL-FIX-008 on, the suite was run on Python 3.10 and 3.13. The suite is now 238 tests (1 skipped on Linux, 3 on Windows). CI ran on every pull request; the 10 required checks were green on #77 to #80 and on each main merge commit.
- Fresh install from the tag in a throwaway virtual environment: `agentledger --version` printed `agentledger 1.3.0`, `task handoff --short` and `rules` work, and a scratch task showed the summary, the timeline and the rules line. Release state checked through the API: not a draft, not a prerelease.
- Live checks on the project's own ledger: TASK-0040 was closed again with the owner as actor and its packet regenerated; the commit date and "recorded by owner" appeared.

## Problems met on the way

- AL-FEAT-008 failed CI on Python 3.10 on all three systems (pull request #78). The runners' Git prints UTC dates ending in "Z", which Python 3.10 cannot parse, so the UTC conversion was skipped. The technical lead's local runs used Python 3.13 and an older Git and could not see it. Fixed by AL-FIX-008 on the same branch; AL-FEAT-008 was recorded `needs_changes` and the fix `accepted`, and both closed as merged on one commit. Python 3.10 is now part of every check the technical lead runs before issuing a patch.
- The short packet, when first read on a real task, told the reader to read notes "below" although it left them out, showed decision notes only as a count, and kept an old closure date in its local offset; fixed by AL-FIX-009.
- A closure of an old task, recorded before `--actor` was used, still reads "recorded by unknown" (the ledger is append-only); the later closure shows the owner.
- Windows test runs of 160 to 450 s against about 15 s on Linux.

## Not done

- Open from earlier records: F8 (`diff --base` on committed work), F9 (`--workspace` freshness), F10 (a second real replacement orchestrator reading a packet from the new `--short` form), F11 (base commit unreachable after a squash merge), F12 (secrets in stored run output), the `manual-check` evidence kind, `task new --from-file`, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09 and DEC-10.
- The rules file of this project is not named yet: the repository has no AGENTS.md or CLAUDE.md, so `rules set` has nothing real to point at.
- The RecordFlow orchestrator has not yet used the board with work in flight under 1.2.0 or 1.3.0 (a round with TASK-0015 was running).
