"""Capture a Git diff of the working tree against a base, new files included, without writing to the repository.

``git diff`` leaves out files Git does not track yet, and ``git add -N`` would change the real index. This module builds a
throwaway index and a throwaway object directory outside the repository, marks the untracked (not ignored) files as
intent-to-add in that index, and asks Git for the diff against the base commit. The repository's index, objects, refs and
files are not touched. The diff bytes are Git's own bytes (no re-encoding), so they can be applied with ``git apply``.
"""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
from pathlib import Path
from typing import Any

from agentledger.snapshot import GitError, _decode, _repo_locations, git

DEFAULT_MAX_DIFF_BYTES = 2 * 1024 * 1024
MAX_STAT_CHARS = 8000


class DiffError(RuntimeError):
    """Raised when the diff cannot be captured (no commits, bad base, too large)."""


def _remove_tree(path: str) -> None:
    def _make_writable_and_retry(func: Any, target: str, _exc: Any) -> None:
        # Git object files are read-only; on Windows deleting them fails unless the flag is cleared first.
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass

    shutil.rmtree(path, onerror=_make_writable_and_retry)


def _resolve_base(repo_root: str, base: str | None) -> tuple[str, str, str]:
    head_result = git(["-C", repo_root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}"], check=False)
    if head_result.returncode != 0:
        raise DiffError("the repository has no commits yet, so there is nothing to compare the working tree with")
    head = _decode(head_result.stdout.strip())
    if base is None:
        return head, head, "HEAD"
    ref_result = git(["-C", repo_root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"], check=False)
    if ref_result.returncode != 0:
        raise DiffError(f"base {base!r} is not a commit of this repository")
    ref_commit = _decode(ref_result.stdout.strip())
    merge_base = git(["-C", repo_root, "merge-base", ref_commit, head], check=False)
    if merge_base.returncode != 0 or not merge_base.stdout.strip():
        raise DiffError(f"base {base!r} and HEAD have no common ancestor")
    return _decode(merge_base.stdout.strip()), head, base


def capture_diff(repo: str | Path, *, base: str | None = None, max_bytes: int = DEFAULT_MAX_DIFF_BYTES) -> dict[str, Any]:
    """Return the diff of the working tree against *base* (default: HEAD) as bytes plus facts about it.

    With ``base`` the comparison starts at the merge base of *base* and HEAD, so an executor's commits on a branch are
    included together with any uncommitted changes.
    """
    try:
        repo_root, common_dir = _repo_locations(os.fspath(repo))
    except GitError as exc:
        raise DiffError(str(exc)) from exc
    base_commit, head, base_name = _resolve_base(repo_root, base)
    roots = git(["-C", repo_root, "rev-list", "--max-parents=0", "HEAD"], check=False)
    root_commits = [_decode(line) for line in roots.stdout.splitlines() if line] if roots.returncode == 0 else []

    scratch = tempfile.mkdtemp(prefix="agentledger-diff-")
    try:
        objects = os.path.join(scratch, "objects")
        os.mkdir(objects)
        env = {
            "GIT_INDEX_FILE": os.path.join(scratch, "index"),
            "GIT_OBJECT_DIRECTORY": objects,
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": os.path.join(common_dir, "objects"),
        }
        steps = (
            ["-C", repo_root, "read-tree", base_commit],
            ["-C", repo_root, "add", "-A", "-N", "--", "."],
        )
        for step in steps:
            if git(step, check=False, extra_env=env).returncode != 0:
                raise DiffError(f"Git could not prepare the comparison ({step[2]} failed)")
        common = ["-C", repo_root, "diff", "--binary", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"]
        patch = git([*common, base_commit], check=False, extra_env=env)
        if patch.returncode not in (0, 1):
            raise DiffError("Git could not compute the diff")
        # no --binary here: with it, git diff --stat prints the whole patch after the stat
        stat_out = git(
            ["-C", repo_root, "diff", "--stat=120", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", base_commit],
            check=False,
            extra_env=env,
        )
    finally:
        _remove_tree(scratch)

    diff_bytes = patch.stdout
    if len(diff_bytes) > max_bytes:
        raise DiffError(
            f"the diff is {len(diff_bytes)} bytes, over the limit of {max_bytes}; nothing was stored "
            "(raise --max-bytes, or give --base a nearer commit)"
        )
    file_count = sum(1 for line in diff_bytes.split(b"\n") if line.startswith(b"diff --git "))
    stat_text = _decode(stat_out.stdout).strip() if stat_out.returncode in (0, 1) else ""
    return {
        "diff_bytes": diff_bytes,
        "base_commit": base_commit,
        "base_ref": base_name,
        "head": head,
        "file_count": file_count,
        "stat": stat_text[:MAX_STAT_CHARS],
        "root_commits": root_commits,
    }
