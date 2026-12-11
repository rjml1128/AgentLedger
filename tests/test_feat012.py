"""AL-FEAT-012: `guide` - the workflow for an orchestrator, executor, reviewer or owner, printed from inside the package."""
from __future__ import annotations

import os
import re
import shlex
import tempfile
import unittest
from pathlib import Path

from agentledger.cli import _build_parser
from agentledger.guide import COLD_START_QUESTIONS, TOPICS, guide_text
from tests.test_board import ok
from tests.test_store import run_cli

ROOT = Path(__file__).resolve().parents[1]


def command_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.startswith("    python -m agentledger ")]


class GuideCommandTests(unittest.TestCase):
    def test_no_topic_lists_the_four_guides(self) -> None:
        text = ok(run_cli(["guide"]))
        for topic in ("orchestrator", "executor", "reviewer", "owner"):
            self.assertIn(f"  {topic}: ", text)

    def test_each_guide_prints_and_an_unknown_topic_is_refused(self) -> None:
        for topic in TOPICS:
            self.assertIn(f"AgentLedger guide: {topic}", ok(run_cli(["guide", topic])))
        self.assertEqual(run_cli(["guide", "manager"]).returncode, 2)

    def test_it_works_outside_a_repository(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                self.assertIn("cold start", ok(run_cli(["guide", "orchestrator"])).lower())
            finally:
                os.chdir(old)

    def test_the_text_is_ascii_and_has_no_angle_bracket_placeholders_in_commands(self) -> None:
        for topic in TOPICS:
            text = guide_text(topic)
            text.encode("ascii")
            for line in command_lines(text):
                self.assertNotRegex(line, r"<[A-Za-z]", line)


class GuideStaysTrueTests(unittest.TestCase):
    def test_every_command_in_every_guide_parses_against_the_real_command_line(self) -> None:
        parser = _build_parser()
        seen = 0
        for topic in TOPICS:
            for line in command_lines(guide_text(topic)):
                tokens = shlex.split(line)[3:]
                if "--" in tokens:
                    tokens = tokens[: tokens.index("--")]
                try:
                    parser.parse_args(tokens)
                except SystemExit as exc:
                    self.fail(f"{topic} guide teaches a command the tool does not accept (exit {exc.code}): {line}")
                seen += 1
        self.assertGreater(seen, 25)

    def test_the_orchestrator_guide_prints_every_cold_start_question(self) -> None:
        text = guide_text("orchestrator")
        for question in COLD_START_QUESTIONS:
            self.assertIn(question, text)

    def test_the_delegate_procedure_carries_the_same_questions(self) -> None:
        delegate = (ROOT / "skills" / "agentledger" / "procedures" / "delegate.md").read_text(encoding="utf-8")
        for question in COLD_START_QUESTIONS:
            self.assertIn(question, delegate)

    def test_the_guides_teach_what_the_experiment_got_wrong(self) -> None:
        text = guide_text("orchestrator")
        for expected in (
            "python -m agentledger",
            "never inside a shell here-string",
            "SAME task",
            "--allowed takes one list of paths",
            "never angle brackets",
            "never the executor's name",
            "COMMAND --help",
        ):
            self.assertIn(expected, text)
        self.assertIn("task closeout", guide_text("owner"))
        self.assertIn("task check", guide_text("owner"))
        self.assertIn("you never record a verdict", guide_text("executor"))
        self.assertRegex(guide_text("owner"), r"Orchestrator: none of them")


if __name__ == "__main__":
    unittest.main()
