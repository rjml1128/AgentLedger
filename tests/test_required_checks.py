"""AL-CMD-003: required checks declared at task creation and judged by recorded runs."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tests.test_verify import GIT, init_repo, run_cli

PASS_ARGV = [sys.executable, "-c", "pass"]
FAIL_ARGV = [sys.executable, "-c", "import sys; sys.exit(3)"]
SHORT_PROGRAM = os.path.basename(sys.executable)
PASS_CHECK = f"{SHORT_PROGRAM} -c pass"
FAIL_CHECK = f"{SHORT_PROGRAM} -c import sys; sys.exit(3)"


@unittest.skipUnless(GIT, "Git is required")
class RequiredCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        self.store = Path(self._tmp.name) / "store"
        self.base = ["--repo", str(self.repo), "--store", str(self.store)]

    def new_task(self, *checks: str) -> None:
        args = ["task", "new", *self.base, "--title", "Checks", "--objective", "Test", "--allowed", "allowed_dir/"]
        for check in checks:
            args.extend(["--check", check])
        res = run_cli(args)
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))

    def make_run(self, argv: list[str], actor: str = "worker-1") -> int:
        return run_cli(["run", "TASK-0001", *self.base, "--actor", actor, "--json", "--", *argv]).returncode

    def finish(self, *, no_hash: bool = False) -> dict[str, Any]:
        rep_file = self.store.parent / "report.md"
        rep_file.write_text("## Files changed\n- created: allowed_dir/b.py\n", encoding="utf-8")
        self.assertEqual(run_cli(["report", "import", "TASK-0001", *self.base, "--file", str(rep_file), "--executor", "worker-1"]).returncode, 0)
        end = ["snapshot", *self.base, "--task", "TASK-0001", "--label", "end"]
        if no_hash:
            end.append("--no-hash")
        self.assertEqual(run_cli(end).returncode, 0)
        res = run_cli(["verify", "TASK-0001", *self.base, "--json"])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        return json.loads(res.stdout.decode("utf-8"))

    def write_b(self) -> None:
        (self.repo / "allowed_dir" / "b.py").write_text("b = 1\n", encoding="utf-8")

    def test_check_with_a_passing_run_on_the_final_state_is_met(self) -> None:
        self.new_task(PASS_CHECK)
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish()
        self.assertEqual([e["status"] for e in data["required_checks"]], ["met"])
        self.assertEqual(data["required_checks"][0]["run_id"], "run-0001")
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
        self.assertEqual(data["counts"]["checks_met"], 1)
        self.assertEqual(data["counts"]["checks_missing"], 0)

    def test_check_written_with_the_full_program_path_and_extra_spaces_matches(self) -> None:
        self.new_task("  " + " ".join(PASS_ARGV).replace(" -c", "   -c"))
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        self.assertEqual(self.finish()["required_checks"][0]["status"], "met")

    def test_check_without_any_run_is_missing_and_caps_the_ceiling(self) -> None:
        self.new_task(PASS_CHECK)
        self.write_b()
        data = self.finish()
        self.assertEqual(data["required_checks"][0]["status"], "missing")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
        self.assertEqual(data["counts"]["checks_missing"], 1)
        self.assertTrue(any(PASS_CHECK in reason for reason in data["reasons"]), data["reasons"])

    def test_run_before_the_last_change_is_stale(self) -> None:
        self.new_task(PASS_CHECK)
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        self.write_b()
        data = self.finish()
        self.assertEqual(data["required_checks"][0]["status"], "stale")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
        self.assertEqual(data["counts"]["checks_stale_or_unknown"], 1)

    def test_end_snapshot_without_hashes_cannot_confirm_freshness(self) -> None:
        self.new_task(PASS_CHECK)
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish(no_hash=True)
        self.assertEqual(data["required_checks"][0]["status"], "freshness_unknown")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")

    def test_failed_run_lowers_the_ceiling_to_needs_changes(self) -> None:
        self.new_task(FAIL_CHECK)
        self.write_b()
        self.assertEqual(self.make_run(FAIL_ARGV), 3)
        data = self.finish()
        self.assertEqual(data["required_checks"][0]["status"], "failed")
        self.assertEqual(data["mechanical_ceiling"], "needs_changes")
        self.assertEqual(data["counts"]["checks_failed"], 1)

    def test_the_latest_run_decides_and_any_actor_counts(self) -> None:
        self.new_task(PASS_CHECK)
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV, actor="worker-1"), 0)
        # A later run of a different command does not change the verdict on this check.
        self.assertEqual(self.make_run(FAIL_ARGV, actor="worker-1"), 3)
        self.assertEqual(self.make_run(PASS_ARGV, actor="technical-lead"), 0)
        data = self.finish()
        entry = data["required_checks"][0]
        self.assertEqual((entry["status"], entry["run_id"], entry["actor"]), ("met", "run-0003", "technical-lead"))

    def test_a_later_failing_rerun_overrides_an_earlier_pass(self) -> None:
        flaky = [sys.executable, "-c", "import os,sys; sys.exit(0 if not os.path.exists('flag.txt') else 1)"]
        self.new_task(f"{SHORT_PROGRAM} -c import os,sys; sys.exit(0 if not os.path.exists('flag.txt') else 1)")
        self.write_b()
        self.assertEqual(self.make_run(flaky), 0)
        (self.repo / "flag.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.make_run(flaky), 1)
        (self.repo / "flag.txt").unlink()
        data = self.finish()
        self.assertEqual(data["required_checks"][0]["status"], "failed")
        self.assertEqual(data["required_checks"][0]["run_id"], "run-0002")

    def test_a_run_with_different_arguments_is_not_the_check(self) -> None:
        self.new_task(PASS_CHECK)
        self.write_b()
        self.assertEqual(self.make_run([sys.executable, "-c", "pass  # different"]), 0)
        self.assertEqual(self.finish()["required_checks"][0]["status"], "missing")

    def test_tasks_without_checks_behave_as_before(self) -> None:
        self.new_task()
        self.write_b()
        data = self.finish()
        self.assertEqual(data["required_checks"], [])
        self.assertNotIn("checks_met", data["counts"])
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")

    def test_checks_are_listed_by_task_show_and_in_the_verification_text(self) -> None:
        self.new_task(PASS_CHECK, "git status")
        self.write_b()
        shown = run_cli(["task", "show", "TASK-0001", *self.base]).stdout.decode("utf-8")
        self.assertIn(f"Required checks [reported]: {PASS_CHECK}; git status", shown)
        data = self.finish()
        self.assertEqual(sorted(e["status"] for e in data["required_checks"]), ["missing", "missing"])
        text = Path(data["md_file"]).read_text(encoding="utf-8")
        self.assertIn("## Required Checks [derived]", text)
        self.assertIn("**missing**", text)

    def test_empty_and_too_many_checks_are_rejected(self) -> None:
        args = ["task", "new", *self.base, "--title", "T", "--objective", "O"]
        self.assertNotEqual(run_cli([*args, "--check", "   "]).returncode, 0)
        many: list[str] = []
        for index in range(21):
            many.extend(["--check", f"cmd {index}"])
        self.assertNotEqual(run_cli([*args, *many]).returncode, 0)


if __name__ == "__main__":
    unittest.main()
