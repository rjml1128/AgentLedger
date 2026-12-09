"""Read-only, bounded Git workspace observation for AgentLedger.

The collector never fetches, writes refs, runs hooks, or intentionally updates
Git's index. It disables optional index locking and fsmonitor for every Git
invocation. Output is a workspace observation, not a backup or attestation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "1.3.0"
SCHEMA_VERSION = "0.2.0"
DEFAULT_MAX_PATHS = 50
DEFAULT_MAX_OUTPUT_BYTES = 64 * 1024
MAX_BRANCHES = 200
MAX_WORKTREES = 50
HASH_ALGORITHM = "sha256"
MAX_HASH_FILES = 2000
MAX_HASH_FILE_BYTES = 20 * 1024 * 1024


class GitError(RuntimeError):
    pass


def _decode(value: bytes) -> str:
    """Decode Git path/ref bytes losslessly for round-tripping through JSON.

    Uses UTF-8 with surrogateescape so that invalid bytes (for example
    non-UTF-8 filenames on POSIX) are preserved as surrogate code points and
    can be round-tripped back to the original bytes with os.fsencode. This
    works identically on POSIX and Windows; os.fsdecode alone would raise
    UnicodeDecodeError on Windows for bytes that are not valid UTF-8.
    """
    return value.decode("utf-8", errors="surrogateescape")


def git(
    args: list[str],
    cwd: str | bytes | Path | None = None,
    *,
    check: bool = True,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run Git with optional index writes and repository fsmonitor disabled."""
    command = [
        "git",
        "--no-optional-locks",
        "-c",
        "core.fsmonitor=false",
        *args,
    ]
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_PAGER"] = "cat"
    if extra_env:
        env.update(extra_env)
    result = subprocess.run(
        command,
        cwd=os.fspath(cwd) if cwd is not None else None,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and result.returncode != 0:
        # Git stderr can contain absolute local paths; keep default error output
        # useful without leaking repository/worktree locations.
        raise GitError(f"Git command failed (exit {result.returncode})")
    return result


def _parse_header(record: bytes, branch: dict[str, str | None]) -> None:
    key, separator, value = record[2:].partition(b" ")
    if not separator:
        return
    name = _decode(key)
    if name.startswith("branch."):
        name = name[len("branch."):]
    branch[name] = _decode(value) or None


def parse_porcelain_v2(output: bytes | str) -> dict[str, Any]:
    """Parse `git status --porcelain=v2 -z` without lossy path splitting."""
    raw = output if isinstance(output, bytes) else os.fsencode(output)
    records = raw.split(b"\0")
    branch: dict[str, str | None] = {}
    changes: list[dict[str, str]] = []
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record:
            continue
        if record.startswith(b"# "):
            _parse_header(record, branch)
            continue
        if record.startswith(b"? "):
            changes.append({"kind": "untracked", "xy": "??", "path": _decode(record[2:])})
            continue
        if record.startswith(b"! "):
            changes.append({"kind": "ignored", "xy": "!!", "path": _decode(record[2:])})
            continue
        if record.startswith(b"1 "):
            parts = record.split(b" ", 8)
            if len(parts) == 9:
                changes.append({"kind": "ordinary", "xy": _decode(parts[1]), "path": _decode(parts[8])})
            continue
        if record.startswith(b"2 "):
            parts = record.split(b" ", 9)
            if len(parts) == 10:
                original = records[index] if index < len(records) else b""
                index += 1
                changes.append({
                    "kind": "renamed_or_copied",
                    "xy": _decode(parts[1]),
                    "path": _decode(parts[9]),
                    "orig_path": _decode(original),
                })
            continue
        if record.startswith(b"u "):
            parts = record.split(b" ", 10)
            if len(parts) == 11:
                changes.append({"kind": "unmerged", "xy": _decode(parts[1]), "path": _decode(parts[10])})
    return {"branch": branch, "changes": changes}


def _hash_worktree_files(
    worktree_path: str,
    relevant: list[dict[str, str]],
) -> tuple[dict[str, dict[str, Any]], bool]:
    """Hash existing changed/untracked files (raw bytes, no newline normalization)."""
    hashes: dict[str, dict[str, Any]] = {}
    hashed_count = 0
    truncated = False
    for item in relevant:
        rel_path = item.get("path", "")
        if not rel_path or rel_path in hashes:
            continue
        full_path = os.path.join(worktree_path, rel_path)
        if os.path.islink(full_path):
            if hashed_count >= MAX_HASH_FILES:
                truncated = True
                if len(hashes) < MAX_HASH_FILES + 50:
                    hashes[rel_path] = {"skipped": "limit"}
                continue
            try:
                target_bytes = os.readlink(full_path).encode("utf-8", errors="surrogateescape")
                hashes[rel_path] = {
                    "sha256": hashlib.sha256(target_bytes).hexdigest(),
                    "size": len(target_bytes),
                    "symlink": True,
                }
                hashed_count += 1
            except OSError:
                hashes[rel_path] = {"skipped": "unreadable"}
            continue

        if not os.path.lexists(full_path) or os.path.isdir(full_path):
            continue

        if hashed_count >= MAX_HASH_FILES:
            truncated = True
            if len(hashes) < MAX_HASH_FILES + 50:
                hashes[rel_path] = {"skipped": "limit"}
            continue

        try:
            st = os.lstat(full_path)
            if st.st_size > MAX_HASH_FILE_BYTES:
                hashes[rel_path] = {"skipped": "too_large"}
                continue
            h = hashlib.sha256()
            size = 0
            with open(full_path, "rb") as fh:
                while True:
                    chunk = fh.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
                    size += len(chunk)
            hashes[rel_path] = {"sha256": h.hexdigest(), "size": size}
            hashed_count += 1
        except OSError:
            hashes[rel_path] = {"skipped": "unreadable"}
    return hashes, truncated


def _status_summary(
    worktree_path: str,
    *,
    max_paths: int | None,
    include_hashes: bool = True,
) -> dict[str, Any]:
    result = git([
        "-C", worktree_path,
        "status", "--porcelain=v2", "--branch", "--untracked-files=all", "-z",
    ], check=False)
    if result.returncode != 0:
        return {
            "status_collected": False,
            "status_error": f"git status failed (exit {result.returncode})",
        }

    parsed = parse_porcelain_v2(result.stdout)
    changes = parsed["changes"]
    relevant = [item for item in changes if item["kind"] != "ignored"]
    staged_count = sum(1 for item in relevant if item["kind"] not in {"untracked"} and item.get("xy", "..")[0] not in {"." , "?"})
    unstaged_count = sum(1 for item in relevant if item["kind"] not in {"untracked"} and item.get("xy", "..")[1] not in {".", "?"})
    untracked_count = sum(1 for item in relevant if item["kind"] == "untracked")
    selected = relevant if max_paths is None else relevant[:max_paths]
    summary: dict[str, Any] = {
        "status_collected": True,
        "status_headers": parsed["branch"],
        "changes": selected,
        "change_counts": {
            "total": len(relevant),
            "staged": staged_count,
            "unstaged": unstaged_count,
            "untracked": untracked_count,
        },
        "changes_truncated": len(selected) < len(relevant),
        "unmerged_path_count": sum(1 for item in relevant if item["kind"] == "unmerged"),
    }
    if include_hashes:
        content_hashes, hashes_truncated = _hash_worktree_files(worktree_path, relevant)
        summary["content_hashes"] = content_hashes
        summary["content_hashes_truncated"] = hashes_truncated
    return summary


OPERATION_FILE_MARKERS: tuple[tuple[str, str], ...] = (
    ("merge", "MERGE_HEAD"),
    ("cherry_pick", "CHERRY_PICK_HEAD"),
    ("revert", "REVERT_HEAD"),
    ("bisect", "BISECT_START"),
)


def _hash_limitation(include_hashes: bool) -> str:
    if include_hashes:
        return (
            "Content hashes cover changed and untracked files only, within the file-count and size limits in "
            "hash_policy; files that are clean in Git are not hashed and there is no full-tree fingerprint."
        )
    return (
        "Content hashing was disabled for this snapshot; changes inside an already-dirty path "
        "may not be distinguishable from earlier changes."
    )


def _operation_state(worktree_path: str, unmerged_count: int | None) -> dict[str, Any]:
    """Report Git operations that are paused or in progress in one worktree.

    Reads state files in the worktree's own Git directory. Never modifies anything.
    """
    result = git(["-C", worktree_path, "rev-parse", "--absolute-git-dir"], check=False)
    if result.returncode != 0:
        return {"state": "unknown", "operations": [], "unmerged_path_count": unmerged_count}
    git_dir = _decode(result.stdout.strip())
    operations: list[str] = []
    for name, marker in OPERATION_FILE_MARKERS:
        if os.path.exists(os.path.join(git_dir, marker)):
            operations.append(name)
    if os.path.isdir(os.path.join(git_dir, "rebase-merge")):
        operations.append("rebase")
    elif os.path.isdir(os.path.join(git_dir, "rebase-apply")):
        applying = os.path.exists(os.path.join(git_dir, "rebase-apply", "applying"))
        operations.append("am" if applying else "rebase")
    if os.path.isdir(os.path.join(git_dir, "sequencer")) and not {"cherry_pick", "revert"} & set(operations):
        operations.append("sequencer")
    operations.sort()
    if operations:
        state = "in_progress"
    elif unmerged_count:
        state = "conflicts_only"
    else:
        state = "none"
    return {"state": state, "operations": operations, "unmerged_path_count": unmerged_count}


def _worktree_output(repo_root: str) -> tuple[bytes, bytes, bool]:
    """Return (output, token separator, newline_form) of `git worktree list --porcelain`.

    `-z` exists from Git 2.36. Older Git rejects it (exit 129), so fall back to the newline form. That form never
    quotes paths, so a path that contains a newline is printed as several lines; see _worktree_records.
    """
    result = git(["worktree", "list", "--porcelain", "-z"], repo_root, check=False)
    if result.returncode == 0:
        return result.stdout, b"\0", False
    return git(["worktree", "list", "--porcelain"], repo_root).stdout, b"\n", True


_WORKTREE_KEYS = {b"worktree", b"HEAD", b"branch", b"locked", b"detached", b"bare", b"prunable"}


def _worktree_records(repo_root: str) -> list[dict[str, Any]]:
    output, separator_byte, newline_form = _worktree_output(repo_root)
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    for token in output.split(separator_byte):
        if not token:
            if current:
                entries.append(current)
                current = {}
            continue
        key, separator, value = token.partition(b" ")
        if newline_form and key not in _WORKTREE_KEYS and "_path" in current:
            # Old Git: a path containing a newline continues on the next line. A continuation line that itself starts
            # with one of the keywords above (for example "HEAD ") is misread; that case is not handled.
            current["_path"] += "\n" + _decode(token)
            continue
        if key == b"worktree":
            current["_path"] = _decode(value)
        elif key == b"HEAD":
            current["head"] = _decode(value)
        elif key == b"branch":
            branch = _decode(value)
            current["branch"] = branch.removeprefix("refs/heads/")
        elif key == b"locked":
            current["locked"] = True
            if separator:
                current["locked_reason"] = _decode(value)
        elif key in {b"detached", b"bare", b"prunable"}:
            current[_decode(key)] = True
    if current:
        entries.append(current)
    return entries


LOCAL_ONLY_WALK_LIMIT = 20000
_TRACK_AHEAD_RE = re.compile(r"ahead (\d+)")
_TRACK_BEHIND_RE = re.compile(r"behind (\d+)")


def _parse_track(track: str) -> tuple[bool, int | None, int | None] | None:
    """Parse `%(upstream:track)` (C locale) into (gone, ahead, behind); None if the text is not recognized."""
    text = track.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    if text == "gone":
        return True, None, None
    if text == "":
        return False, 0, 0
    ahead = _TRACK_AHEAD_RE.search(text)
    behind = _TRACK_BEHIND_RE.search(text)
    if not ahead and not behind:
        return None
    return False, int(ahead.group(1)) if ahead else 0, int(behind.group(1)) if behind else 0


def _local_only_counts(repo_root: str, tips: dict[str, str]) -> tuple[dict[str, int], int] | None:
    """Count, per branch tip, the commits reachable from it and from no refs/remotes/* ref, using one Git process.

    Returns (counts by branch ref, total across all local branches) or None when the commit graph
    is too large or Git failed; the caller then falls back to one Git process per branch.
    """
    result = git(
        ["rev-list", f"--max-count={LOCAL_ONLY_WALK_LIMIT + 1}", "--parents", "--branches", "--not", "--remotes"],
        repo_root,
        check=False,
    )
    if result.returncode != 0:
        return None
    parents: dict[str, list[str]] = {}
    for line in result.stdout.splitlines():
        parts = line.decode("ascii", errors="replace").split()
        if parts:
            parents[parts[0]] = parts[1:]
    if len(parents) > LOCAL_ONLY_WALK_LIMIT:
        return None
    counts: dict[str, int] = {}
    for ref, tip in tips.items():
        seen: set[str] = set()
        stack = [tip] if tip in parents else []
        while stack:
            commit = stack.pop()
            if commit in seen:
                continue
            seen.add(commit)
            stack.extend(parent for parent in parents[commit] if parent in parents and parent not in seen)
        counts[ref] = len(seen)
    return counts, len(parents)


def _branch_inventory(repo_root: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    # LC_ALL=C keeps the `[ahead N, behind M]` / `[gone]` text parseable; one process lists every branch.
    result = git([
        "for-each-ref",
        "--format=%(refname)%09%(objectname)%09%(upstream)%09%(upstream:track)",
        "refs/heads",
    ], repo_root, extra_env={"LC_ALL": "C", "LANGUAGE": "C"})
    branches: list[dict[str, Any]] = []
    all_lines = [line for line in result.stdout.splitlines() if line]
    selected = all_lines[:MAX_BRANCHES]
    rows = [line.split(b"\t") for line in selected]
    tips = {_decode(parts[0]): _decode(parts[1]) for parts in rows if len(parts) >= 4}
    walked = _local_only_counts(repo_root, tips)
    for parts in rows:
        if len(parts) < 4:
            continue
        full_ref, commit_b, upstream_b, tracking_b = parts[:4]
        full_ref_s = _decode(full_ref)
        name = full_ref_s.removeprefix("refs/heads/")
        commit = _decode(commit_b)
        upstream = _decode(upstream_b) or None
        tracking = _decode(tracking_b) or None
        has_upstream = upstream is not None
        upstream_gone = False
        ahead = behind = None
        if upstream:
            parsed = _parse_track(tracking or "")
            if parsed is not None:
                upstream_gone, ahead, behind = parsed
            else:
                exists = git(["show-ref", "--verify", "--quiet", upstream], repo_root, check=False)
                upstream_gone = exists.returncode != 0
                if not upstream_gone:
                    counts = git(["rev-list", "--left-right", "--count", full_ref_s + "..." + upstream], repo_root, check=False)
                    if counts.returncode == 0:
                        values = counts.stdout.strip().split()
                        if len(values) == 2:
                            ahead, behind = int(values[0]), int(values[1])
        if walked is not None:
            local_only_count: int | None = walked[0][full_ref_s]
        else:
            local_only = git(["rev-list", "--count", full_ref_s, "--not", "--remotes"], repo_root, check=False)
            local_only_count = int(local_only.stdout.strip() or b"0") if local_only.returncode == 0 else None
        branches.append({
            "name": name,
            "head": commit,
            "upstream": upstream,
            "has_upstream": has_upstream,
            "upstream_gone": upstream_gone,
            "ahead_of_upstream": ahead,
            "behind_upstream": behind,
            "local_only_commits": local_only_count,
            "tracking_summary": tracking,
        })

    if walked is not None:
        total_count: int | None = walked[1]
    else:
        total = git(["rev-list", "--count", "--branches", "--not", "--remotes"], repo_root, check=False)
        total_count = int(total.stdout.strip() or b"0") if total.returncode == 0 else None
    return branches, {
        "total": len(all_lines),
        "included": len(branches),
        "truncated": len(all_lines) > len(branches),
        "local_only_commits_across_local_branches": total_count,
        "local_only_basis": "commits reachable from local branch refs and no locally available refs/remotes/* ref",
    }


_GIT_VERSION_CACHE: list[str | None] = []


def _git_version() -> str | None:
    """Return `git --version`, asked once per process (the installed Git does not change mid-run)."""
    if not _GIT_VERSION_CACHE:
        result = git(["--version"], check=False)
        _GIT_VERSION_CACHE.append(result.stdout.decode(errors="replace").strip() if result.returncode == 0 else None)
    return _GIT_VERSION_CACHE[0]


def _repo_locations(requested: str) -> tuple[str, str]:
    """Return (repo_root, common_dir) for *requested* using one Git process, with the old three-step fallback.

    The fallback keeps the original errors for bare repositories and for paths that are not repositories.
    """
    combined = git(
        ["-C", requested, "rev-parse", "--is-bare-repository", "--show-toplevel", "--git-common-dir"],
        check=False,
    )
    lines = combined.stdout.split(b"\n") if combined.returncode == 0 else []
    if len(lines) >= 3 and lines[0].strip() == b"false":
        repo_root = os.path.realpath(_decode(lines[1].strip()))
        common_raw = _decode(lines[2].strip())
        common_dir = os.path.realpath(common_raw if os.path.isabs(common_raw) else os.path.join(repo_root, common_raw))
        return repo_root, common_dir
    bare = git(["-C", requested, "rev-parse", "--is-bare-repository"], check=False)
    if bare.returncode != 0:
        raise GitError("not a Git repository or repository is unavailable")
    if bare.stdout.strip() == b"true":
        raise GitError("bare repositories are not supported for workspace snapshots")
    root_result = git(["-C", requested, "rev-parse", "--show-toplevel"])
    repo_root = os.path.realpath(_decode(root_result.stdout.strip()))
    common_result = git(["-C", repo_root, "rev-parse", "--git-common-dir"])
    common_raw = _decode(common_result.stdout.strip())
    common_dir = os.path.realpath(common_raw if os.path.isabs(common_raw) else os.path.join(repo_root, common_raw))
    return repo_root, common_dir


def collect_workspace_state(path: str | Path = ".", *, max_paths: int | None = None) -> dict[str, Any]:
    """Cheap subset of a snapshot for `workspace_digest`: HEAD plus the current worktree's changes and hashes.

    Uses 3 Git processes instead of about 12. The result has the same `repository.head` and
    `current_worktree` fields that `workspace_digest` reads, so digests equal those of `collect_snapshot`.
    """
    repo_root, _common = _repo_locations(os.fspath(path))
    head_result = git(["-C", repo_root, "rev-parse", "--verify", "HEAD"], check=False)
    head = _decode(head_result.stdout.strip()) if head_result.returncode == 0 else None
    current = _status_summary(repo_root, max_paths=max_paths, include_hashes=True)
    return {
        "observation": {"git_version": _git_version()},
        "repository": {"head": head},
        "current_worktree": current,
    }


def _path_id(path: str) -> str:
    return hashlib.sha256(os.fsencode(os.path.normcase(os.path.abspath(path)))).hexdigest()[:12]


def collect_snapshot(
    path: str | Path = ".",
    *,
    max_paths: int | None = DEFAULT_MAX_PATHS,
    include_absolute_paths: bool = False,
    include_hashes: bool = True,
) -> dict[str, Any]:
    requested = os.fspath(path)
    repo_root, common_dir = _repo_locations(requested)

    head_result = git(["-C", repo_root, "rev-parse", "--verify", "HEAD"], check=False)
    head = _decode(head_result.stdout.strip()) if head_result.returncode == 0 else None
    branch_result = git(["-C", repo_root, "branch", "--show-current"], check=False)
    branch = _decode(branch_result.stdout.strip()) or None
    remotes_result = git(["-C", repo_root, "remote"], check=False)
    remotes = [_decode(line) for line in remotes_result.stdout.splitlines() if line]

    worktrees_raw = _worktree_records(repo_root)
    current_real = os.path.realpath(repo_root)
    # Always include the invoking worktree, even when the inventory cap is hit.
    current_raw = next((item for item in worktrees_raw if os.path.realpath(item.get("_path", "")) == current_real), None)
    selected_worktrees = worktrees_raw[:MAX_WORKTREES]
    if current_raw is not None and current_raw not in selected_worktrees:
        selected_worktrees = worktrees_raw[: MAX_WORKTREES - 1] + [current_raw]
    worktrees: list[dict[str, Any]] = []
    current_worktree: dict[str, Any] | None = None
    for item in selected_worktrees:
        wt_path = item.pop("_path")
        is_current = os.path.realpath(wt_path) == current_real
        wt: dict[str, Any] = {
            "worktree_id": _path_id(wt_path),
            "is_current": is_current,
            "head": item.get("head"),
            "branch": item.get("branch"),
            "detached": bool(item.get("detached", False)),
            "locked": bool(item.get("locked", False)),
            "prunable": bool(item.get("prunable", False)),
        }
        if include_absolute_paths:
            wt["path"] = wt_path
        if wt.get("prunable") or not os.path.isdir(wt_path):
            wt.update({"status_collected": False, "status_error": "worktree is prunable or path is unavailable"})
        else:
            wt.update(_status_summary(wt_path, max_paths=max_paths, include_hashes=include_hashes))
        wt["operation_in_progress"] = _operation_state(wt_path, wt.get("unmerged_path_count"))
        worktrees.append(wt)
        if is_current:
            current_worktree = wt

    if current_worktree is None:
        current_worktree = {
            "status_collected": False,
            "status_error": "current worktree was not present in Git worktree inventory",
            "changes": [],
            "change_counts": {"total": 0, "staged": 0, "unstaged": 0, "untracked": 0},
            "changes_truncated": False,
            "operation_in_progress": {"state": "unknown", "operations": [], "unmerged_path_count": None},
        }

    branches, branch_summary = _branch_inventory(repo_root)
    stash_result = git(["-C", repo_root, "stash", "list", "--format=%H"], check=False)
    stash_count = len([line for line in stash_result.stdout.splitlines() if line]) if stash_result.returncode == 0 else None

    roots_result = git(["-C", repo_root, "rev-list", "--max-parents=0", "HEAD"], check=False) if head else None
    root_commits = [_decode(line) for line in roots_result.stdout.splitlines() if line] if roots_result and roots_result.returncode == 0 else []
    repository_id = hashlib.sha256("\n".join(sorted(root_commits)).encode("ascii")).hexdigest() if root_commits else None

    snapshot: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "snapshot_id": str(uuid.uuid4()),
        "observation": {
            "kind": "observed",
            "collector": "agentledger.snapshot",
            "collector_version": VERSION,
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "time_source": "system_clock",
            "git_version": _git_version(),
        },
        "repository": {
            "repository_id": repository_id,
            "root_commits": root_commits,
            "head": head,
            "branch": branch,
            "remotes": remotes,
            "root": repo_root if include_absolute_paths else ".",
            "git_common_dir": common_dir if include_absolute_paths else "not_disclosed",
            "paths_redacted": not include_absolute_paths,
        },
        "worktrees": worktrees,
        "worktree_inventory": {
            "total": len(worktrees_raw),
            "included": len(worktrees),
            "truncated": len(worktrees_raw) > len(worktrees),
        },
        "branches": branches,
        "branch_inventory": branch_summary,
        "current_worktree": current_worktree,
        "stashes": {"count": stash_count, "contents_included": False},
        "hash_policy": {
            "enabled": include_hashes,
            "algorithm": HASH_ALGORITHM,
            "max_files_per_worktree": MAX_HASH_FILES,
            "max_file_bytes": MAX_HASH_FILE_BYTES,
            "mode": "raw bytes",
        },
        "limitations": [
            "Remote-tracking refs are only locally available refs and may be stale; no fetch or network query was performed.",
            "Commits classified as local-only are not reachable from locally available refs/remotes/* refs at collection time.",
            "Ignored files are not inventoried.",
            "Stash contents are not captured; only the stash count is recorded.",
            "Other clones and worktrees outside this Git common directory are not visible.",
            "A snapshot is an observation, not a backup or recovery artifact.",
            _hash_limitation(include_hashes),
            "Operation-in-progress detection reads Git state files (MERGE_HEAD, CHERRY_PICK_HEAD, REVERT_HEAD, rebase-merge, rebase-apply, sequencer, BISECT_START); an operation whose state is kept by another tool is not detected.",
            "A snapshot cannot identify which person or agent made a change.",
            "Unsaved editor buffers and files outside the repository are not visible.",
            "Submodule internals are not recursively inventoried.",
            "Status is collected sequentially; concurrent workspace changes can make sections reflect slightly different moments.",
        ],
    }
    return snapshot


def _bounded_payload(snapshot: dict[str, Any], max_bytes: int, *, pretty: bool = False) -> tuple[str, bool]:
    """Serialize within a byte budget, dropping detail but preserving totals."""
    def encode() -> str:
        return json.dumps(snapshot, ensure_ascii=True, indent=2 if pretty else None, separators=None if pretty else (",", ":"))

    payload = encode()
    if len(payload.encode("utf-8")) <= max_bytes:
        return payload, False

    # Reduce per-worktree path detail first, retaining exact total counts.
    for wt in snapshot.get("worktrees", []):
        changes = wt.get("changes")
        if isinstance(changes, list) and changes:
            wt["changes"] = []
            wt["changes_truncated"] = True
    snapshot["transport"] = {"truncated": True, "reason": "path detail omitted to meet output budget", "max_bytes": max_bytes}
    payload = encode()
    if len(payload.encode("utf-8")) <= max_bytes:
        return payload, True

    for wt in snapshot.get("worktrees", []):
        if isinstance(wt.get("content_hashes"), dict) and wt["content_hashes"]:
            wt["content_hashes"] = {}
            wt["content_hashes_truncated"] = True
    payload = encode()
    if len(payload.encode("utf-8")) <= max_bytes:
        return payload, True

    for key in ("branches", "worktrees"):
        values = snapshot.get(key)
        if isinstance(values, list) and values:
            snapshot[key] = values[: min(10, len(values))]
            if key == "branches":
                snapshot.setdefault("branch_inventory", {})["truncated"] = True
            else:
                snapshot.setdefault("worktree_inventory", {})["truncated"] = True
    payload = encode()
    if len(payload.encode("utf-8")) > max_bytes:
        # This should only occur for pathological metadata sizes. Never silently
        # exceed the promised budget or emit a misleading partial JSON document.
        raise GitError(f"snapshot metadata exceeds output budget of {max_bytes} bytes")
    return payload, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a bounded, read-only AgentLedger Git workspace snapshot.")
    parser.add_argument("path", nargs="?", default=".", help="Repository path (default: current directory)")
    parser.add_argument("--pretty", action="store_true", help="Indent JSON for readability (default is compact)")
    parser.add_argument("--full", action="store_true", help="Include all changed paths; output is no longer paste-size bounded")
    parser.add_argument("--include-absolute-paths", action="store_true", help="Include absolute repository and worktree paths (may expose usernames and local layout)")
    parser.add_argument("--no-hash", action="store_true", help="Disable SHA-256 content hashing of changed/untracked files")
    parser.add_argument("--max-output-bytes", type=int, default=DEFAULT_MAX_OUTPUT_BYTES, help=f"Maximum default JSON output size (default: {DEFAULT_MAX_OUTPUT_BYTES})")
    args = parser.parse_args(argv)
    if args.max_output_bytes < 1024 and not args.full:
        parser.error("--max-output-bytes must be at least 1024")
    try:
        snapshot = collect_snapshot(
            args.path,
            max_paths=None if args.full else DEFAULT_MAX_PATHS,
            include_absolute_paths=args.include_absolute_paths,
            include_hashes=not args.no_hash,
        )
        if args.full:
            payload = json.dumps(snapshot, ensure_ascii=True, indent=2 if args.pretty else None, separators=None if args.pretty else (",", ":"))
        else:
            payload, _ = _bounded_payload(snapshot, args.max_output_bytes, pretty=args.pretty)
        print(payload)
        return 0
    except (GitError, OSError) as exc:
        print(json.dumps({"kind": "error", "message": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
