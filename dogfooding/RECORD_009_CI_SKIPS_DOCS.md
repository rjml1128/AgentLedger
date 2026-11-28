# Record 009: CI skips documentation-only changes (AL-CI-002)

Date: 2026-11-29. Task: TASK-0016. PR #23, merged (main 0f0fa5d).

## What was built

`paths-ignore` on the `pull_request` and `push` triggers of `.github/workflows/tests.yml`: root-level `*.md`, `docs/`, `dogfooding/`, `handoffs/`, `decisions/`, `architecture/`, `archive/`. A change touching any other path (`agentledger/`, `tests/`, `scripts/`, `skills/`, `.github/`) still runs the whole matrix. `tests/test_ci_workflow.py` (4 tests) checks the lists, that no code path is ignored, and that the manual trigger, branch filters and matrix remain. No branch protection or ruleset exists on the repository (Settings, Rules, checked by the owner; on a private free repository rules are not enforced anyway), so skipped runs cannot block a merge.

## First live use of the new safeguards

- `task new --check "python scripts/run_tests.py"`: the check was `met` (run-0003 and run-0004 after the last edit).
- `task prompt --expect-sha256`: the ledger compared the saved prompt with the issued hash; the executor also printed the same hash.
- The executor recorded no verdict, started from a fresh branch, applied the patch itself and wrote its report to the designated folder. The ceiling was `no_mechanical_objections` with 0 contradicted claims. No deviations. The technical lead then recorded the verdict.

## A bug the tests could not see

The first draft indented `paths-ignore` two spaces too deep. My own tests passed, because they used the same wrong indentation in their pattern; a real YAML parser rejected the file. The fix was made before the task was issued. Lesson: a test that reads a file with a regex can share the author's mistake; validate formats with a real parser at least once. The test suite has no YAML parser (standard library only), so this check stays a manual step.

## Observations

- The Windows suite took about 90 s for 117 tests on the executor's machine (not comparable with earlier numbers; different model and load).
- GitHub warns that the pinned actions (`checkout` v4.2.2, `setup-python` v5.3.0) target Node.js 20, which is being forced to Node 24. They still work; they will need updating, with new pinned SHAs, before Node 20 support ends.

## Not tested

Whether a docs-only PR really shows no workflow run (this record's own PR is the check); that a mixed docs-and-code PR still runs everything (stated by GitHub's documentation, not tested here).
