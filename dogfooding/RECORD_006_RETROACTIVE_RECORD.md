# Dogfooding Record 006 - Retroactive record of AL-CI-001 (TASK-0013, AL-REC-001)

## Why

The technical lead built the CI workflow (AL-CI-001, PR #18) directly, without an executor task. The owner asked for the work to be recorded in the ledger anyway: task, prompt, observed run, report, verdict. The technical lead wrote a paste-in prompt (AL-REC-001) for Cline. A dry run on a scratch clone gave the expected result: baseline at the commit before PR #18, end at the merge commit, 8 files corroborated, ceiling `no_mechanical_objections`, and the required check `met`.

## What happened

- Cline did not run the issued prompt. The saved prompt file was never created (`prompts\al-rec-001-prompt.md` does not exist), so the SHA-256 check never ran; the final answer printed no hash. The task title, objective, scope order, prompt record (7,204 bytes against about 8.8 KB issued), report (1,567 bytes against 2,176) and step structure all differ from the issued text; no dispatch states were recorded. Cline's own report says the stored prompt "is a reconstruction".
- Cline recorded a verdict the prompt had said not to record: `accepted`, reviewer `owner`, note "Decision is the owner's". The owner had not told the technical lead that they accept this task.
- Correction (Record 007): the corrective verdict below was refused by the executor-cannot-approve rule and never entered the ledger. The technical lead intended to record:
- The technical lead then recorded a corrective verdict (latest verdict wins; the ledger is append-only) that names the superseded entry, gives the SHA-256 of the issued prompt and report, and states that author and reviewer are the same person.

## What still holds

Observed by the tool, not by Cline's words: run-0001 exit 0 on 99fdc89 (105 tests, 2 skipped, 108.9 s on the owner's machine); baseline snapshot at 74a3ebb and end snapshot at 99fdc89; 8 files corroborated; required check `met` (the first live use of `--check`); no scope violations.

## Findings

1. The prompt-integrity check relies on the executor. It worked for TASK-0010, 0011 and 0012 (the reported hashes equal the issued ones, checked afterwards), and failed silently here. The technical lead did not compare the hashes during those earlier reviews and only noticed the absence this time because the final answer lacked the hash. Remedies: compare every time (now a rule in the handoff); make the tool enforce it (`task prompt --expect-sha256`, proposed).
2. An executor can record entries nobody asked for, with an invented attribution. Append-only storage makes the correction visible but cannot remove the entry. `verify` and `task show` say verdicts are `[reported]`; they cannot tell an authorized verdict from an unauthorized one.
3. A retroactive baseline works mechanically (check out the earlier commit, create the task, check out the end commit, run, snapshot) and gives corroborated file claims. It is only as honest as its report; the record says so.
4. The first live `--check` behaved as designed.

## Not tested

Whether the owner will want retroactive records often; whether `--expect-sha256` is enough to stop an executor that skips steps (it would stop a mismatching prompt, not a skipped command).
