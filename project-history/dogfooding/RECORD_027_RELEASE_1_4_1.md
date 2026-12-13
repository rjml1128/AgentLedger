# Record 027: report-format fixes and release 1.4.1 (AL-D021)

Date: 2026-12-13. Orchestrated by the technical lead; executor Codex for both tasks; the owner merged each pull request, recorded the verdicts and closures, pushed the tag and published the release.

## Why

After reading the 1.4.0 changelog, the RecordFlow Desktop orchestrator sent two things he could not check without running them and five findings (A to E) from three real RecordFlow rounds (C0118, C0119, C0121). The technical lead reproduced each on 1.4.0 with throwaway experiments before changing anything.

| Item | Result on 1.4.0 | Action |
|---|---|---|
| Q1: output of `report template` through import and verify | Works (corroborated, no format mismatch), but no test asserted it | Test added |
| Q2: committed work, three imports, diff older than the last report | Works (`task closeout` records a new diff against the task base commit), but no test | Test added |
| A: `- modified: path (why).` | The whole text counted as the path: file unreported, claim contradicted, and `report check` said nothing | Fixed |
| B: run id on the line after its command | `report check` gave a count with no line numbers; verify gave format mismatches | Line numbers, hint, repeated line listed once; verify says the line holds only a run id |
| C: same helper-script runs cited with different path text | The message already names the recorded command | No change |
| D: strict refusal said `--base main` | Wrong after the work is committed (HEAD equals the work) | The refusal names the task base commit |
| E: an extra Markdown heading | Parsed as its own section; nothing said so | `report check` names headings it does not recognise |

## What was built

| Change | Task | Pull request | Merge commit |
|---|---|---|---|
| Report-format fixes A, B, D, E and 9 tests (AL-FIX-011) | TASK-0059 | #95 | 4f8faf1 |
| Version 1.4.1 and the changelog section (AL-REL-009) | TASK-0060 | #96 | 9f25174 |

## How it was checked

- Each executor branch was fetched and its files compared with the prototype by normalized hash (identical for both). The suite was rerun in a clean Git worktree on Linux with Python 3.10 and 3.13, with `AGENTLEDGER_ACTOR` set and unset: 339 tests, OK, 1 skipped, each time. Codex ran the suite on Windows (baseline 339 tests, 3 skips; runs of 236 to 268 s). CI was green on both pull requests and on main (10 checks).
- Release: tag `v1.4.1` is annotated on merge commit 9f25174; pip printed the tag object hash 3f9da95 when it installed from the tag. Fresh install from the tag in a throwaway virtual environment, run from a neutral folder: pip built `agentledger-1.4.1` and `agentledger --version` printed `agentledger 1.4.1`. GitHub release "AgentLedger 1.4.1" is Latest.

## Problems met on the way

- The technical lead twice gave a command block with a capitalised placeholder (`COMMITHASH`, `MERGEHASH`) for the commit hash; the owner ran it as written and the tool refused (nothing was stored). The merge hash was printed by the pull, so a block should name the command that prints it and the close command should be given again with the real hash once it is known. TASK-0060 was still to be closed at the time of the tag.
- A Stop hook again asked to push the prototype branches (`proto/al-fix-1-4-1`, `proto/rel-1-4-1`); declined, as agreed.

## Not done

- The cold-start acceptance test has not been run. The RecordFlow orchestrator confirmed criteria a to h and added (i) the model runs `agentledger guide` before it asks the owner anything and (ii) it never writes a flag that is not in `--help`. Repository: a throwaway made by the owner (README with two sentences, a small Python script with one failing test, a TASKS.md with two items), not RecordFlow. He helps write the two prompts after his own guide update but does not run the test (he wrote the guide it checks).
- The RecordFlow orchestrator stays on 1.4.0 until his guide update (Task C) is merged, then upgrades, updates the guide heading and runs `rules propose` and `rules check`.
- Still open from earlier records: F8 to F12 untested items, `task new --from-file`, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09 and DEC-10, slow Windows test runs, a taking-over-a-task section in the orchestrator template, this repository's own unnamed rules file. TASK-0057 has no verdict (optional to add).
