"""AL-UX-002: `task show --workspace` compares each recorded run with the current workspace."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from agentledger.runs import run_freshness
from tests.test_verify import GIT, init_repo, run_cli

PASS_ARGV = [sys.executable, "-c", "pass"]


@unittest.skipUnless(GIT, "Git is required")
class RunFreshnessTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        self.store = Path(self._tmp.name) / "store"
        self.base = ["--repo", str(self.repo), "--store", str(self.store)]
        res = run_cli(["task", "new", *self.base, "--title", "T", "--objective", "O", "--allowed", "allowed_dir/"])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))

    def record_run(self) -> None:
        res = run_cli(["run", "TASK-0001", *self.base, "--actor", "worker-1", "--", *PASS_ARGV])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))

    def show(self, *extra: str) -> str:
        res = run_cli(["task", "show", "TASK-0001", *self.base, *extra])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        return res.stdout.decode("utf-8")

    def freshness(self) -> str:
        data = json.loads(self.show("--workspace", "--json"))
        return data["runs"][-1]["freshness"]

    def test_unchanged_workspace_after_the_run(self) -> None:
        self.record_run()
        self.assertEqual(self.freshness(), "unchanged")
        self.assertIn("[workspace unchanged since this run]", self.show("--workspace"))

    def test_editing_a_tracked_file_after_the_run_makes_it_changed(self) -> None:
        self.record_run()
        (self.repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
        self.assertEqual(self.freshness(), "changed")
        self.assertIn("CHANGED since this run", self.show("--workspace"))

    def test_a_new_untracked_file_after_the_run_makes_it_changed(self) -> None:
        self.record_run()
        (self.repo / "allowed_dir" / "new.py").write_text("n = 1\n", encoding="utf-8")
        self.assertEqual(self.freshness(), "changed")

    def test_reverting_the_edit_makes_it_unchanged_again(self) -> None:
        self.record_run()
        target = self.repo / "allowed_dir" / "a.py"
        original = target.read_text(encoding="utf-8")
        target.write_text("a = 2\n", encoding="utf-8")
        self.assertEqual(self.freshness(), "changed")
        target.write_text(original, encoding="utf-8")
        self.assertEqual(self.freshness(), "unchanged")

    def test_each_run_is_judged_separately(self) -> None:
        self.record_run()
        (self.repo / "allowed_dir" / "new.py").write_text("n = 1\n", encoding="utf-8")
        self.record_run()
        runs = json.loads(self.show("--workspace", "--json"))["runs"]
        self.assertEqual([r["freshness"] for r in runs], ["changed", "unchanged"])

    def test_without_the_flag_nothing_is_compared_and_a_hint_is_printed(self) -> None:
        self.record_run()
        (self.repo / "allowed_dir" / "new.py").write_text("n = 1\n", encoding="utf-8")
        text = self.show()
        self.assertNotIn("CHANGED", text)
        self.assertIn("--workspace", text)
        self.assertNotIn("freshness", json.loads(self.show("--json"))["runs"][0])

    def test_the_flag_never_writes_to_the_store(self) -> None:
        self.record_run()
        events = self.store / "tasks" / "TASK-0001" / "events.jsonl"
        before = events.read_bytes()
        self.show("--workspace")
        self.assertEqual(events.read_bytes(), before)

    def test_no_runs_means_no_hint_and_no_error(self) -> None:
        text = self.show("--workspace")
        self.assertIn("Command runs [observed]: 0", text)
        self.assertNotIn("not checked", text)

    def test_unknown_when_a_digest_is_missing_or_partial(self) -> None:
        current = {"digest": "d1", "partial": False}
        self.assertEqual(run_freshness({"workspace_after_digest": "d1"}, current), "unchanged")
        self.assertEqual(run_freshness({"workspace_after_digest": "d2"}, current), "changed")
        self.assertEqual(run_freshness({}, current), "unknown")
        self.assertEqual(run_freshness({"workspace_after_digest": "d1", "workspace_after_partial": True}, current), "unknown")
        self.assertEqual(run_freshness({"workspace_after_digest": "d1"}, {"digest": "d1", "partial": True}), "unknown")


if __name__ == "__main__":
    unittest.main()