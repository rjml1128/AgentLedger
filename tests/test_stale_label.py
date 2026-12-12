"""AL-FEAT-014: runs recorded under an earlier prompt are not called stale, and a prompt is labelled by its first line."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from agentledger.handoff import _prompt_label
from tests.test_verify import GIT, init_repo, run_cli

PASS_ARGV = [sys.executable, "-c", "pass"]


class PromptLabelTests(unittest.TestCase):
    def test_the_first_non_empty_line_is_the_label_even_when_a_heading_comes_later(self) -> None:
        self.assertEqual(_prompt_label("\n\nRFA-C0117-D: Build dependencies without debug info\n\n## AgentLedger\nbody\n"), "RFA-C0117-D: Build dependencies without debug info")
        self.assertEqual(_prompt_label("TASK AL-FEAT-011 - lessons\n# Heading later\n"), "TASK AL-FEAT-011 - lessons")

    def test_heading_marks_and_emphasis_are_removed_and_long_labels_are_cut(self) -> None:
        self.assertEqual(_prompt_label("## **Fix the panel**\nbody"), "Fix the panel")
        self.assertEqual(_prompt_label("   \n  \n"), "(empty)")
        self.assertTrue(_prompt_label("x" * 300).endswith("..."))


@unittest.skipUnless(GIT, "Git is required")
class StaleRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        self.store = Path(self._tmp.name) / "store"
        self.base = ["--repo", str(self.repo), "--store", str(self.store)]
        self.ok(["task", "new", *self.base, "--title", "T", "--objective", "O", "--allowed", "allowed_dir/"])

    def ok(self, args: list[str]) -> str:
        res = run_cli(args)
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        return res.stdout.decode("utf-8")

    def run_pass(self) -> None:
        self.ok(["run", "TASK-0001", *self.base, "--actor", "worker-1", "--", *PASS_ARGV])

    def prompt(self, number: int) -> None:
        path = Path(self._tmp.name) / f"prompt{number}.md"
        path.write_bytes(f"Prompt number {number}\n".encode("utf-8"))
        self.ok(["task", "prompt", "TASK-0001", *self.base, "--file", str(path), "--actor", "owner"])

    def runs(self) -> list[dict]:
        return json.loads(self.ok(["task", "show", "TASK-0001", *self.base, "--workspace", "--json"]))["runs"]

    def test_only_runs_under_the_latest_prompt_are_compared_with_the_workspace(self) -> None:
        self.run_pass()
        self.prompt(1)
        self.run_pass()
        self.prompt(2)
        self.run_pass()
        (self.repo / "allowed_dir" / "a.py").write_bytes(b"a = 2\n")
        runs = self.runs()
        self.assertEqual([r["after_prompt"] for r in runs], [None, 1, 2])
        self.assertEqual([r["freshness"] for r in runs], ["changed", "earlier_prompt", "changed"])
        text = self.ok(["task", "show", "TASK-0001", *self.base, "--workspace"])
        self.assertEqual(text.count("recorded under an earlier prompt: not compared with the workspace"), 1)
        self.assertEqual(text.count("workspace CHANGED since this run"), 2)

    def test_a_single_prompt_behaves_as_before(self) -> None:
        self.prompt(1)
        self.run_pass()
        self.assertEqual([r["freshness"] for r in self.runs()], ["unchanged"])
        (self.repo / "allowed_dir" / "a.py").write_bytes(b"a = 3\n")
        self.assertEqual([r["freshness"] for r in self.runs()], ["changed"])


if __name__ == "__main__":
    unittest.main()
