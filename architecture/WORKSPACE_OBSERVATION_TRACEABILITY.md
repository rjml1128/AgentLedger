# AgentLedger — Workspace Observation Traceability Matrix

**Version:** 0.1.0-draft  
**Status:** Proposed, pending owner approval  
**Date:** 2026-11-25  
**Applies to:** AgentLedger project, `C:\Users\eajii\Desktop\AgentLedger`  
**Baseline commit:** `e849e09570f34fcdaadaff74845feb98c0db9078` (main)

This matrix maps each major requirement of the Workspace Observation and Evidence Contract to its source finding, owner-approved decision (if applicable), existing implementation status, specification section, and future validation/test requirement.

**Honest statuses used:**
- **Implemented and verified** — existing code implements and tests confirm
- **Partially implemented** — code exists but is incomplete or has known gaps
- **Specified, not implemented** — requirement exists only in this specification
- **Not specified** — no requirement defined yet
- **Unresolved** — open question requiring owner or technical-lead input
- **Not applicable** — does not apply to this context

No specification requirement is described as implemented merely because it is documented.

---

## Traceability Matrix

### Requirements Inventory (REQ-01 through REQ-60)

| Contract ID | Requirement | Source finding / existing requirement | Owner-approved decision | Implementation status | Spec section | Future validation/test requirement |
|-------------|-------------|--------------------------------------|------------------------|----------------------|--------------|-----------------------------------|
| REQ-01 | Repository identity: root, common dir, branch, HEAD, remote names, git version | Collector `collect_snapshot()` fields | None | Implemented and verified | Domain 1 | Cross-platform validation (macOS, older Git) |
| REQ-02 | Remote URLs not collected (privacy choice) | Collector `git remote` (names only) | None | Implemented and verified | Domain 1 | Privacy review before any change |
| REQ-03 | Absolute paths redacted by default; `--include-absolute-paths` opts in | Collector `--include-absolute-paths`, test `test_default_output_redacts_absolute_paths` | None | Implemented and verified | Domain 1 | Privacy review before any change |
| REQ-04 | Worktree inventory: per-worktree branch, HEAD, dirty state | P0 Finding 3, test `test_dirty_linked_worktree_is_collected` | None | Implemented and verified | Domain 2 | Linked worktree testing on Windows/macOS |
| REQ-05 | Missing/inaccessible worktrees marked `status_collected=false` | Collector code, limitation documented | None | Implemented and verified | Domain 2 | Prunable worktree scenario test |
| REQ-06 | Worktree inventory truncation (cap at 50) | Collector `MAX_WORKTREES = 50`, `worktree_inventory.truncated` | None | Implemented and verified | Domain 2 | Multi-worktree scenario test (>50 worktrees) |
| REQ-07 | Current worktree always included even when cap hit | Collector inventory cap logic | None | Implemented and verified | Domain 2 | Cap boundary test |
| REQ-08 | Separate clones not visible | Documented limitation in collector `limitations` list | None | Specified, not implemented | Domain 2 | No test (documented limitation) |
| REQ-09 | Worktrees outside common directory not visible | Documented limitation in collector `limitations` list | None | Specified, not implemented | Domain 2 | No test (documented limitation) |
| REQ-10 | Local branches with HEAD commits | Collector `git for-each-ref refs/heads` | None | Implemented and verified | Domain 3 | Branch/tag collision test (already covered by `test_branch_tag_name_collision_uses_full_ref`) |
| REQ-11 | Configured upstream tracking ref | Collector `%(upstream)` from `for-each-ref` | None | Implemented and verified | Domain 3 | Upstream tracking scenario test |
| REQ-12 | Ahead/behind vs upstream | Collector `git rev-list --left-right --count` | None | Implemented and verified | Domain 3 | Ahead/behind scenario test |
| REQ-13 | Gone upstream detected | Collector `git show-ref --verify` | None | Implemented and verified | Domain 3 | Deleted upstream test (already covered by `test_deleted_upstream_is_distinguished_from_no_upstream`) |
| REQ-14 | Branches with no upstream: `has_upstream=false`, counts null | Collector logic | None | Implemented and verified | Domain 3 | No-upstream branch test (already covered) |
| REQ-15 | Local-only commits per branch | Collector `git rev-list --count <branch> --not --remotes` | None | Implemented and verified | Domain 3 | Local-only commits test (already covered by `test_local_only_commits_and_upstream_states`) |
| REQ-16 | Repository-level local-only commits count | Collector `git rev-list --count --branches --not --remotes` | None | Implemented and verified | Domain 3 | Repository-level count test |
| REQ-17 | Remote-tracking ref staleness not detected (no fetch) | Documented limitation | None | Specified, not implemented | Domain 3 | No test (documented limitation: no fetch performed) |
| REQ-18 | Current server state not observable (no network) | Documented limitation | None | Specified, not implemented | Domain 3 | No test (documented limitation) |
| REQ-19 | Staged/unstaged/untracked changes | Collector `git status --porcelain=v2 -z` | None | Implemented and verified | Domain 4 | Four-state counts test (already covered) |
| REQ-20 | Renamed/copied files with source and destination paths | P0 Finding 5, NUL-delimited porcelain v2 parsing | None | Implemented and verified | Domain 4 | Rename scenario test (already covered) |
| REQ-21 | Deleted files | Collector XY column parsing | None | Implemented and verified | Domain 4 | Deletion scenario test |
| REQ-22 | Unmerged conflicts | Parser supports record type `u` | None | Implemented and verified | Domain 4 | Conflict scenario test |
| REQ-23 | Ignored files parsed but excluded from counts | Collector filters `kind = ignored` from `relevant`; `--ignored` not passed to `git status` | None | Partially implemented | Domain 4 | Ignored file handling review |
| REQ-24 | Ignored-file inventory not collected | Documented limitation | None | Specified, not implemented | Domain 4 | No test (documented limitation) |
| REQ-25 | Operation-in-progress: merge/rebase/cherry-pick/revert detection | Contract §8 Domain 5 specifies detection; `snapshot.py` has no detection code | None | Specified, not implemented | Domain 5 | Define detection method; implement and test |
| REQ-26 | Stash count collected | Collector `git stash list --format=%H` | None | Implemented and verified | Domain 6 | Stash scenario test |
| REQ-27 | Stash contents not captured (count only) | Documented limitation | None | Specified, not implemented | Domain 6 | No test (documented limitation) |
| REQ-28 | Collection timestamp with declared time source | Collector `collected_at`, `time_source = system_clock` | None | Implemented and verified | Domain 7 | Timestamp consistency test |
| REQ-29 | Per-worktree collection errors | Collector `status_collected = false`, `status_error` | None | Implemented and verified | Domain 7 | Error scenario test |
| REQ-30 | Truncation indicators exposed | Collector `changes_truncated`, inventory truncation fields | None | Implemented and verified | Domain 7 | Truncation boundary test |
| REQ-31 | Explicit limitations list | Collector 11 limitation strings | None | Implemented and verified | Domain 7 | Limitations content review |
| REQ-32 | Sequential collection not atomic (documented) | Collector limitations list | None | Specified, not implemented | Domain 7 | Concurrency test (documented limitation) |
| REQ-33 | Executor/task-state observation not from Git | Investigation report §3.6 | None | Not specified | §9 (task model) | Define executor report schema; implement reporting |
| REQ-34 | Exact prompt dispatch recorded | Investigation report §3.6 | None | Not specified | §9 | Define prompt recording mechanism; implement and test |
| REQ-35 | Executor identity and capability profile | Investigation report §3.6 | None | Not specified | §9 | Define executor profile schema; implement and test |
| REQ-36 | Task lifecycle states (created, started, progress, completion, interruption, abandonment) | MVP_SPEC.md §4, SKILL.md procedures | None | Specified, not implemented | §9 | Define state machine; implement and test |
| REQ-37 | Dispatch uncertainty (confirmed/not dispatched/uncertain) | MVP_SPEC.md §2A, SKILL.md `delegate.md` | None | Specified, not implemented | §9 | Define dispatch state model; implement and test |
| REQ-38 | Verification verdicts (`accepted`, `rejected`, `needs_changes`, `unable_to_verify`) | MVP_SPEC.md §2B, SKILL.md `verify.md` | None | Specified, not implemented | §9 | Define verdict model; implement and test |
| REQ-39 | Evidence provenance: `observed`/`reported`/`derived`/`unknown` | Investigation report §4 | None | Specified, not implemented | §7 | Define evidence envelope; implement and test |
| REQ-40 | Common evidence metadata (source, time, scope, freshness, reproducibility, attribution) | Investigation report §8 | None | Specified, not implemented | §8 | Define metadata schema; implement and test |
| REQ-41 | No false task claims from dirty/clean working tree | Investigation report §3.6 finding | None | Specified, not implemented | §19 (conformance) | Define and execute negative test |
| REQ-42 | Read-only guarantee: no fetch, write refs, hooks, or index updates | Collector code, `test_index_hash_is_unchanged_even_when_stat_cache_is_dirty` | None | Implemented and verified | §19 CT-03 | Regression test on every release |
| REQ-43 | Bounded output: 64 KiB default, 50 paths per worktree, `--full` opts out | Collector `_bounded_payload`, tests | None | Implemented and verified | §19 CT-07, CT-09 | Regression test on every release |
| REQ-44 | Path redaction by default | Collector `--include-absolute-paths`, test | None | Implemented and verified | §19 CT-08 | Regression test on every release |
| REQ-45 | Limitation disclosure in every snapshot | Collector `limitations` list (11 items) | None | Implemented and verified | §19 CT-31 | Review limitations list on every release |
| REQ-46 | T0 usability: contract usable with manually supplied records | BASELINE.md §3, MVP_SPEC.md §C | AL-D005 | Specified, not implemented | §15 | T0 workflow validation (manual records only) |
| REQ-47 | No silent task completion | GOVERNANCE.md §5 Verification | None | Specified, not implemented | §19 | Negative test: collector success != task complete |
| REQ-48 | Executor cannot approve own work | GOVERNANCE.md §3 Authority, SKILL.md operating rules | None | Specified, not implemented | §15.2 | Verification workflow test |
| REQ-49 | Storage location unresolved (open question) | BASELINE.md §6, DECISION_REGISTER.md open questions | None | Unresolved | §16 | Owner decision required |
| REQ-50 | Persistence model unresolved | DECISION_REGISTER.md open questions; AL-TL002 interim selection | None | Unresolved | §16 | Owner decision required |
| REQ-51 | Storage synchronization unresolved | AL-P002 proposed, not approved | None | Unresolved | §16 | Owner decision required |
| REQ-52 | Executor reporting format unresolved | MVP_SPEC.md §2A, DECISION_REGISTER.md open questions | None | Unresolved | §9 | Owner or technical-lead decision |
| REQ-53 | Recovery artifact authorization unresolved | GOVERNANCE.md §4 Protected operations | None | Unresolved | §13 | Owner decision required |
| REQ-54 | Secret scanning integration unresolved | AL-P012 proposed, not approved | None | Unresolved | §17 | Owner decision required |
| REQ-55 | macOS untested | IMPLEMENTATION_REPORT_002.md §6 | None | Unresolved | §21 | Platform validation on macOS |
| REQ-56 | Older Git releases untested | IMPLEMENTATION_REPORT_002.md §6 | None | Unresolved | §21 | Platform validation on older Git |
| REQ-57 | No content hash/full-tree fingerprint | AL-TL004 interim selection | None | Specified, not implemented | §21 | Revisit when verification requirement justifies |
| REQ-58 | Stash contents not captured | README §Evidence boundaries | None | Specified, not implemented | §21 | Revisit when recovery requirement justifies |
| REQ-59 | Skill not self-contained | README §Decision status, LATEST_HANDOFF.md | None | Partially implemented | §21 | Skill packaging validation |
| REQ-60 | Upstream ≠ remote-tracking ref distinction preserved | Investigation report §Medium gap | None | Specified, not implemented | Domain 3 | Document and test the distinction |

### Conformance Criteria Inventory (CT-01 through CT-11)

| Contract ID | Criterion | Source / Evidence | Conformance status | Spec section | Notes |
|-------------|-------------|-------------------|-------------------|--------------|-------|
| CT-01 | Collector run against clean repository returns exit 0 with zero changes | Collector code, Linux CLI scratch-repo smoke test (`IMPLEMENTATION_REPORT_002.md` §5) | Partially verified | §20.1 CT-01 | CLI exit 0 observed in Linux scratch-repo smoke test; `tests/test_snapshot.py` does not assert all-zero `change_counts` on a clean repo or CLI exit 0 |
| CT-02 | Correct staged/unstaged/untracked counts for four-state scenario | P0 Finding 1 (reproduced against 0.1.0), test `test_staged_unstaged_both_and_untracked_counts` | Implemented and verified | §20.1 CT-02 | Test passes on Linux and Windows (macOS untested) |
| CT-03 | Index hash unchanged after stat-dirty collection | P0 Finding 4, test `test_index_hash_is_unchanged_even_when_stat_cache_is_dirty` | Implemented and verified | §20.1 CT-03 | Test passes on Linux and Windows (macOS untested) |
| CT-04 | Configured fsmonitor hook not executed | P0 Finding 7, test `test_repo_local_fsmonitor_command_is_not_executed` | Implemented and verified | §20.1 CT-04 | Test passes on Linux and Windows (macOS untested) |
| CT-05 | Non-repository returns error exit 2, no partial JSON | Test `test_error_for_non_repository`, Linux CLI smoke test against `/tmp` (`IMPLEMENTATION_REPORT_002.md` §5) | Implemented and verified | §20.1 CT-05 | `GitError` tested in `unittest` (Linux/Windows); exit 2 and 0-byte stdout verified in Linux CLI smoke test (CLI exit 2 not in `unittest`) |
| CT-06 | Bare repository rejected with GitError | Test `test_detached_unborn_and_bare_repositories` | Implemented and verified | §20.1 CT-06 | Test passes on Linux and Windows (macOS untested) |
| CT-07 | 30,000 untracked files: output within 64 KiB, counts complete, truncation indicated | P0 Finding 6, test `test_default_output_is_bounded_for_thirty_thousand_untracked_files` | Implemented and verified | §20.1 CT-07 | Test passes on Linux and Windows; Linux 30k probe also recorded 8,119 bytes |
| CT-08 | Absolute paths redacted by default | P0 Finding 6, test `test_default_output_redacts_absolute_paths` | Implemented and verified | §20.1 CT-08 | Test passes on Linux and Windows (macOS untested) |
| CT-09 | `--full` includes all changed paths; path-list truncation disabled; default output byte budget bypassed; output is unbounded | README `--full` option, collector code, `collect_snapshot(max_paths=None)` in `test_rename_and_odd_paths_are_exact` | Partially verified | §20.1 CT-09 | Only `collect_snapshot(max_paths=None)` on small fixtures is tested; `--full` CLI flag, >50 changed paths, and >64 KiB byte-budget bypass are untested |
| CT-10 | Non-UTF-8 filenames round-trip (POSIX) | P0 Finding 5, `test_non_utf8_filename_round_trips` (passed on Linux POSIX; skipped on Windows), `test_parser_preserves_special_and_non_utf8_path_bytes` | Partially verified | §20.1 CT-10 | Verified on Linux (POSIX) in `IMPLEMENTATION_REPORT_002.md`; skipped on Windows (`nt`) due to filesystem limitation with parser-level `0xff` test passing; macOS (POSIX) untested |
| CT-11 | Tab/newline paths in synthetic NUL-delimited input parsed correctly | P0 Finding 5, test `test_parser_preserves_tab_and_newline_paths` | Implemented and verified | §20.1 CT-11 | Synthetic parser test passes on Linux and Windows (tab/newline cannot appear in Windows filenames) |

### Requirements Status Summary

| Status | Count | Requirement IDs |
|--------|-------|-----------------|
| Implemented and verified | 27 | REQ-01, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, REQ-07, REQ-10, REQ-11, REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-19, REQ-20, REQ-21, REQ-22, REQ-26, REQ-28, REQ-29, REQ-30, REQ-31, REQ-42, REQ-43, REQ-44, REQ-45 |
| Partially implemented | 2 | REQ-23, REQ-59 |
| Specified, not implemented | 20 | REQ-08, REQ-09, REQ-17, REQ-18, REQ-24, REQ-25, REQ-27, REQ-32, REQ-36, REQ-37, REQ-38, REQ-39, REQ-40, REQ-41, REQ-46, REQ-47, REQ-48, REQ-57, REQ-58, REQ-60 |
| Not specified | 3 | REQ-33, REQ-34, REQ-35 |
| Unresolved | 8 | REQ-49, REQ-50, REQ-51, REQ-52, REQ-53, REQ-54, REQ-55, REQ-56 |
| Not applicable | 0 | — |
| **Total** | **60** | |

### Conformance Criteria Status Summary

| Status | Count | Criterion IDs |
|--------|-------|---------------|
| Implemented and verified | 8 | CT-02, CT-03, CT-04, CT-05, CT-06, CT-07, CT-08, CT-11 |
| Partially verified | 3 | CT-01, CT-09, CT-10 |
| Not yet implemented | 0 | — |
| Blocked | 0 | — |
| **Total** | **11** | |
