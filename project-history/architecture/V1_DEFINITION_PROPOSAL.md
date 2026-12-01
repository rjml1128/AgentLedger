# Version 1 definition (proposal)

Status: **Approved by the owner on 2026-11-29 (AL-D010 in `decisions/DECISION_REGISTER.md`).** Proposed by the technical lead the same day.

## Purpose of version 1

A person with a Git repository and any AI orchestrator can (1) record what was asked, done and observed for each executor task, (2) check an executor's report against observed evidence, and (3) hand the work to another orchestrator that can resume it from the records alone, with the limits stated honestly.

## Criteria (each is checkable)

| # | Criterion | State on 2026-12-01 |
|---|---|---|
| 1 | The core commands work and are tested on Linux, Windows and macOS in CI: `task new/prompt/dispatch/show/list/verdict`, `snapshot`, `run`, `report import`, `verify`, `export` | Met. CI green on 3 operating systems, Python 3.10 and 3.13 |
| 2 | A new orchestrator on a different model can resume from the records, shown by resume tests that pass | Met: four resume tests passed (22/24, 22/26, 16/20, 17/20). Test 004 used the skill folder alone (Record 014) |
| 3 | The skill is self-contained: an AI given only the skill folder knows how to install and run the tool, how to resume, delegate and verify, and has the missing templates (state card, interruption and retry record) | Met (AL-SKILL-001, PR #31; confirmed by resume test 004, which found and fixed gaps in PR #38, #39, #40) |
| 4 | Installable by a stranger in one documented step, with a version number | Met except the release itself (AL-PKG-001, PR #32): `pyproject.toml`, version 0.2.0, `--version`, install smoke test on 3 operating systems. No tag, no changelog yet |
| 5 | A newcomer can tell whether recorded evidence is stale without a report | Met (AL-UX-002, `task show --workspace`; it over-reports after a commit, stated in the QUICKSTART) |
| 6 | Known limits are stated in one place and in the README: command evidence is not tamper-proof and does not prove test adequacy; not validated on older Git, macOS store round trip, default store location on Windows | Met once this documentation change is merged: README section "What AgentLedger does not prove" (AL-DOC-001) |
| 7 | The validation gaps in criterion 6 are either tested or stated as untested in the release notes | Met. Oldest Git 2.25.1 tested in CI (AL-GIT-001, PR #33); Python 3.10 on all three systems and the default store location from a subdirectory, linked worktree and unusual paths tested (AL-VAL-002, PR #36). The store round trip and default location were already covered on Windows and macOS by `tests/test_store.py`. Stated as untested in the README: Python 3.14 and later, Git 2.22 to 2.25, very large Windows repositories |
| 8 | Owner decisions that change what the tool claims are made. DEC-09 (approval per tier) and DEC-10 (retention) may stay open if the release notes say so | Met. DEC-01, 02, 03, 05, 06 approved on 2026-11-29; DEC-09 and DEC-10 stay open and the changelog and README say so |

Out of scope for version 1: automatic sync, secret scanning, a hosted service, an import command, a Rust rewrite, tiers above the current ones.

## Task list (proposed order)

1. **AL-UX-002** `task show --workspace`. Done (PR #28).
2. **AL-SKILL-001** Done (PR #31). Make the skill self-contained: state-card template, interruption and retry record template, a short "install and run" section, and a test that every path the skill mentions exists. (Criterion 3)
3. **AL-PKG-001** Done (PR #32). Packaging: a `pyproject.toml` with no dependencies, a version number, `python -m agentledger --version`, install instructions, and a CI job that installs the built package on 3 operating systems. (Criterion 4)
4. **AL-VAL-001** Done (AL-GIT-001, PR #33; AL-VAL-002, PR #36). Validate the gaps: oldest supported Git (decide the floor and test it in CI), Python 3.10 on Windows and macOS, a store round trip on macOS, the default store location on Windows. (Criteria 6, 7)
5. **AL-DOC-001** Done with this change (README, CHANGELOG.md). README "what this does not prove" section, release notes and changelog, and a statement of the owner decisions still open. (Criterion 6)
6. **Resume test 004** Done: 17/20 (Record 014). On a strong model, with the self-contained skill only (no repository docs). It must pass. (Criteria 2, 3)
7. **Release**: tag version 1 once criteria 1 to 8 hold, recorded as an owner decision.

Rough size: tasks 2 to 5 are one executor task each, with the validation task possibly needing two.

## What would change this plan

A resume test failing on the skill alone; a validation gap turning up a real bug; an owner decision on DEC-09 or DEC-10 that changes what `verify` may claim.
