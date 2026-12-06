# Record 021: release 1.1.1 (AL-D014)

Date: 2026-12-06. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the verdicts and pushed the tag.

## Why 1.1.1

Field trial 2 (Record 020, RecordFlow Desktop, three real tasks on 1.1.0) and the fresh-chat handoff test found small, real problems: report parsing failed silently when the report format was not stated, `verify` printed counts without names, some mistakes were recorded without a word, and a packet pasted into a chat box was cut in the middle. 1.1.1 fixes the findings that could be fixed without a design change. The snapshot schema stays 0.2.0.

## What was released

| Task | Pull request | Change | Trial 2 findings |
|---|---|---|---|
| AL-FIX-004 | #64 | `report check` dry run; `verify` prints the ceiling reasons, unreported files, command lines with no run id and ignored Files-section lines; changed files the report does not name lower the ceiling; `task dispatch` without `--prompt` warns; `task verdict accepted` warns against a weak ceiling unless a `--note` gives the reason; Windows launch hint for `.cmd` tools; report format in the templates; README `python -m agentledger` | F1, F2, F3, F4, F5, F6 |
| AL-FIX-005 | #65 | `task handoff` says the ledger does not see GitHub; docs say to attach long packets as a file and to record pull request, CI and merge as notes | fresh-chat handoff test |
| AL-REL-004 | #66 | version 1.1.1 and the changelog section | |

Tag `v1.1.1` on merge commit 19bacca; GitHub release "AgentLedger 1.1.1" marked Latest; `agentledger --version` prints `agentledger 1.1.1`.

## The fresh-chat handoff test (first run)

The packet of TASK-0036 (29,547 bytes) was given to a new chat with no memory and no project. It answered all five questions correctly: task and goal, what was done by whom with which run ids, the recorded verdict and its reason, the next safe action, and a correct list of what the packet does not say (no diff recorded, no commit or push evidence, no CI result, no acceptance criteria evaluated, Linux run and PR number only in the verdict text). It invented nothing. It also showed three gaps: a 29 KB paste was cut in the middle by the chat box (the model noticed and read the rest), the derived next action was stale because the ledger cannot see GitHub (PR #64 was already merged), and no diff was stored for that task because the technical lead's prompt did not contain a diff step. All three are handled: the docs and the packet line (AL-FIX-005) and the prompt step 4.3a.

## How it was checked

- Each executor branch was fetched by the technical lead, compared by normalized file hashes with the prototype, and the suite rerun on Linux in a clean worktree (192 tests, 1 skipped) before the verdict command was given. CI ran on every pull request (10 required checks, all green for #64, #65 and #66).
- All three reports attached as files; verify ceiling `no_mechanical_objections`, `command_claims_unrecorded: 0`.
- Fresh install on the owner's Windows machine from the tag, in a throwaway virtual environment: `pip install git+https://github.com/rjml1128/AgentLedger.git@v1.1.1` built `agentledger-1.1.1`, `agentledger --version` printed `agentledger 1.1.1`, `report check --help` worked, and the environment was deleted afterwards. (pip printed the annotated tag object, 56ea83e, as the resolved commit; the tag points at 19bacca.)
- First use of the 1.1.0 note command to record a GitHub outcome: a decision note on TASK-0037 ("PR #65 merged; CI green on all 10 checks").

## Problems met on the way

- The prompts for TASK-0036 and TASK-0038 had no `diff` step although the feature and the boilerplate existed; the verdict guard warned "no diff has been captured since the latest report" on both. The step is in the prompt template from AL-FIX-005 on; TASK-0038 was a release copy of an older prompt.
- `task note --stdin` with a typed Ctrl+Z failed in PowerShell ("the note is empty"); the here-string pipe works. The documentation should show the here-string form.
- One report had a typo in a per-file timing line (`test-fix003.py`); cosmetic.
- Windows test runs take about 150 to 320 s against about 12 s on Linux.

## Not done

Still open from Record 020: F7 (a close-out command for the seven-step order), F8 (`diff --base` on committed work, untested), F9 (`--workspace` freshness, untested), F10 (second handoff test on a task with a diff, and with a real replacement orchestrator), F11 (base commit unreachable after a squash merge, effect unknown), F12 (secrets in stored run output, not inspected), the `manual-check` evidence kind for visual and keyboard checks, `task new --from-file`. Also open: a local viewer (an idea only; a mockup is being evaluated), the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09, DEC-10.
