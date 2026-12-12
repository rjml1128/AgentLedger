"""AL-FIX-011: report lines that end in punctuation, run ids on the next line, base commit in the refusal, unknown headings."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agentledger.verify import check_report_text, parse_report
from tests.test_board import ok
from tests.test_feat010 import cli, make_task
from tests.test_store import run_cli
from tests.test_verify import git, init_repo

REPORT_TEXT = "## Files changed\n- modified: other.txt (why)\n\n## Commands run\n- python -c print(1) => exit 0 [run-0001]\n"
COMMIT = ["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-q", "-m"]


def verification(repo: Path, tid: str) -> dict:
    return json.loads(ok(cli(repo, "verify", tid, "--json")))


class PunctuationTests(unittest.TestCase):
    def paths(self, body: str) -> list[str]:
        return [f["path"] for f in parse_report("## Files changed\n" + body)["claimed_files"]]

    def test_a_note_followed_by_a_full_stop_still_names_the_path(self) -> None:
        self.assertEqual(self.paths("- modified: src/a.py (why).\n"), ["src/a.py"])
        self.assertEqual(self.paths("- created: src/b.py.\n"), ["src/b.py"])
        self.assertEqual(self.paths("- src/c.py (why);\n"), ["src/c.py"])
        self.assertEqual(self.paths("- modified: `src/d.py`, \n"), ["src/d.py"])

    def test_report_check_flags_a_path_that_still_holds_a_note(self) -> None:
        res = check_report_text("## Files changed\n- modified: src/a.py (one) and more\n")
        self.assertTrue(any("include a note or punctuation" in p for p in res["problems"]))
        self.assertEqual(check_report_text("## Files changed\n- modified: src/a.py (why).\n")["problems"], [])


class RunIdOnNextLineTests(unittest.TestCase):
    TEXT = "## Commands run\n- python -m unittest => exit 0\n[run-0001]\n- python -m unittest => exit 0\n[run-0001]\n"

    def test_report_check_gives_line_numbers_once_per_line_and_the_hint(self) -> None:
        res = check_report_text(self.TEXT)
        self.assertEqual(len(res["uncited_command_lines"]), 1)
        item = res["uncited_command_lines"][0]
        self.assertEqual(item["lines"], [2, 4])
        self.assertTrue(item["run_id_on_next_line"])
        self.assertTrue(any("run id stands alone on the line after" in p for p in res["problems"]))

    def test_the_cli_prints_the_line_numbers_and_the_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            res = cli(repo, "report", "check", "--stdin", stdin=self.TEXT.encode("utf-8"))
            self.assertEqual(res.returncode, 1)
            out = res.stdout.decode()
            self.assertIn("line 2, 4: - python -m unittest => exit 0 (the run id is on the next line; put it on the same line)", out)

    def test_verify_says_the_run_id_stands_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_bytes(b"changed\n")
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            report = "## Files changed\n- modified: other.txt\n\n## Commands run\n- python -c print(1) => exit 0\n[run-0001]\n"
            ok(cli(repo, "report", "import", tid, "--stdin", "--actor", "owner", stdin=report.encode("utf-8")))
            data = verification(repo, tid)
            self.assertGreaterEqual(data["counts"]["command_claims_format_mismatch"], 1)
            self.assertIn("the line holds only a run id", json.dumps(data))


class HeadingTests(unittest.TestCase):
    def test_a_heading_outside_the_known_list_is_named(self) -> None:
        text = "# Executor Report\n## Files changed\n- modified: a.py\n## Commands run\n- none\n## RFA-C0118: quoted title\n- x\n"
        res = check_report_text(text)
        self.assertEqual(res["unrecognised_headings"], ["RFA-C0118: quoted title"])
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            out = ok(cli(repo, "report", "check", "--stdin", stdin=text.encode("utf-8")))
            self.assertIn("Headings not recognised", out)
            self.assertIn("RFA-C0118: quoted title", out)

    def test_the_template_headings_are_all_recognised(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            text = ok(cli(repo, "report", "template", tid))
            self.assertEqual(check_report_text(text)["unrecognised_headings"], [])


class CloseoutFlowTests(unittest.TestCase):
    def test_the_template_output_is_corroborated_by_closeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_bytes(b"changed\n")
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            ok(cli(repo, "snapshot", "--task", tid, "--label", "end"))
            template = ok(cli(repo, "report", "template", tid))
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--executor", "codex", "--actor", "owner", stdin=template.encode("utf-8")))
            data = verification(repo, tid)
            self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
            self.assertEqual(data["counts"]["command_claims_corroborated"], 1)
            self.assertEqual(data["counts"]["command_claims_format_mismatch"], 0)

    def test_committed_work_with_three_imports_and_an_old_diff_is_closed_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            base = json.loads(ok(cli(repo, "task", "show", tid, "--json")))["base_commit"]
            (repo / "other.txt").write_bytes(b"changed\n")
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            ok(cli(repo, "snapshot", "--task", tid, "--label", "end"))
            git(["add", "."], repo)
            git([*COMMIT, "work"], repo)
            for _ in range(3):
                ok(cli(repo, "report", "import", tid, "--stdin", "--actor", "owner", stdin=REPORT_TEXT.encode("utf-8")))
            refused = cli(repo, "task", "verdict", tid, "--verdict", "accepted", "--reviewer", "technical-lead", "--strict", "--actor", "owner")
            self.assertEqual(refused.returncode, 2)
            err = refused.stderr.decode()
            self.assertIn("no diff has been captured since the latest report", err)
            self.assertIn(f"add --base {base}", err)
            self.assertNotIn("--base main", err)
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--executor", "codex", "--actor", "owner", stdin=REPORT_TEXT.encode("utf-8")))
            self.assertEqual(verification(repo, tid)["mechanical_ceiling"], "no_mechanical_objections")


if __name__ == "__main__":
    unittest.main()
