# Release checklist for version 1

Status: prepared by the technical lead on 2026-12-01. Nothing here has been done. The release is the owner's decision.

## Where things stand

All eight criteria of `architecture/V1_DEFINITION_PROPOSAL.md` (AL-D010) are met. The package version is `0.2.0` (`agentledger/snapshot.py`, `VERSION`). `SCHEMA_VERSION` (the version of the snapshot file format) is also `0.2.0` and is a different thing; it should stay as it is unless the file format changes. No Git tag exists. The repository is private.

## Decisions for the owner

1. **Version number.** Options: `1.0.0` (matches "version 1" in AL-D010; the README and changelog already state the limits), or `0.9.0` / `1.0.0rc1` if you want a trial period first. The technical lead recommends `1.0.0`. Note that the command output text and the store layout are not frozen; `1.0.0` here means "the version-1 criteria are met", not "the interfaces will never change".
2. **Publishing.** Options: tag and GitHub release only (private repository), or also publish the package to PyPI. The technical lead recommends tag and GitHub release only for now; PyPI publication would make the package public and needs a package name check and an account, so it is a separate decision.
3. **Whether to wait** for the two known loose ends that do not block version 1: the Node 20 deprecation warning for the pinned GitHub Actions, and a friendlier error for Git older than 2.22.

## Steps after the owner decides (version 1.0.0 as the example)

1. Technical lead writes a small task, AL-REL-001: change `VERSION` to the chosen number in `agentledger/snapshot.py`, change the expected version in `tests/test_snapshot.py`, give the changelog's first section its version and date. The executor applies it from a patch like the earlier tasks; CI must be green on all checks.
2. Owner merges the pull request, waits for CI on `main`, and records the verdict.
3. Fresh install check, from a clean folder (the technical lead gives the exact commands): clone, `python -m venv`, `pip install .`, `agentledger --version` prints the chosen number.
4. Owner tags the merge commit: `git tag -a v1.0.0 -m "AgentLedger version 1"` then `git push origin v1.0.0`.
5. Owner creates a GitHub release from the tag and pastes the changelog section as the release notes.
6. Technical lead records the decision as AL-D011 in `decisions/DECISION_REGISTER.md` and updates the handoff.

## Not part of the release

Automatic sync, secret scanning, a hosted service, an import command, tiers above the current ones (AL-D010). DEC-09 (approval per capability tier) and DEC-10 (retention) stay open and are stated as open in the changelog.
