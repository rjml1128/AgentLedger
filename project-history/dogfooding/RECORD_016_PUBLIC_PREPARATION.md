# Record 016: preparing the repository for the public (AL-D011)

Date: 2026-12-01. Done by the technical lead directly (documentation, packaging metadata and path changes; not an executor task). CI on the pull request is the independent check.

## Decisions (owner, 2026-12-01)

Release 1.0.0 as a tag and GitHub release, then make the repository public. From the options offered: MIT license; keep the history and the author email; move internal records to `project-history/`. Recorded as AL-D011.

## Audit

- Secrets: none found in the tracked files or in the full history (searched for common token, key and credential patterns and for `.env`, key and certificate file names).
- Personal data: the owner's email address is the author of 58 commits (kept by decision); four architecture documents named the owner's local folder (replaced by "the AgentLedger repository"); one record mentions the owner's local ops folder and the executor tools used (kept as history; explained in `project-history/README.md`).
- About 25 merged executor and prototype branches exist on GitHub (to delete before going public).

## What changed

- New README for strangers (what it is, why, what you get, install, a tour that was run for real, limits, status, license); the detailed privacy, evidence and "does not prove" sections moved to `docs/LIMITS.md`.
- `LICENSE` (MIT, "RJL" as holder, to be changed if the owner prefers another name), `CONTRIBUTING.md`, `SECURITY.md`.
- `project-history/`: the former `dogfooding/`, `decisions/`, `handoffs/`, `architecture/`, `archive/`, `GOVERNANCE.md` and four loose root reports (under `reports/`), with a README that explains them and the path change. Historical documents were not edited except the four path lines and living documents.
- Packaging: SPDX license, license file, project URLs and keywords in `pyproject.toml`; `setuptools>=77`. The wheel builds and carries the license.
- CI: documentation-only paths are now `*.md`, `LICENSE`, `docs/**`, `project-history/**`; the matching test and the skill-files test were updated for the new paths.

## Not done

Version bump, tag, release, the GitHub settings and the visibility change (see `architecture/RELEASE_CHECKLIST.md`).
