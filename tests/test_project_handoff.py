"""AL-FEAT-013: `project handoff`, one page about every task and the standing rules of a repository."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_board import ok
from tests.test_feat010 import cli, make_task
from tests.test_rules_store import make_repo


def accept(repo: Path, tid: str) -> None:
    ok(cli(repo, "task", "verdict", tid, "--verdict", "accepted", "--reviewer", "rev", "--actor", "owner"))


def project(repo: Path, *extra: str) -> str:
    return ok(cli(repo, "project", "handoff", *extra))


class ProjectHandoffTests(unittest.TestCase):
    def test_an_empty_ledger_still_gives_a_readable_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            page = project(repo)
            self.assertIn("# AgentLedger project handoff", page)
            self.assertIn("do not commit it", page)
            self.assertIn("Tasks recorded: 0 (0 open, 0 closed)", page)
            self.assertIn("None. Every recorded task is closed.", page)
            self.assertIn("It does not say what to do next.", page)
            self.assertIn("Branch main", page)

    def test_open_tasks_closed_tasks_and_what_needs_attention(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            first = make_task(repo)
            second = make_task(repo)
            third = make_task(repo)
            accept(repo, first)
            ok(cli(repo, "task", "close", first, "--as", "merged", "--commit", "abcdef1234567", "--actor", "owner"))
            ok(cli(repo, "task", "close", second, "--as", "abandoned", "--note", "mistake", "--actor", "owner"))
            page = project(repo)
            self.assertIn("Tasks recorded: 3 (1 open, 2 closed)", page)
            self.assertIn(f"- {third} t - no-prompt", page)
            self.assertIn(f"python -m agentledger task handoff {third} --out handoff-{third}.txt", page)
            self.assertIn(f"- {first} t - merged, commit abcdef1, CI not recorded", page)
            self.assertIn(f"- {second} t - abandoned, CI not recorded", page)
            attention = page.split("## Needs attention")[1].split("## Closed tasks")[0]
            self.assertIn(f"{first} t: merged but no CI result was recorded", attention)
            self.assertNotIn(second, attention)

    def test_a_merge_without_a_verdict_a_red_ci_and_an_unclosed_acceptance_are_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            red, accepted, green = make_task(repo), make_task(repo), make_task(repo)
            for tid in (red, green):
                accept(repo, tid)
            accept(repo, accepted)
            ok(cli(repo, "task", "close", red, "--as", "merged", "--commit", "abcdef1234567", "--ci", "red", "--actor", "owner"))
            ok(cli(repo, "task", "close", green, "--as", "merged", "--commit", "1234567abcdef", "--ci", "green", "--actor", "owner"))
            attention = project(repo).split("## Needs attention")[1].split("## Closed tasks")[0]
            self.assertIn(f"{red} t: merged with CI red", attention)
            self.assertIn(f"{accepted} t: accepted but not closed", attention)
            self.assertNotIn(green, attention)

    def test_the_closed_list_is_limited_and_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ids = [make_task(repo) for _ in range(4)]
            for tid in ids:
                ok(cli(repo, "task", "close", tid, "--as", "abandoned", "--note", "x", "--actor", "owner"))
            page = project(repo, "--closed", "2")
            section = page.split("## Closed tasks")[1].split("## Standing rules")[0]
            self.assertIn("(newest 2 of 4)", section)
            self.assertIn(ids[3], section)
            self.assertIn(ids[2], section)
            self.assertNotIn(ids[0], section)
            self.assertLess(section.index(ids[3]), section.index(ids[2]))

    def test_rules_and_plan_files_are_named_and_no_next_step_is_invented(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            self.assertIn("No plan file was found", project(repo))
            (repo / "docs" / "TASKS.md").write_bytes(b"# Tasks\n")
            ok(cli(repo, "rules", "set", "AGENTS.md", "--actor", "owner"))
            ok(cli(repo, "rules", "add", "--kind", "preference", "--topic", "t", "--text", "Claim text.", "--actor", "owner"))
            page = project(repo)
            self.assertIn("docs/TASKS.md", page.split("## Where the plan lives")[1])
            self.assertIn("this page does not choose the next step", page)
            self.assertIn("AGENTS.md", page.split("## Standing rules")[1])
            self.assertIn("Claim text.", page)
            self.assertIn("rules check: 0 flags", page)

    def test_out_writes_utf8_without_a_bom_or_crlf_and_the_notice_goes_to_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "add", "--kind", "process", "--topic", "café", "--text", "café rule", "--actor", "owner"))
            out_file = Path(tmp) / "out" / "project-handoff.md"
            res = cli(repo, "project", "handoff", "--out", str(out_file))
            self.assertIn("Wrote", ok(res))
            self.assertIn(b"sensitive", res.stderr)
            raw = out_file.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r\n", raw)
            self.assertIn("café rule", raw.decode("utf-8"))

    def test_the_rule_index_is_one_line_per_file_and_nothing_contradicts_itself(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "propose", "--actor", "owner"))
            ok(cli(repo, "rules", "confirm", "--all", "--actor", "owner"))
            tid = make_task(repo)
            for page in (project(repo), ok(cli(repo, "task", "handoff", tid, "--short"))):
                index = [line for line in page.splitlines() if line.startswith("  - AGENTS.md (") or line.startswith("  - docs/PLANNER_GUIDE.md (")]
                self.assertEqual(len(index), 2, page)
                self.assertIn("process: Process", index[0])
                self.assertIn("mistake: Mistakes to avoid", index[0])
                self.assertNotIn("Found in the repository folder", page)
                self.assertNotIn("No standing rules are named", page)

    def test_the_command_has_help_and_json_flags_are_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            self.assertIn("--closed", ok(cli(repo, "project", "handoff", "--help")))
            self.assertEqual(json.loads(ok(cli(repo, "rules", "check", "--json")))["flags"], [])


if __name__ == "__main__":
    unittest.main()
