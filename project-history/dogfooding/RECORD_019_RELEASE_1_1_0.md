# Record 019: release 1.1.0 (AL-D013)

Date: 2026-12-05. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and pushed the tag.

## Why 1.1.0

The ledger lives in the local Git directory (`.git/agentledger`), which is not pushed. When an orchestrator is cut off (usage limit, session reset), a replacement could not see why work was accepted or rejected, and diffs travelled as hand-attached files. 1.1.0 makes the records portable by paste and teaches orchestrators the etiquette. The snapshot schema stays 0.2.0.

## What was released

| Task | Pull request | Change |
|---|---|---|
| AL-FEAT-001 | #55 | `task note --kind ...`: verbatim decision, review or free-form notes |
| AL-FEAT-002 | #56 | `diff`: stores the working tree diff against a base, new and binary files included, without writing to the repository |
| AL-FEAT-003b | #57 | `task handoff`: one paste-able markdown packet for a replacement orchestrator |
| test-race fix | #58 | diff and handoff tests no longer share a temporary directory (macOS CI race) |
| AL-FEAT-004 | #59 | verdict warnings and `--strict`; template `ORCHESTRATOR_AGENTS.md`; resume, verify and delegate procedures and the executor boilerplate use the new commands |
| AL-REL-003 | #60 | version 1.1.0 and the changelog section |

Tag `v1.1.0` on merge commit aba1515; `agentledger --version` prints `agentledger 1.1.0` on the owner's machine.

Fresh install on the owner's Windows machine from the tag, in a throwaway virtual environment: `pip install git+https://github.com/rjml1128/AgentLedger.git@v1.1.0` built `agentledger-1.1.0`, `agentledger --version` printed `agentledger 1.1.0`, `task handoff --help` worked, and the environment was deleted afterwards. (pip printed the annotated tag object, aa22767, as the resolved commit; the tag points at aba1515.)

## How it was checked

- Each executor branch was fetched by the technical lead, compared by normalized file hashes with the prototype, and the suite rerun on Linux (184 tests, 1 skipped) before the verdict command was given. CI ran on every pull request (10 required checks).
- AL-FEAT-004 and AL-REL-003 reports: verify ceiling `no_mechanical_objections`, `command_claims_unrecorded: 0`.
- The verdict guard warned on the owner's own verdicts for TASK-0034 and TASK-0035 ("no diff has been captured since the latest report"), which is the intended behaviour: the technical lead verified from the pushed branch, not from a stored diff.

## Problems met on the way

- AL-FEAT-003 failed on Windows (CRLF in a stored report); fixed by normalizing line endings in the handoff and testing with CRLF input (TASK-0032 closed `unable_to_verify`, then AL-FEAT-003b).
- The prompt generator dropped `--check` from step 0.3 in two prompts (TASK-0033 had no required check); later prompts are asserted to contain it.
- Some executor reports were not attached as files, only summarized in chat.
- Windows test runs still take about 130 to 165 s against about 12 s on Linux.

## Not done

- The second field trial (on another orchestrator's real repository, using note, diff and handoff) was deferred until 1.1.0 and is the next work.
- Still open: F4 and F6 (verdict and per-run freshness), F8, F9, F11, F12, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09, DEC-10.
