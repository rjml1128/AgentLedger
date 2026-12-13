# Changelog

Version 1 is defined in `project-history/architecture/V1_DEFINITION_PROPOSAL.md` (AL-D010); all eight criteria were met at 1.0.0 (2026-12-01).

## Unreleased

Nothing yet.

## 1.4.1 - 2026-12-13

Report-format fixes found by the RecordFlow Desktop orchestrator in real rounds (C0118, C0119, C0121). No change to the snapshot file format.

- A Files line that ends with a full stop, comma or semicolon after its note, such as `- modified: src/a.py (why).`, now names the path `src/a.py`. Before, the whole text counted as the path, so the file was reported as unreported and the claim as contradicted. `report check` also warns when a claimed path still holds a note or punctuation.
- A command line whose run id is on the next physical line: `report check` now prints the line numbers, lists a repeated line once and says "the run id is on the next line; put it on the same line", and `verify` says the line holds only a run id.
- `task verdict --strict` and the verdict warnings now say to add `--base` with the task's base commit when the work is committed (HEAD equals the work and shows no changes), not `--base main`.
- `report check` names headings it does not recognise ("Headings not recognised"): the lines under them are read as unverified claims.
- New tests: the output of `report template` goes through `task closeout` and is corroborated; committed work with three report imports and an older diff is closed out with `task closeout`.

### Known limits

Unchanged from 1.4.0 and 1.0.0 (`docs/LIMITS.md`). The ledger still cannot see GitHub (pull requests, CI, merges): a merge or a CI result is known only if someone records it with `task close` (`--commit`, `--ci`) or a note. `report check` checks the shape of a report only, not whether its claims are true.

## 1.4.0 - 2026-12-12

Closing the loop between the executor, the owner and a replacement orchestrator, from the handover experiment on a RecordFlow task (a fresh orchestrator with only the packet) and the review by the RecordFlow Desktop orchestrator, who also supplied his real rules files for the rules store. No change to the snapshot file format (schema stays 0.2.0). New files in the store: `rules.jsonl` (the rules store); nothing existing is rewritten.

A built-in guide for any model:

- New `guide [orchestrator|executor|reviewer|owner]`: prints the workflow for that role from text inside the package (no skill files, no repository needed), including eleven cold-start questions to ask the owner, the exact commands in order, who runs what, and the pitfalls seen in practice (prompt as a file, one `--allowed` list, prompt 2 on the same task, no guessed flags). The delegate procedure carries the same questions. A test parses every command line in the guides against the real command line.

Closeout and handover readiness:

- `task closeout TASK-ID --report FILE` (or `--stdin`): after an executor reports, imports the report, captures the diff and verifies, in that order, so the diff cannot be older than the report. It prints the next steps (review note, then `task verdict --strict`) and records no note and no verdict. When HEAD shows no changes and the task's base commit differs from HEAD, the committed work is diffed against the task's base commit (`--base REF` overrides). It checks the diff can be taken before importing, so a refusal leaves nothing half recorded. It warns of a duplicate report, an empty diff and a missing end snapshot.
- `report template TASK-ID [--out FILE] [--force]`: prints a report skeleton in the repository's executor-report layout with the start state, the changed files (created, modified, deleted, read from Git, committed work included) and the recorded runs (`command => exit N [run-NNNN]`) already filled in, so the report starts in a format that verify reads. The filled lines are drafts for the executor to check.
- `task closeout --handoff FILE` also writes the full handoff packet to FILE as UTF-8 (so no shell redirection and no encoding problem), and each step prints one line saying what it does.
- The handoff packet starts with "Ready to review?": whether the report is imported, a diff was captured after it and a verification ran after that diff, with the exact command for every step still missing (the task's base commit filled in for the diff). It also has a "Who does what" section (no verdict is recorded, the reader is the reviewer, the report is a claim and the diff and verification are the evidence, the tool never decides) and a ledger position (event count) so two packets can be ordered.
- A refused or warned verdict, and `task show`, name the command to run next (`diff`, `verify`, `task closeout`, `task note`), not only the reason.

From the handover experiment on a RecordFlow task (a fresh orchestrator with only the packet and attachments):

- Fix: repeating `--allowed` or `--excluded` on `task new` now accumulates every occurrence. Before, argparse kept only the last occurrence, so `--allowed a/ --allowed b/` silently allowed only `b/`.
- New `task check TASK-ID --result passed|failed|partial --text TEXT` (or `--file`, `--stdin`): records the owner's manual check of the work as its own kind of note, with a result. The packet shows it first under "Read this first" (or says none is recorded), and `task verdict --strict` refuses `accepted` while the latest check is `failed` or `partial`. `task note --kind check` is not accepted; use `task check`. The mechanical verify ceiling is unchanged: a person's check is reported evidence, not a mechanical result.
- The packet has a "Commands for the owner" section with the task id filled in and copy-ready blocks (review note in PowerShell and bash, manual check, verdict, close, packet file with `--out`), for orchestrators that cannot run commands. Placeholders are capitalised words (REVIEWER_NAME), never angle brackets, which PowerShell reads as redirection.
- Standing rule names are expanded to the files behind them with sizes (a folder becomes its files; a missing name is flagged), so the owner knows what to attach.
- After a `needs_changes` verdict the packet says to write the next prompt on the same task and to open a new task only if the scope changes.
- The packet counts events recorded by `unknown` and says how to fix it.

Rules store (requested by the RecordFlow Desktop orchestrator after reading his real rules files):

- New rules store next to the task events (`rules.jsonl`, append-only). Entries are pointers (a file, folder or `file#Heading`, stored as the place plus size, hash and commit, never a copy of the text) or claims (one to three sentences with an optional reason, for rules that exist in no file), each with a kind (process, preference, syntax, review, mistake) and a scope (project or a role). Commands: `rules add`, `rules propose`, `rules proposals`, `rules confirm`, `rules reject`, `rules retire`, `rules show --kind --scope --since --all`, `rules export`. `rules set`, `rules show` and `rules clear` keep working as before.
- `rules propose` (the `init --propose` of the design) splits the rules files by heading and proposes one pointer each, with a kind guessed from the heading words. It understands nothing about the text, and nothing is a rule until someone confirms it.
- A new claim with the same topic and scope replaces the old one (the old one is retired with a pointer to the new). Claims that look like secrets are refused with the kind named and the value never printed; claims are capped at 20 KB together; a claim saved without a reason says so.
- New `rules check`: only reports. Flags a pointer whose file is missing, empty or changed since it was recorded, a heading that is gone, a folder with new or removed files, claims older than 90 days (`--max-age-days`), duplicate topics, a claim naming a path or AgentLedger command that no longer exists, syntax entries written for an older AgentLedger version, and secret-looking text in claims or pointed files. It prints the files to give a new orchestrator.
- Every handoff packet prints claims in full with who recorded them and when, the pointers as an index with each file's size and the commit it was recorded at, a line for proposals that are not rules yet, and `rules check: N flags`. A packet with no store entries is unchanged.

Project handoff:

- New `project handoff [--out FILE] [--closed N]`: one page about the whole repository's ledger, generated when asked (with the time and the tool version) and not meant to be committed. It lists the repository state, the open tasks with phase and next action, what needs attention (a task merged with no verdict, no commit or no CI result, a merge with CI red, an accepted task not closed), the newest closed tasks with commit and CI, the standing rules, and which plan files (`docs/TASKS.md`, `ROADMAP.md` and the like) exist. It says plainly that the project's own plan, not the tool, decides the next step, and that nothing was checked against GitHub.
- The rule index in a packet is now one line per file (size, the commit it was recorded at, and the recorded parts grouped by kind) instead of one entry per heading, so 23 pointers no longer fill a page. A packet no longer says "No standing rules are named" or "Found in the repository folder: AGENTS.md" when the rules store already holds confirmed entries or a pointer to that file.

Stale runs and prompt labels:

- `task show --workspace` no longer calls every run of a task "workspace CHANGED" once a fix pass exists. A run recorded under an earlier prompt is marked "recorded under an earlier prompt: not compared with the workspace"; only the latest prompt's runs (and runs before any prompt) are compared. Each run in `--json` carries `after_prompt`. Required-check freshness in `verify` is unchanged.
- A prompt is labelled in the timeline by its first non-empty line, not by the first Markdown heading anywhere in it. A prompt that starts with a plain title line and has `##` headings further down was labelled by the first heading ("AgentLedger"), which told a reviewer nothing.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The ledger still cannot see GitHub (pull requests, CI, merges): a merge or a CI result is known only if someone records it with `task close` (`--commit`, `--ci`) or a note. The rules store records where rules live and what a few typed rules say; it does not understand rule text, and `rules check` reports problems without deciding anything.


## 1.3.1 - 2026-12-10

Better handover packets and fewer warnings that mean nothing, from the real handover test on a RecordFlow task and the RecordFlow Desktop orchestrator's review. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `task prompt --reason TEXT` records in one sentence why a prompt exists (at most 300 characters, shown as reported in `task show` and in the packet timeline).
- `rules set --outside TEXT` (repeatable) records standing rules that are not in the repository, for example rules kept in an orchestrator's project memory. `rules set` needs at least one file name or one `--outside` entry.
- The handoff summary has its own "Standing rules" section, placed before the timeline: files in the repository, rules outside it ("the owner has to give you these directly"), and what the packet does not contain.
- The handoff summary shows the first line of each prompt in the timeline (its first heading), the reason when one was recorded, "Verdicts recorded: n", the commands that did not succeed with whether a later run of the same command passed, "Review notes: n" with the first line of each, and a hint to record the pull request, CI and merge result as a decision note when a closed task has none.
- The handoff warns when a task declared no allowed or excluded paths, or no required checks, because "no scope violations" then means nothing.
- `task close --ci green|red|unknown` records the CI result as the person says it; `task show` and the packet print it, and it replaces the "record the CI and merge result" hint.
- `task new` warns when no allowed paths, excluded paths or required checks were declared, and the verification file says so under "Scope Violations" and "Required Checks" ("none" meant nothing there).
- `report import` warns when the report is byte for byte the same as an earlier one of the task, and the packet timeline marks the repeat.
- `Files changed` lines also accept `added` (as created), `removed` (deleted), `moved` (renamed) and `updated`, `changed`, `edited` (modified); the help text and the error for ignored lines name the accepted verbs.
- A Tests or Commands line that does not start with the command now says when the command appears later in the line ("move it to the start").
- `verify` counts claims that only fail because the line does not start with the command (`command_claims_format_mismatch`) and words that reason as "wrong format" instead of "contradicted".

### Changed

- A verdict repeated by the same reviewer within twelve hours is marked REPEAT in the packet timeline, with the first line of its note.
- The packet says when the latest diff is identical to the one before it and counts distinct diffs.

### Fixed

- The test suite no longer fails when the environment variable `AGENTLEDGER_ACTOR` is set (one test assumed it was not).

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The ledger still cannot see GitHub (pull requests, CI, merges): a merge or a CI result is known only if someone records it with `task close` (`--commit`, `--ci`) or a note.

## 1.3.0 - 2026-12-09

Better handovers and a more honest ledger, from the second handover test (a fresh chat read a real task packet) and the review by the RecordFlow Desktop orchestrator. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `AGENTLEDGER_ACTOR` sets the default actor, and `task note`, `task close` and `report import` warn when no actor is given (the ledger showed "recorded by unknown" for every owner statement).
- `task close --as merged --commit HASH` stores the commit's date from Git when the commit exists in the repository (a warning when it does not); `task show` and `task handoff` print it, so "merged at X, closure recorded at Y" is visible.
- `task prompt` warns when the prompt has the same content as an earlier prompt of the task, and the handoff names such a pair.
- The handoff prints "Decision notes: n" next to the gate and unverified note counts.
- `task new` warns when another open task has the same title.
- `rules set NAME ...`, `rules show` and `rules clear` record the names of the files that hold the owner's standing rules; the handoff prints them, names an `AGENTS.md` or `CLAUDE.md` found in the repository, and says what the packet does not contain.

### Changed

- The handoff packet is rebuilt: a two-minute summary first (read-this-first lines, a timeline of every recorded event in UTC with command runs grouped and labelled with the prompt they came after, the branch and any other task in flight on it, the closure, the files of the diff), then the evidence after a `Details` heading. `task handoff --short` prints only the summary. In the verification section, command claims with the same status and detail are printed once with the run ids that share them, and long lists of unverified claims show the first ten and the total. The diff file list appears once, in the summary. The summary also lists the first line of each gate, unverified and decision note (up to eight), so a reader of `--short` sees what the owner decided; the short packet no longer points at sections it leaves out; closure dates recorded earlier with a local offset are shown in UTC.
- The commit date stored by `task close --commit` is converted to UTC, like every other time in the ledger.
- A task whose executor recorded command runs after the prompt, with no dispatch recorded, is shown as `with-executor` (executor named from the runs, marked as such) and the handoff says so, instead of "not dispatched".

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The ledger still cannot see GitHub (pull requests, CI, merges): a merge is known only if someone records it with `task close` or a note. The packet's timeline and prompt labels are derived from the order of recorded events; a prompt that was sent but never recorded is not visible.

## 1.2.0 - 2026-12-07

A state board and clean-up commands for tasks, and fixes from the third field trial (RecordFlow Desktop, rounds C0114-C to C0114-E) and the study of two executors working at the same time. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `task list` is a state board. Each task shows its phase (`no-prompt`, `prompt-ready`, `with-executor`, `report-pending`, `needs-verify`, `in-review`, the verdict, or how it ended), its base commit, its branch, the executor and who acts next. `report-pending` means the executor recorded an end snapshot and no report is imported yet. The phase and the next step are derived from the order of the recorded events; they are a reading aid, not a decision, and the ledger still cannot see GitHub. `task list --open` leaves out tasks that are accepted, rejected, merged, superseded or abandoned. The JSON keeps the old keys and gains `phase`, `next_action`, `open`, `branch`, `executor`, `last_event_at`, `closure` and `shares_branch_with`. A warning is printed when two tasks in flight (`prompt-ready`, `with-executor`, `report-pending`) have the same branch, because if they share a folder their changes mix in each other's diff and verification.
- `task close TASK-ID --as merged|superseded|abandoned` records how a task ended outside the ledger (`--commit HASH` with merged, `--by TASK-ID` with superseded, `--note` required with abandoned). It is not a verdict and changes no verdict. The board shows the new phase and `task list --open` hides the task; a later prompt, dispatch, report, verification or verdict reopens it. `task show` prints the closure and `task handoff` says the task is closed.
- `task dispatch --state prepared|attempted` warns when the repository's HEAD has moved since the task's baseline snapshot, and names the fix (`snapshot --task TASK-ID --label baseline`; verify uses the latest baseline). A stale baseline made `verify` list files from earlier commits as not reported.
- `verify` names which unreported files were changed by commits made after the baseline, adds a warning that the baseline may be stale, and records them as `unreported_from_commits` in the verification file.
- `task new` warns when the working tree has uncommitted changes (the baseline then includes them) and says a correction to earlier uncommitted work is the next prompt of that task.
- Orchestrator template: how to run two executors at the same time, one lane per folder and branch (`git worktree add`); closing a task with `task close`; importing a report that exists only in the chat with `report import --stdin`.

### Changed

- `verify`: a file the report names as modified, that was already modified (uncommitted) at the baseline and is identical at the end, is now `unverifiable` with the reason, not `contradicted`. The task did not change it, but the earlier work may be what the report means, so the ceiling is `no_objections_with_unknowns` (with the reason and the file names), not `needs_changes`. With a clean baseline, a claimed file that did not change is still `contradicted`.

### Fixed

- Writers to one task take turns. Every write that numbers a record or appends an event now takes a lock file (`.lock` in the task folder), so an executor and the owner writing to the same task at the same moment can no longer produce duplicate sequence numbers or overwrite a numbered file (a note, a run, a report). Writers to different tasks never wait for each other.
- Report parsing no longer inflates the count of unverified claims. A markdown table is one statement (its header and the number of rows), a fenced code block is one statement, and table separator lines, horizontal rules, labels that end with a colon and plain "none" lines are not counted. A line, row or code line that cites a run id still stays on its own. A real round reported 57 unverified claims, most of them table rows and separators.
- `task handoff` prints "Dispatch with no prompt number" for a dispatch recorded without `--prompt`, not "Prompt None dispatch".

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The ledger still cannot see GitHub (pull requests, CI, merges): a merge is known only if someone records it with `task close` or a note.

## 1.1.1 - 2026-12-06

Fixes and guidance from the second field trial (RecordFlow Desktop, three real tasks) and the fresh-chat handoff test. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `report check --file FILE` (or `--stdin`): a dry run of the report parser. It needs no task and writes nothing. It prints the headings found, whether a Files section was found, the files understood, the Files-section lines that would be ignored (for example `- path: reason`), the run ids cited and the command or test lines with no run id, and exits 1 when it finds a problem.
- `verify` prints the names behind its counts: the ceiling reasons, the changed files the report does not name, the command or test lines with no run id and the Files-section lines that were not understood. The same lists are in the verification file and in the handoff packet.
- `task dispatch` prints a warning when no `--prompt N` is given (the entry is still recorded).
- `task verdict` warns when `accepted` is recorded while the latest verification ceiling is `unable_to_verify` or `needs_changes`; giving a reason with `--note` silences it, and `--strict` refuses it.
- `task handoff` says that the ledger does not see GitHub (pull request, CI, merge) and to record those outcomes as notes.
- On Windows, the launch error of `run` says that commands such as `pnpm` and `npm` are `.cmd` scripts and need `--shell`.

### Changed

- Changed files that the report does not name now lower the verification ceiling to `no_objections_with_unknowns`. Before, they were counted but did not change the ceiling.
- The report format (a `Files changed` heading, one `- modified: path (why)` line per file, run ids on command lines) is stated in the executor prompt boilerplate, the executor report template and the orchestrator template. The docs say to attach a long handoff packet as a file instead of pasting it, and the README says to use `python -m agentledger` when the `agentledger` command is not on `PATH`.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). Visual and keyboard checks still have no evidence slot, so the ceiling for UI work stays at `no_objections_with_unknowns`.

## 1.1.0 - 2026-12-05

Handing work over: a new orchestrator can pick up a task from the records, and diffs no longer depend on the chat. No change to the snapshot file format (schema stays 0.2.0).

### Added

- `task note TASK-ID --kind KIND`: store a decision, review or free-form note verbatim (`notes/note-NNNN.md`, provenance reported).
- `diff TASK-ID [--base REF] [--max-bytes N] [--force]`: store the working tree diff against a base exactly as Git prints it, new and binary files included, ignored files left out (`diffs/diff-NNNN.patch`, provenance observed). It never writes to the repository.
- `task handoff TASK-ID [--out FILE] [--full] [--no-diff] [--max-diff-chars N]`: print one paste-able markdown packet with the next safe action, notes, prompts, reports, the latest verification, command runs and the latest diff, for a replacement orchestrator.
- `task verdict` warns when it is recorded without a prompt, an imported report, a verification or a diff made after the latest report, or (for `needs_changes` and `rejected`) a review note; `--strict` refuses the verdict when any warning applies.
- `task show` lists diffs and notes.
- Skill: new template `ORCHESTRATOR_AGENTS.md` (roles, the first thing to do in a new session, reviewing a report and a diff, the human in the loop, what to do when cut off); the resume, verify and delegate procedures and the executor prompt boilerplate use the new commands.

### Fixed

- Test isolation: the diff and handoff tests no longer share a temporary directory when the test files run in parallel.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`). The store stays local (`.git/agentledger`, not pushed); `task handoff` and `task export` are how it travels.

## 1.0.1 - 2026-12-03

Fixes from the first field trial of 1.0.0 (`project-history/dogfooding/RECORD_017_FIELD_TRIAL_1.md`). No change to the snapshot file format (schema stays 0.2.0).

### Fixed

- `verify`: a report line that cites a run is matched against the recorded command with quote characters ignored, so a command written with different quoting is no longer reported as contradicted. The contradiction message now says how to write the line (start it with the command, quotes aside, one command per line).
- `verify`: command or test claims in the report that cite no recorded run now lower the ceiling to `no_objections_with_unknowns` and are counted as `command_claims_unrecorded`; before, they only stayed unverified.
- `task dispatch --prompt N` refuses a prompt number that is not recorded for the task (record it with `task prompt` first, or leave out `--prompt`).
- `task verdict`: without `--actor`, the reviewer is also recorded as the actor.
- `task show`: the unknowns list now includes unverified claim counts (non-file claims, unrecorded command claims, failed, missing and stale or unknown required checks).
- Tests: the Git helper in `tests/test_store.py` no longer passes on the caller's `GIT_CONFIG_*` variables, which made two tests fail in shells that define them (seen on Windows with Git 2.56).
- CI: the test workflow runs on every pull request and push (no path filters), because the `main` ruleset requires all checks.

### Known limits

Unchanged from 1.0.0 (`docs/LIMITS.md`).

## 1.0.0 - 2026-12-01

### Included

- Read-only Git workspace snapshots with content hashes, linked worktrees and operation-in-progress detection.
- A local task and evidence store outside the working tree: tasks, append-only events, verbatim prompts (with `--expect-sha256`), dispatch states, snapshots, imported reports, verdicts, zip export.
- `run`: records a command's exit code, output and workspace state as observed evidence.
- `verify`: compares a report with snapshots and recorded runs, and checks required checks (`task new --check`); it computes a ceiling and issues no verdict.
- `task show --workspace`: shows whether each recorded run is still current (`unchanged`, `CHANGED`, `unknown`). `task show` also lists the dispatch state of each prompt, so a retry prompt does not hide an earlier one.
- A self-contained skill with references and templates (state card, interruption record).
- Installable package with the `agentledger` command and `--version`, no dependencies.
- Git before 2.36 is supported (tested from 2.25.1); CI runs Linux, Windows and macOS on Python 3.10 and 3.13 and builds Git 2.25.1 for an extra job.

### Known limits

See `docs/LIMITS.md`. In short: command evidence is not tamper-proof and does not prove test adequacy; verification is mechanical and most non-file claims stay unverified; not a secret scanner; no sync; Python 3.14 and later, Git 2.22 to 2.25 and very large Windows repositories are not tested.

### Owner decisions still open

DEC-09 (approval workflow per capability tier) and DEC-10 (retention and pruning). Neither changes what the tool claims today.
