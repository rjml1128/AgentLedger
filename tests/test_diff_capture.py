"""AL-FEAT-002: diff captures the working tree against a base, new files included, without writing to the repository."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo

GIT_ID = ["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid"]


def ok(result) -> str:
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


def git(repo: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    done = subprocess.run(["git", *GIT_ID, *args], cwd=repo, capture_output=True, env=env)
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    return done.stdout.decode("utf-8", errors="replace")


def tree_state(repo: Path) -> dict[str, object]:
    # git status may refresh the index itself, so take it first; the comparison is of what the tool leaves behind.
    status = git(repo, "status", "--porcelain", "--untracked-files=all")
    git_dir = repo / ".git"
    objects = sorted(p.relative_to(git_dir).as_posix() for p in (git_dir / "objects").rglob("*") if p.is_file())
    return {
        "status": status,
        "index": (git_dir / "index").read_bytes(),
        "objects": objects,
        "refs": git(repo, "for-each-ref"),
    }


class DiffCaptureTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def new_task(self, tmp: str) -> Path:
        repo = init_repo(Path(tmp) / "repo")
        ok(run_cli(["task", "new", "--repo", str(repo), "--title", "t", "--objective", "o", "--allowed", "allowed_dir"]))
        return repo

    def capture(self, repo: Path, *extra: str) -> dict:
        result = run_cli(["diff", "TASK-0001", "--repo", str(repo), "--json", *extra])
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return json.loads(result.stdout.decode("utf-8"))

    def test_the_diff_holds_changed_deleted_staged_new_and_binary_files_but_not_ignored_ones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            (repo / ".gitignore").write_text("*.log\n", encoding="utf-8")
            git(repo, "add", ".gitignore")
            git(repo, "commit", "-q", "-m", "ignore logs")
            ok(run_cli(["task", "new", "--repo", str(repo), "--title", "t2", "--objective", "o"]))
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            (repo / "other.txt").unlink()
            (repo / "allowed_dir" / "fresh.py").write_text("fresh = 1\n", encoding="utf-8")
            (repo / "staged.py").write_text("staged = 1\n", encoding="utf-8")
            git(repo, "add", "staged.py")
            (repo / "blob.bin").write_bytes(b"x\x00y\x01")
            (repo / "debug.log").write_text("not for the diff\n", encoding="utf-8")
            res = self.capture(repo)
            text = Path(res["diff_file"]).read_bytes().decode("utf-8")
            for expected in ("a/allowed_dir/a.py", "a/other.txt", "a/allowed_dir/fresh.py", "a/staged.py", "a/blob.bin"):
                self.assertIn(f"diff --git {expected} ", text)
            self.assertIn("deleted file mode", text)
            self.assertIn("GIT binary patch", text)
            self.assertNotIn("debug.log", text)
            self.assertEqual(res["file_count"], 5)
            self.assertEqual(res["base_ref"], "HEAD")
            self.assertIn("5 files changed", res["stat"])
            self.assertNotIn("diff --git", res["stat"])  # the stat is a summary, not a second copy of the patch
            shown = ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)]))
            self.assertIn("Diffs [observed]: 1", shown)
            self.assertIn("5 file(s)", shown)

    def test_the_stored_diff_rebuilds_the_working_tree_from_the_base_with_git_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            (repo / "allowed_dir" / "a.py").write_text("a = 2\nb = 3\n", encoding="utf-8")
            (repo / "new_dir").mkdir()
            (repo / "new_dir" / "n.py").write_text("n = 1\n", encoding="utf-8")
            (repo / "blob.bin").write_bytes(bytes(range(256)))
            res = self.capture(repo)
            clone = Path(tmp) / "clone"
            git(Path(tmp), "clone", "-q", str(repo), str(clone))
            git(clone, "checkout", "-q", res["base_commit"])
            git(clone, "apply", "--binary", res["diff_file"])
            for rel in ("allowed_dir/a.py", "new_dir/n.py", "blob.bin"):
                self.assertEqual((clone / rel).read_bytes(), (repo / rel).read_bytes(), rel)

    def test_capturing_a_diff_leaves_the_index_objects_refs_status_and_files_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            (repo / "new.py").write_text("new = 1\n", encoding="utf-8")
            (repo / "allowed_dir" / "a.py").write_text("a = 9\n", encoding="utf-8")
            before = tree_state(repo)
            scratch = Path(tmp) / "scratch"  # a private temp directory: other test files capture diffs in parallel
            scratch.mkdir()
            files_before = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}
            with mock.patch.object(tempfile, "tempdir", str(scratch)):
                self.capture(repo)
            self.assertEqual(tree_state(repo), before)
            files_after = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}
            self.assertEqual(files_after, files_before)
            self.assertEqual(list(scratch.iterdir()), [])  # the throwaway index and object directory are removed

    def test_base_covers_work_that_is_already_committed_on_a_branch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            git(repo, "switch", "-q", "-c", "work")
            (repo / "allowed_dir" / "a.py").write_text("a = 5\n", encoding="utf-8")
            git(repo, "commit", "-q", "-am", "executor commit")
            (repo / "uncommitted.py").write_text("u = 1\n", encoding="utf-8")
            plain = self.capture(repo)
            self.assertEqual(plain["file_count"], 1)  # HEAD already has the commit: only the new file
            based = self.capture(repo, "--base", "main")
            text = Path(based["diff_file"]).read_text(encoding="utf-8")
            self.assertEqual(based["file_count"], 2)
            self.assertIn("a/allowed_dir/a.py", text)
            self.assertIn("a/uncommitted.py", text)
            self.assertEqual(based["base_ref"], "main")
            self.assertEqual(based["base_commit"], git(repo, "rev-parse", "main").strip())

    def test_an_empty_diff_is_recorded_and_says_so(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            out = ok(run_cli(["diff", "TASK-0001", "--repo", str(repo)]))
            self.assertIn("files=0", out)
            self.assertIn("the diff is empty", out)

    def test_a_too_large_diff_a_bad_base_and_a_repository_without_commits_are_refused_and_store_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            (repo / "big.txt").write_text("x" * 5000 + "\n", encoding="utf-8")
            too_big = run_cli(["diff", "TASK-0001", "--repo", str(repo), "--max-bytes", "1000"])
            self.assertNotEqual(too_big.returncode, 0)
            self.assertIn("over the limit of 1000", too_big.stderr.decode(errors="replace"))
            bad_base = run_cli(["diff", "TASK-0001", "--repo", str(repo), "--base", "no-such-branch"])
            self.assertNotEqual(bad_base.returncode, 0)
            self.assertIn("is not a commit", bad_base.stderr.decode(errors="replace"))
            self.assertIn("Diffs [observed]: 0", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))
            empty = Path(tmp) / "empty"
            empty.mkdir()
            git(empty, "init", "-q")
            no_commits = run_cli(["diff", "TASK-0001", "--repo", str(empty), "--store", str(Path(tmp) / "store2")])
            self.assertNotEqual(no_commits.returncode, 0)


if __name__ == "__main__":
    unittest.main()
