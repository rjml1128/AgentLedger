"""AL-VAL-001: Git older than 2.36 (no `worktree list -z`) must work, including unusual worktree paths."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agentledger.snapshot as snapshot_module
from agentledger.snapshot import _worktree_records
from tests.test_verify import GIT, git, init_repo

REAL_GIT = snapshot_module.git


def git_without_z(args, cwd=None, **kwargs):
    """Behave like Git before 2.36: `worktree list` rejects -z with a usage error (exit 129)."""
    if args[:2] == ["worktree", "list"] and "-z" in args:
        return subprocess.CompletedProcess(["git", *args], 129, b"", b"error: unknown switch `z'")
    return REAL_GIT(args, cwd, **kwargs)


def fake_git(outputs):
    """A replacement for snapshot.git that returns canned results in order: (returncode, stdout)."""
    calls = []

    def fake(args, cwd=None, **kwargs):
        calls.append(list(args))
        code, out = outputs[len(calls) - 1]
        if code != 0 and kwargs.get("check", True):
            raise snapshot_module.GitError("Git command failed")
        return subprocess.CompletedProcess(["git", *args], code, out, b"")

    fake.calls = calls
    return fake


class WorktreeRecordParsingTests(unittest.TestCase):
    Z_OUTPUT = b"worktree /r\0HEAD abc\0branch refs/heads/main\0\0worktree /w\0HEAD def\0detached\0locked why\0\0"
    OLD_OUTPUT = (b'worktree /r\nHEAD abc\nbranch refs/heads/main\n\n'
                  b'worktree /w\nx\nHEAD def\ndetached\nlocked why\n\n')

    def test_z_output_is_used_when_git_accepts_it(self) -> None:
        fake = fake_git([(0, self.Z_OUTPUT)])
        with mock.patch.object(snapshot_module, "git", fake):
            records = _worktree_records("/r")
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("-z", fake.calls[0])
        self.assertEqual([r["_path"] for r in records], ["/r", "/w"])
        self.assertEqual(records[1]["locked_reason"], "why")

    def test_old_git_falls_back_to_the_newline_form_and_rejoins_a_path_with_a_newline(self) -> None:
        fake = fake_git([(129, b""), (0, self.OLD_OUTPUT)])
        with mock.patch.object(snapshot_module, "git", fake):
            records = _worktree_records("/r")
        self.assertEqual(len(fake.calls), 2)
        self.assertIn("-z", fake.calls[0])
        self.assertNotIn("-z", fake.calls[1])
        self.assertEqual([r["_path"] for r in records], ["/r", "/w\nx"])
        self.assertEqual(records[0]["branch"], "main")
        self.assertTrue(records[1]["detached"])

    def test_a_real_failure_still_raises(self) -> None:
        fake = fake_git([(129, b""), (128, b"")])
        with mock.patch.object(snapshot_module, "git", fake):
            with self.assertRaises(snapshot_module.GitError):
                _worktree_records("/r")


@unittest.skipUnless(GIT, "Git is required")
class OldGitIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")

    def records(self, *, old: bool) -> list[dict]:
        patcher = mock.patch.object(snapshot_module, "git", git_without_z) if old else mock.patch.object(snapshot_module, "git", REAL_GIT)
        with patcher:
            return _worktree_records(str(self.repo))

    def test_old_and_new_git_paths_give_the_same_records(self) -> None:
        linked = Path(self._tmp.name) / "linked tree é"
        git(["worktree", "add", "-b", "other", str(linked)], self.repo)
        new, old = self.records(old=False), self.records(old=True)
        self.assertEqual(len(new), 2)
        self.assertEqual(new, old)

    def test_a_worktree_path_with_a_newline_survives_the_fallback(self) -> None:
        linked = Path(self._tmp.name) / "line\nbreak"
        try:
            git(["worktree", "add", "-b", "nl", str(linked)], self.repo)
        except Exception:  # file systems that refuse a newline in a name (Windows)
            self.skipTest("this file system refuses a newline in a directory name")
        paths = {Path(r["_path"]).name for r in self.records(old=True)}
        self.assertIn("line\nbreak", paths)
        self.assertEqual(self.records(old=True), self.records(old=False))


if __name__ == "__main__":
    unittest.main()
