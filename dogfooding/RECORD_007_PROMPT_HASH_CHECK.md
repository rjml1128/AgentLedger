# Record 007: prompt hash check (AL-INT-001) and the TASK-0013 verdict

Date: 2026-11-28. Task: TASK-0015 in the owner's ledger. PR #20, merged.

## What was built

- `task prompt TASK --file F --expect-sha256 HASH` compares the normalized SHA-256 (CRLF to LF, trailing newlines removed, UTF-8) and stores nothing on a mismatch or a malformed hash. Stored bytes stay verbatim. Without the flag, `task show` says "hash check: not requested".
- `task show` prints the latest verdict with reviewer, recording actor, time, seq, number of verdict entries and the note.
- 8 new tests; two deliberate breakages are each caught. Full suite 113 tests OK on Linux.

## How the task ran (honest account)

- The prompt hash printed by Cline equals the issued one. The tool did not check it, because the flag did not exist yet.
- The branch `al/prompt-hash-check` and the finished commit (7ae4511) already existed when Cline started, so Cline did not apply the patch. Its report says so. The ledger therefore holds baseline and end snapshots with no changes between them, and `verify` gave ceiling `needs_changes` with 4 contradicted file claims. That reflects the process, not a code defect.
- The task number was TASK-0015, not the expected TASK-0014 (an earlier task existed). Cline used the executor model Nemotron through Cline because the usual model was out of tokens.
- The technical lead reviewed independently: the four files match the prototype (the test file lacks only a final newline) and the suite passes. Verdict accepted, with the note above.

## TASK-0013: the corrective verdict was refused

`task show TASK-0013` still showed `accepted by owner`, recorded by cline, 1 verdict entry. The technical lead's corrective verdict was refused by the rule that a reviewer who is also an executor cannot approve (the report was imported with `--executor technical-lead`). The refusal was not noticed at the time, and Record 006 and the handoff wrongly said a corrective verdict existed. Lesson: after a verdict command, confirm the result with `task show` (the entry count and note are now visible). The fix chosen is for the owner to record a verdict in the owner's own words.

## Not tested

Windows timings from this run are not comparable (slower model and machine, 100 to 160 s). `--expect-sha256` stops a mismatching prompt, not a skipped step.
