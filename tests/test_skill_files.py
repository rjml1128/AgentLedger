"""AL-SKILL-001: the skill folder is self-contained and its documented commands exist."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "agentledger"
# Project-level records the skill tells the reader to open; they live outside the skill folder on purpose.
PROJECT_FILES = {"project-history/GOVERNANCE.md", "project-history/decisions/DECISION_REGISTER.md"}
PATH_RE = re.compile(r"`((?:procedures|templates|references)/[A-Za-z0-9_.-]+\.md)`")
COMMAND_RE = re.compile(r"python -m agentledger ((?:task|report) [a-z]+|[a-z]+)")
REQUIRED_TEMPLATE_WORDS = {
    "STATE_CARD.md": ["Dispatch state", "Safest next action", "Evidence needed first", "NOT FOUND"],
    "INTERRUPTION_RECORD.md": ["Dispatch state", "Retry rule", "Preserve", "outside the allowed paths"],
    "ORCHESTRATOR_AGENTS.md": ["First thing in a new session", "task handoff", "Reviewing a report and a diff", "The human in the loop", "When you are cut off", "Two executors at the same time", "git worktree add"],
}


def skill_markdown() -> list[Path]:
    return sorted(SKILL.rglob("*.md"))


class SkillFilesTests(unittest.TestCase):
    def test_front_matter_names_the_skill(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", text)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1).strip(), "agentledger")
        self.assertTrue(0 < len(match.group(2).strip()) <= 1024)

    def test_every_file_the_skill_names_exists(self) -> None:
        for path in skill_markdown():
            text = path.read_text(encoding="utf-8")
            for name in PATH_RE.findall(text):
                self.assertTrue((SKILL / name).is_file(), f"{path.name} names {name}, which does not exist")

    def test_project_files_named_are_the_declared_ones_and_exist(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for name in PROJECT_FILES:
            self.assertIn(name, text)
            self.assertTrue((ROOT / name).is_file(), name)

    def test_no_skill_file_points_outside_the_skill_with_a_relative_path(self) -> None:
        for path in skill_markdown():
            self.assertNotIn("](../", path.read_text(encoding="utf-8"), path.name)

    def test_every_documented_command_exists(self) -> None:
        seen: set[str] = set()
        for path in skill_markdown():
            seen.update(COMMAND_RE.findall(path.read_text(encoding="utf-8")))
        self.assertTrue({"task new", "task prompt", "task verdict", "run", "verify", "report import", "export"} <= seen, seen)
        for command in sorted(seen):
            result = subprocess.run(
                [sys.executable, "-m", "agentledger", *command.split(), "--help"],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, f"{command}: {result.stderr}")

    def test_every_documented_option_exists_in_the_help(self) -> None:
        text = (SKILL / "references" / "CLI.md").read_text(encoding="utf-8")
        combined = ""
        for command in ("task new", "task prompt", "task note", "task handoff", "task dispatch", "task show", "task list", "task close", "task verdict", "snapshot", "diff", "report import", "report check", "verify", "run", "export", "rules set", "task closeout", "report template", "task check", "guide", "rules add", "rules propose", "rules confirm", "rules retire", "rules show", "rules export", "rules check", "project handoff"):
            combined += subprocess.run([sys.executable, "-m", "agentledger", *command.split(), "--help"],
                                       cwd=ROOT, capture_output=True, text=True, timeout=60).stdout
        for option in sorted(set(re.findall(r"`(--[a-z][a-z0-9-]+)", text))):
            self.assertIn(option, combined, f"CLI.md documents {option}, which no command accepts")

    def test_templates_have_their_required_fields(self) -> None:
        for name, words in REQUIRED_TEMPLATE_WORDS.items():
            text = (SKILL / "templates" / name).read_text(encoding="utf-8")
            for word in words:
                self.assertIn(word, text, f"{name} lacks {word}")

    def test_skill_files_are_ascii_and_have_no_trailing_spaces(self) -> None:
        for path in skill_markdown():
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.isascii(), f"{path.name} has non-ASCII characters")
            for number, line in enumerate(text.splitlines(), 1):
                self.assertEqual(line, line.rstrip(), f"{path.name}:{number} has trailing spaces")


if __name__ == "__main__":
    unittest.main()
