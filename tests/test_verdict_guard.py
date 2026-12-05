"""AL-FEAT-004: a verdict warns when the ledger lacks what a reviewer should have seen; --strict refuses."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


class VerdictGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None):
        argv = list(args)
        if argv[0] == "task":
            argv = [argv[0], argv[1], *argv[2:], "--repo", str(repo)]
        else:
            argv = [*argv, "--repo", str(repo)]
        return run_cli(argv, stdin_bytes=stdin) if stdin is not None else run_cli(argv)

    def ok(self, repo: Path, *args: str, stdin: bytes | None = None) -> str:
        result = self.cli(repo, *args, stdin=stdin)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout.decode("utf-8")

    def start(self, tmp: str) -> Path:
        repo = init_repo(Path(tmp) / "repo")
        self.ok(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "allowed_dir")
        return repo

    def add_prompt_and_report(self, tmp: str, repo: Path) -> None:
        prompt = Path(tmp) / "p.md"
        prompt.write_text("do it\n", encoding="utf-8")
        self.ok(repo, "task", "prompt", "TASK-0001", "--file", str(prompt))
        report = Path(tmp) / "r.md"
        report.write_text("## Files changed\n- modified: allowed_dir/a.py\n", encoding="utf-8")
        self.ok(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")

    def verdict(self, repo: Path, verdict: str, *extra: str):
        return self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", verdict, "--reviewer", "lead", *extra)

    def test_a_verdict_on_a_bare_task_is_recorded_with_warnings_for_the_missing_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            result = self.verdict(repo, "accepted")
            self.assertEqual(result.returncode, 0)
            err = result.stderr.decode(errors="replace")
            self.assertIn("warning: no prompt is recorded", err)
            self.assertIn("warning: no executor report is imported", err)
            self.assertIn("Verdict [reported]: accepted by lead", self.ok(repo, "task", "show", "TASK-0001"))

    def test_strict_refuses_and_records_nothing_while_evidence_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            self.add_prompt_and_report(tmp, repo)
            refused = self.verdict(repo, "accepted", "--strict")
            self.assertNotEqual(refused.returncode, 0)
            err = refused.stderr.decode(errors="replace")
            self.assertIn("not recorded (--strict)", err)
            self.assertIn("has not been verified", err)
            self.assertIn("no diff has been captured", err)
            self.assertNotIn("Verdict [reported]", self.ok(repo, "task", "show", "TASK-0001"))

    def test_a_complete_ledger_gives_no_warnings_and_passes_strict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            self.add_prompt_and_report(tmp, repo)
            self.ok(repo, "verify", "TASK-0001")
            self.ok(repo, "diff", "TASK-0001")
            result = self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "accepted", "--reviewer", "lead", "--note", "checked by hand", "--strict", "--json")
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            self.assertEqual(json.loads(result.stdout.decode("utf-8"))["warnings"], [])
            self.assertEqual(result.stderr.decode(errors="replace").count("warning:"), 0)

    def test_a_rejection_without_a_review_note_since_the_latest_report_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            self.add_prompt_and_report(tmp, repo)
            self.ok(repo, "verify", "TASK-0001")
            self.ok(repo, "diff", "TASK-0001")
            self.ok(repo, "task", "note", "TASK-0001", "--kind", "review", "--stdin", stdin=b"an older review\n")
            report = Path(tmp) / "r2.md"
            report.write_text("## Files changed\n- modified: allowed_dir/a.py\n", encoding="utf-8")
            self.ok(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            self.ok(repo, "verify", "TASK-0001")
            self.ok(repo, "diff", "TASK-0001")
            stale = self.verdict(repo, "needs_changes")
            self.assertIn("no review note was recorded since the latest report", stale.stderr.decode(errors="replace"))
            self.ok(repo, "task", "note", "TASK-0001", "--kind", "review", "--stdin", stdin=b"why it is not accepted\n")
            fresh = self.verdict(repo, "needs_changes")
            self.assertNotIn("review note", fresh.stderr.decode(errors="replace"))
            accepted = self.verdict(repo, "accepted")  # an acceptance does not need a review note
            self.assertNotIn("review note", accepted.stderr.decode(errors="replace"))

    def test_a_new_report_makes_the_earlier_verification_and_diff_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            self.add_prompt_and_report(tmp, repo)
            self.ok(repo, "verify", "TASK-0001")
            self.ok(repo, "diff", "TASK-0001")
            report = Path(tmp) / "r2.md"
            report.write_text("## Files changed\n- modified: allowed_dir/a.py\n", encoding="utf-8")
            self.ok(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            err = self.verdict(repo, "accepted").stderr.decode(errors="replace")
            self.assertIn("the latest report has not been verified", err)
            self.assertIn("no diff has been captured since the latest report", err)


if __name__ == "__main__":
    unittest.main()
