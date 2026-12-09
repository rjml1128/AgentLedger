"""AL-FEAT-008: handoff packet v2 - timeline, summary before details, prompt labels, collapsed repeats, rules block, --short."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.handoff import collapse_verification, timeline_lines
from tests.test_board import commit, ok
from tests.test_store import run_cli
from tests.test_verify import git, init_repo


def ev(seq: int, kind: str, actor: str = "owner", at: str = "2026-12-06T05:12:50+00:00", **data) -> dict:
    return {"seq": seq, "at": at, "type": kind, "actor": actor, "provenance": "reported", "data": data}


class TimelineAndCollapseTests(unittest.TestCase):
    def test_timeline_groups_runs_and_labels_them_with_the_prompt_before_them(self) -> None:
        events = [
            ev(1, "task_created"),
            ev(2, "prompt_recorded", prompt_number=1, normalized_sha256="a" * 64),
            ev(3, "command_run", actor="codex", run_id="run-0001", exit_code=0),
            ev(4, "command_run", actor="codex", run_id="run-0002", exit_code=0),
            ev(5, "prompt_recorded", prompt_number=2, normalized_sha256="b" * 64),
            ev(6, "command_run", actor="codex", run_id="run-0003", exit_code=1),
            ev(7, "task_closed", closed_as="merged", commit="abc1234", commit_date="2026-12-06T05:44:25+00:00"),
        ]
        lines = timeline_lines(events)
        self.assertEqual(len(lines), 6)
        self.assertIn("2 command run(s) run-0001 to run-0002 by codex, exit code(s) 0 (after prompt 1)", lines[2])
        self.assertIn("1 command run(s) run-0003 by codex, exit code(s) 1 (after prompt 2)", lines[4])
        self.assertIn("closed as merged, commit abc1234 (committed 2026-12-06T05:44:25+00:00), recorded by owner", lines[5])
        self.assertTrue(lines[0].startswith("- 2026-12-06 05:12 UTC  task created by owner"))

    def test_collapse_prints_repeated_command_claims_once_and_caps_long_claim_lists(self) -> None:
        claims = "".join(f"- run-000{n} Tests: **stale** - exit 0 recorded, but the workspace changed after this run (claim: python x [run-000{n}])\n" for n in range(1, 5))
        other = "- run-0009 Tests: **corroborated** - fine (claim: y [run-0009])\n"
        unverified = "".join(f"- [Start state] claim {n} -> unverified\n" for n in range(25))
        md = (
            "# Verification v\n\n- Reasons:\n\n## Command Claims With Recorded Runs [derived]\n" + claims + other + "\n"
            "## Unverified Non-File Claims [reported]\n" + unverified + "\n## Other [x]\n- keep\n"
        )
        out = collapse_verification(md)
        self.assertEqual(out.count("**stale**"), 1)
        self.assertIn("same status and detail for 3 more claim(s): run-0002, run-0003, run-0004", out)
        self.assertIn("**corroborated**", out)
        self.assertEqual(out.count("claim 0 ->") + out.count("claim 9 ->"), 2)
        self.assertNotIn("claim 10 ->", out)
        self.assertIn("15 more unverified claims not shown here (total 25)", out)
        self.assertIn("## Other [x]\n- keep", out)

    def test_collapse_leaves_short_lists_and_none_alone(self) -> None:
        md = "## Unverified Non-File Claims [reported]\n- (none)\n"
        self.assertIn("- (none)", collapse_verification(md))
        short = "## Unverified Non-File Claims [reported]\n- a\n- b\n"
        self.assertEqual(collapse_verification(short), short)


class GitDateTests(unittest.TestCase):
    def test_git_dates_are_converted_to_utc_whatever_form_git_prints(self) -> None:
        from agentledger.store import _git_date_to_utc

        self.assertEqual(_git_date_to_utc("2026-12-06T13:44:25+08:00"), "2026-12-06T05:44:25+00:00")
        self.assertEqual(_git_date_to_utc("2026-12-08T14:17:08Z"), "2026-12-08T14:17:08+00:00")
        self.assertEqual(_git_date_to_utc("2026-12-08T14:17:08+00:00"), "2026-12-08T14:17:08+00:00")
        self.assertEqual(_git_date_to_utc("not a date"), "not a date")


class PacketTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None):
        return run_cli([*args, "--repo", str(repo)], stdin_bytes=stdin)

    def make_task(self, repo: Path) -> str:
        tid = json.loads(ok(self.cli(repo, "task", "new", "--title", "t", "--objective", "o", "--json")))["task_id"]
        ok(self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"first prompt\n"))
        ok(self.cli(repo, "task", "dispatch", tid, "--state", "attempted", "--prompt", "1", "--executor", "codex"))
        ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
        ok(self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"second prompt\n"))
        ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(2)"]))
        return tid

    def test_packet_has_summary_then_details_a_timeline_and_prompt_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            text = ok(self.cli(repo, "task", "handoff", tid))
            order = [text.index(h) for h in ("## Read this first", "## Timeline", "## Task", "## State", "## Files in the latest diff", "# Details", "## Notes", "## Command runs")]
            self.assertEqual(order, sorted(order))
            self.assertIn("1 command run(s) run-0001 by codex, exit code(s) 0 (after prompt 1)", text)
            self.assertIn("1 command run(s) run-0002 by codex, exit code(s) 0 (after prompt 2)", text)
            self.assertIn("- run-0001 exit 0", text)
            self.assertRegex(text, r"- run-0002 exit 0 at \S+ by codex \(after prompt 2\): python -c print\(2\)")
            self.assertIn("Branch ", text)
            self.assertIn("no other task in flight is recorded on it", text)

    def test_short_packet_stops_after_the_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            text = ok(self.cli(repo, "task", "handoff", tid, "--short"))
            self.assertIn("## Timeline", text)
            self.assertIn("## Files in the latest diff", text)
            self.assertNotIn("# Details", text)
            self.assertNotIn("```\nsecond prompt", text)
            self.assertIn("[short packet:", text)
            self.assertLess(len(text), len(ok(self.cli(repo, "task", "handoff", tid))))

    def test_rules_names_are_stored_shown_cleared_and_printed_in_the_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            before = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("No standing rules are named in this ledger", before)
            self.assertIn("does not contain the owner's standing preferences", before)
            self.assertIn("rules of that task unless the owner's rules files say", before)
            ok(self.cli(repo, "rules", "set", "AGENTS.md", "docs/governing/"))
            self.assertIn("AGENTS.md; docs/governing/", ok(self.cli(repo, "rules", "show")))
            after = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("In the repository (names only, recorded by owner): AGENTS.md; docs/governing/", after)
            self.assertNotIn("No standing rules are named in this ledger", after)
            self.assertIn("Cleared.", ok(self.cli(repo, "rules", "clear")))
            self.assertIn("No standing rules are named in this ledger", ok(self.cli(repo, "task", "handoff", tid)))

    def test_rules_set_needs_a_name_and_warns_without_actor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            self.assertEqual(self.cli(repo, "rules", "set", "  ").returncode, 2)
            os.environ.pop("AGENTLEDGER_ACTOR")
            res = self.cli(repo, "rules", "set", "AGENTS.md")
            self.assertEqual(res.returncode, 0)
            self.assertIn("no actor given", res.stderr.decode())

    def test_an_agents_file_in_the_repository_is_named_in_the_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            self.assertNotIn("Found in the repository folder", ok(self.cli(repo, "task", "handoff", tid)))
            (repo / "AGENTS.md").write_text("rules\n", encoding="utf-8")
            self.assertIn("Found in the repository folder: AGENTS.md", ok(self.cli(repo, "task", "handoff", tid)))
            ok(self.cli(repo, "rules", "set", "AGENTS.md"))
            self.assertNotIn("Found in the repository folder", ok(self.cli(repo, "task", "handoff", tid)))

    def test_shared_branch_is_named_for_tasks_in_flight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            first = self.make_task(repo)
            second = json.loads(ok(self.cli(repo, "task", "new", "--title", "u", "--objective", "o", "--json")))["task_id"]
            ok(self.cli(repo, "task", "prompt", second, "--stdin", stdin=b"p\n"))
            text = ok(self.cli(repo, "task", "handoff", first))
            self.assertIn(f"is shared by tasks in flight: {second}", text)

    def test_closure_commit_date_is_stored_in_utc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            commit(repo, "a.txt", "a\n")
            head = git(["rev-parse", "HEAD"], repo).decode().strip()
            res = json.loads(ok(self.cli(repo, "task", "close", tid, "--as", "merged", "--commit", head[:10], "--json")))
            self.assertTrue(res["commit_date"].endswith("+00:00"), res["commit_date"])
            text = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn(f"(committed {res['commit_date']})", text)
            self.assertRegex(text, r"- Closure \[reported\]: merged, commit \S+ \(committed \S+\), recorded by owner")


if __name__ == "__main__":
    unittest.main()
