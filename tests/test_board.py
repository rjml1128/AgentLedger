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

    def start_work(self, repo: Path, tid: str) -> None:
        ok(run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"work\n"))
        ok(self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1", "--executor", "codex"))

    def test_two_tasks_in_flight_on_one_branch_are_flagged_until_one_is_done(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            first = self.new_task(repo, "one")
            second = self.new_task(repo, "two")
            self.assertEqual(self.rows(repo)[first]["shares_branch_with"], [])
            self.assertNotIn("same branch", self.cli(repo, "task", "list").stderr.decode())
            self.start_work(repo, first)
            self.assertEqual(self.rows(repo)[first]["shares_branch_with"], [])
            self.start_work(repo, second)
            rows = self.rows(repo)
            self.assertEqual(rows[first]["shares_branch_with"], [second])
            result = self.cli(repo, "task", "list")
            self.assertIn("in flight on the same branch", result.stderr.decode())
            self.assertIn("worktree", result.stderr.decode())
            ok(self.cli(repo, "task", "verdict", first, "--verdict", "rejected", "--reviewer", "lead"))
            self.assertEqual(self.rows(repo)[second]["shares_branch_with"], [])
            self.assertNotIn("same branch", self.cli(repo, "task", "list").stderr.decode())

    def test_end_snapshot_without_a_report_reads_report_pending(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            self.start_work(repo, tid)
            self.assertEqual(self.rows(repo)[tid]["phase"], "with-executor")
            ok(self.cli(repo, "snapshot", "--task", tid, "--label", "end"))
            row = self.rows(repo)[tid]
            self.assertEqual(row["phase"], "report-pending")
            self.assertIn("import the report", row["next_action"])
            (repo / "report.md").write_text(REPORT, encoding="utf-8")
            ok(self.cli(repo, "report", "import", tid, "--file", str(repo / "report.md")))
            self.assertEqual(self.rows(repo)[tid]["phase"], "needs-verify")

    def test_close_marks_merged_superseded_and_abandoned_and_a_new_prompt_reopens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            old, new, stray = self.new_task(repo, "old"), self.new_task(repo, "new"), self.new_task(repo, "stray")
            ok(self.cli(repo, "task", "close", old, "--as", "superseded", "--by", new))
            row = self.rows(repo)[old]
            self.assertEqual(row["phase"], "superseded")
            self.assertEqual(row["closure"]["by_task"], new)
            self.assertIn(f"by {new}", row["next_action"])
            ok(self.cli(repo, "task", "close", stray, "--as", "abandoned", "--note", "created by mistake"))
            self.assertEqual(self.rows(repo)[stray]["phase"], "abandoned")
            self.start_work(repo, new)
            ok(self.cli(repo, "task", "verdict", new, "--verdict", "accepted", "--reviewer", "lead", "--note", "by hand"))
            merged = self.cli(repo, "task", "close", new, "--as", "merged", "--commit", "ABCDEF1234567", "--actor", "owner")
            self.assertEqual(merged.returncode, 0, merged.stderr.decode())
            self.assertNotIn("no actor given", merged.stderr.decode())
            self.assertIn("was not found in this repository", merged.stderr.decode())
            row = self.rows(repo)[new]
            self.assertEqual(row["phase"], "merged")
            self.assertEqual(row["closure"]["commit"], "abcdef1234567")
            self.assertIn("commit abcdef1", row["next_action"])
            self.assertEqual(self.rows(repo, "--open"), {})
            shown = ok(self.cli(repo, "task", "show", new))
            self.assertIn("Closure [reported]: merged, commit abcdef1234567", shown)
            ok(run_cli(["task", "prompt", new, "--stdin", "--repo", str(repo)], stdin_bytes=b"more\n"))
            self.assertEqual(self.rows(repo)[new]["phase"], "prompt-ready")
            self.assertIn(new, self.rows(repo, "--open"))

    def test_handoff_says_a_closed_task_is_closed_until_a_prompt_reopens_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            ok(self.cli(repo, "task", "close", tid, "--as", "abandoned", "--note", "created by mistake"))
            text = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("The task is closed as abandoned", text)
            self.assertIn("created by mistake", text)
            ok(run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"again\n"))
            reopened = ok(self.cli(repo, "task", "handoff", tid))
            self.assertNotIn("The task is closed as", reopened)
            self.assertIn("is recorded but not dispatched", reopened)

    def test_close_checks_its_arguments_and_warns_about_merged_without_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid, other = self.new_task(repo), self.new_task(repo)
            for args in (
                ("--as", "abandoned"),
                ("--as", "merged", "--commit", "not-a-hash"),
                ("--as", "superseded", "--commit", "abcdef1"),
                ("--as", "merged", "--by", other),
                ("--as", "superseded", "--by", tid),
                ("--as", "superseded", "--by", "TASK-0999"),
            ):
                result = self.cli(repo, "task", "close", tid, *args)
                self.assertNotEqual(result.returncode, 0, args)
                self.assertIn("nothing was stored", result.stderr.decode(), args)
            self.assertEqual(self.rows(repo)[tid]["phase"], "no-prompt")
            result = self.cli(repo, "task", "close", tid, "--as", "merged")
            self.assertEqual(result.returncode, 0)
            self.assertIn("no accepted verdict", result.stderr.decode())

    def test_new_task_warns_when_the_working_tree_is_dirty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            clean = self.cli(repo, "task", "new", "--title", "t", "--objective", "o")
            self.assertNotIn("uncommitted", clean.stderr.decode())
            (repo / "half_done.txt").write_text("x\n", encoding="utf-8")
            dirty = self.cli(repo, "task", "new", "--title", "t2", "--objective", "o")
            self.assertEqual(dirty.returncode, 0)
            self.assertIn("1 uncommitted change(s)", dirty.stderr.decode())
            self.assertIn("next prompt of that earlier task", dirty.stderr.decode())

    def test_file_already_modified_at_baseline_and_unchanged_is_unverifiable_not_contradicted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            (repo / "allowed_dir").mkdir(exist_ok=True)
            (repo / "allowed_dir" / "a.py").write_text("earlier round\n", encoding="utf-8")
            tid = self.new_task(repo)
            ok(self.cli(repo, "snapshot", "--task", tid, "--label", "end"))
            (repo / "report.md").write_text(REPORT, encoding="utf-8")
            ok(self.cli(repo, "report", "import", tid, "--file", str(repo / "report.md")))
            res = json.loads(ok(self.cli(repo, "verify", tid, "--json")))
            self.assertEqual(res["counts"]["contradicted"], 0)
            self.assertEqual(res["counts"]["unverifiable"], 1)
            self.assertEqual(res["mechanical_ceiling"], "no_objections_with_unknowns")
            self.assertTrue(any("already modified (uncommitted) at the baseline" in r and "allowed_dir/a.py" in r for r in res["reasons"]))
            claim = res["claim_evaluations"][0]
            self.assertEqual(claim["classification"], "unchanged_already_modified")
            self.assertIn("did not change it", claim["reason"])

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
