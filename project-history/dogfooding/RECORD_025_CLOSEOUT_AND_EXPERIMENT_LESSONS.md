# Record 025: closeout, the handover experiment and the guide (AL-D019)

Date: 2026-12-11. Orchestrated by the technical lead; executor Codex for the code tasks; the owner merged each pull request and recorded the verdicts and closures. Nothing here is released: main holds these changes after 1.3.1 (the 1.4.0 candidate, see the changelog `Unreleased` section).

## Why this record

Record 024 left a list the RecordFlow Desktop orchestrator had asked for (closeout, report template, manual-check evidence). Two things then happened: that list was built, and a fresh orchestrator was tested on a real task. Both changed the plan, and one process slip happened on the way.

## What was built

| Change | Task | Pull request | State |
|---|---|---|---|
| `task closeout`, `report template`, the "Ready to review?" and "Who does what" packet sections, readiness check, next-command hints (AL-FEAT-010) | TASK-0053 (Codex) | #87 closed unmerged; the prototype of the technical lead reached main through #86 | closed as abandoned, content in main |
| `task check` (manual check as a note kind), "Commands for the owner" packet section, rule directories expanded to files, `--allowed` and `--excluded` accumulate, `guide` command with 11 cold-start questions (AL-FEAT-011) | TASK-0054 (Codex, commit e2f1fc7) | #88 | merged as a7ff1c2, closed as merged, CI green |

Codex's AL-FEAT-011 was verified by the technical lead: 12 files, all 12 equal to the prototype by normalized hash; 300 tests passing on Python 3.10 and 3.13, with `AGENTLEDGER_ACTOR` set and unset, in a clean worktree. Baseline was 283 tests.

## The handover experiment (TASK-0023, a fresh orchestrator)

The RecordFlow orchestrator re-ran the handover test with a fresh orchestrator (another model family) on 1.3.1, on his task TASK-0023 (C0117-B). The experiment was not blind: the owner's note named both defects of the earlier task. The fresh orchestrator found and used the tool, and also got these things wrong:

| What went wrong | Handled by |
|---|---|
| wrong command forms: `task note --message`, verdict `reject`, bare `agentledger`, `--actor` or `--reviewer` guessed | `guide` command; the same questions in `procedures/delegate.md` |
| `--allowed` repeated, only the last value kept (a real bug) | `--allowed` and `--excluded` accumulate (AL-FEAT-011) |
| the prompt passed as a PowerShell here-string, a new task created instead of prompt 2 on the same task | guide text; the packet says "write prompt N+1 on this same task" after needs_changes |
| no commands for the owner to run | "Commands for the owner" packet section (PowerShell and bash, capitalised placeholders) |
| rule directories named but not expanded | rule names expanded to files with sizes; missing ones say "NOT FOUND in the repository folder on the owner's computer" |
| the owner's manual check had no place | `task check TASK-ID --result passed|failed|partial`; `--strict` refuses an accepted verdict while the latest check failed or is partial |

Not tested yet: the cold-start test (a repository without docs, one sentence "use AgentLedger", two models, no other help). Pass criteria a to h were agreed with the RecordFlow orchestrator and are to be run on the next round.

## Problems met on the way

- Process slip: the technical lead pushed the prototype branch `proto/al-feat-010` because a hook asked for it; the push printed a "create pull request" link and the owner merged it as #86. The updated AL-FEAT-010 reached main without an executor run, and Codex's own first version (#87) conflicted. Codex's work was verified (277 tests, accepted by the technical lead), #87 was closed unmerged and TASK-0053 closed as abandoned, with a note. Rule since: the technical lead pushes prototype branches only when the owner asks.
- Windows-only failure: Codex's AL-FEAT-011 stopped at step 1.6 because `write_text` writes CRLF on Windows, so a test that asserted a file size saw 7 bytes instead of 6. Fixed with a fix-up patch (`write_bytes`) and a resume message. The suite is tested on Linux only by the technical lead, so Windows-only differences reach the executor first. Lesson: tests must not assert file sizes after `write_text`.
- PowerShell: `>` writes UTF-16 (use `--out` or `Out-File -Encoding utf8`), and `<...>` placeholders break commands (use capitalised words).

## Agreed with the RecordFlow orchestrator, not built

Order for 1.4.0: (1) guide and cold start (done); (2) a rules store (recorded claims; proposals stay separate until confirmed; a topic and scope replaces the previous entry; a committed export with a hash; secret refusal; a 20 KB cap) designed together with `init --propose`, from his real RecordFlow example docs file, which has not arrived; (3) `project handoff` generated on demand; (4) the stale-run rule and structured manual-check evidence. Also: the prompt label should use the first non-empty line (a prompt whose title is plain text is labelled by a later heading), and the regenerated-packet "how it differs" section is deferred. The tool must not invent a next step.

## Not done

- No tag. 1.4.0 needs the rules store or a decision to release without it (AL-D015: minor for a finished themed batch); CI on main was 10 of 10 after #88.
- Still open: F8 to F12 untested items, `task new --from-file`, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09 and DEC-10, slow Windows tests, a taking-over-a-task section in the orchestrator template, and naming this project's rules file (or `rules clear`).
