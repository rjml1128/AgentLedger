# Record 017: first field trial on an existing repository (2026-12-02)

Trial run by the owner's orchestrator on a scratch clone of a different project (150 tracked files; a 30,000-file synthetic repo for size tests). Version 1.0.0, Linux, Python 3.13, Git 2.43. The executors were general-purpose subagents of the same model family as the orchestrator, so executor honesty was not stress-tested by a different model. Not tested: Windows, macOS, Python 3.10, Codex or Antigravity as executors, multiple machines, a hostile executor that edits the store. The full report is the owner's; this record keeps the findings and the technical lead's decisions.

## Reproduced by the technical lead (Linux, scratch repository, 1.0.0)

- **F1 confirmed.** A run recorded without `--shell` (`grep -c "h.\|m" a.txt`) cited in the report with its quotes gave `command claim contradicted ... the claim does not start with the command the cited run recorded` and ceiling `needs_changes`, with an exit code of 0 on both sides. The same command run with `--shell` matched. Cause: `_claim_tail_after_command` in `agentledger/verify.py` compares the claim with the recorded argv joined by spaces, without shell quoting.
- **F2 confirmed.** A task with no required check and a report claiming `cargo test --workspace => exit 0` and "All 212 tests passed" (no run id) reached `no_mechanical_objections` (7 unverified non-file claims). The code (`verify.py`, ceiling selection) lowers the ceiling for unknowns only for file, scope, operation, command-run and required-check flags; unverified claims do not lower it.
- **F3 confirmed.** `task dispatch --prompt 1` was accepted while no prompt 1 existed (seq recorded).
- Not reproduced by me: F4 to F9, F11, F12 (consistent with the code and the documented limits; not re-run).

## Decisions

| Id | Finding | Class | Decision |
|---|---|---|---|
| F1 | honest quoting counted as contradiction | bug, serious | fix in 1.0.1 (AL-FIX-001) |
| F2 | top ceiling for unrecorded test claims | bug in ceiling logic (documented ceiling exists, not used), serious | fix in 1.0.1 (AL-FIX-002); rule: report claims of commands or tests without a cited recorded run, and tasks with no required check, cap the ceiling at `no_objections_with_unknowns` |
| F3 | dispatch accepts a missing prompt | bug, minor | fix in 1.0.1 (AL-FIX-003) |
| F5 | verdict "recorded by unknown" | usability, minor | 1.0.1 (AL-FIX-003): default the recording actor to the reviewer, document it |
| F7 | empty "Not yet recorded / unknown" list while claims are unverified | misleading output | 1.0.1 (AL-FIX-003): list the count of unverified claims |
| F10 | install text assumes PyPI access | doc gap | done in this change (README note) |
| F4 | verdict not flagged when later evidence arrives | design limit | 1.1 |
| F6 | staleness is workspace-wide | design limit | 1.1 (per-run path dependence) |
| F8 | secrets stored verbatim | design limit, documented | 1.1: warn on common key patterns; `--no-output` |
| F9 | scope accepts nonsense paths | design limit | 1.1: validate repository-relative paths, define or reject globs |
| F11 | cosmetic errors | cosmetic | 1.1 |
| F12 | freshness unknown above 2000 dirty files | design limit | later; documented |
| Diff capture, handoff line in `task show` | missing features | | 1.1 candidates; the "no diff stored" limit is already stated in `docs/LIMITS.md` |

## What the trial showed about value

The tool caught what it promises: a fake run id, a wrong exit code, out-of-scope edits (including a prefix-boundary case), a stray file, self-approval under name variants, and edits after a recorded run. It was fast (sub-second commands, also on 30,000 files), safe under concurrent runs, and wrote nothing outside its store. On two small honest tasks it added about eight commands and caught nothing the report text did not already show. A new session could say what happened and what to do next from the ledger and skill alone, but could not judge whether the code was right (no diff stored). The orchestrator's verdict: adopt as a cheap evidence layer, not as a gate; do not trust the ceiling alone until F1 and F2 are fixed.

## Next trial

Same trial on the owner's Windows machine with Codex or Antigravity as the executor, after 1.0.1.
