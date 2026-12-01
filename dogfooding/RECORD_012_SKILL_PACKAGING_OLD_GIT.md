# Record 012: self-contained skill, packaging, older Git (AL-SKILL-001, AL-PKG-001, AL-GIT-001)

Date: 2026-11-29 to 2026-12-01. Tasks: TASK-0018 (PR #31), TASK-0019 (PR #32), TASK-0020 (PR #33). Main after these: e267a9a.

## What was built

- **AL-SKILL-001.** The skill folder now stands alone: `references/CLI.md`, `references/EVIDENCE.md`, `templates/STATE_CARD.md`, `templates/INTERRUPTION_RECORD.md`, an "Install and run" section and a "Reference files" list in `SKILL.md`. 8 tests check that every file the skill names exists, that every documented command and option exists in the CLI help, and that the templates keep their required words.
- **AL-PKG-001.** `pyproject.toml` (no dependencies, Python 3.10 or later, console script `agentledger`), the version in one place (`agentledger/snapshot.py`, 0.2.0), `agentledger --version`, and a CI job `package` on Linux, Windows and macOS that installs the package into a clean environment and runs `scripts/package_smoke.py` from a temporary directory against the installed copy, not the checkout. 8 tests. First draft of the smoke script followed the virtual-environment symlink and missed the console script; fixed with `sysconfig.get_path("scripts")`.
- **AL-GIT-001.** AgentLedger failed on every Git older than 2.36, because `git worktree list --porcelain -z` does not exist there. That includes Ubuntu 22.04 (Git 2.34.1) and 20.04 (2.25.1). The collector now tries the `-z` form and falls back to the plain form, joining continuation lines when a worktree path contains a newline. Test helpers no longer use `git init -b` (needs 2.28). 5 new tests. A new CI job `old Git 2.25.1` builds Git 2.25.1 from a pinned commit and runs the whole suite with it. The tested floor is Git 2.25.1; the code floor is 2.22 (`branch --show-current`), below which nothing was tested and the error is not friendly.

Suite size after these three: 148 tests (142 before AL-GIT-001).

## How the tasks ran

- TASK-0018 and TASK-0019 ran with Cline from saved prompt and patch files (the delivery method adopted after AL-UX-002): Cline applied the patch, checked normalized hashes of every file and did not retype text. Both were accepted by the technical lead after an independent check against the prototype.
- TASK-0020 ran with Codex, not Cline. The prompt told the executor to use `--actor cline`, so the ledger shows the runs as actor `cline` and the report as `executor=cline`. This is wrong for this task; the executor was Codex. The technical lead decided the verdict (reviewer `technical-lead`), so the reviewer-is-not-executor rule was not at risk.
- Codex's sandbox could not write to `.git` or start Python until the owner gave it full access.
- Its shell had blank `GIT_CONFIG_VALUE_n` variables (set by Codex itself for credentials; Windows drops blank values), so the baseline failed in 2 tests (`run-0001`). The tests only pass the environment through; this was an environment fault, reproduced on Linux by removing the variable. The variables were cleared in the executor's session only and the baseline passed (`run-0002`). The failed run stays in the ledger and the report says so.
- The first CI run of the new `old Git 2.25.1` job failed: the runner's compiler now defaults to C23, where `thread_local` is a keyword and Git 2.25.1 uses it as a struct name. Reproduced locally with `-std=gnu2x`; fixed with `CFLAGS="-g -O2 -std=gnu99"` (commit 4008d3a, applied by Codex from a patch). Lesson: a CI job that builds old software from source can break when the runner image changes; this job now fixes the language standard.
- Two errors by the technical lead, both caught by the executor's stop rules: an expected file hash computed without trimming trailing newlines (the executor's value was the correct one), and an expected skipped-test count taken from Linux (Windows skips 3 tests: symlink and newline-name cases).
- PR #34 (the technical lead's prototype branch, pushed because a stop hook demanded it) was opened and merged by mistake. It changed no file (the trees were identical) but main now carries the prototype's commits next to Codex's. The technical lead does not push prototype branches any more unless asked.

## Verdict on TASK-0020

`verify` gave ceiling `needs_changes` because one report line, "first baseline (before edits): python scripts/run_tests.py => ... [run-0001]", did not start with the command the cited run recorded; the tool requires that. The facts in the line are true (run-0001 failed, and the cause was disclosed). Everything else was clean: 9 file claims corroborated, no scope violation, required check met, executor tree identical to the technical lead's prototype, all 8 CI checks green including old Git 2.25.1. The technical lead accepted (ledger seq 14) and said in the note that the ceiling was overridden on purpose.

Follow-up worth considering: the executor boilerplate should say that a line citing a run must start with the exact command, with any label after it.

## Not tested

Python 3.10 on Windows and macOS; the default store location on Windows; a store round trip on macOS; the old-Git job runs on Linux only; Git between 2.22 and 2.25 and below 2.22 are untested.
