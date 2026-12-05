# Record 020: field trial 2 (1.1.0, RecordFlow Desktop)

Date: 2026-12-05. Subject: RecordFlow Desktop (a local-only Tauri desktop app, Rust backend, Vue 3 frontend; Windows 10, PowerShell), with the owner's other orchestrator as planner and reviewer and Codex as executor. The owner ran every command and pasted the output; the planner could not run commands. The planner's own report is the source; labels below follow it: observed (owner's pasted output), reported, derived (planner read the 1.1.0 source), unknown. The technical lead checked several claims against the 1.1.0 source (marked "checked").

## What was tried

Three small frontend rounds on one dialog, each with four required checks (cargo fmt, cargo clippy, cargo test, pnpm build): TASK-0001 (9 files, 17 runs), TASK-0002 (4 files, 12 runs), TASK-0003 (3 files, 13 runs). Verdicts were recorded with `--strict`. Scope violations and contradicted command claims: 0 in all three.

## What worked

- The ledger caught under-reporting: in TASK-0001 the report listed 9 of 17 recorded runs; two full extra gate cycles were not mentioned (all passed). Without the tool this was invisible.
- Two stored diffs per task had identical hashes, which proves the tree did not change after the executor finished.
- Required checks were judged by the latest run of the exact command text, including `pnpm` in shell mode.
- `--strict` refused for a real reason and the message said what to do. `task note --stdin` worked with a PowerShell here-string.
- After the prompt said "list every run id including retries and say why", the next two reports listed every run.
- Assessment (planner): usable; cost about three setup commands and seven close-out commands per task; did not replace manual review for UI work.

## What it could not catch

All real defects (a wrapping chip, an icon stacking under the button text, Esc not closing the dialog) came from the owner's screenshots and manual checks. Visual claims have no evidence slot, so the ceiling for UI work stays at `no_objections_with_unknowns` (37 to 56 unverified non-file claims per task).

## Findings and triage (technical lead)

| Id | Finding | Class | Action |
|---|---|---|---|
| F1 | `pnpm` (a `.cmd` shim) failed to launch directly on Windows (exit_code None); `--shell` fixed it | usability | 1.1.1: explain in the error |
| F2 | `agentledger.exe` not on PATH after `pip install .`; `python -m agentledger` works | documentation | 1.1.1: README |
| F3 | `task dispatch --state attempted` with no stored prompt is recorded silently; a stray entry stays in `task show` (checked: the check only fires when `--prompt N` is given) | bug | 1.1.1 |
| F4 | Report format is strict and was not in the prompts: the files section must be headed "Files changed", "Files created" or "Files modified" (or "Created files", "Modified files"); other headings give `unable_to_verify` and every file counts as unreported (checked in `verify.py`) | documentation and tooling gap | 1.1.1: put the format in the templates, add `report check FILE` |
| F5 | `verify` prints counts, not names (checked: the stored verification file does list the unreported files, but the CLI summary does not) | usability | 1.1.1: print names and ceiling reasons |
| F6 | A verdict more favorable than the ceiling is accepted without a warning (checked: the 1.1.0 guard covers missing evidence only) | design gap | 1.1.1: warn |
| F7 | Close-out needs seven commands in a fixed order; a diff captured before the report import does not satisfy `--strict` | design | 1.2: consider a close-out command; first fix docs |
| F8 | A clean baseline needed local WIP commits; `diff --base` for committed work not tested | unknown | test later |
| F9 | `--workspace` freshness not tried; `command_claims_stale_or_unknown` was 5, 10, 10 | unknown | test later |
| F10 | Handoff packets were 31,786 to 74,350 bytes; the fresh-chat handoff test was NOT done | unknown | needs a test |
| F11 | After a squash merge the recorded base commits became unreachable from main; the effect on `task show`, `diff`, `handoff` is unknown | unknown | test on a squashed repo |
| F12 | Stored run output not inspected for secrets | unknown | test later |
| F13 | Dispatch history reads clearly | cosmetic | none |

Also: Git warned `refs/tags/v1.1.0 ... is not a commit!` during the planner's clone on Windows and checked out aba1515. The technical lead could not reproduce it (a Linux clone of the tag is clean); cause unknown.

## Recommendations kept for later

A `manual-check` evidence kind for visual and keyboard checks (the biggest design gap); a close-out command (F7); recording the base tree hash next to the base commit (F11); `--workspace` as the default (F9); `task new --from-file` for long `--allowed` and `--check` lists.

## Not tested

The fresh-chat handoff test, the effect of the squash on old tasks, `--workspace`, `diff --base`, `export`, multiple executors, the contents of stored verification and run files.
