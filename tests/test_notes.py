"""AL-FEAT-001: task note stores a review, a decision, a gate or an unverified list verbatim."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


def ok(result) -> str:
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


class NoteTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def new_task(self, tmp: str) -> Path:
        repo = init_repo(Path(tmp) / "repo")
        ok(run_cli(["task", "new", "--repo", str(repo), "--title", "t", "--objective", "o", "--allowed", "app.py"]))
        return repo

    def test_a_note_is_stored_verbatim_numbered_and_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            first = Path(tmp) / "n1.md"
            raw = "Rejected: the danger button is blue at rest.\r\nKeep 1280x720.\r\n".encode("utf-8")
            first.write_bytes(raw)
            out = ok(run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "review", "--file", str(first), "--actor", "lead"]))
            self.assertIn("kind=review", out)
            result = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "decision", "--stdin", "--json"], stdin_bytes=b"Owner: keep the current look.\n")
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            data = json.loads(result.stdout.decode("utf-8"))
            self.assertEqual(data["note_number"], 2)
            self.assertEqual(Path(data["note_file"]).name, "note-0002.md")
            self.assertEqual(Path(data["note_file"]).read_bytes(), b"Owner: keep the current look.\n")
            store_note = Path(data["note_file"]).parent / "note-0001.md"
            self.assertEqual(store_note.read_bytes(), raw)  # not normalized
            shown = ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)]))
            self.assertIn("Notes [reported]: 2", shown)
            self.assertIn("note-0001.md [review]", shown)
            self.assertIn("note-0002.md [decision]", shown)
            self.assertIn("by lead", shown)

    def test_a_note_can_point_at_a_prompt_and_a_report_that_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            prompt = Path(tmp) / "p.md"
            prompt.write_text("do it\n", encoding="utf-8")
            report = Path(tmp) / "r.md"
            report.write_text("## Files changed\n- modified: app.py\n", encoding="utf-8")
            ok(run_cli(["task", "prompt", "TASK-0001", "--repo", str(repo), "--file", str(prompt)]))
            ok(run_cli(["report", "import", "TASK-0001", "--repo", str(repo), "--file", str(report)]))
            result = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "review", "--prompt", "1", "--report", "1", "--stdin"], stdin_bytes=b"needs changes: scope\n")
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            self.assertIn("[review, prompt 1, report 1]", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))
            for flag, number in (("--prompt", "2"), ("--report", "2")):
                refused = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "review", flag, number, "--stdin"], stdin_bytes=b"x\n")
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn("is not recorded", refused.stderr.decode(errors="replace"))
            self.assertIn("Notes [reported]: 1", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))

    def test_an_empty_note_and_an_unknown_kind_are_refused_and_store_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            empty = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "review", "--stdin"], stdin_bytes=b" \r\n\n")
            self.assertNotEqual(empty.returncode, 0)
            self.assertIn("empty", empty.stderr.decode(errors="replace"))
            bad_kind = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "praise", "--stdin"], stdin_bytes=b"x\n")
            self.assertEqual(bad_kind.returncode, 2)
            self.assertIn("Notes [reported]: 0", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))

    def test_a_utf16_note_from_powershell_is_accepted_verbatim_and_included_in_an_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            raw = "Gate: wait for CI\r\n".encode("utf-16")
            result = run_cli(["task", "note", "TASK-0001", "--repo", str(repo), "--kind", "gate", "--stdin", "--json"], stdin_bytes=raw)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            self.assertEqual(Path(json.loads(result.stdout.decode("utf-8"))["note_file"]).read_bytes(), raw)
            archive = Path(tmp) / "out.zip"
            ok(run_cli(["export", "TASK-0001", "--repo", str(repo), "--out", str(archive)]))
            with zipfile.ZipFile(archive) as zf:
                self.assertIn("TASK-0001/notes/note-0001.md", zf.namelist())


if __name__ == "__main__":
    unittest.main()
