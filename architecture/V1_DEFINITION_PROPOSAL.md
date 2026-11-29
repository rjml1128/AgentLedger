# Version 1 definition (proposal)

Status: **Proposed by the technical lead on 2026-11-29. Not owner-approved.** Approval would be recorded in `decisions/DECISION_REGISTER.md`. Until then "version 1" means nothing in particular.

## Purpose of version 1

A person with a Git repository and any AI orchestrator can (1) record what was asked, done and observed for each executor task, (2) check an executor's report against observed evidence, and (3) hand the work to another orchestrator that can resume it from the records alone, with the limits stated honestly.

## Criteria (each is checkable)

| # | Criterion | State on 2026-11-29 |
|---|---|---|
| 1 | The core commands work and are tested on Linux, Windows and macOS in CI: `task new/prompt/dispatch/show/list/verdict`, `snapshot`, `run`, `report import`, `verify`, `export` | Met. CI green on 3 operating systems, Python 3.10 and 3.13 |
| 2 | A new orchestrator on a different model can resume from the records, shown by resume tests that pass | Met so far: three tests passed (22/24, 22/26, 16/20). The last was only just a pass |
| 3 | The skill is self-contained: an AI given only the skill folder knows how to install and run the tool, how to resume, delegate and verify, and has the missing templates (state card, interruption and retry record) | **Not met.** The skill files are 81 lines and point to files outside the folder; the state-card template and retry records are missing |
| 4 | Installable by a stranger in one documented step, with a version number | **Not met.** No packaging, no release, no changelog; it runs only from a checkout |
| 5 | A newcomer can tell whether recorded evidence is stale without a report | In progress (AL-UX-002, `task show --workspace`) |
| 6 | Known limits are stated in one place and in the README: command evidence is not tamper-proof and does not prove test adequacy; not validated on older Git, macOS store round trip, default store location on Windows | Partly met. The limits exist in the handoff; they are not in the README |
| 7 | The validation gaps in criterion 6 are either tested or stated as untested in the release notes | **Not met** |
| 8 | Owner decisions that change what the tool claims are made. DEC-09 (approval per tier) and DEC-10 (retention) may stay open if the release notes say so | Partly met. DEC-01, 02, 03, 05, 06 approved on 2026-11-29 |

Out of scope for version 1: automatic sync, secret scanning, a hosted service, an import command, a Rust rewrite, tiers above the current ones.

## Task list (proposed order)

1. **AL-UX-002** `task show --workspace`. In progress with Cline.
2. **AL-SKILL-001** Make the skill self-contained: state-card template, interruption and retry record template, a short "install and run" section, and a test that every path the skill mentions exists. (Criterion 3)
3. **AL-PKG-001** Packaging: a `pyproject.toml` with no dependencies, a version number, `python -m agentledger --version`, install instructions, and a CI job that installs the built package on 3 operating systems. (Criterion 4)
4. **AL-VAL-001** Validate the gaps: oldest supported Git (decide the floor and test it in CI), Python 3.10 on Windows and macOS, a store round trip on macOS, the default store location on Windows. (Criteria 6, 7)
5. **AL-DOC-001** README "what this does not prove" section, release notes and changelog, and a statement of the owner decisions still open. (Criterion 6)
6. **Resume test 004** on a strong model, with the self-contained skill only (no repository docs). It must pass. (Criteria 2, 3)
7. **Release**: tag version 1 once criteria 1 to 8 hold, recorded as an owner decision.

Rough size: tasks 2 to 5 are one executor task each, with the validation task possibly needing two.

## What would change this plan

A resume test failing on the skill alone; a validation gap turning up a real bug; an owner decision on DEC-09 or DEC-10 that changes what `verify` may claim.
