"""AL-VAL-002: the default store location, found from a subdirectory, a linked worktree and unusual paths."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.store import resolve_store_dir
from tests.test_store import run_cli
from tests.test_verify import git, init_repo


def new_task(repo: Path, title: str) -> str:
    result = run_cli(["task", "new", "--repo", str(repo), "--title", title, "--objective", "check the store location"])
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


def task_ids(repo: Path) -> list[str]:
    result = run_cli(["task", "list", "--repo", str(repo), "--json"])
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    data = json.loads(result.stdout.decode("utf-8"))
    rows = data["tasks"] if isinstance(data, dict) else data
    return sorted(row["task_id"] for row in rows)


class StoreLocationTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def test_the_default_store_is_the_same_from_root_subdirectory_and_linked_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            sub = repo / "pkg" / "deep"
            sub.mkdir(parents=True)
            linked = Path(tmp) / "linked"
            git(["worktree", "add", "-b", "other", str(linked)], repo)
            new_task(repo, "from the root")
            expected = repo / ".git" / "agentledger"
            self.assertTrue(expected.is_dir())
            for where in (repo, sub, linked):
                found = resolve_store_dir(where)
                self.assertTrue(os.path.samefile(found, expected), f"{where} resolved to {found}")
            self.assertFalse((linked / "agentledger").exists())

    def test_tasks_made_from_a_subdirectory_and_a_linked_worktree_share_one_numbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            sub = repo / "pkg"
            sub.mkdir()
            linked = Path(tmp) / "linked"
            git(["worktree", "add", "-b", "other", str(linked)], repo)
            new_task(repo, "one")
            new_task(sub, "two")
            new_task(linked, "three")
            self.assertEqual(task_ids(repo), ["TASK-0001", "TASK-0002", "TASK-0003"])
            self.assertEqual(task_ids(linked), ["TASK-0001", "TASK-0002", "TASK-0003"])
            self.assertEqual(git(["status", "--porcelain"], repo), b"")

    def test_a_repository_path_with_spaces_and_a_non_ascii_name_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo with spaces éè")
            out = new_task(repo, "unusual path")
            self.assertIn("TASK-0001", out)
            self.assertTrue(os.path.samefile(resolve_store_dir(repo), repo / ".git" / "agentledger"))
            self.assertEqual(task_ids(repo), ["TASK-0001"])
            self.assertEqual(git(["status", "--porcelain"], repo), b"")


if __name__ == "__main__":
    unittest.main()
