"""AL-FIX-004: report check, names behind verify's counts, dispatch and verdict warnings, pnpm hint."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.runs import start_error_message
from agentledger.verify import check_report_text
from tests.test_store import run_cli
from tests.test_verify import init_repo

GOOD = "## Files changed\n- modified: src/a.py (why)\n- created: src/b.py\n\n## Commands run\n- python -m unittest => OK [run-0001]\n"
BAD = "## Changes\n- src/a.py: fixed the thing\n\n## Tests\n- python -m unittest => OK\n"
BAD_LINES = "## Files changed\n- src/a.py: fixed the thing\n- modified: src/b.py\n"


class ReportCheckTests(unittest.TestCase):
    def test_a_well_formed_report_has_no_problems(self) -> None:
        res = check_report_text(GOOD)
        self.assertTrue(res["files_section_found"])
        self.assertEqual([f["path"] for f in res["claimed_files"]], ["src/a.py", "src/b.py"])
        self.assertEqual(res["run_ids"], ["run-0001"])
        self.assertEqual(res["problems"], [])

    def test_a_wrong_heading_and_uncited_test_line_are_reported_with_the_fix(self) -> None:
        res = check_report_text(BAD)
        self.assertFalse(res["files_section_found"])
        self.assertEqual(res["headings"], ["Changes", "Tests"])
        self.assertEqual(len(res["uncited_command_claims"]), 1)
        text = " ".join(res["problems"])
        self.assertIn('"Files changed"', text)
        self.assertIn("cite no run id", text)

    def test_a_colon_note_line_is_listed_as_ignored(self) -> None:
        res = check_report_text(BAD_LINES)
        self.assertEqual([f["path"] for f in res["claimed_files"]], ["src/b.py"])
        self.assertEqual(res["skipped_file_lines"], ["- src/a.py: fixed the thing"])
        self.assertTrue(any("not understood" in p for p in res["problems"]))

    def test_a_missing_cmd_shim_on_windows_says_to_use_shell(self) -> None:
        exc = FileNotFoundError(2, "The system cannot find the file specified")
        self.assertIn("--shell", start_error_message(exc, shell=False, os_name="nt"))
        self.assertNotIn("--shell", start_error_message(exc, shell=True, os_name="nt"))
        self.assertNotIn("--shell", start_error_message(exc, shell=False, os_name="posix"))


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def cli(self, repo: Path, *args: str):
        argv = list(args)
        if argv[0] == "task":
            argv = [argv[0], argv[1], *argv[2:], "--repo", str(repo)]
        else:
            argv = [*argv, "--repo", str(repo)]
        return run_cli(argv)

    def ok(self, repo: Path, *args: str) -> str:
        result = self.cli(repo, *args)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout.decode("utf-8")

    def test_report_check_needs_no_repository_and_signals_problems_by_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "good.md", Path(tmp) / "bad.md"
            good.write_text(GOOD, encoding="utf-8")
            bad.write_text(BAD, encoding="utf-8")
            res = run_cli(["report", "check", "--file", str(good)])
            self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
            self.assertIn("Files understood: 2", res.stdout.decode())
            res = run_cli(["report", "check", "--file", str(bad)])
            self.assertEqual(res.returncode, 1)
            self.assertIn("Files section found: NO", res.stdout.decode())

    def test_dispatch_without_a_prompt_number_warns_and_with_one_does_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            self.ok(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "src")
            res = self.cli(repo, "task", "dispatch", "TASK-0001", "--state", "attempted", "--executor", "codex")
            self.assertEqual(res.returncode, 0)
            self.assertIn("warning: no --prompt N was given", res.stderr.decode())
            self.assertIn("no prompt is recorded for this task yet", res.stderr.decode())
            prompt = Path(tmp) / "p.md"
            prompt.write_text("do it\n", encoding="utf-8")
            self.ok(repo, "task", "prompt", "TASK-0001", "--file", str(prompt))
            res = self.cli(repo, "task", "dispatch", "TASK-0001", "--state", "attempted", "--prompt", "1", "--executor", "codex")
            self.assertEqual(res.stderr.decode(), "")

    def test_verify_names_what_it_counted_and_accepting_against_a_weak_ceiling_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            self.ok(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "allowed_dir")
            (repo / "allowed_dir").mkdir(exist_ok=True)
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            (repo / "allowed_dir" / "b.py").write_text("b = 2\n", encoding="utf-8")
            self.ok(repo, "snapshot", "--task", "TASK-0001", "--label", "end")
            report = Path(tmp) / "r.md"
            report.write_text(BAD_LINES.replace("src/", "allowed_dir/"), encoding="utf-8")
            self.ok(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            out = self.ok(repo, "verify", "TASK-0001")
            self.assertIn("Changed files not named in the report:", out)
            self.assertIn("  - allowed_dir/a.py", out)
            self.assertIn("Lines in the Files section that were not understood:", out)
            self.assertIn("- allowed_dir/a.py: fixed the thing", out)
            self.assertNotIn("ceiling=no_mechanical_objections", out)
            self.assertIn("ceiling=no_objections_with_unknowns", out)
            res = self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "accepted", "--reviewer", "lead")
            self.assertNotIn("ceiling is", res.stderr.decode())
            report.write_text(BAD, encoding="utf-8")
            self.ok(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            self.assertIn("ceiling=unable_to_verify", self.ok(repo, "verify", "TASK-0001"))
            res = self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "accepted", "--reviewer", "lead")
            self.assertIn("the latest verification ceiling is unable_to_verify", res.stderr.decode())
            res = self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "accepted", "--reviewer", "lead", "--note", "checked by hand")
            self.assertNotIn("ceiling is", res.stderr.decode())
            res = self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "needs_changes", "--reviewer", "lead")
            self.assertNotIn("ceiling is", res.stderr.decode())


if __name__ == "__main__":
    unittest.main()
