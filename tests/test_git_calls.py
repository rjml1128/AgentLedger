"""AL-PERF-003: Git process budgets and lightweight workspace state (Git processes are slow on Windows)."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agentledger.snapshot as snapshot_module
from agentledger.runs import workspace_digest
from agentledger.snapshot import GitError, collect_snapshot, collect_workspace_state
from tests.test_verify import GIT, git, init_repo

REAL_RUN = subprocess.run


def count_git_processes(func):
    """Return (result, number of Git processes started by agentledger.snapshot while func ran)."""
    with mock.patch.object(snapshot_module.subprocess, "run", wraps=REAL_RUN) as spy:
        result = func()
    return result, spy.call_count


@unittest.skipUnless(GIT, "Git is required")
class GitCallBudgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")

    def test_workspace_state_digest_equals_full_snapshot_digest(self) -> None:
        def same(label: str, path: Path | None = None) -> None:
            target = path or self.repo
            full = workspace_digest(collect_snapshot(target, max_paths=None))
            light = workspace_digest(collect_workspace_state(target))
            self.assertEqual(full, light, label)

        same("clean")
        (self.repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
        same("modified")
        (self.repo / "new_file.txt").write_text("x", encoding="utf-8")
        same("untracked")
        git(["add", "allowed_dir/a.py"], self.repo)
        same("staged")
        (self.repo / "allowed_dir" / "a.py").unlink()
        same("deleted")
        same("started from a subdirectory", self.repo / "excluded_dir")

    def test_workspace_state_digest_equals_full_snapshot_digest_in_a_linked_worktree(self) -> None:
        linked = Path(self._tmp.name) / "linked"
        git(["worktree", "add", "-b", "other", str(linked)], self.repo)
        (linked / "only_here.txt").write_text("q", encoding="utf-8")
        self.assertEqual(
            workspace_digest(collect_snapshot(linked, max_paths=None)),
            workspace_digest(collect_workspace_state(linked)),
        )

    def test_workspace_state_digest_equals_full_snapshot_digest_with_unborn_head(self) -> None:
        unborn = Path(self._tmp.name) / "unborn"
        unborn.mkdir()
        git(["init"], unborn)
        (unborn / "f.txt").write_text("1", encoding="utf-8")
        self.assertEqual(
            workspace_digest(collect_snapshot(unborn, max_paths=None)),
            workspace_digest(collect_workspace_state(unborn)),
        )

    def test_workspace_state_uses_at_most_three_git_processes_once_warm(self) -> None:
        collect_workspace_state(self.repo)  # first call may also ask for the Git version
        _, calls = count_git_processes(lambda: collect_workspace_state(self.repo))
        self.assertLessEqual(calls, 3)

    def test_full_snapshot_stays_within_its_git_process_budget_once_warm(self) -> None:
        collect_snapshot(self.repo)
        _, calls = count_git_processes(lambda: collect_snapshot(self.repo))
        self.assertLessEqual(calls, 12)

    def test_git_version_is_asked_once_per_process(self) -> None:
        collect_workspace_state(self.repo)
        _, calls = count_git_processes(lambda: snapshot_module._git_version())
        self.assertEqual(calls, 0)

    def test_workspace_state_rejects_non_repositories_with_the_same_error(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as plain:
            with self.assertRaises(GitError) as ctx:
                collect_workspace_state(plain)
        self.assertEqual(str(ctx.exception), "not a Git repository or repository is unavailable")

    def test_workspace_state_rejects_bare_repositories_with_the_same_error(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            bare = Path(tmp) / "bare.git"
            git(["init", "--bare", str(bare)], Path(tmp))
            with self.assertRaises(GitError) as ctx:
                collect_workspace_state(bare)
        self.assertEqual(str(ctx.exception), "bare repositories are not supported for workspace snapshots")


if __name__ == "__main__":
    unittest.main()
