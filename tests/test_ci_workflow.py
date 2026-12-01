"""AL-CI-002: the CI workflow skips documentation-only changes and nothing else."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"
EXPECTED_IGNORED = ["*.md", "docs/**", "dogfooding/**", "handoffs/**", "decisions/**", "architecture/**", "archive/**"]
CODE_PATHS = ["agentledger", "tests", "scripts", "skills", ".github"]


def trigger_block(text: str, trigger: str) -> str:
    match = re.search(rf"^  {trigger}:\n((?:    .*\n|\n)*)", text, re.MULTILINE)
    assert match, f"trigger {trigger} not found"
    return match.group(1)


def ignored_paths(block: str) -> list[str]:
    match = re.search(r"^    paths-ignore:\n((?:      - .*\n)+)", block, re.MULTILINE)
    return [line.strip()[2:].strip('"') for line in match.group(1).splitlines()] if match else []


class CiWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WORKFLOW.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_pull_request_and_push_ignore_exactly_the_documentation_paths(self) -> None:
        for trigger in ("pull_request", "push"):
            self.assertEqual(ignored_paths(trigger_block(self.text, trigger)), EXPECTED_IGNORED, trigger)

    def test_no_code_path_is_ever_ignored(self) -> None:
        for trigger in ("pull_request", "push"):
            for pattern in ignored_paths(trigger_block(self.text, trigger)):
                for code in CODE_PATHS:
                    self.assertFalse(pattern.startswith(code), f"{trigger} ignores {pattern}")
                self.assertNotIn(pattern, ("**", "*", "*.py", "**.py", "*.yml", "**/*.yml"))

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