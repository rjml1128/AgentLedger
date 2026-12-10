from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tests.test_verify import GIT, _setup_task, init_repo, run_cli

PASS_ARGV = [sys.executable, "-c", "pass"]
FAIL_ARGV = [sys.executable, "-c", "import sys; sys.exit(3)"]


def cmd(argv: list[str]) -> str:
    return " ".join(argv)


@unittest.skipUnless(GIT, "Git is required")
class VerifyCommandClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "repo")
        self.store = Path(self._tmp.name) / "store"
        _setup_task(self.repo, self.store, allowed=["allowed_dir/"])

    def make_run(self, argv: list[str], actor: str = "worker-1") -> int:
        res = run_cli(["run", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store), "--actor", actor, "--json", "--", *argv])
        return res.returncode

    def write_b(self, text: str = "b = 1\n") -> None:
        (self.repo / "allowed_dir" / "b.py").write_text(text, encoding="utf-8")

    def finish(self, test_lines: list[str], *, no_hash: bool = False, extra: str = "") -> dict[str, Any]:
        report = "## Files changed\n- created: allowed_dir/b.py\n## Tests\n" + "".join(f"- {line}\n" for line in test_lines) + extra
        rep_file = self.store.parent / "report.md"
        rep_file.write_text(report, encoding="utf-8")
        base = ["--repo", str(self.repo), "--store", str(self.store)]
        self.assertEqual(run_cli(["report", "import", "TASK-0001", *base, "--file", str(rep_file), "--executor", "worker-1"]).returncode, 0)
        end = ["snapshot", *base, "--task", "TASK-0001", "--label", "end"]
        if no_hash:
            end.append("--no-hash")
        self.assertEqual(run_cli(end).returncode, 0)
        res = run_cli(["verify", "TASK-0001", *base, "--json"])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        return json.loads(res.stdout.decode("utf-8"))

    def test_fresh_passing_run_is_corroborated_and_keeps_the_ceiling(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish([f"`{cmd(PASS_ARGV)}` => OK [run-0001]"])
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
        self.assertEqual([e["status"] for e in data["command_claim_evaluations"]], ["corroborated"])
        self.assertEqual(data["counts"]["command_claims_corroborated"], 1)
        self.assertEqual(data["counts"]["unverified_non_file_claims"], 0)
        self.assertEqual(data["unverified_claims"], [])

    def test_program_may_be_written_without_its_directory(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        short = os.path.basename(sys.executable)
        data = self.finish([f"{short} -c pass => OK [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "corroborated")

    def test_run_before_the_last_change_is_stale(self) -> None:
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        self.write_b()
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "corroborated_stale")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
        self.assertTrue(any("run-0001" in r for r in data["reasons"]), data["reasons"])

    def test_end_snapshot_without_hashes_cannot_confirm_freshness(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0001]"], no_hash=True)
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "corroborated_freshness_unknown")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")

    def test_success_claim_for_a_failed_run_is_contradicted(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(FAIL_ARGV), 3)
        data = self.finish([f"{cmd(FAIL_ARGV)} => OK [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "contradicted")
        self.assertEqual(data["mechanical_ceiling"], "needs_changes")
        self.assertEqual(data["counts"]["command_claims_contradicted"], 1)

    def test_honest_report_of_a_failed_run_is_corroborated(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(FAIL_ARGV), 3)
        data = self.finish([f"{cmd(FAIL_ARGV)} => exit 3 [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "corroborated")
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")

    def test_wrong_exit_code_in_the_claim_is_contradicted(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish([f"{cmd(PASS_ARGV)} => exit 1 [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "contradicted")
        self.assertEqual(data["counts"]["command_claims_format_mismatch"], 0)
        self.assertEqual(data["mechanical_ceiling"], "needs_changes")

    def test_citing_a_run_of_a_different_command_is_contradicted(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish(["python -m unittest discover -s tests => OK [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "contradicted")
        self.assertIn("does not start with the command", data["command_claim_evaluations"][0]["detail"])
        self.assertEqual(data["counts"]["command_claims_format_mismatch"], 1)
        self.assertTrue(any("wrong format (run-0001)" in r for r in data["reasons"]))
        self.assertEqual(data["mechanical_ceiling"], "needs_changes")

    def test_citing_a_run_that_does_not_exist_is_contradicted(self) -> None:
        self.write_b()
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0099]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "contradicted")
        self.assertIn("not found", data["command_claim_evaluations"][0]["detail"])
        self.assertEqual(data["mechanical_ceiling"], "needs_changes")

    def test_claims_without_a_run_id_stay_unverified(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0001]", "echo hi => exit 0"])
        self.assertEqual(len(data["command_claim_evaluations"]), 1)
        self.assertEqual([c["claim"] for c in data["unverified_claims"]], ["- echo hi => exit 0"])
        self.assertEqual(data["unverified_claims"][0]["status"], "unverified: no captured evidence")
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
        self.assertEqual(data["counts"]["command_claims_unrecorded"], 1)

    def test_invented_test_claims_without_a_run_id_cap_the_ceiling(self) -> None:
        # AL-FIX-002: a task without required checks and a report that only claims passing tests used to reach the top ceiling.
        self.write_b()
        data = self.finish(["cargo test --workspace => exit 0", "All 212 tests passed."])
        self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
        self.assertEqual(data["counts"]["command_claims_unrecorded"], 2)
        self.assertTrue(any("cite no recorded run" in reason for reason in data["reasons"]))

    def test_none_under_tests_and_claims_in_other_sections_do_not_cap_the_ceiling(self) -> None:
        self.write_b()
        data = self.finish(["None"], extra="## Not verified / not done\n- CI on other operating systems was not run locally.\n")
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
        self.assertEqual(data["counts"]["command_claims_unrecorded"], 0)
        self.assertGreaterEqual(data["counts"]["unverified_non_file_claims"], 1)

    def test_quotes_around_an_argument_do_not_matter(self) -> None:
        argv = [sys.executable, "-c", "pass # two words"]
        self.write_b()
        self.assertEqual(self.make_run(argv), 0)
        data = self.finish([f'{sys.executable} -c "pass # two words" => exit 0 [run-0001]'])
        self.assertEqual([e["status"] for e in data["command_claim_evaluations"]], ["corroborated"])
        self.assertEqual(data["counts"]["command_claims_contradicted"], 0)
        self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")

    def test_single_quotes_and_a_quoted_command_with_a_wrong_exit_code_are_still_checked(self) -> None:
        argv = [sys.executable, "-c", "pass # two words"]
        self.write_b()
        self.assertEqual(self.make_run(argv), 0)
        data = self.finish([f"{sys.executable} -c 'pass # two words' => exit 1 [run-0001]"])
        self.assertEqual(data["command_claim_evaluations"][0]["status"], "contradicted")
        self.assertIn("claim says exit 1", data["command_claim_evaluations"][0]["detail"])

    def test_a_different_argument_is_still_contradicted_and_the_message_says_how_to_fix_the_line(self) -> None:
        argv = [sys.executable, "-c", "pass # two words"]
        self.write_b()
        self.assertEqual(self.make_run(argv), 0)
        data = self.finish([f'{sys.executable} -c "pass # other words" => exit 0 [run-0001]'])
        evaluation = data["command_claim_evaluations"][0]
        self.assertEqual(evaluation["status"], "contradicted")
        self.assertIn("does not start with the command", evaluation["detail"])
        self.assertIn("one command per line", evaluation["detail"])

    def test_one_line_may_cite_several_runs(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        self.assertEqual(self.make_run(PASS_ARGV, actor="technical-lead"), 0)
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0001] [run-0002]"])
        self.assertEqual([e["run_id"] for e in data["command_claim_evaluations"]], ["run-0001", "run-0002"])
        self.assertEqual([e["status"] for e in data["command_claim_evaluations"]], ["corroborated", "corroborated"])

    def test_markdown_lists_command_claims(self) -> None:
        self.write_b()
        self.assertEqual(self.make_run(PASS_ARGV), 0)
        data = self.finish([f"{cmd(PASS_ARGV)} => OK [run-0001]"])
        text = Path(data["md_file"]).read_text(encoding="utf-8")
        self.assertIn("## Command Claims With Recorded Runs [derived]", text)
        self.assertIn("run-0001", text)


if __name__ == "__main__":
    unittest.main()
