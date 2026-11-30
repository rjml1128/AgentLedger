"""AL-PKG-001: the package metadata, the --version flag and the install smoke test are consistent."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

from agentledger import __version__
from agentledger.cli import main

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")


class PackagingTests(unittest.TestCase):
    def test_the_version_has_one_source_of_truth(self) -> None:
        self.assertIn('version = { attr = "agentledger.snapshot.VERSION" }', PYPROJECT)
        self.assertIn('dynamic = ["version"]', PYPROJECT)
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")

    def test_metadata_matches_what_the_project_promises(self) -> None:
        self.assertIn('name = "agentledger"', PYPROJECT)
        self.assertIn('requires-python = ">=3.10"', PYPROJECT)
        self.assertIn("dependencies = []", PYPROJECT)
        self.assertIn('agentledger = "agentledger.cli:main"', PYPROJECT)
        self.assertIn('packages = ["agentledger"]', PYPROJECT)

    def test_the_console_script_target_exists_and_is_callable(self) -> None:
        self.assertTrue(callable(main))

    def test_version_flag_in_process(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            main(["--version"])
        self.assertEqual(caught.exception.code, 0)

    def test_version_flag_from_the_module_entry_point(self) -> None:
        result = subprocess.run([sys.executable, "-m", "agentledger", "--version"], cwd=ROOT,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"agentledger {__version__}")

    def test_the_smoke_script_exists_and_compiles(self) -> None:
        source = (ROOT / "scripts" / "package_smoke.py").read_text(encoding="utf-8")
        compile(source, "package_smoke.py", "exec")

    def test_ci_builds_and_smoke_tests_the_package_on_three_systems(self) -> None:
        text = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8").replace("\r\n", "\n")
        job = text.split("\n  package:\n", 1)
        self.assertEqual(len(job), 2, "no package job in the workflow")
        for needle in ("ubuntu-latest", "windows-latest", "macos-latest", "python -m pip install .", "python scripts/package_smoke.py"):
            self.assertIn(needle, job[1])

    def test_build_leftovers_are_ignored_by_git(self) -> None:
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
        for entry in ("build/", "dist/", "*.egg-info/"):
            self.assertIn(entry, ignored)


if __name__ == "__main__":
    unittest.main()
