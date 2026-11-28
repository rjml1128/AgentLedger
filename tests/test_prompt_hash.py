"""AL-INT-001: `task prompt --expect-sha256` and the verdict note in `task show`."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tests.test_verify import GIT, init_repo, run_cli

TEXT = "Line one\nLine two\nLine three\n"
EXPECTED = hashlib.sha256(TEXT.rstrip("\n").encode("utf-8")).hexdigest()


@unittest.skipUnless(GIT, "Git is required")
class PromptHashTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.repo = init_repo(self.root / "repo")
        self.store = self.root / "store"
        self.base = ["--repo", str(self.repo), "--store", str(self.store)]
        res = run_cli(["task", "new", *self.base, "--title", "T", "--objective", "O", "--allowed", "allowed_dir/"])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))

    def write_prompt(self, data: bytes, name: str = "prompt.md") -> str:
        path = self.root / name
        path.write_bytes(data)
        return str(path)

    def prompt(self, path: str, *extra: str):
        return run_cli(["task", "prompt", "TASK-0001", *self.base, "--file", path, *extra])

    def show(self) -> str:
        return run_cli(["task", "show", "TASK-0001", *self.base]).stdout.decode("utf-8")

    def stored_prompts(self) -> list[str]:
        folder = self.store / "tasks" / "TASK-0001" / "prompts"
        return sorted(item.name for item in folder.glob("prompt-*.md")) if folder.is_dir() else []

    def test_matching_hash_is_stored_and_shown_as_checked(self) -> None:
        res = self.prompt(self.write_prompt(TEXT.encode()), "--expect-sha256", EXPECTED)
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        self.assertIn("[expected hash verified]", res.stdout.decode())
        shown = self.show()
        self.assertIn("hash check: passed", shown)
        self.assertIn(f"normalized_sha256={EXPECTED}", shown)
        self.assertEqual(self.stored_prompts(), ["prompt-0001.md"])

    def test_windows_line_endings_and_trailing_newlines_do_not_matter(self) -> None:
        crlf = TEXT.replace("\n", "\r\n").encode() + b"\r\n\r\n"
        res = self.prompt(self.write_prompt(crlf), "--expect-sha256", EXPECTED.upper())
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        stored = (self.store / "tasks" / "TASK-0001" / "prompts" / "prompt-0001.md").read_bytes()
        self.assertEqual(stored, crlf, "the stored bytes stay verbatim")

    def test_mismatch_stores_nothing_and_fails(self) -> None:
        res = self.prompt(self.write_prompt((TEXT + "changed\n").encode()), "--expect-sha256", EXPECTED)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("mismatch", res.stderr.decode(errors="replace"))
        self.assertIn(EXPECTED, res.stderr.decode(errors="replace"))
        self.assertEqual(self.stored_prompts(), [])
        self.assertIn("Prompts [reported]: 0", self.show())

    def test_malformed_expected_hash_is_rejected(self) -> None:
        res = self.prompt(self.write_prompt(TEXT.encode()), "--expect-sha256", "abc123")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("64 hexadecimal", res.stderr.decode(errors="replace"))
        self.assertEqual(self.stored_prompts(), [])

    def test_without_an_expected_hash_behaviour_is_unchanged_and_says_so(self) -> None:
        res = self.prompt(self.write_prompt(TEXT.encode()))
        self.assertEqual(res.returncode, 0)
        self.assertIn("[no expected hash given]", res.stdout.decode())
        self.assertIn("hash check: not requested", self.show())

    def test_json_output_carries_the_hashes(self) -> None:
        res = run_cli(["task", "prompt", "TASK-0001", *self.base, "--json", "--file", self.write_prompt(TEXT.encode()),
                       "--expect-sha256", EXPECTED])
        data = json.loads(res.stdout.decode())
        self.assertEqual(data["normalized_sha256"], EXPECTED)
        self.assertTrue(data["expected_sha256_verified"])

    def test_task_show_prints_the_latest_verdict_with_its_note_and_the_entry_count(self) -> None:
        first = run_cli(["task", "verdict", "TASK-0001", *self.base, "--verdict", "needs_changes",
                         "--reviewer", "reviewer-a", "--actor", "recorder", "--note", "first note"])
        self.assertEqual(first.returncode, 0, first.stderr.decode(errors="replace"))
        second = run_cli(["task", "verdict", "TASK-0001", *self.base, "--verdict", "accepted",
                          "--reviewer", "reviewer-b", "--actor", "recorder", "--note", "Decision is the lead's."])
        self.assertEqual(second.returncode, 0, second.stderr.decode(errors="replace"))
        shown = self.show()
        self.assertIn("accepted by reviewer-b", shown)
        self.assertIn("recorded by recorder", shown)
        self.assertIn("2 verdict entries", shown)
        self.assertIn("note: Decision is the lead's.", shown)
        self.assertNotIn("first note", shown)

    def test_task_show_without_a_note_prints_no_note_line(self) -> None:
        run_cli(["task", "verdict", "TASK-0001", *self.base, "--verdict", "accepted", "--reviewer", "r"])
        self.assertNotIn("  note:", self.show())


if __name__ == "__main__":
    unittest.main()