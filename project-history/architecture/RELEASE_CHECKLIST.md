# Release checklist for version 1

Status: updated 2026-12-01 after the owner's decisions (AL-D011). Steps 1 to 4 were done on 2026-12-01 (PR #42, AL-REL-001 as PR #44, fresh install check passed, tag `v1.0.0` on 07e3973). Steps 5 to 8 were done on 2026-12-01 and 2026-12-02 (release page, branch cleanup, settings, public visibility, ruleset, private vulnerability reporting). The release is complete.

## Decided by the owner (2026-12-01)

- Release as **1.0.0**, as a Git tag and a GitHub release. No PyPI for now.
- Make the repository **public afterwards**, under the **MIT** license.
- Keep the Git history as it is, including the author email on the owner's commits.
- Internal development records live in `project-history/`; the README is written for strangers.

## Where things stand

All eight criteria of `project-history/architecture/V1_DEFINITION_PROPOSAL.md` (AL-D010) are met. The package version is `0.2.0` (`agentledger/snapshot.py`, `VERSION`). `SCHEMA_VERSION` (the snapshot file format) is also `0.2.0` and is a different thing; leave it unless the file format changes. No Git tag exists. The repository is private. A security audit of the files and the whole history found no secrets; personal data found: the owner's email in commit authors (kept by decision) and one local folder path in four architecture documents (removed).

## Steps

1. **Public-preparation change** (README, LICENSE, CONTRIBUTING, SECURITY, `docs/LIMITS.md`, move to `project-history/`, packaging metadata). The owner reviews and merges it; CI must be green on all checks.
2. **AL-REL-001** (executor task): change `VERSION` to `1.0.0` in `agentledger/snapshot.py`, the expected version in `tests/test_snapshot.py`, and give the changelog's first section its version and date. CI green; the technical lead verifies and records the verdict.
3. **Fresh install check**, from a clean folder: clone the merge commit, `python -m venv`, `pip install .`, `agentledger --version` prints `1.0.0`. The technical lead gives the exact commands.
4. **Tag**: the owner runs `git tag -a v1.0.0 -m "AgentLedger version 1"` and `git push origin v1.0.0` on the merge commit of step 2.
5. **GitHub release** from the tag, with the changelog section as the notes.
6. **Before making the repository public** (GitHub settings, done by the owner; the technical lead gives click-by-click steps):
   - delete the merged `al/*` and `techlead/*` branches (about 25; pull requests keep their history);
   - add a branch ruleset for `main`: require a pull request and the status checks (tests, package, old Git), block force pushes;
   - turn on private vulnerability reporting (Settings, Code security) so `SECURITY.md` works;
   - set the repository description and topics; confirm the Actions setting "require approval for first-time contributors" is on;
   - re-read the public pages (README, docs, `project-history/README.md`) once as a stranger would.
7. **Make the repository public** (Settings, danger zone). This cannot be taken back in practice: the content will be copied and indexed.
8. The technical lead updates AL-D011 with the actual dates and the handoff.

## Not part of the release

Automatic sync, secret scanning, a hosted service, an import command, tiers above the current ones (AL-D010). DEC-09 (approval per capability tier) and DEC-10 (retention) stay open and are stated as open in the changelog. Known loose ends that do not block it: the Node 20 deprecation warning on the pinned GitHub Actions, and a friendlier error for Git older than 2.22.
