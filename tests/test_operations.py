from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agentledger.snapshot import collect_snapshot

_ENV = {
    "GIT_AUTHOR_NAME": "AgentLedger Test",
    "GIT_AUTHOR_EMAIL": "agentledger-test@example.invalid",
    "GIT_COMMITTER_NAME": "AgentLedger Test",
    "GIT_COMMITTER_EMAIL": "agentledger-test@example.invalid",
    "GIT_EDITOR": "true",
    "GIT_TERMINAL_PROMPT": "0",
}


def run_git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    env.update(_ENV)
    result = subprocess.run(
        ["git", *args], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
    )
    if check and result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace')}")
    return result


def commit_file(repo: Path, name: str, text: str, message: str) -> None:
    (repo / name).write_text(text, encoding="utf-8")
    run_git(["add", name], repo)
    run_git(["commit", "-m", message], repo)


def new_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    run_git(["init"], root)
    run_git(["symbolic-ref", "HEAD", "refs/heads/" + "main"], root)
    commit_file(root, "f.txt", "base\n", "base")
    return root


def diverge(repo: Path) -> None:
    """Leave the repo on main with branch 'side'; both changed f.txt, so combining them conflicts."""
    run_git(["switch", "-c", "side"], repo)
    commit_file(repo, "f.txt", "side\n", "side change")
    run_git(["switch", "main"], repo)
    commit_file(repo, "f.txt", "main\n", "main change")


def op_state(repo: Path) -> dict[str, Any]:
    return collect_snapshot(repo)["current_worktree"]["operation_in_progress"]


class OperationInProgressTests(unittest.TestCase):
    def test_clean_repository_has_no_operation(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            self.assertEqual(
                op_state(repo), {"state": "none", "operations": [], "unmerged_path_count": 0}
            )

    def test_merge_conflict_is_detected_and_not_modified(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            diverge(repo)
            self.assertNotEqual(run_git(["merge", "side"], repo, check=False).returncode, 0)
            before = run_git(["status", "--porcelain=v2"], repo).stdout
            state = op_state(repo)
            after = run_git(["status", "--porcelain=v2"], repo).stdout
            self.assertEqual(state["state"], "in_progress")
            self.assertEqual(state["operations"], ["merge"])
            self.assertEqual(state["unmerged_path_count"], 1)
            self.assertEqual(before, after)

    def test_cherry_pick_conflict(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            diverge(repo)
            self.assertNotEqual(run_git(["cherry-pick", "side"], repo, check=False).returncode, 0)
            self.assertEqual(op_state(repo)["operations"], ["cherry_pick"])

    def test_revert_conflict(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            commit_file(repo, "f.txt", "one\n", "one")
            commit_file(repo, "f.txt", "two\n", "two")
            self.assertNotEqual(run_git(["revert", "HEAD~1"], repo, check=False).returncode, 0)
            self.assertEqual(op_state(repo)["operations"], ["revert"])

    def test_rebase_conflict(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            diverge(repo)
            run_git(["switch", "side"], repo)
            self.assertNotEqual(run_git(["rebase", "main"], repo, check=False).returncode, 0)
            self.assertEqual(op_state(repo)["operations"], ["rebase"])

    def test_bisect_in_progress(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            commit_file(repo, "f.txt", "2\n", "two")
            commit_file(repo, "f.txt", "3\n", "three")
            run_git(["bisect", "start"], repo)
            self.assertEqual(op_state(repo)["operations"], ["bisect"])
            run_git(["bisect", "reset"], repo)
            self.assertEqual(op_state(repo)["state"], "none")

    def test_am_and_rebase_apply_markers(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            apply_dir = repo / ".git" / "rebase-apply"
            apply_dir.mkdir()
            (apply_dir / "applying").write_text("", encoding="utf-8")
            self.assertEqual(op_state(repo)["operations"], ["am"])
            os.remove(apply_dir / "applying")
            self.assertEqual(op_state(repo)["operations"], ["rebase"])

    def test_sequencer_directory_without_head_files(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            (repo / ".git" / "sequencer").mkdir()
            self.assertEqual(op_state(repo)["operations"], ["sequencer"])

    def test_conflicts_without_an_operation(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            (repo / "f.txt").write_text("stashed\n", encoding="utf-8")
            run_git(["stash"], repo)
            commit_file(repo, "f.txt", "other\n", "other")
            self.assertNotEqual(run_git(["stash", "pop"], repo, check=False).returncode, 0)
            state = op_state(repo)
            self.assertEqual(state["state"], "conflicts_only")
            self.assertEqual(state["operations"], [])
            self.assertEqual(state["unmerged_path_count"], 1)

    def test_linked_worktree_reports_its_own_operation(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            diverge(repo)
            linked = Path(tmp) / "linked"
            run_git(["worktree", "add", str(linked), "side"], repo)
            self.assertNotEqual(run_git(["merge", "main"], linked, check=False).returncode, 0)
            snapshot = collect_snapshot(repo)
            self.assertEqual(snapshot["current_worktree"]["operation_in_progress"]["state"], "none")
            other = [w for w in snapshot["worktrees"] if not w["is_current"]]
            self.assertEqual(len(other), 1)
            self.assertEqual(other[0]["operation_in_progress"]["operations"], ["merge"])

    def test_limitation_text_matches_hash_policy(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = new_repo(Path(tmp) / "repo")
            on = collect_snapshot(repo)["limitations"]
            off = collect_snapshot(repo, include_hashes=False)["limitations"]
            self.assertFalse(any("No file-content hashes" in item for item in on))
            self.assertTrue(any("Content hashes cover" in item for item in on))
            self.assertTrue(any("Content hashing was disabled" in item for item in off))


if __name__ == "__main__":
    unittest.main()
