# Record 018: release 1.0.1 (AL-D012)

Date: 2026-12-03. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and published the release.

## What was released

Version 1.0.1 is the first patch release. It answers the first field trial of 1.0.0 (Record 017) and changes no file format (snapshot schema stays 0.2.0).

| Task | Pull request | Change |
|---|---|---|
| AL-FIX-001 | #49 | `verify` ignores quote characters when matching a run-cited claim to the recorded command; the contradiction message says how to write the line |
| AL-TEST-001 | #50 | the Git helper in `tests/test_store.py` no longer passes on the caller's `GIT_CONFIG_*` variables |
| AL-FIX-002 | #51 | command or test claims that cite no recorded run lower the ceiling to `no_objections_with_unknowns` (`command_claims_unrecorded`) |
| AL-FIX-003 | #52 | `task dispatch --prompt N` refuses an unrecorded prompt; `task verdict` records the reviewer as actor by default; `task show` lists unverified counts |
| CI | #47 | no path filters, because the `main` ruleset requires all 10 checks |
| AL-REL-002 | #53 | version 1.0.1 and the changelog section |

Findings of Record 017 handled here: F1, F2, F3, F5, F7.

## How it was checked

- Each executor branch was fetched by the technical lead, compared by normalized file hashes with the prototype, and the suite was rerun on Linux (164 tests, 1 skipped) before the verdict command was given. CI ran on every pull request (10 required checks).
- AL-REL-002 report: verify ceiling `no_mechanical_objections`, `command_claims_unrecorded: 0`. The report convention introduced with AL-FIX-002 (baseline under "Start state" without a run id; every command or test line starts with the command and cites its run id) worked as intended.
- Fresh install on the owner's Windows machine from the tag, in a virtual environment: `pip install git+https://github.com/rjml1128/AgentLedger.git@v1.0.1`; `agentledger --version` printed `agentledger 1.0.1`. (pip printed the annotated tag object, dd2a8b3, as the resolved commit; the tag points at 7951cb5.)

## Problems met on the way

- Codex cannot clear the `GIT_CONFIG_*` variables its shell injects; step 0.1a was waived in the prompts and the test side was fixed (AL-TEST-001).
- AL-FIX-002 needed two attempts (a leftover local branch and ledger TASK-0025, closed with `unable_to_verify`; the second attempt is TASK-0027).
- Windows test runs take 100 to 245 s against about 12 s on Linux; not investigated further.
- macOS jobs sometimes queue or are cancelled; "Re-run failed jobs" fixes it.

## Not done (candidates for 1.1)

F4 verdict freshness, F6 per-run staleness, F8 secret warnings, F9 scope validation, F11 cosmetics, F12 freshness with more than 2000 dirty files, diff capture, a handoff line in `task show`. Also open: a second field trial of 1.0.1 on a real existing repository on the owner's Windows machine (Codex and Antigravity as executors), the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09, DEC-10.
