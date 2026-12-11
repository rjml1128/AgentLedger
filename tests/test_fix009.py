"""AL-FIX-009: the short packet no longer points at sections it leaves out, note first lines appear in the summary, old closure dates are shown in UTC."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.handoff import _closure_sentence, timeline_lines
from tests.test_board import ok
from tests.test_store import run_cli
from tests.test_verify import init_repo


class OldDateTests(unittest.TestCase):
    def test_a_closure_stored_with_a_local_offset_is_shown_in_utc(self) -> None:
        closure = {"closed_as": "merged", "commit": "9eecffa", "commit_date": "2026-12-06T13:44:25+08:00", "at": "2026-12-07T10:01:15+00:00", "provenance": "reported"}
        self.assertIn("committed 2026-12-06T05:44:25+00:00 according to git", _closure_sentence(closure))
        events = [{"seq": 1, "at": "2026-12-07T10:01:15+00:00", "type": "task_closed", "actor": "owner", "provenance": "reported", "data": {"closed_as": "merged", "commit": "9eecffa", "commit_date": "2026-12-06T13:44:25+08:00"}}]
        self.assertIn("(committed 2026-12-06T05:44:25+00:00)", timeline_lines(events)[0])


class ShortPacketTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None):
        return run_cli([*args, "--repo", str(repo)], stdin_bytes=stdin)

    def task_with_notes(self, repo: Path, count: int = 1) -> str:
        tid = json.loads(ok(self.cli(repo, "task", "new", "--title", "t", "--objective", "o", "--json")))["task_id"]
        for n in range(count):
            ok(self.cli(repo, "task", "note", tid, "--stdin", "--kind", "decision", stdin=f"\nDecision number {n}: PR merged\nmore text\n".encode()))
        return tid

    def test_short_packet_does_not_point_at_sections_it_leaves_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.task_with_notes(repo)
            short = ok(self.cli(repo, "task", "handoff", tid, "--short"))
            full = ok(self.cli(repo, "task", "handoff", tid))
            self.assertIn("This is the SHORT packet", short)
            self.assertIn("notes in the full packet (run without --short) first", short)
            self.assertNotIn("notes below first", short)
            self.assertNotIn("read them below", short)
            self.assertIn("notes below first", full)
            self.assertIn("The first sections (up to \"Details\")", full)
            self.assertNotIn("SHORT packet", full)

    def test_first_line_of_each_decision_note_is_in_both_packets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.task_with_notes(repo)
            for flags in ((), ("--short",)):
                text = ok(self.cli(repo, "task", "handoff", tid, *flags))
                self.assertIn("  - note-0001.md [decision] by owner: Decision number 0: PR merged", text)
                self.assertNotIn("more text", text.split("## Timeline")[0])

    def test_more_than_eight_notes_are_counted_not_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.task_with_notes(repo, count=10)
            text = ok(self.cli(repo, "task", "handoff", tid, "--short"))
            head = text.split("## Timeline")[0]
            self.assertIn("Decision number 7: PR merged", head)
            self.assertNotIn("Decision number 8: PR merged", head)
            self.assertIn("[2 more review, gate, unverified, decision or check notes not shown here]", head)


if __name__ == "__main__":
    unittest.main()
