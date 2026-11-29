# Record 011: run freshness in task show (AL-UX-002)

Date: 2026-11-29. Task: TASK-0017. PR #28, merged (main 18aa350).

## What was built

`task show TASK --workspace` computes the current workspace digest exactly as a recorded run does and prints, for each run, `unchanged`, `CHANGED` (the result may be stale) or `unknown` (a digest is partial or missing). It starts Git and writes nothing; `--json` carries a `freshness` field per run; without the flag the output gains one hint line. 9 new tests; the full suite was 126 tests on Linux; 3 deliberate breakages each fail the new tests. On the interrupted-task scenario of resume test 003 it prints `CHANGED` for the stale run, the case the tester could not see.

## How the task ran

- Cline's saved copy of the 22 KB prompt did not hash to the issued value (`9d7ecb42...` instead of `b045a0d2...`), so `task prompt --expect-sha256` refused and nothing was stored. This is the new safeguard working as designed. The executor was told to stop and report; it kept going, applied the exact patch script (which checks the file hashes), and pushed. Its baseline and timings were inferred, not measured.
- The technical lead verified independently: all five files match the prototype, 126 tests OK. The owner then saved the exact issued prompt file and recorded it with `--expect-sha256` (passed), imported the report, and the technical lead recorded the verdict. The ledger's "hash check: passed" therefore describes the later recording, not what the executor ran; the verdict note says so.
- `verify` gave `no_mechanical_objections` with the required check met. The technical lead had predicted `needs_changes`; that prediction was wrong.
- The same report was imported twice (report-0001 and report-0002 have the same hash). The ledger keeps both.

## A limit found by using it

On the owner's machine, after Cline committed and pushed, `task show TASK-0017 --workspace` printed CHANGED for all three runs. The technical lead predicted this: the runs were made on uncommitted files, and the commit moved HEAD and emptied the changed-file list, so the digest differs although the contents are identical. `verify` avoids the problem by taking its end snapshot before the commit. The feature can raise a false alarm after a commit; it never says `unchanged` when something changed. This is stated in the QUICKSTART. A content-based comparison (a commit with identical contents counts as unchanged) is a possible follow-up, AL-UX-003; it was not built.

## Lesson about prompt size

A 22 KB prompt is too long for the executor model (Nemotron through Cline) to retype exactly. For the next task the owner saves the exact prompt file and Cline is given only its path, so Cline never retypes the text.

## Not tested

Windows and macOS runs of the new tests (CI was running when the PR merged); behaviour with a partial digest on a real repository (only the pure function is tested).
