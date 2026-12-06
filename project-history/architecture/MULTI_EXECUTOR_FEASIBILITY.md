# Feasibility study: one orchestrator, two executors

Date: 2026-12-06. Status: proposal, not a decision. Author: technical lead. Requested by the owner. Version studied: 1.1.1.

## Question

The owner runs one orchestrator and two executors (Codex and Antigravity IDE) on a free plan and wants more throughput: executor 1 on one task (for example the frontend), executor 2 on another (for example the backend), without them colliding. Tasks also pile up because corrections and additions to a task arrive before it is committed and pushed. Can AgentLedger support this, on the same branch or on different branches?

## Short answer

- Different branches in different Git worktrees: feasible today, nearly for free. The ledger already works this way (observed below). About three small tasks add safety and visibility.
- The same branch, which means the same working tree: not feasible with the present verification, and not safe in Git terms. The first task's verification blames the second task's files (observed).
- The real limit is not the ledger. It is the human carrying prompts and reports and the orchestrator's review tokens on a free plan. Parallel executors only help while executor time dominates, which is not measured yet.

## Evidence (spike on 1.1.1, Linux, a throwaway repository; Windows not tested)

Observed:

1. One working tree, two tasks, disjoint folders (TASK-0001 allowed `frontend`, TASK-0002 allowed `backend`, both started in the same tree). TASK-0001, which was started first, verified as `needs_changes`: one scope violation and one unreported file, both `backend/a.txt`, the other task's work. TASK-0002 verified clean, because the earlier change was in its baseline. So two tasks in one tree pollute each other's scope check, snapshot and diff.
2. Two worktrees on two branches (`fe`, `be`, made with `git worktree add -b`). Both tasks verified `no_mechanical_objections`, each with a private snapshot and diff. There is one shared store, `<git-common-dir>/agentledger`, so `task list` shows both tasks from either folder. Each snapshot records its branch and head.
3. Twelve parallel `task new` calls across both worktrees: twelve unique ids, no failures.
4. Writers to one task at the same time are not safe. The event log and the numbered files (`note-NNNN.md`, `run-NNNN.json`) are written by "read the last number, then write", with no lock (the code says "single-writer assumed"). Sixteen simultaneous appends to one task produced 3 distinct sequence numbers (13 duplicates); sixteen simultaneous numbered-file writers produced 12 files (4 overwritten). Ten parallel CLI notes happened to be fine, because process start-up spreads the calls. Writers on different tasks never meet, so two executors on two tasks are unaffected; an executor and the owner writing to the same task at the same moment can collide.

Derived (not tested):

5. Git allows a branch in only one worktree at a time. "Same branch" for two executors therefore means one working tree (observation 1), or sequential work, or two branches merged later.
6. Each worktree needs its own build artifacts: a Rust `target` folder, `node_modules`, a virtual environment. For a Tauri project this is disk and compile time per lane.
7. A follow-up correction can already be a second prompt on the same task (the ledger keeps several prompts, reports and verifications per task); what is missing is that the lane (worktree and branch) is not visible.

## What the ledger lacks for parallel lanes

1. A per-task write lock (observation 4).
2. The lane is invisible: `task list` does not show branch or worktree, so the orchestrator cannot see which task sits in which lane.
3. No guard against starting a second task in a worktree that already has an open task (observation 1), or against two open tasks whose `--allowed` paths overlap.
4. No state board: which tasks wait for the executor, for the report, for verification, for the verdict.
5. No link between tasks ("this is a correction to TASK-0003", "depends on TASK-0004"), so piled-up follow-ups look unrelated.

## Proposal (ordered; each is a small task and a minor release at most)

1. Per-task write lock: an exclusive lock file with retry around every append and numbered-file allocation. Needed whatever else is decided. No format change.
2. `task list` shows the branch and the worktree folder (taken from the baseline snapshot) and a workflow state (prepared, attempted, report imported, verified, verdict), and sorts tasks that wait for review first.
3. Guards in `task new`: warn when another open task already uses this worktree ("use `git worktree add`"), when the working tree is dirty, or when `--allowed` overlaps another open task. Warnings, not refusals.
4. `task new --related TASK-ID` (and later `--depends-on`), recorded as reported data, shown in `task list` and the handoff packet; `task dispatch` warns when a dependency has no accepted verdict.
5. Documentation and templates: a "lanes" recipe (`git worktree add ..\repo-lane1 -b feat/x main`, open that folder in the executor, pass `--repo` to every command), the worktree path and branch printed in the executor prompt so the executor checks its folder first, and the rule that a correction before commit is prompt N+1 of the same task in the same lane.
6. Later, only if the pilot asks: `agentledger lane new` (creates worktree and branch), a merge-conflict preview between lanes (`git merge-tree --write-tree` needs Git 2.38 or newer; the project supports 2.22 and newer, so it would be optional).

Not proposed: an orchestrator-side scheduler, automatic assignment of tasks to executors, or any attempt to make two tasks share one working tree.

## Risks and limits

- Review throughput: two lanes double the reports and diffs waiting for one free-tier orchestrator. A state board and handoff packets help; the limit stays.
- The human stays the transport: two prompts out, two reports back. Gains exist only while executors are slow (Windows test runs take 150 to 320 seconds against about 12 on Linux).
- Merge order: the second pull request needs main merged into its branch after the first is merged, as is done today; conflicts surface at merge time, not before.
- Build cost per worktree (observation 6); a shared `CARGO_TARGET_DIR` trades disk for lock contention.
- Whether Antigravity IDE and Codex open and work in a worktree folder as expected is untested.
- Windows behaviour of everything above is untested.

## Pilot (before building anything beyond items 1 and 5)

One week on one real project with two lanes, using only documentation and `--repo`. Count: tasks closed per day against the previous week, time executors waited for the owner, time the owner waited for review, scope or diff pollution events, merge conflicts, and how often a follow-up could have been a second prompt on an open task. Success: more closed tasks per day with no pollution event and no unreviewed task older than a day.

## Decisions needed from the owner

1. Do both executors run on the same computer, and can each be opened on a different folder?
2. Are most follow-ups corrections to work that the same executor just did (then the second-prompt route covers them), or additions that another executor could do in parallel?
3. Go for items 1 and 5 first (lock and recipe), pilot, then decide on 2 to 4?
