from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_tests.py"

PASSING = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertTrue(True)\n\n    def test_two(self):\n        self.assertEqual(1, 1)\n"
SKIPPING = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertTrue(True)\n\n    @unittest.skip('not now')\n    def test_skipped(self):\n        self.fail('never runs')\n"
FAILING = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_bad(self):\n        self.assertEqual(1, 2)\n"
BROKEN = "import module_that_does_not_exist_anywhere\n"


def run_script(root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *extra],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class ParallelRunnerTests(unittest.TestCase):
    def make_root(self, files: dict[str, str]) -> Path:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "tests").mkdir()
        for name, text in files.items():
            (root / "tests" / name).write_text(text, encoding="utf-8")
        return root

    def test_all_files_pass(self) -> None:
        root = self.make_root({"test_a.py": PASSING, "test_b.py": SKIPPING})
        res = run_script(root, "--jobs", "2")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("PASS test_a.py: 2 tests, 0 skipped", res.stdout)
        self.assertIn("PASS test_b.py: 2 tests, 1 skipped", res.stdout)
        self.assertIn("Ran 4 tests in", res.stdout)
        self.assertIn("OK (skipped=1)", res.stdout)

    def test_one_failing_file_fails_the_run_and_shows_its_output(self) -> None:
        root = self.make_root({"test_a.py": PASSING, "test_bad.py": FAILING})
        res = run_script(root, "--jobs", "2")
        self.assertEqual(res.returncode, 1)
        self.assertIn("PASS test_a.py", res.stdout)
        self.assertIn("FAIL test_bad.py", res.stdout)
        self.assertIn("FAILED (1 of 2 test files failed: test_bad.py)", res.stdout)
        self.assertIn("output of test_bad.py", res.stderr)
        self.assertIn("AssertionError", res.stderr)

    def test_a_file_that_cannot_be_imported_fails_the_run(self) -> None:
        root = self.make_root({"test_a.py": PASSING, "test_broken.py": BROKEN})
        res = run_script(root)
        self.assertEqual(res.returncode, 1)
        self.assertIn("FAIL test_broken.py", res.stdout)

    def test_single_job_gives_the_same_result(self) -> None:
        root = self.make_root({"test_a.py": PASSING, "test_b.py": SKIPPING})
        res = run_script(root, "--jobs", "1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("Ran 4 tests in", res.stdout)

    def test_no_test_files_is_an_error(self) -> None:
        root = self.make_root({})
        res = run_script(root)
        self.assertEqual(res.returncode, 1)
        self.assertIn("no test files found", res.stderr)


if __name__ == "__main__":
    unittest.main()
