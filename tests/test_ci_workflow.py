"""AL-CI-002 (changed 2026-12-02): the CI workflow has no path filters, because main requires its checks."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"


def trigger_block(text: str, trigger: str) -> str:
    match = re.search(rf"^  {trigger}:\n((?:    .*\n|\n)*)", text, re.MULTILINE)
    assert match, f"trigger {trigger} not found"
    return match.group(1)


class CiWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WORKFLOW.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_no_trigger_filters_by_path(self) -> None:
        # The ruleset on main requires these checks; a path filter would leave a documentation-only pull request unmergeable.
        for trigger in ("pull_request", "push"):
            block = trigger_block(self.text, trigger)
            self.assertNotIn("paths-ignore", block, trigger)
            self.assertNotRegex(block, r"(?m)^    paths:", trigger)

    def test_the_manual_trigger_and_the_branch_filters_remain(self) -> None:
        self.assertRegex(self.text, r"(?m)^  workflow_dispatch:\n")
        for trigger in ("pull_request", "push"):
            self.assertIn("branches: [main]", trigger_block(self.text, trigger))

    def test_an_old_git_job_builds_a_pinned_commit_and_checks_it_is_the_one_in_use(self) -> None:
        parts = self.text.split("\n  old-git:\n", 1)
        self.assertEqual(len(parts), 2, "no old-git job in the workflow")
        job = parts[1]
        for needle in ("--branch v2.25.1", "c522f061d551c9bb8684a7c3859b2ece4499b56b", "$GITHUB_PATH", "-std=gnu99",
                       'test "$(git --version)" = "git version 2.25.1"', "python scripts/run_tests.py"):
            self.assertIn(needle, job)

    def test_the_oldest_supported_python_runs_on_every_operating_system(self) -> None:
        job = self.text.split("\n  test:\n", 1)[1].split("\n  package:\n", 1)[0]
        for operating_system in ("ubuntu-latest", "windows-latest", "macos-latest"):
            self.assertRegex(job, rf'- os: {operating_system}\n            python: "3.10"')
            self.assertRegex(job, rf'- os: {operating_system}\n            python: "3.13"')

    def test_the_test_matrix_is_unchanged(self) -> None:
        for needle in ("ubuntu-latest", "windows-latest", "macos-latest", 'python: "3.10"', "python scripts/run_tests.py"):
            self.assertIn(needle, self.text)


if __name__ == "__main__":
    unittest.main()