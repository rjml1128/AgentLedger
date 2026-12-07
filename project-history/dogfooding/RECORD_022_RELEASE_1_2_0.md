# Record 022: field trial 3 and release 1.2.0 (AL-D016)

Date: 2026-12-07. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and closures, and pushed the tag.

## Why 1.2.0

Two inputs. First, the owner asked how to develop faster and hand over more easily on a free plan. The technical lead studied two executors working at the same time (`architecture/MULTI_EXECUTOR_FEASIBILITY.md`, PR #68) and concluded that parallel code lanes were not worth their cost for the field-trial project now; the cheaper gains were a board that shows where every task stands, a warning when a baseline is stale, and clean-up commands. The owner chose that option. Second, field trial 3 on the second orchestrator's real project (below) found noise and gaps in 1.1.1. 1.2.0 is a minor release because it adds commands. The snapshot schema stays 0.2.0.

## Field trial 3 (1.1.1, RecordFlow Desktop)

Subject: the owner's other orchestrator (a free-tier Claude, project "RecordFlow Desktop", a local-only Tauri app with a Rust backend and a Vue 3 frontend; the owner approved naming it publicly). Rounds C0114-C to C0114-E, run on 1.1.1 plus the board as it existed, with the orchestrator's own report and two raw terminal captures (a task close-out and a verdict plus handoff) as evidence. The findings were reported by that orchestrator; the technical lead checked each against the code before acting.

| Finding | Kind | Handled in 1.2.0 |
|---|---|---|
| The task list gave no sense of which task needed what next; finished and abandoned tasks looked alive | usability | `task list` state board with phases and `--open` (FEAT-005) |
| No way to say a task was merged, superseded or abandoned outside the ledger | design gap | `task close --as merged\|superseded\|abandoned` (FEAT-006) |
| `verify` listed files from earlier commits as not reported when HEAD had moved after the baseline | bug-like | dispatch warning, `unreported_from_commits`, fix command named (FEAT-006) |
| Starting a task on a dirty tree silently put old uncommitted work in the baseline | usability | `task new` warning (FEAT-006) |
| A report that claims a file already dirty at the baseline, unchanged at the end, was "contradicted" | wrong verdict-like result | now `unverifiable`, ceiling `no_objections_with_unknowns`, with the file names (FIX-007) |
| 57 "unverified claims" in one report, mostly table rows and separators | noise | report parser counts statements (FIX-007) |
| Handoff read "Prompt None dispatch" | cosmetic bug | fixed wording, closure sentence (FIX-007) |
| An executor and the owner writing to one task at once could duplicate a sequence number | race | per-task write lock (FIX-006, PR #70) |
| Report existing only in the chat could not be imported easily | documentation | `report import --stdin` in the template (FEAT-006) |

Tips for the other orchestrator, passed on through the owner: give `--actor` and `--allowed` to `task new`; record baseline runs under "Start state" without run ids; use `task close` after merges.

## What was released

| Task | Pull request | Change |
|---|---|---|
| AL-FIX-006 | #70 | per-task write lock |
| AL-FEAT-005 | #72 | state board: `task list` phases, `--open`, shared-branch warning for tasks in flight, `agentledger/board.py` |
| AL-FEAT-006 | #73 | `task close`, stale-baseline warning on dispatch, `unreported_from_commits`, dirty-tree warning on `task new`, template updates |
| AL-FIX-007 | #74 | dirty-baseline classification in `verify`, report statement counting, handoff wording and closure sentence |
| AL-REL-005 | #75 | version 1.2.0 and the changelog section |

Documentation pull requests #68 (multi-executor study), #69 and #71 (release policy, AL-D015). Tag `v1.2.0` on merge commit 07557e2; GitHub release "AgentLedger 1.2.0" published and marked Latest.

## How it was checked

- Each executor branch was fetched by the technical lead, compared by normalized file hashes with the prototype, and the suite rerun in a clean Git worktree on Linux before the verdict command was given. The suite grew to 214 tests (1 skipped on Linux, 3 on Windows). CI ran on every pull request; the 10 required checks were green on #70 to #75 and on main after the release merge.
- Executor reports were attached as files; no executor recorded a verdict.
- Fresh install from the tag in a throwaway virtual environment: `pip install git+https://github.com/rjml1128/AgentLedger.git@v1.2.0 --force-reinstall --no-deps`, `agentledger --version` printed `agentledger 1.2.0`, `task list --help` shows `--open`, and in a scratch repository `task new`, `task close --as abandoned --note ...` and `task list` worked. Release state checked through the API: not a draft, not a prerelease.
- The technical lead also used the new commands on the project's own ledger: loose tasks were closed with `task close` (TASK-0040 and TASK-0041 merged; TASK-0043 closed with `--commit 07557e2`).

## Problems met on the way

- The board's first phase order showed a rejected task with no prompt as `no-prompt`; a verdict now wins over missing prompt.
- The shared-branch warning fired on finished tasks and was narrowed to tasks in flight.
- `task close` with an unknown task id raised an internal error; it now checks the task file.
- The handoff did not know about closure (found in a smoke test, fixed in FIX-007).
- The dirty-baseline case first kept the ceiling `no_mechanical_objections`, which was too strong; changed to `no_objections_with_unknowns` before the patch was issued.
- The report parser counted a table header as a table of its own; fixed before the patch was issued.
- The owner pasted angle-bracket placeholders into PowerShell (an "operator '<' is reserved" error); real values are given in every command from now on.
- Verdict commands run seconds before a merge landed gave a stale `git pull`; the note was checked afterwards against the API and was accurate.
- Windows test runs still take about 150 to 320 s against 12 to 17 s on Linux.

## Not done

Open from Record 021, unchanged: F8 (`diff --base` on committed work), F9 (`--workspace` freshness), F10 (a second handoff test with a real replacement orchestrator), F11 (base commit unreachable after a squash merge), F12 (secrets in stored run output), the `manual-check` evidence kind, `task new --from-file`. Also: the Node 20 action warning, a friendlier error for Git older than 2.22, a section on taking over a task in the orchestrator template, an optional bulk close of old accepted tasks (needs a note), DEC-09 and DEC-10. The two-lane executor pilot was judged not worth it for now; the cheaper variant (a second executor on read-only or documentation-only work in the same folder) is untested.
