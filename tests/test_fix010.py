"""AL-FIX-010: more accepted report verbs, duplicate report import warning, empty-scope warnings, task close --ci, prose-start message."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.handoff import timeline_lines
from agentledger.verify import parse_report
from tests.test_board import ok
from tests.test_store import run_cli
from tests.test_verify import init_repo


def ev(seq: int, kind: str, **data) -> dict:
    return {"seq": seq, "at": "2026-12-08T10:00:00+00:00", "type": kind, "actor": "owner", "provenance": "reported", "data": data}


class ReportVerbTests(unittest.TestCase):
    def claims(self, lines: str) -> list[tuple[str, str]]:
        parsed = parse_report("## Files changed\n" + lines + "\n\n## Tests\n- none\n")
        return [(c["action"], c["path"]) for c in parsed["claimed_files"]]

    def test_synonyms_are_read_as_the_canonical_verbs(self) -> None:
        got = self.claims(
            "- added: a.py\n- removed: b.py\n- updated: c.py\n- changed: d.py\n- edited: e.py\n- moved: f.py => g.py\n- Added: h.py\n- renamed: i.py -> j.py"
        )
        self.assertEqual(
            got,
            [("created", "a.py"), ("deleted", "b.py"), ("modified", "c.py"), ("modified", "d.py"), ("modified", "e.py"), ("renamed", "g.py"), ("created", "h.py"), ("renamed", "j.py")],
        )

    def test_the_accepted_verbs_are_named_in_the_help_text(self) -> None:
        from agentledger.verify import FILES_SECTION_HELP

        for word in ("added", "removed", "moved", "updated"):
            self.assertIn(word, FILES_SECTION_HELP)


class DuplicateReportTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def test_importing_the_same_report_twice_warns_and_the_timeline_marks_the_repeat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = json.loads(ok(run_cli(["task", "new", "--title", "t", "--objective", "o", "--json", "--repo", str(repo)])))["task_id"]
            first = run_cli(["report", "import", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"## Files changed\n- modified: a.py\n")
            self.assertEqual(first.returncode, 0)
            self.assertNotIn("byte for byte", first.stderr.decode())
            second = run_cli(["report", "import", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"## Files changed\n- modified: a.py\n")
            self.assertEqual(second.returncode, 0)
            self.assertIn("byte for byte the same as report 1", second.stderr.decode())
            third = run_cli(["report", "import", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"## Files changed\n- modified: b.py\n")
            self.assertNotIn("byte for byte", third.stderr.decode())

    def test_timeline_marks_a_repeated_report(self) -> None:
        events = [ev(1, "report_imported", report_number=1, sha256="a" * 64), ev(2, "report_imported", report_number=2, sha256="a" * 64), ev(3, "report_imported", report_number=3, sha256="b" * 64)]
        lines = timeline_lines(events)
        self.assertNotIn("REPEAT", lines[0])
        self.assertIn("report 2 imported by owner; REPEAT: byte for byte the same as report 1", lines[1])
        self.assertNotIn("REPEAT", lines[2])


class ScopeWarningTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def test_task_new_warns_only_when_nothing_is_declared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            bare = run_cli(["task", "new", "--title", "t", "--objective", "o", "--repo", str(repo)])
            self.assertEqual(bare.returncode, 0)
            self.assertIn("no allowed paths and no required checks were declared", bare.stderr.decode())
            for extra in (["--allowed", "src/"], ["--check", "python -c print(1)"], ["--excluded", "docs/"]):
                res = run_cli(["task", "new", "--title", "t" + extra[0], "--objective", "o", "--repo", str(repo), *extra])
                self.assertNotIn("no allowed paths and no required checks", res.stderr.decode(), extra)

    def test_verification_file_says_when_scope_and_checks_were_not_declared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = json.loads(ok(run_cli(["task", "new", "--title", "t", "--objective", "o", "--json", "--repo", str(repo)])))["task_id"]
            (repo / "x.txt").write_text("x\n", encoding="utf-8")
            ok(run_cli(["snapshot", "--task", tid, "--label", "end", "--repo", str(repo)]))
            ok(run_cli(["report", "import", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"## Files changed\n- created: x.txt\n"))
            ok(run_cli(["verify", tid, "--repo", str(repo)]))
            md = next(Path(repo / ".git" / "agentledger" / "tasks" / tid / "verification").glob("*.md")).read_text(encoding="utf-8")
            self.assertIn("WARNING: no allowed or excluded paths were declared", md)
            self.assertIn("WARNING: no required checks were declared", md)
            declared = json.loads(ok(run_cli(["task", "new", "--title", "d", "--objective", "o", "--allowed", "x.txt", "--check", "python -c print(1)", "--json", "--repo", str(repo)])))["task_id"]
            ok(run_cli(["snapshot", "--task", declared, "--label", "end", "--repo", str(repo)]))
            ok(run_cli(["report", "import", declared, "--stdin", "--repo", str(repo)], stdin_bytes=b"## Files changed\n- created: x.txt\n"))
            ok(run_cli(["verify", declared, "--repo", str(repo)]))
            md2 = next(Path(repo / ".git" / "agentledger" / "tasks" / declared / "verification").glob("*.md")).read_text(encoding="utf-8")
            self.assertNotIn("WARNING: no allowed", md2)
            self.assertNotIn("WARNING: no required checks", md2)


class CloseCiTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def test_ci_result_is_stored_shown_and_replaces_the_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = json.loads(ok(run_cli(["task", "new", "--title", "t", "--objective", "o", "--json", "--repo", str(repo)])))["task_id"]
            bad = run_cli(["task", "close", tid, "--as", "merged", "--ci", "maybe", "--repo", str(repo)])
            self.assertEqual(bad.returncode, 2)
            ok(run_cli(["task", "close", tid, "--as", "merged", "--ci", "green", "--repo", str(repo)]))
            self.assertIn("CI green (as the person said)", ok(run_cli(["task", "show", tid, "--repo", str(repo)])))
            packet = ok(run_cli(["task", "handoff", tid, "--short", "--repo", str(repo)]))
            self.assertIn("merged, CI green", packet)
            self.assertNotIn("No CI result and no decision note", packet)
            other = json.loads(ok(run_cli(["task", "new", "--title", "u", "--objective", "o", "--json", "--repo", str(repo)])))["task_id"]
            ok(run_cli(["task", "close", other, "--as", "merged", "--repo", str(repo)]))
            self.assertIn("No CI result and no decision note", ok(run_cli(["task", "handoff", other, "--short", "--repo", str(repo)])))


class ProseStartTests(unittest.TestCase):
    def test_message_says_when_the_command_appears_later_in_the_line(self) -> None:
        from agentledger.verify import _evaluate_command_claims

        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp)
            (runs / "run-0001.json").write_text(json.dumps({"argv": ["python", "scripts/run_tests.py"], "exit_code": 0, "timed_out": False}), encoding="utf-8")
            later = _evaluate_command_claims([{"section": "Tests", "claim": "Full suite: python scripts/run_tests.py => OK [run-0001]"}], runs, None)[0]
            self.assertEqual(later["status"], "contradicted")
            self.assertTrue(later["format_mismatch"])
            self.assertIn("the command appears later in the line", later["detail"])
            other = _evaluate_command_claims([{"section": "Tests", "claim": "python -m unittest => OK [run-0001]"}], runs, None)[0]
            self.assertNotIn("appears later", other["detail"])


if __name__ == "__main__":
    unittest.main()
