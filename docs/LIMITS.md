# What AgentLedger records, hides and does not prove

Read this before relying on a record or sharing one.

## What AgentLedger does not prove

- **Command evidence is not tamper-proof.** The store is plain files. A recorded run shows what ran and how it ended; it does not show that the tests were sufficient, and anyone with write access can edit the store.
- **A line in a report is matched to a run only if it starts with the recorded command and ends with `[run-NNNN]`.** Quote characters are ignored, so `grep -c "x" f` matches a run recorded as `grep -c x f`; anything else must be the same. Cite one command per line. Report lines without a run id stay unverified, and a Commands or Tests line without one lowers the ceiling to `no_objections_with_unknowns`; most other non-file claims in a report are unverified and do not.
- **`verify` is mechanical.** It compares a report with snapshots and recorded runs and computes a ceiling (`unable_to_verify`, `needs_changes`, `no_objections_with_unknowns`, `no_mechanical_objections`). It never decides whether the work is good. Only a recorded verdict does that, and a verdict can overrule the ceiling; the note should say why.
- **Dispatch state `attempted` never proves delivery.** And "hash check: passed" on a prompt describes what was recorded, not what the executor ran.
- **The executor-cannot-approve rule compares names.** It stops an executor named in a dispatch or a report from recording a verdict; it cannot stop someone who uses another name.
- **Freshness.** `task show --workspace` can show `CHANGED` for runs made on uncommitted files after a commit, although the contents are identical. It never shows `unchanged` when something changed.
- **Not a secret scanner, no sync, one writer per task.** Prompts, reports, snapshots and exports can contain sensitive paths, branch names and content. Nothing is published or pushed automatically; moving a record to another machine is a manual export.
- **Cross-model resume is shown on a small sample:** four resume tests (22 of 24, 22 of 26, 16 of 20 and 17 of 20 points), two of them by weaker models and the last one using only the skill folder. They show that a new orchestrator can resume from the records, not that every one will. The scoring sheets are not published, so they stay usable as unseen exams; the results are in `project-history/dogfooding/`.
- **Validated on:** Linux, Windows and macOS, Python 3.10 and 3.13, current Git on all three and Git 2.25.1 on Linux. Not validated: Python 3.14 or later in CI, Git between 2.22 and 2.25, very large repositories on Windows, concurrent executors.

## Output and privacy defaults

- Snapshot output is capped at 64 KiB and lists at most 50 changed paths per worktree. Counts remain complete; omitted details are marked as truncated. `--full` includes all changed paths and bypasses the paste-size cap.
- Absolute repository and worktree paths are omitted by default. Changed paths are repository-relative and branch names remain visible. `--include-absolute-paths` opts in.
- Content hashes are on by default (changed and untracked files, at most 2,000 per worktree, files over 20 MiB skipped). `--no-hash` disables them. A hash does not reveal content but can confirm a guess about it.
- The task store lives in `<git-common-dir>/agentledger/` by default, outside the working tree. Override with `--store PATH` or `AGENTLEDGER_HOME`. It assumes one writer per task. Stored prompts, reports, snapshots and exports can contain sensitive paths, branch names and content; review before sharing. The collector and store are not secret scanners.
- Nothing is published, synced or pushed automatically.

## Evidence boundaries

The collector records status for linked worktrees in the same Git common directory and counts commits reachable from local branches but from no locally available `refs/remotes/*` ref. Remote-tracking refs may be stale; no network fetch is performed.

It does not inventory ignored files, recursively inspect submodules, capture stash contents, fingerprint the full tree, identify who made a change, or act as a backup/recovery artifact. Collection is sequential, so concurrent changes can produce observations from slightly different moments. Content hashes let verification detect a change inside a file that was already dirty at baseline, within the hashing limits above. Each worktree reports `operation_in_progress` (`none`, `in_progress`, `conflicts_only` or `unknown`, with merge, cherry_pick, revert, bisect, rebase, am or sequencer), read from Git state files; `verify` caps its ceiling at `no_objections_with_unknowns` when the baseline or end snapshot is not `none`.
