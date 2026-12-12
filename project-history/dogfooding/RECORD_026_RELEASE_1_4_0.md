# Record 026: the rules store, project handoff and release 1.4.0 (AL-D020)

Date: 2026-12-12. Orchestrated by the technical lead; executor Codex for every code or version task; the owner merged each pull request, recorded the closures, pushed the tag and published the release. Record 025 covered what was built first (closeout, manual check, guide); this one covers the rest of 1.4.0 and the release.

## What was built after Record 025

| Change | Task | Pull request | Merge commit |
|---|---|---|---|
| Rules store: pointers and claims, `rules add|propose|proposals|confirm|reject|retire|show|export|check`, rule index and `rules check` line in every packet (AL-FEAT-012) | TASK-0055 | #90 | bab27dd |
| `project handoff`, one-line-per-file rule index, no contradictory "no standing rules" lines (AL-FEAT-013) | TASK-0056 | #91 | 1a547bb |
| Stale-run rule for `task show --workspace`, prompt label from the first non-empty line (AL-FEAT-014) | TASK-0057 | #92 | 802a89c |
| Version 1.4.0 and the changelog section (AL-REL-008) | TASK-0058 | #93 | eef1e40 |

Record 025 itself was PR #89 (merge 13a9572).

## The design of the rules store, from the RecordFlow orchestrator's real files

He sent his executor rules file (7 KB), planner guide (16 KB), the standing rules of his task file and one real executor prompt. Together the two rules files are about 23 KB and about 120 list lines under 23 headings, over the 20 KB cap agreed earlier, and only a few lines say why. So the store keeps places, not text: a pointer (file, folder or `file#Heading`, with size, hash and the commit it was recorded at) and a claim (one to three sentences with an optional reason, for a rule that exists in no file). Each has a kind (process, preference, syntax, review, mistake) and a scope (project or a role). `rules propose` splits a file by heading and proposes; nothing is a rule until confirmed. `rules check` only reports. His answers shaped it: pointers show the recorded commit, claims are printed in full with who recorded them and when, and `rules check` flags the items on his list. On his real files `rules propose` made 23 proposals and `rules check` raised no false secret flag. Syntax entries carry the AgentLedger version they were written for, so his guide's "AgentLedger 1.3.1" heading will be flagged as possibly out of date now that 1.4.0 exists, which is correct.

## How it was checked

- Each executor branch was fetched and its files compared with the prototype by normalized hash (all identical for #90 to #93); the suite was rerun in a clean Git worktree on Linux with Python 3.10 and 3.13, with `AGENTLEDGER_ACTOR` set and unset: 318, 326, 330 and 330 tests. Codex ran the suite on Windows each time (235 to 481 s per run; baseline and final counts matched; 3 Windows skips). CI was green on every pull request and on main.
- Release: tag `v1.4.0` is annotated; the tag object is fa576d1 and it points to merge commit eef1e40 (pip prints the tag object hash when it installs from a tag). Fresh install from the tag in a throwaway virtual environment, run from a neutral folder: pip built `agentledger-1.4.0`, `agentledger --version` printed `agentledger 1.4.0`, and `guide owner`, `project handoff --help` and `rules check --help` ran. GitHub release "AgentLedger 1.4.0" is Latest. Main CI was green on the release merge before tagging.

## Problems met on the way

- Wrong command form from the technical lead: the first review-note command for TASK-0055 used `task note --text`, which does not exist (`task note` takes `--file` or `--stdin`; `task check` takes `--text`). The accepted verdict was recorded, then the review note was added after it.
- TASK-0057 was closed as merged with no verdict recorded (the owner chose not to run the verdict commands). The close command the technical lead had given did not mention the missing verdict; the tool warned. The record stays as it is. Rule since: the verdict commands come before the close command in the same block.
- The first rule index was one entry per heading (23 lines for 2 files), and a packet said "No standing rules are named" while the store held entries. Both were found by running the store on his real files and fixed in AL-FEAT-013.
- At release the rules test used a rule file written for 1.3.1 and expected no flag; with 1.4.0 installed the check correctly flags it. The test now sets the installed version for that check (AL-REL-008).
- A Stop hook asked repeatedly to push prototype branches; the technical lead declined each time, as agreed with the owner (prototype branches are pushed only when the owner asks). Record branches are pushed because the owner asked the technical lead to open those pull requests.

## Not done

- The cold-start acceptance test (a repository without docs, one sentence "use AgentLedger", two models, only that sentence as help) has not been run. Pass criteria a to h were agreed with the RecordFlow orchestrator.
- The RecordFlow orchestrator has not yet installed 1.4.0, run `rules propose` on his repository, or tried `project handoff` and `task check` on a real round.
- Still open from earlier records: F8 to F12 untested items, `task new --from-file`, the Node 20 action warning, a friendlier error for Git older than 2.22, DEC-09 and DEC-10, slow Windows test runs, a taking-over-a-task section in the orchestrator template, this repository's own unnamed rules file (`rules clear` or name one). TASK-0057 has no verdict (optional to add).
