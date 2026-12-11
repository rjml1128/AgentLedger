"""AL-FEAT-011: lessons from the handover experiment on TASK-0023: repeated --allowed accumulates, `task check` (manual check
with a result), commands for the owner in the packet, files behind the rule names, next step after needs_changes."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_board import ok
from tests.test_feat010 import REPORT, cli, make_task
from tests.test_verify import init_repo


def short(repo: Path, tid: str) -> str:
    return ok(cli(repo, "task", "handoff", tid, "--short"))


class RepeatedScopeTests(unittest.TestCase):
    def test_every_occurrence_of_allowed_and_excluded_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            res = ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "a/", "b.txt", "--allowed", "c/", "--allowed", "d/",
                         "--excluded", "x/", "--excluded", "y/", "--json"))
            info = json.loads(ok(cli(repo, "task", "show", json.loads(res)["task_id"], "--json")))
            self.assertEqual(info["scope"]["allowed"], ["a/", "b.txt", "c/", "d/"])
            self.assertEqual(info["scope"]["excluded"], ["x/", "y/"])

    def test_the_default_is_not_shared_between_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "a/"))
            second = json.loads(ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--json")))["task_id"]
            self.assertEqual(json.loads(ok(cli(repo, "task", "show", second, "--json")))["scope"]["allowed"], [])


class ManualCheckTests(unittest.TestCase):
    def test_a_check_is_stored_with_its_result_and_shown_first_in_the_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            self.assertIn("- Manual check by the owner: none recorded.", short(repo, tid))
            ok(cli(repo, "task", "check", tid, "--result", "failed", "--text", "The error line is gray.", "--actor", "owner"))
            text = short(repo, tid)
            read_first = text.split("## Read this first\n", 1)[1]
            self.assertTrue(read_first.startswith("- Manual check by the owner [reported]: failed (1 recorded; the latest is by owner"))
            self.assertIn("[check] by owner: Manual check: failed", text)
            info = json.loads(ok(cli(repo, "task", "show", tid, "--json")))
            self.assertEqual(info["notes"][0]["kind"], "check")
            self.assertEqual(info["notes"][0]["result"], "failed")

    def test_a_check_needs_text_and_a_valid_result_and_has_its_own_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            self.assertEqual(cli(repo, "task", "check", tid, "--result", "maybe", "--text", "x").returncode, 2)
            res = cli(repo, "task", "check", tid, "--result", "passed", "--text", "   ")
            self.assertEqual(res.returncode, 2)
            self.assertIn("empty", res.stderr.decode())
            self.assertEqual(cli(repo, "task", "note", tid, "--kind", "check", "--stdin", stdin=b"x\n").returncode, 2)
            self.assertEqual(cli(repo, "task", "check", tid, "--result", "passed", "--stdin", "--actor", "owner", stdin=b"Looked at it.\n").returncode, 0)

    def test_an_accepted_verdict_is_refused_under_strict_while_the_latest_check_failed_or_partial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            ok(cli(repo, "task", "prompt", tid, "--stdin", "--actor", "owner", stdin=b"# Change\nbody\n"))
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            ok(cli(repo, "task", "check", tid, "--result", "partial", "--text", "Only half of it was checked.", "--actor", "owner"))
            args = ("task", "verdict", tid, "--verdict", "accepted", "--reviewer", "technical-lead", "--strict", "--note", "ok", "--actor", "owner")
            res = cli(repo, *args)
            self.assertEqual(res.returncode, 2)
            self.assertIn("the latest manual check is partial", res.stderr.decode())
            self.assertIn(f"task check {tid} --result passed", res.stderr.decode())
            ok(cli(repo, "task", "check", tid, "--result", "passed", "--text", "All of it was checked.", "--actor", "owner"))
            self.assertEqual(cli(repo, *args).returncode, 0)


class PacketCommandsTests(unittest.TestCase):
    def test_the_packet_gives_copy_ready_commands_with_the_task_id_and_no_angle_brackets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            text = short(repo, tid)
            section = text.split("## Commands for the owner", 1)[1].split("\n## ", 1)[0]
            for expected in (
                f"task note {tid} --kind review --stdin",
                f"task check {tid} --result passed --text",
                f"task verdict {tid} --verdict VERDICT --reviewer REVIEWER_NAME --strict",
                f"task close {tid} --as merged --commit COMMIT_HASH --ci green",
                f"task handoff {tid} --out handoff-{tid}.txt",
                "<<'EOF'",
            ):
                self.assertIn(expected, section)
            self.assertNotIn("<reviewer>", section)
            self.assertNotIn("<REVIEWER", section)
            self.assertLess(text.index("## Standing rules"), text.index("## Commands for the owner"))
            self.assertLess(text.index("## Commands for the owner"), text.index("## Timeline"))

    def test_events_by_unknown_are_counted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = json.loads(ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--actor", "unknown", "--json")))["task_id"]
            self.assertRegex(short(repo, tid), r"- \d+ event\(s\) in this task are recorded by 'unknown'")
            named = json.loads(ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--actor", "owner", "--json")))["task_id"]
            self.assertNotIn("recorded by 'unknown'", short(repo, named))

    def test_after_needs_changes_the_next_prompt_goes_on_the_same_task(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            ok(cli(repo, "task", "prompt", tid, "--stdin", "--actor", "owner", stdin=b"# Change\nbody\n"))
            ok(cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1", "--executor", "codex", "--actor", "owner"))
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            ok(cli(repo, "task", "verdict", tid, "--verdict", "needs_changes", "--reviewer", "technical-lead", "--actor", "owner"))
            text = short(repo, tid)
            self.assertIn("write prompt 2 on this same task", text)
            self.assertIn("open a new task only if the scope changes", text)


class RuleFilesTests(unittest.TestCase):
    def test_names_are_expanded_to_files_with_sizes_and_missing_names_are_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            (repo / "AGENTS.md").write_bytes(b"rules\n")
            (repo / "docs" / "governing").mkdir(parents=True)
            (repo / "docs" / "governing" / "style.md").write_bytes(b"abc")
            (repo / "docs" / "governing" / "tone.md").write_bytes(b"abcde")
            tid = make_task(repo)
            ok(cli(repo, "rules", "set", "AGENTS.md", "docs/governing/", "MISSING.md", "--actor", "owner"))
            text = short(repo, tid)
            self.assertIn("- In the repository (names only, recorded by owner): AGENTS.md; docs/governing/; MISSING.md.", text)
            self.assertIn("The files behind those names", text)
            self.assertIn("AGENTS.md (6 bytes)", text)
            self.assertIn("docs/governing/style.md (3 bytes)", text)
            self.assertIn("docs/governing/tone.md (5 bytes)", text)
            self.assertIn("MISSING.md (NOT FOUND in the repository folder", text)


if __name__ == "__main__":
    unittest.main()
