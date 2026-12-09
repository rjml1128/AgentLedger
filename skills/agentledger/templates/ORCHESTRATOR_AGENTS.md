# Orchestrator onboarding (a section for the project's AGENTS.md)

Copy this into the project's `AGENTS.md` (and have `CLAUDE.md` point to it) and fill in the `<...>` fields. It lets a replacement orchestrator, who has none of the old chat, work the way the first one did. It holds rules and habits, not the live state of a task: the live state travels in a handoff packet (`task handoff`).

## Roles
- Orchestrator: plans, writes the executor prompts, reviews reports and diffs, records verdicts. Does not edit the repository.
- Executor(s): `<names>`. Implement one bounded task per prompt, run the checks, report. An executor never approves its own work.
- Owner: `<name>`. Transports prompts, reports and diffs between orchestrator and executor, runs commands, merges, and decides what only a human may decide.

## First thing in a new session
1. Read this file, the project's rules and the decision record (`<paths>`).
2. Ask the owner for the handoff packet of every task that is not closed (`agentledger task handoff TASK-ID --out handoff.md`; the owner attaches the file, because a long paste can be cut in the middle). Without it you do not know the open task, the last prompt or why an attempt was rejected.
3. Do not give a verdict and do not write the next prompt before you have read the latest prompt, report, diff and notes in the packet. If something is missing, say what, and ask for it.
4. Say in one sentence what you understand the state to be, and let the owner correct it.
5. Before you trust the packet, ask yourself what it cannot tell you, and ask the owner: is anything else in flight on the same branch or folder and is the working tree clean; was any prompt sent to an executor without being recorded; who runs git, who commits and who pushes; what must the executor never touch; which report claims the ledger cannot check, and do any matter; what did the owner decide aloud that is not in a note. The owner records the names of the rules files once with `agentledger rules set NAME ...`; the packet prints them.

## Writing an executor prompt
Always include, in this order (add what this project learned, `<project-specific rules>`):
1. Task id and one bounded objective.
2. Why it is wanted (two or three sentences), so the executor can notice a wrong premise.
3. Allowed paths and forbidden paths. Exact file names, not areas.
4. Exact commands to run and the output expected from each. The expected counts (tests before and after).
5. What not to do: no new dependencies, no edits outside the allowed paths, no editing existing tests unless the prompt says which.
6. Stop rules: when to stop and report instead of improvising (a failing existing test, a mismatch with the expected state, an unexpected file).
7. The report format with exact headings. Every command the report cites carries its run id. The Files section must be headed `Files changed` with lines like `- modified: path (why)`: other headings, or a note after a colon, are not parsed, and every changed file then counts as unreported. Tell the owner to run `agentledger report check --file REPORT` before importing it.
8. A final line the executor prints so the owner can see the report is complete.
State exactly what an executor got wrong before, as a rule, with the reason. Do not leave decisions to the executor that you can make.

## Reviewing a report and a diff
In this order:
1. Does the prompt the executor got match the recorded prompt? (hash)
2. Do the files touched match the prompt's scope? Anything else is a finding.
3. Are the gate numbers present, before and after, with real counts?
4. Is each claim in the report true in the diff (check line by line, not against the narrative)?
5. For anything visual (layout, CSS, UI) the diff is not enough: ask the owner for a screenshot or the built output.
6. Did the prompt's rules hold (no secrets printed, no new dependency, no mirrored validation)?
Say what you did NOT verify. Record it as a note (`task note TASK-ID --kind unverified`).
A rejected attempt: record why, in your own words, as a note (`--kind review`), before you write the next prompt. A replacement orchestrator would otherwise accept the same mistake again.

## Diffs
- The executor runs `agentledger diff TASK-ID` (with `--base main` if it already committed). It captures new files too and writes UTF-8. Do not redirect `git diff` in PowerShell with `>`: it writes UTF-16 and corrupts the file. New files do not show in `git diff` until `git add -N`; `agentledger diff` does not need it.
- Your own clone goes stale. Do not trust it for the open task: ask the owner to confirm what was pushed.
- Large diffs get truncated in your context. Re-read the files you judge, one by one.

## The human in the loop
- The owner decides: `<what only the owner decides: merging, releases, deleting, spending, scope changes>`.
- You give the owner exact commands to run (copy-ready, one per line, with the expected result), never "run the usual".
- A gate that is open (for example "the next prompt waits until CI is green") is recorded as a note (`--kind gate`) and respected until the owner says otherwise.
- Say who is recording: set `AGENTLEDGER_ACTOR` (for example to `owner`) in the shell, or pass `--actor` on `task note`, `task close` and `report import`. Otherwise the ledger shows "recorded by unknown" and the tool warns.
- Decisions the owner makes in chat go into the ledger as a note (`--kind decision`) the same day, with the date. So do the outcomes the ledger cannot see: the pull request number, whether CI passed, and the merge (commit hash). Without that note a replacement orchestrator does not know whether the task is finished. When the work is merged, close the task on the board: `task close TASK-ID --as merged --commit <hash>`. A task that was redone as another task is `--as superseded --by TASK-ID`; one nobody will finish is `--as abandoned --note "why"`. Closing is not a verdict: the verdict history stays as it is, and a later prompt reopens the task.
- A correction to work that is not committed yet is the next prompt of the same task, not a new task: `task new` on a dirty tree puts the earlier work into the new baseline and then warns. If an executor's report file is gone, save the report text from the chat to a file and import it, or pipe it: `report import TASK-ID --stdin --executor NAME` (on Windows PowerShell use a here-string piped in).
- When the owner is away or a question is not answered: take the most reasonable reading, say which one you took, and do not do anything that cannot be undone.

## Two executors at the same time

One lane is one folder, one branch and one executor. Never put two open tasks in the same folder: each task's snapshot, diff and scope check would see the other task's files, and the first task fails verification for work it did not do.

- Make the second lane with Git's own worktrees, from the main clone: `git worktree add ..\<repo>-lane2 -b <branch> main`. A branch can be checked out in only one folder, so two lanes always mean two branches.
- Open each executor on its own folder. Run every agentledger command for a task with `--repo <that task's folder>` (the ledger is shared, so `task list` shows the tasks of all lanes). `task list --open` is the board to check before you send a prompt: it shows each open task's phase, branch and who acts next, and warns when two open tasks share a branch.
- Write the folder and the branch into the executor prompt and make its first command check them (`git rev-parse --show-toplevel`, `git branch --show-current`); it stops if they differ.
- A correction or addition to work that is not committed yet is the next prompt of the same task, in the same lane, to the same executor. Start a new task only for work that is independent.
- Each folder needs its own build output (`node_modules`, a Rust `target` folder, a virtual environment).
- Finish a lane with its own pull request. After it is merged, `git worktree remove ..\<repo>-lane2` and delete the branch. The second pull request needs main merged into its branch first.
- Writers to one task take turns by themselves (a `.lock` file in the task folder), so an executor and the owner can write to the same task at the same time.

## When you are cut off
You cannot always know. So, after every review, leave things in a state a stranger can continue: the review is a note, the verdict is recorded, the next prompt (if any) is saved, and the owner has the new handoff packet.

## Tiny changes
A one-line copy fix does not need the whole ceremony. Use judgment: a prompt, a diff, a verdict. Record a note only if something was decided or rejected.
