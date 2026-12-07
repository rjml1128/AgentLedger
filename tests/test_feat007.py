"""AL-FEAT-007: actor warning, commit date on a closure, repeated prompts, duplicate titles, executor activity without a dispatch."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_board import commit, ok
from tests.test_store import run_cli
from tests.test_verify import git, init_repo


class Feat007Tests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ.pop("AGENTLEDGER_ACTOR", None)

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None):
        return run_cli([*args, "--repo", str(repo)], stdin_bytes=stdin)

    def new_task(self, repo: Path, title: str = "t") -> str:
        return json.loads(ok(self.cli(repo, "task", "new", "--title", title, "--objective", "o", "--json")))["task_id"]

    def test_notes_close_and_report_import_warn_when_no_actor_is_given(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            noted = self.cli(repo, "task", "note", tid, "--stdin", "--kind", "decision", stdin=b"x\n")
            self.assertEqual(noted.returncode, 0)
            self.assertIn("no actor given", noted.stderr.decode())
            named = self.cli(repo, "task", "note", tid, "--stdin", "--kind", "decision", "--actor", "owner", stdin=b"y\n")
            self.assertNotIn("no actor given", named.stderr.decode())
            closed = self.cli(repo, "task", "close", tid, "--as", "abandoned", "--note", "mistake")
            self.assertIn("no actor given", closed.stderr.decode())
            report = Path(tmp) / "r.md"
            report.write_text("## Files changed\n- none\n", encoding="utf-8")
            imported = self.cli(repo, "report", "import", tid, "--file", str(report))
            self.assertIn("no actor given", imported.stderr.decode())

    def test_actor_environment_variable_is_used_and_silences_the_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            os.environ["AGENTLEDGER_ACTOR"] = "owner"
            noted = self.cli(repo, "task", "note", tid, "--stdin", "--kind", "decision", stdin=b"x\n")
            self.assertNotIn("no actor given", noted.stderr.decode())
            shown = json.loads(ok(self.cli(repo, "task", "show", tid, "--json")))
            self.assertEqual(shown["notes"][-1]["actor"], "owner")

    def test_closure_records_the_commit_date_from_git_and_shows_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            commit(repo, "a.txt", "a\n")
            head = git(["rev-parse", "HEAD"], repo).decode().strip()
            closed = self.cli(repo, "task", "close", tid, "--as", "merged", "--commit", head[:10], "--actor", "owner", "--json")
            self.assertEqual(closed.returncode, 0, closed.stderr.decode())
            res = json.loads(closed.stdout.decode())
            self.assertRegex(res["commit_date"], r"^\d{4}-\d\d-\d\dT")
            shown = ok(self.cli(repo, "task", "show", tid))
            self.assertIn(f"commit dated {res['commit_date']} in git", shown)
            handoff = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("according to git; the closure may have been recorded later", handoff)

    def test_unknown_commit_gives_a_warning_and_no_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            closed = self.cli(repo, "task", "close", tid, "--as", "merged", "--commit", "abcdef1234567", "--actor", "owner", "--json")
            self.assertEqual(closed.returncode, 0)
            self.assertNotIn("commit_date", json.loads(closed.stdout.decode()))
            self.assertIn("was not found in this repository", closed.stderr.decode() + closed.stdout.decode())

    def test_repeated_prompt_content_warns_and_the_handoff_names_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            first = self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"do it\n")
            self.assertNotIn("same content", first.stderr.decode())
            second = self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"do it\r\n")
            self.assertEqual(second.returncode, 0)
            self.assertIn("same content as prompt 1", second.stderr.decode())
            third = self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"do something else\n")
            self.assertNotIn("same content", third.stderr.decode())
            handoff = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("Prompt 2 has the same content as prompt 1", handoff)
            self.assertNotIn("Prompt 3 has the same content", handoff)

    def test_handoff_counts_decision_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            self.assertIn("- Decision notes: 0", ok(self.cli(repo, "task", "handoff", tid)))
            ok(self.cli(repo, "task", "note", tid, "--stdin", "--kind", "decision", "--actor", "owner", stdin=b"PR merged\n"))
            self.assertIn("- Decision notes: 1", ok(self.cli(repo, "task", "handoff", tid)))

    def test_new_task_warns_about_an_open_task_with_the_same_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            first = self.new_task(repo, "Add the thing")
            second = self.cli(repo, "task", "new", "--title", "  add   THE thing ", "--objective", "o")
            self.assertEqual(second.returncode, 0)
            self.assertIn(f"another open task has the same title: {first}", second.stderr.decode())
            ok(self.cli(repo, "task", "close", first, "--as", "abandoned", "--note", "x", "--actor", "owner"))
            third = self.cli(repo, "task", "new", "--title", "Add the thing", "--objective", "o")
            self.assertIn("another open task has the same title", third.stderr.decode())  # the second one is still open
            other = self.cli(repo, "task", "new", "--title", "Different", "--objective", "o")
            self.assertNotIn("same title", other.stderr.decode())

    def test_runs_by_an_executor_without_a_dispatch_show_the_task_as_with_the_executor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            ok(self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"go\n"))
            row = json.loads(ok(self.cli(repo, "task", "list", "--json")))[0]
            self.assertEqual(row["phase"], "prompt-ready")
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            row = json.loads(ok(self.cli(repo, "task", "list", "--json")))[0]
            self.assertEqual((row["phase"], row["executor"], row["executor_from_runs"]), ("with-executor", "codex", True))
            self.assertIn("no dispatch is", row["next_action"])
            text = ok(self.cli(repo, "task", "list"))
            self.assertIn("executor=codex (seen in runs; no dispatch recorded)", text)
            handoff = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("No dispatch is recorded, but commands were recorded by codex after prompt 1", handoff)
            ok(self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1", "--executor", "codex"))
            row = json.loads(ok(self.cli(repo, "task", "list", "--json")))[0]
            self.assertFalse(row["executor_from_runs"])

    def test_runs_by_unknown_actor_do_not_count_as_executor_activity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.new_task(repo)
            ok(self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"go\n"))
            ok(run_cli(["run", tid, "--repo", str(repo), "--", "python", "-c", "print(1)"]))
            self.assertEqual(json.loads(ok(self.cli(repo, "task", "list", "--json")))[0]["phase"], "prompt-ready")


if __name__ == "__main__":
    unittest.main()
