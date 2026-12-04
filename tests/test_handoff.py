"""AL-FEAT-003: task handoff prints a paste-able, read-only packet for one task."""
from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


def ok(result) -> str:
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


class HandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None) -> str:
        argv = list(args)
        if argv[0] == "task":
            argv = [argv[0], argv[1], *argv[2:], "--repo", str(repo)]
        elif argv[0] == "run":
            argv = [argv[0], argv[1], "--repo", str(repo), *argv[2:]]
        else:
            argv = [*argv, "--repo", str(repo)]
        return ok(run_cli(argv, stdin_bytes=stdin) if stdin is not None else run_cli(argv))

    def start(self, tmp: str) -> Path:
        repo = init_repo(Path(tmp) / "repo")
        self.cli(repo, "task", "new", "--title", "Demo task", "--objective", "Make the demo work", "--allowed", "allowed_dir", "--check", "python -c pass")
        return repo

    def handoff(self, repo: Path, *extra: str) -> str:
        return self.cli(repo, "task", "handoff", "TASK-0001", *extra)

    def test_the_next_safe_action_follows_the_recorded_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            self.assertIn("No prompt is recorded yet", self.handoff(repo))
            prompt = Path(tmp) / "p.md"
            prompt.write_text("Do the thing\n", encoding="utf-8")
            self.cli(repo, "task", "prompt", "TASK-0001", "--file", str(prompt))
            self.assertIn("recorded but not dispatched", self.handoff(repo))
            self.cli(repo, "task", "dispatch", "TASK-0001", "--state", "attempted", "--prompt", "1", "--executor", "codex")
            self.assertIn("has not been imported yet", self.handoff(repo))
            report = Path(tmp) / "r.md"
            report.write_text("## Files changed\n- modified: allowed_dir/a.py\n", encoding="utf-8")
            self.cli(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            self.assertIn("Run `agentledger verify TASK-0001`", self.handoff(repo))
            self.assertIn("No diff is recorded", self.handoff(repo))
            self.cli(repo, "verify", "TASK-0001")
            self.assertIn("The review is open", self.handoff(repo))
            self.cli(repo, "task", "verdict", "TASK-0001", "--verdict", "needs_changes", "--reviewer", "lead", "--note", "scope")
            packet = self.handoff(repo)
            self.assertIn("A verdict is recorded: needs_changes by lead", packet)
            self.assertIn("Latest verdict [reported]: needs_changes by lead", packet)

    def test_the_packet_carries_what_a_replacement_needs_to_review(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            prompt = Path(tmp) / "p.md"
            prompt.write_text("EXACT PROMPT TEXT: touch only allowed_dir\n", encoding="utf-8")
            self.cli(repo, "task", "prompt", "TASK-0001", "--file", str(prompt))
            self.cli(repo, "task", "dispatch", "TASK-0001", "--state", "attempted", "--prompt", "1", "--executor", "codex")
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            (repo / "brand_new.py").write_text("new = 1\n", encoding="utf-8")
            self.cli(repo, "run", "TASK-0001", "--actor", "codex", "--", "python", "-c", "pass")
            self.cli(repo, "snapshot", "--task", "TASK-0001", "--label", "end")
            report = Path(tmp) / "r.md"
            report.write_text("## Files changed\n- modified: allowed_dir/a.py\nREPORT BODY \u2713\n", encoding="utf-8")
            self.cli(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            self.cli(repo, "verify", "TASK-0001")
            self.cli(repo, "diff", "TASK-0001")
            self.cli(repo, "task", "note", "TASK-0001", "--kind", "review", "--prompt", "1", "--stdin", stdin=b"Rejected: blue button at rest.\n")
            self.cli(repo, "task", "note", "TASK-0001", "--kind", "gate", "--stdin", stdin=b"Next prompt waits for CI.\n")
            self.cli(repo, "task", "note", "TASK-0001", "--kind", "unverified", "--stdin", stdin=b"Layout not seen rendered.\n")
            packet = self.handoff(repo)
            for expected in (
                "# Handoff: TASK-0001 - Demo task",
                "Make the demo work",
                "EXACT PROMPT TEXT: touch only allowed_dir",
                "REPORT BODY \u2713",
                "Rejected: blue button at rest.",
                "Next prompt waits for CI.",
                "Layout not seen rendered.",
                "[review, prompt 1]",
                "Gate notes: 1",
                "Notes about what was not verified: 1",
                "run-0001 exit 0",
                "diff --git a/allowed_dir/a.py b/allowed_dir/a.py",
                "diff --git a/brand_new.py b/brand_new.py",
                "Prompt 1 dispatch [reported]: attempted, executor codex",
                "Mechanical ceiling [derived]",
            ):
                self.assertIn(expected, packet)
            order = [packet.index(h) for h in ("## Read this first", "## Task", "## State", "## Notes", "## Prompts", "## Reports", "## Verification", "## Command runs", "## Diff")]
            self.assertEqual(order, sorted(order))
            self.assertNotRegex(packet, r"(?m)^## Base Checks")  # the verification report's headings sit one level lower

    def test_earlier_prompts_and_reports_are_one_line_unless_full_is_given(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            for n, body in ((1, "FIRST PROMPT BODY"), (2, "SECOND PROMPT BODY")):
                path = Path(tmp) / f"p{n}.md"
                path.write_text(f"Prompt {n} title\n{body}\n", encoding="utf-8")
                self.cli(repo, "task", "prompt", "TASK-0001", "--file", str(path))
            default = self.handoff(repo)
            self.assertIn("SECOND PROMPT BODY", default)
            self.assertNotIn("FIRST PROMPT BODY", default)
            self.assertIn("Prompt 1 title  [text omitted; use --full]", default)
            self.assertIn("FIRST PROMPT BODY", self.handoff(repo, "--full"))

    def test_the_diff_can_be_left_out_or_is_left_out_when_too_large_and_a_fence_survives_backticks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n" * 50, encoding="utf-8")
            self.cli(repo, "diff", "TASK-0001")
            self.assertNotIn("diff --git", self.handoff(repo, "--no-diff"))
            self.assertIn("--no-diff", self.handoff(repo, "--no-diff"))
            small = self.handoff(repo, "--max-diff-chars", "50")
            self.assertNotIn("diff --git", small)
            self.assertIn("over the limit of 50", small)
            self.assertIn("1 file changed", small)  # the stat stays
            self.cli(repo, "task", "note", "TASK-0001", "--kind", "decision", "--stdin", stdin=b"Use this:\n```\ncode\n```\nthen stop\n")
            packet = self.handoff(repo)
            self.assertIn("````\nUse this:\n```\ncode\n```\nthen stop\n````", packet)

    def test_out_writes_utf8_without_bom_and_the_ledger_is_not_changed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.start(tmp)
            report = Path(tmp) / "r.md"
            report.write_bytes("## Files changed\r\nnaive caf\u00e9 \u2713\r\n".encode("utf-8"))  # CRLF on purpose: Windows editors write it
            self.cli(repo, "report", "import", "TASK-0001", "--file", str(report), "--executor", "codex")
            events = next(Path(tmp).rglob("events.jsonl"))
            before = events.read_bytes()
            target = Path(tmp) / "out" / "handoff.md"
            said = self.cli(repo, "task", "handoff", "TASK-0001", "--out", str(target))
            self.assertIn("Wrote", said)
            raw = target.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r\n", raw)  # CRLF in the stored report is normalized in the packet
            self.assertIn("naive caf\u00e9 \u2713", raw.decode("utf-8"))
            self.assertEqual(events.read_bytes(), before)
            self.assertIn("naive caf\u00e9 \u2713", self.handoff(repo))  # stdout is UTF-8 too
            self.assertEqual(events.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
