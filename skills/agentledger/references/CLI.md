# AgentLedger command reference

The tool is a Python 3.10+ standard-library program that needs Git. From a checkout of AgentLedger run `python -m agentledger ...` in the repository you are working on (use `--repo PATH` from elsewhere). Nothing needs installing. The store of records lives outside the working tree at `<git-common-dir>/agentledger/` (override: `--store PATH` or the environment variable `AGENTLEDGER_HOME`). Every command accepts `--repo PATH`, `--store PATH`, `--json` and `--actor NAME` (who is recording; default `unknown`). Without a shell, use the chat-only path in `SKILL.md` instead.

## The usual order

```bash
python -m agentledger task new --title "Fix parser" --objective "Handle edge case" --allowed agentledger/ --check "python scripts/run_tests.py"
python -m agentledger task prompt TASK-0001 --file prompt.md --expect-sha256 HASH
python -m agentledger task dispatch TASK-0001 --state prepared --prompt 1
python -m agentledger task dispatch TASK-0001 --state attempted --prompt 1 --executor worker-1
python -m agentledger run TASK-0001 --actor worker-1 -- python scripts/run_tests.py
python -m agentledger snapshot --task TASK-0001 --label end --note "After changes"
python -m agentledger diff TASK-0001
python -m agentledger report check --file report.md                                                     # dry run: what verify would find in the report
python -m agentledger report import TASK-0001 --file report.md --executor worker-1
python -m agentledger verify TASK-0001
python -m agentledger task verdict TASK-0001 --verdict accepted --reviewer lead --note "why"            # add --strict to refuse while evidence is missing
python -m agentledger task show TASK-0001
python -m agentledger task show TASK-0001 --workspace
python -m agentledger task handoff TASK-0001 --out handoff.md
python -m agentledger task list
python -m agentledger export TASK-0001
```

## What each command does

- `task new` creates the task and takes a baseline snapshot. `--allowed` and `--excluded` list paths; `--check "COMMAND"` (repeatable) declares a command that must have a passing recorded run.
- `task prompt` stores the exact bytes of the prompt that was sent. With `--expect-sha256 HASH` it refuses, and stores nothing, unless the prompt matches the hash the orchestrator issued (the hash is of the text with CRLF turned into LF and trailing newlines removed, UTF-8, SHA-256). Use `--stdin` instead of `--file` to pipe the text in.
- `task note TASK-ID --kind review|decision|gate|unverified|other --file note.md` stores a note verbatim (`--stdin` also works; `--prompt N` and `--report N` say what it is about). Use it for what is otherwise only in the chat: a reviewer's review message (above all why an attempt was rejected), an owner's decision, a gate that is still open (for example "next prompt waits for CI"), and what was not verified. The tool stores and lists notes; it does not check them.
- `diff TASK-ID [--base REF] [--max-bytes N]` stores the working tree's diff against a base, new files included, exactly as Git printed it (`diffs/diff-NNNN.patch`, UTF-8 safe, no PowerShell redirection involved, `git apply` can replay it). Without `--base` the base is `HEAD`, so it shows uncommitted work only. When the executor has already committed on a branch, use `--base main` (or the branch it started from): the diff then starts at the merge base of that ref and HEAD and includes the commits and any uncommitted changes. Ignored files are left out. A diff over `--max-bytes` (2 MiB) is refused and nothing is stored. The command never writes to the repository: it uses a throwaway index and object directory outside it. The diff is observed evidence of what the workspace held when it was captured, not proof of who changed it.
- `task handoff TASK-ID [--out FILE] [--full] [--no-diff] [--max-diff-chars N]` prints one paste-able markdown packet for a replacement orchestrator who cannot read the local ledger: what to do next (derived from the recorded events, not a decision), the objective and scope, every note in order (reviews, decisions, open gates, what was not verified), the latest prompt and report in full, the latest verification, the recorded command runs and the latest diff. Earlier prompts and reports are one line each unless `--full` is given; a diff over `--max-diff-chars` (100000) is left out and its stat stays. It only reads the ledger and starts no Git. Use `--out FILE` on Windows: redirecting with `>` in PowerShell writes UTF-16, `--out` writes UTF-8. The packet contains prompts, reports and diffs; review it before sharing. A packet of about 30 KB can be cut in the middle when it is pasted into a chat box: attach the file written by `--out` instead of pasting it. The packet says nothing about GitHub (pull request, CI, merge); record those outcomes as notes.
- `task dispatch` records a state: `prepared`, `attempted`, `acknowledged` or `uncertain`. Only `acknowledged` says the executor confirmed receipt. `--prompt N` must name a prompt that `task prompt` has already recorded; otherwise the command is refused. Without `--prompt` the state is still recorded, with a `warning:` that the entry is not tied to a recorded prompt.
- `run TASK-ID [--actor NAME] [--timeout SECONDS] [--shell] -- COMMAND` runs a command, prints its output and records the command, exit code, output and a digest of the workspace before and after. Options go before `--`. The exit code is the command's own (124 on timeout, 127 if it could not start).
- `snapshot --task TASK-ID --label baseline|checkpoint|end` records the Git state. `--no-hash` skips content hashing.
- `report check --file report.md` (or `--stdin`) is a dry run of the report parser; it needs no task and writes nothing. It prints the headings found, whether a Files section was found, the files it understood, the Files-section lines it would ignore (for example `- path: reason`; put a note in parentheses at the end of the line instead), the run ids cited, and the command or test lines that cite no run id. It exits 1 when it finds a problem. The Files section must be headed `Files changed`, `Files created` or `Files modified`, with one line per file: `- modified: path`, `- created: path`, `- deleted: path` or `- renamed: old => new`.
- `report import TASK-ID --file report.md --executor NAME` stores the executor's report verbatim (`--stdin` also works).
- `verify TASK-ID` compares the report with the snapshots and the recorded runs. It prints a mechanical ceiling, not a verdict, and under it the names behind the counts: the ceiling reasons, the changed files the report does not name (these lower the ceiling to `no_objections_with_unknowns`), the command or test lines with no run id, and the Files-section lines that were not understood. The full lists are in the verification file. It refuses when there is no report. `--report N` picks a report.
- `task verdict TASK-ID --verdict accepted|rejected|needs_changes|unable_to_verify --reviewer NAME [--note TEXT] [--strict]` records a verdict. The tool refuses a reviewer who is an executor of the task. The latest verdict wins; the earlier ones stay. Without `--actor`, the reviewer is also recorded as the actor. Before recording, it checks that the ledger holds what a reviewer should have seen and prints `warning:` lines on stderr (and `warnings` in the JSON) for what is missing: a recorded prompt, an imported report, a verification and a diff newer than the latest report, and, for `needs_changes` or `rejected`, a review note newer than the latest report. `accepted` also warns when the latest verification ceiling is `unable_to_verify` or `needs_changes` (the warning goes away when you give a reason with `--note`). The verdict is still recorded; with `--strict` it is refused and nothing is stored. The tool checks that the evidence exists in the ledger, not that the reviewer read it.
- `task show TASK-ID` prints a summary with a provenance label on every line, the latest dispatch state of each prompt, and a list of what is unknown (including how many claims the latest verification left unverified, and failed or missing required checks). With `--workspace` it also compares each recorded run with the current workspace (`unchanged`, `CHANGED`, `unknown`); it starts Git and writes nothing. After a commit it can show CHANGED for runs whose contents are identical (HEAD moved): a false alarm is possible, false comfort is not.
- `task list` lists tasks. `export TASK-ID --out FILE.zip` writes the task folder and a SHA-256 manifest. Records may contain sensitive text; the tool is not a secret scanner.

## Records are plain files

Writers to one task take turns: every write takes a lock file (`.lock` in the task folder), removed when the write is done. A lock older than five minutes is taken to be left by a dead process and is removed. A write that waits 60 seconds refuses and stores nothing; if no agentledger command is running, delete the file and retry. Writers to different tasks never wait for each other.

Every record (`task.json`, `events.jsonl`, `prompts/prompt-NNNN.md`, `notes/note-NNNN.md`, `diffs/diff-NNNN.patch`, `snapshots/<label>-NNNN.json`, `reports/report-NNNN.md`, `runs/run-NNNN.json`) is a UTF-8 file that can be pasted into a chat. The ledger is append-only: a mistake is corrected by recording a newer entry, never by editing an old one.
