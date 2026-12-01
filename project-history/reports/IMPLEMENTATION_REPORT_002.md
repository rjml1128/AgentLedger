# AgentLedger — Implementation Report 002

**Date:** 2026-11-25  
**Scope:** Independent reproduction and correction of the seven P0 collector findings in Claude's `AgentLedger_Implementation_Review_002.md`.  
**Implementation:** Snapshot collector 0.2.0, Python standard library.  
**Decision status:** This report records implementation evidence and interim technical-lead selections. It does not approve Claude's review recommendations as product decisions and does not change AL-D001–AL-D005.

> **Historical record (2026-11-26):** this report describes the 2026-11-25 collector hardening only and is not updated. Later code added content hashing (AL-TL006) and a task store and verifier (AL-TL007); statements below such as "no file-content hashes" and "15 tests" describe that earlier moment. Current state: `handoffs/LATEST_HANDOFF.md`.

## 1. Executive result

The seven findings listed in the owner's instruction were **all reproduced against the original 0.1.0 bootstrap**. They are therefore marked **Confirmed**. The corresponding P0 fixes are implemented in 0.2.0 and covered by automated tests.

The collector is safer to use for workspace observation, but it is not yet a complete evidence/verification system. It has only been exercised here on Linux with Python 3.13.5 and Git 2.47.3. Windows, macOS, older Git releases, very large real repositories, and concurrent executor races remain unverified.

## 2. Finding-by-finding reproduction and disposition

| # | Finding | Reproduction against original 0.1.0 | Status | 0.2.0 correction |
|---|---|---|---|---|
| 1 | Staged/unstaged counts wrong | Created staged-only, unstaged-only, both-modified, and untracked files. Original output was staged **3**, unstaged **3**, untracked **1**; expected staged **2**, unstaged **2**, untracked **1**. | **Confirmed** | Counts each XY column as changed only when its character is neither `.` nor `?`; untracked is counted separately; ignored entries are excluded. Automated four-state test asserts exact counts. |
| 2 | No local-only commit field | Created a `never-pushed` branch with one new commit and no upstream. Original fields were `upstream=null`, `ahead=null`, `behind=null`, `tracking_summary=null`; no local-only field existed. | **Confirmed** | Adds `has_upstream`, `upstream_gone`, `local_only_commits` per branch, plus a repository-level unique count. Counts are explicitly relative to locally available `refs/remotes/*` refs; no fetch is performed. Branch refs use full ref names to avoid branch/tag short-name ambiguity. |
| 3 | Dirty linked worktree invisible | Added a linked worktree, modified a tracked file and created an untracked file there, then collected from the clean main worktree. Original linked-worktree record contained only path/HEAD/branch; neither dirty path appeared. | **Confirmed** | Collects porcelain status for every included, accessible linked worktree in the same Git common directory. Worktree inventory is capped at 50; total/included/truncated fields expose omissions. Prunable or inaccessible worktrees are marked `status_collected=false`. |
| 4 | Collection rewrites `.git/index` | Made a tracked file stat-dirty by advancing its mtime, hashed `.git/index`, ran the original collector, and hashed it again. Hash changed. | **Confirmed** | Every Git invocation uses `--no-optional-locks`, `GIT_OPTIONAL_LOCKS=0`, and `-c core.fsmonitor=false`. The `git diff --stat` calls were removed. The new collector uses no diff-stat command. Automated test hashes the index around a stat-dirty collection and asserts equality. |
| 5 | Rename and unusual paths are lossy | Original rename path was represented as `new name<TAB>old name`; Unicode and tab/quote filenames appeared C-quoted (for example `"caf\\303\\251.txt"`); a non-UTF-8 filename appeared as `"bad-\\377.txt"`. | **Confirmed** | Uses `git status --porcelain=v2 -z`, parses NUL records including the second rename pathname, and decodes path bytes with filesystem `surrogateescape` semantics. Tests cover rename source/destination, Unicode, tab, quote, newline, and non-UTF-8 filenames where supported. |
| 6 | Output unbounded and absolute paths exposed | Created 30,000 untracked files. Original collector returned all 30,000; serialized JSON was **1,981,838 bytes** in this reproduction. | **Confirmed** | Default includes at most 50 changed paths per worktree and caps serialized JSON at 64 KiB, retaining total counts and truncation indicators. `--full` explicitly opts out of the path/output cap. Absolute repository/worktree paths are omitted by default; `--include-absolute-paths` opts in. |
| 7 | Repository-local fsmonitor command executes | Configured `core.fsmonitor` to an executable scratch hook that creates a marker file. The original collector caused the marker to appear. | **Confirmed** | `core.fsmonitor=false` is passed on every Git invocation. Automated integration test verifies the marker is not created. |

### Additional original-bootstrap defect corrected

The branch inventory now uses `%(refname)` and strips `refs/heads/` rather than relying on `%(refname:short)`. This prevents a branch and tag sharing a short name from producing a branch label such as `heads/dup`.

## 3. Technical-lead selections for this implementation

These are deliberately recorded separately from owner-approved decisions:

1. **Python is interim.** Keep the existing collector in Python 3 standard library for now. It is dependency-free, already implemented, and adequate for the current observation feature. This is not a final CLI-language decision; Rust remains deferred pending evidence.
2. **Default observation delivery is stdout-only.** The collector does not write snapshot files. This avoids modifying the workspace being observed and avoids prematurely choosing canonical ledger storage. If persistence is later needed, the user/executor must choose a location outside the working tree.
3. **Redaction default:** omit absolute repository and worktree paths; use repository-relative changed paths and opaque worktree IDs. Branch names and relative filenames remain visible because they are needed for engineering scope and verification. This is not secret scanning; review output before sharing it. Absolute paths require `--include-absolute-paths`.
4. **No content hashes or full-tree fingerprint in this iteration.** These add privacy/performance cost and are not necessary to fix the seven P0 defects. Path-level comparison cannot detect content changes inside a file that was already dirty at baseline. A future requirement may justify bounded per-file hashes, but none are collected now.
5. **Default transport bound:** 64 KiB JSON, at most 50 changed paths per worktree, at most 200 branch records and 50 worktree records. The full path list is available only through explicit `--full`.

See `decisions/DECISION_REGISTER.md` for the separate authorization and interim-selection records.

## 4. Files changed

- `agentledger/snapshot.py` — collector 0.2.0 implementation.
- `tests/test_snapshot.py` — expanded from 2 tests to 15 tests.
- `README.md` — usage, privacy defaults, limits, and decision status.
- `DOGFOODING_STATUS.md` — implementation and validation state.
- `decisions/DECISION_REGISTER.md` — implementation authorization and interim technical-lead selections; AL-D001–AL-D005 unchanged.
- `REVIEW_ADJUDICATION.md` — short disposition record for Review 002.
- `handoffs/LATEST_HANDOFF.md` — current implementation state and outstanding risks.

## 5. Commands run and results

### Environment

```text
python3 --version  -> Python 3.13.5
git --version      -> git version 2.47.3
```

### Original bootstrap baseline

```bash
python3 -m unittest discover -s tests -v
```

Result against the original bootstrap: **2 tests passed**. These tests did not detect the reproduced P0 defects.

Scratch-repository probes were run against the original 0.1.0 module using a Python heredoc (`PYTHONPATH=. python3 -`). Results are recorded in Section 2. The 30,000-file probe returned 1,981,838 JSON bytes; a separate stat-dirty index probe showed a changed index hash; the fsmonitor probe executed its marker hook.

### Updated 0.2.0 implementation

From the updated project root:

```bash
python3 -m unittest discover -s tests -v
```

Result: **15 tests passed**, 0 failures, in 4.515 seconds (final packaged run).

```bash
python3 -m py_compile agentledger/snapshot.py scripts/agentledger-snapshot.py tests/test_snapshot.py
```

Result: exit 0; syntax compilation succeeded.

```bash
python3 scripts/agentledger-snapshot.py --help
```

Result: exit 0; help displayed the `--full`, `--include-absolute-paths`, and `--max-output-bytes` options.

```bash
python3 scripts/agentledger-snapshot.py /tmp
```

Result: exit 2; stdout was 0 bytes; stderr was `{"kind":"error","message":"not a Git repository or repository is unavailable"}`. No partial JSON snapshot was emitted.

A separate 30,000-untracked-file probe against 0.2.0 reported:

```text
untracked=30000
included=50
changes_truncated=true
serialized_output_bytes=8119
configured_cap_bytes=65536
```

A successful scratch-repository CLI smoke test invoked `python3 /mnt/data/AgentLedger_work/AgentLedger/scripts/agentledger-snapshot.py --pretty <scratch-repo>` from a temporary fixture: exit 0, 3,583 stdout bytes, 0 stderr bytes, and valid JSON with schema `0.2.0`, one worktree, one branch, and absolute paths redacted.

The test suite also verified index SHA-256 equality before/after a stat-dirty collection, no execution of the configured fsmonitor hook, exact odd-path round trips, dirty linked-worktree status, upstream/no-upstream/gone-upstream distinctions, detached/unborn/bare behavior, and the branch/tag name collision.

## 6. New and remaining risks

- **Platform compatibility:** Windows and macOS were not tested. Non-UTF-8 filename coverage is POSIX-only. Git-version compatibility is not established for older releases; in particular, the collector uses `git worktree list --porcelain -z`.
- **Concurrency:** worktrees are inspected sequentially. A file can change between worktree/branch/status commands, so the snapshot is not an atomic transaction. Concurrent executors sharing one worktree remain unsafe; the operational assumption should be one writer per worktree until coordination exists.
- **Large repositories:** the 30,000-untracked-file case verifies output bounding, not performance across very large tracked trees, thousands of branches, or many worktrees. `--full` is intentionally unbounded.
- **Path privacy:** absolute roots are hidden by default, but branch names and repository-relative changed paths remain in output and may still disclose sensitive project information.
- **Evidence scope:** no file-content hashes or full-tree fingerprint exist. `root_history_id` hashes root commit identifiers only; it is not a working-tree fingerprint or a unique clone identity (clones sharing the same root history share it). A path already dirty at baseline can be modified further without a new path-level change signal. The collector cannot attribute a change to an executor/person.
- **Git state scope:** ignored files, recursive submodule internals, stash contents, other clones, and worktrees outside the current Git common directory are not captured. Remote-tracking refs may be stale.
- **Workflow gaps:** the skill is not self-contained; report, executor-prompt, and state-card templates and richer retry/interruption records remain incomplete. These are not silently treated as fixed by the P0 collector work.

## 7. Next implementation recommendation

First run the collector on the owner's Windows development environment and inspect/redact the output. If that succeeds, implement the smallest baseline-versus-end changed-path comparison and a consistent executor report template. This will make `verify` useful without expanding into a Rust CLI, hosted service, or broader record-management system.
