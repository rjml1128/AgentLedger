"""AL-FEAT-005: the state board in `task list`, the stale-baseline warning at dispatch and the verify hint."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import git, init_repo

REPORT = "## Files changed\n- modified: allowed_dir/a.py (change)\n"


def ok(result) -> str:
    assert result.returncode == 0, result.stderr.decode(errors="replace") + result.stdout.decode(errors="replace")
    return result.stdout.decode("utf-8")


def commit(repo: Path, name: str, text: str) -> None:
    (repo / name).write_text(text, encoding="utf-8")
    git(["add", name], repo)
    git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", f"change {name}"], repo)


class BoardTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def cli(self, repo: Path, *args: str):
        return run_cli([*args, "--repo", str(repo)])

    def new_task(self, repo: Path, title: str = "t") -> str:
        out = ok(self.cli(repo, "task", "new", "--title", title, "--objective", "o", "--json"))
        return json.loads(out)["task_id"]

    def rows(self, repo: Path, *extra: str) -> dict[str, dict]:
        data = json.loads(ok(self.cli(repo, "task", "list", "--json", *extra)))
        return {row["task_id"]: row for row in data}

    def test_phase_follows_the_recorded_events_and_open_hides_closed_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            self.assertEqual(self.rows(repo)[tid]["phase"], "no-prompt")
            ok(run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"do it\n"))
            self.assertEqual(self.rows(repo)[tid]["phase"], "prompt-ready")
            ok(self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1", "--executor", "codex"))
            row = self.rows(repo)[tid]
            self.assertEqual((row["phase"], row["executor"]), ("with-executor", "codex"))
            ok(self.cli(repo, "snapshot", "--task", tid, "--label", "end"))
            (repo / "report.md").write_text(REPORT, encoding="utf-8")
            ok(self.cli(repo, "report", "import", tid, "--file", str(repo / "report.md")))
            self.assertEqual(self.rows(repo)[tid]["phase"], "needs-verify")
            self.cli(repo, "verify", tid)
            self.assertEqual(self.rows(repo)[tid]["phase"], "in-review")
            ok(self.cli(repo, "task", "verdict", tid, "--verdict", "needs_changes", "--reviewer", "lead", "--note", "fix"))
            row = self.rows(repo)[tid]
            self.assertEqual(row["phase"], "needs_changes")
            self.assertIn("next prompt", row["next_action"])
            ok(run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"again\n"))
            self.assertEqual(self.rows(repo)[tid]["phase"], "prompt-ready")
            ok(self.cli(repo, "task", "verdict", tid, "--verdict", "accepted", "--reviewer", "lead", "--note", "by hand"))
            self.assertEqual(self.rows(repo)[tid]["phase"], "accepted")
            self.assertEqual(self.rows(repo, "--open"), {})
            self.assertIn("No open tasks.", ok(self.cli(repo, "task", "list", "--open")))

    def test_text_board_shows_phase_base_branch_and_next_action(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo, "Board title")
            text = ok(self.cli(repo, "task", "list"))
            self.assertIn(tid, text)
            self.assertIn("no-prompt", text)
            self.assertIn("branch=main", text)
            self.assertIn("Board title", text)
            self.assertIn("next: orchestrator: record the prompt", text)

    def test_two_open_tasks_on_one_branch_are_flagged_until_one_closes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            first = self.new_task(repo, "one")
            second = self.new_task(repo, "two")
            rows = self.rows(repo)
            self.assertEqual(rows[first]["shares_branch_with"], [second])
            result = self.cli(repo, "task", "list")
            self.assertIn("are open on the same branch", result.stderr.decode())
            self.assertIn("worktree", result.stderr.decode())
            ok(self.cli(repo, "task", "verdict", first, "--verdict", "rejected", "--reviewer", "lead"))
            self.assertEqual(self.rows(repo)[second]["shares_branch_with"], [])
            self.assertNotIn("same branch", self.cli(repo, "task", "list").stderr.decode())

    def test_dispatch_warns_when_commits_landed_after_the_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            ok(run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"p\n"))
            current = self.cli(repo, "task", "dispatch", tid, "--state", "prepared", "--prompt", "1")
            self.assertNotIn("baseline", current.stderr.decode())
            commit(repo, "late.txt", "late\n")
            stale = self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1")
            self.assertEqual(stale.returncode, 0)
            text = stale.stderr.decode()
            self.assertIn("1 commit(s) later", text)
            self.assertIn(f"snapshot --task {tid} --label baseline", text)
            as_json = json.loads(ok(self.cli(repo, "task", "dispatch", tid, "--state", "prepared", "--prompt", "1", "--json")))
            self.assertTrue(any("baseline" in w for w in as_json["warnings"]))
            ok(self.cli(repo, "snapshot", "--task", tid, "--label", "baseline"))
            self.assertNotIn("baseline", self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1").stderr.decode())
            commit(repo, "later.txt", "later\n")
            acked = self.cli(repo, "task", "dispatch", tid, "--state", "acknowledged", "--prompt", "1")
            self.assertNotIn("baseline", acked.stderr.decode())

    def test_verify_says_which_unreported_files_came_from_commits_after_the_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            commit(repo, "early.txt", "from an earlier round\n")
            ok(self.cli(repo, "snapshot", "--task", tid, "--label", "end"))
            (repo / "report.md").write_text(REPORT, encoding="utf-8")
            ok(self.cli(repo, "report", "import", tid, "--file", str(repo / "report.md")))
            result = self.cli(repo, "verify", tid, "--json")
            res = json.loads(result.stdout.decode("utf-8"))
            self.assertIn("early.txt", res["unreported_changes"])
            self.assertEqual(res["unreported_from_commits"], ["early.txt"])
            self.assertTrue(any("baseline is stale" in w for w in res["warnings"]))
            text = ok(self.cli(repo, "verify", tid))
            self.assertIn("changed by commits after the baseline", text)


if __name__ == "__main__":
    unittest.main()
