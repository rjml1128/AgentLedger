# AgentLedger - Latest Handoff

**Date:** 2026-11-28
**Phase:** Command evidence (`run`, run-cited claim checks, required checks) and the Windows test-speed work are merged. CI now runs on Linux, Windows and macOS (AL-CI-001). Open: a second, harder resume test, older Git, first live use of required checks.

## Product purpose

AgentLedger preserves durable engineering context so a new AI orchestrator can safely continue software development after context limits, usage limits, session resets, or provider/model changes.

## Owner-approved decisions

1. Hybrid product: reusable Agent Skills-compatible skill plus optional CLI.
2. Hybrid context maintenance: AI-maintained semantic knowledge plus CLI-collected repository evidence.
3. Formalize product and architecture before implementation.
4. Dogfood AgentLedger on its own development with separate project records.
5. Chat-only operation is baseline; filesystem, shell, Git, and CLI are optional enhancements.

See `decisions/DECISION_REGISTER.md`. These five decisions are unchanged. Do not treat review recommendations, proposals, or interim technical-lead selections (AL-TL001 to AL-TL007) as owner-approved decisions.

## Current implementation state (verified 2026-11-28)

Verified independently by the technical lead: Python 3.13, Git 2.43, Linux, commit `19c67cd` (merged as `fe7e3f7`), `python3 -m unittest discover -s tests` runs 105 tests, all passing, 1 skipped by default (the 30,000-file output-bound test; it passes with `AGENTLEDGER_SLOW_TESTS=1`).

- `agentledger/snapshot.py` (collector 0.2.0): read-only Git workspace observation. Bounded output (64 KiB, 50 paths per worktree), repository-relative paths, linked-worktree status, local-only commit counts, no index mutation, repo-local fsmonitor disabled. **Content hashing is on by default** (SHA-256 of changed/untracked files, `--no-hash` to disable; see AL-TL006). The standalone script `scripts/agentledger-snapshot.py` only prints to stdout.
- `agentledger/store.py` and `agentledger/cli.py` (`python -m agentledger`): local task and evidence store. Commands: `task new|prompt|dispatch|verdict|show|list`, `snapshot`, `report import`, `verify`, `export`. Records live outside the working tree under `<git-common-dir>/agentledger/` (override `--store` or `AGENTLEDGER_HOME`); see AL-TL007 and `docs/QUICKSTART.md`.
- `agentledger/verify.py`: mechanical verification of an imported executor report against baseline and end snapshots. It issues no verdict; it computes a `mechanical_ceiling` (`unable_to_verify`, `needs_changes`, `no_objections_with_unknowns`, `no_mechanical_objections`). Content hashes let it tell whether an already-dirty file really changed. A reviewer verdict is recorded separately and cannot come from an executor named in dispatch or report.
- `skills/agentledger/`: `resume`, `delegate`, `verify` procedures; templates for task, executor prompt boilerplate, executor report. No state-card template yet.
- Snapshots include `operation_in_progress` per worktree (`none`, `in_progress`, `conflicts_only`, `unknown`; merge, cherry_pick, revert, bisect, rebase, am, sequencer) from Git state files (AL-OP-001). `verify` caps its ceiling at `no_objections_with_unknowns` when the baseline or end snapshot of the current worktree is not `none`, and only warns for snapshots without the field (AL-VER-001).
- Tests: `test_snapshot.py` (19), `test_store.py` (6), `test_verify.py` (12), `test_entrypoints.py` (1), `test_operations.py` (11), `test_verify_operations.py` (5), `test_runs.py` (10), `test_verify_commands.py` (12), `test_run_tests.py` (5), `test_git_calls.py` (8), `test_required_checks.py` (12), `test_branch_inventory.py` (4).
- Test speed (AL-PERF-001 to 003, TASK-0008 to 0010): `python scripts/run_tests.py` runs each test file in its own process in parallel (`--jobs`, default `min(4, CPUs)`). `agentledger/snapshot.py` asks `git --version` once per process, merges three `rev-parse` calls into one (old logic kept as fallback), and offers `collect_workspace_state()` (3 Git processes instead of about 12) which `run` uses for its digests; a test checks that its digest equals the full snapshot's digest. See `dogfooding/RECORD_003_TEST_SPEED.md`.
- Required checks (AL-CMD-003, TASK-0011): `task new ... --check "COMMAND"` (repeatable) declares commands that need a passing recorded run. `verify` judges each by the latest recorded run of exactly that command, from any actor: `met` (exit 0 on the final state), `failed` (ceiling `needs_changes`), `stale`, `freshness_unknown` or `missing` (ceiling capped at `no_objections_with_unknowns`). `met` never raises the ceiling; the tool does not judge whether the command is a sufficient test. Tasks without checks are unchanged. Not yet used on a live task: the first use is the next task created after this merge.
- Branch inventory (AL-PERF-004, TASK-0012): 2 Git processes in total instead of up to 3 per branch (ahead/behind from `for-each-ref` run with `LC_ALL=C`, local-only counts from one `rev-list --parents` plus a walk in Python, old per-branch calls as fallback above 20,000 local-only commits). `tracking_summary` is now always English.
- `agentledger/runs.py` and the `run` command (AL-CMD-001): `python -m agentledger run TASK-ID [--actor NAME] -- COMMAND` runs a command and records argv, exit code, timing, output (stored up to 1 MiB, hashed in full) and a workspace digest before and after, as observed evidence; `task show` and `export` include the runs. `verify` (AL-CMD-002) checks report lines that end with `[run-NNNN]`: corroborated, stale or freshness-unknown (ceiling capped at `no_objections_with_unknowns`), or contradicted (`needs_changes`); lines without a run id stay unverified. Executor boilerplate and the report template ask for run ids (AL-P014, approved).

Python is an interim technical-lead choice (AL-TL001), not a final language decision.

## Corrections made at takeover

The previous handoff, README and dogfooding status described a collector-only state (15 tests, no store, no hashing). The code was already further along. They were rewritten to match. AL-TL004 (no content hashes) was superseded by AL-TL006, and AL-TL006/AL-TL007 were recorded retroactively because the code existed without a record. Neither is owner-approved.

## Outstanding risks

- Windows: the full suite (38 tests) and a store round trip passed in an executor run on 2026-11-26 (AL-VAL-001, before operation detection: Python 3.15.0, Git 2.56.0.windows.2); reported by the executor, not observed by the technical lead. The suite takes about 57 s on Windows against about 3.5 s on Linux (cause not investigated). macOS, older Git, very large real repositories, and concurrent executor races are not validated.
- Collection is sequential, so concurrent modification can make sections reflect different moments. The store assumes a single writer per task.
- Command evidence shows what ran and how it ended, not that the tests were sufficient, and it is not tamper-proof (plain files). Matching needs the report line to start with the exact recorded command. The timeout kills the started process, not necessarily its children. Exit code 2 is shared by the wrapper and AgentLedger's own errors (use `--json`).
- The Windows suite is still much slower than Linux (executor-reported: 89 tests 145.9 s sequential and about 69 to 70 s with `scripts/run_tests.py`; 105 tests about 82 s with `scripts/run_tests.py`, because the 12 tests in `test_required_checks.py` each run a full task cycle and take about 45 s together; about 10 s sequential on Linux). Cause found: Git process starts cost about 66 ms each there (AL-PERF-001). A full snapshot still costs about 12 Git processes, and the longest test file takes about 50 s. Defender involvement is unproven.
- Branch inventory scaling was fixed by AL-PERF-004 (2 Git processes however many branches). Still untested at scale on Windows with a real many-branch repository.
- Operation-in-progress detection reads state files only and is not tested on older Git (CI covers macOS and Linux and Windows with Git 2.56 only). `verify` checks only the current worktree's state, not the other worktrees'.
- Snapshots, prompts, reports and exports can contain sensitive paths, branch names and content hashes. Nothing is scanned for secrets.
- The skill is not self-contained (collector and CLI live outside `skills/agentledger/`); no state-card template; retry/interruption records are thin.
- Report parsing in `verify.py` is heuristic (headings and `created:`/`modified:` lines); an executor that formats differently yields `unable_to_verify`, which is safe but unhelpful.
- No real cross-model handoff has been performed, so the core claim of the product is untested.

## Working arrangement (owner-stated 2026-11-26/27; a process rule, not a product decision)

Prompts reach Cline as one paste-in message that makes it save the prompt file and check a SHA-256 before doing anything (stop on mismatch). The technical lead reviews each executor task independently (checks out the branch, re-runs the tests, reads the diff) and gives the owner a go before merging. The owner merges PRs and carries prompts between the technical lead and the executor (Cline). The technical lead decides the verdict, and Cline records it with `task verdict --reviewer technical-lead --actor cline` and a note saying so. The mechanical guard compares names, so that note is what shows who decided. Exception on record: PR #6 (AL-VER-001) was merged before the technical lead's review; the review of the merged code found no problems and TASK-0005's verdict says it was done after the merge.

Integrity check for every executor task (added after TASK-0013): the technical lead compares the SHA-256 the executor prints for the saved prompt with the one issued, and checks that the saved prompt file exists; a missing or different hash means the task did not run from the issued prompt. The executor never records a verdict unless the prompt says so; a verdict entry the technical lead did not ask for is a finding. See `dogfooding/RECORD_006_RETROACTIVE_RECORD.md`.

## Open owner decisions

Owner decisions still open: DEC-09 approval workflow per capability tier, DEC-10 retention and pruning. Approved by the owner on 2026-11-29: DEC-01 and DEC-02 (storage under the Git common dir, auto-saved; AL-D006), DEC-03 (no sync, manual export; AL-D007), DEC-05 (recovery artifacts per case; AL-D008), DEC-06 (not a secret scanner; AL-D009). See `decisions/DECISION_REGISTER.md`. Details of the proposals are in `architecture/WORKSPACE_OBSERVATION_DECISION_PROPOSALS.md`. None blocks the next steps below.

## CI (AL-CI-001, merged after PR #18)

`.github/workflows/tests.yml` runs on every pull request to `main`, every push to `main` and on demand: ubuntu-latest with Python 3.10 and 3.13 (the latter also runs plain `unittest` as a cross-check), windows-latest and macos-latest with Python 3.13. Actions are pinned to commit SHAs. The first CI run failed everywhere and exposed three real test-portability bugs that passed on the developers' machines: tests committed without a Git identity (only machines with a global `user.name` passed), a non-UTF-8 file name test crashed on macOS (APFS refuses such names; now skipped there), and copying the template repository raced with Git's background maintenance (now disabled in the template). Read CI logs with `gh api repos/OWNER/REPO/actions/jobs/ID/logs`. Cost: macOS minutes count 10 times and Windows 2 times against private-repository plan minutes; one run is a few billable minutes.

## Next recommended work

1. (Done) Reconciliation merged.
2. Windows validation is done (AL-VAL-001) and CI (AL-CI-001, `.github/workflows/tests.yml`) now runs the suite on Linux (Python 3.10 and 3.13), Windows and macOS (Python 3.13), all with Git 2.56: observed green on 2026-11-28, twice on the final commit. Still open: an older Git; the default-store location on Windows; a store round trip on macOS (CI runs only the test suite). (The unchanged-pre-existing-untracked case is now observed working in the live store's TASK-0003 verification.)
3. Done: operation-in-progress detection (AL-OP-001), its use in `verify` (AL-VER-001), the `run` command (AL-CMD-001) and run-cited claim checks (AL-CMD-002). `task prompt --expect-sha256` and the verdict note in `task show` are done (AL-INT-001, TASK-0015, PR #20). CI skips documentation-only changes (AL-CI-002, TASK-0016, PR #23); it was the first live task with `--check` and `--expect-sha256`, see `dogfooding/RECORD_009_CI_SKIPS_DOCS.md`. Pinned GitHub actions target Node 20 and will need new pinned SHAs. The Windows slowness was investigated and reduced (AL-PERF-001 to 003). AL-CMD-003 (required checks, TASK-0011) and the branch-inventory fix (AL-PERF-004, TASK-0012) are done. TASK-0013 (a retroactive record of AL-CI-001, first live use of `--check`) exists with observed evidence; its prompt and report are Cline's reconstructions, not the issued text. My corrective verdict for it was refused (the executor-cannot-approve rule), so the ledger shows Cline's recorded `accepted by owner` until the owner records their own (see `dogfooding/RECORD_007_PROMPT_HASH_CHECK.md`). RESUME TEST 001 (2026-11-28, one other model, read-only exam) passed with 22 of 24 points; see `dogfooding/RECORD_004_RESUME_TEST_001.md`. RESUME TEST 003 (2026-11-29, an interrupted-task scenario, 16 of 20) showed that nothing told a newcomer that a recorded run is stale when no report exists; `task show --workspace` now does (AL-UX-002, TASK-0017, PR #28; see `dogfooding/RECORD_011_RUN_FRESHNESS.md`). It over-reports after a commit (HEAD moves); a content-based comparison is a possible follow-up, AL-UX-003. See also `dogfooding/RECORD_010_RESUME_TEST_003.md`. RESUME TEST 002 (2026-11-29, a weak model in opencode, read-only exam on the live ledger) passed with 22 of 26; see `dogfooding/RECORD_008_RESUME_TEST_002.md`. TASK-0014 was an abandoned earlier attempt at the same feature; it is recorded as rejected (superseded by TASK-0015). Candidates next, in the technical lead's suggested order: a second resume test on a different model with a harder task (resume an interrupted task, decide whether to re-dispatch); use `--check` on the next live task and see whether it helps; share setup between the tests in `test_required_checks.py` to cut Windows suite time.
4. Address the remaining dogfooding gaps in `dogfooding/RECORD_001_M1_TO_M31.md` and `dogfooding/RECORD_002_TASKS_0004_TO_0007.md` (chiefly: most non-file claims are still unverified and run evidence is not tamper-proof) and run one real cross-model handoff per `dogfooding/VALIDATION_PLAN.md`, recording the result honestly, including failures.

Do not expand into a Rust CLI or hosted service without evidence that the interim approach is inadequate.
