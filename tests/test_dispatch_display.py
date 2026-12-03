"""AL-UX-003: task show lists the latest dispatch state of every prompt, not only the newest entry."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


def make_task(repo: Path, prompts: int = 2) -> None:
    result = run_cli(["task", "new", "--repo", str(repo), "--title", "t", "--objective", "o"])
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    for number in range(1, prompts + 1):  # AL-FIX-003: dispatch refuses a prompt number that is not recorded
        prompt_file = repo.parent / f"prompt-{number}.md"
        prompt_file.write_text(f"prompt {number}\n", encoding="utf-8")
        recorded = run_cli(["task", "prompt", "TASK-0001", "--repo", str(repo), "--file", str(prompt_file)])
        assert recorded.returncode == 0, recorded.stderr.decode(errors="replace")


def dispatch(repo: Path, state: str, *extra: str) -> None:
    result = run_cli(["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", state, *extra])
    assert result.returncode == 0, result.stderr.decode(errors="replace")


def show(repo: Path, *flags: str) -> str:
    result = run_cli(["task", "show", "TASK-0001", "--repo", str(repo), *flags])
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


class DispatchByPromptTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def test_a_retry_prompt_does_not_hide_the_earlier_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            make_task(repo)
            dispatch(repo, "prepared", "--prompt", "1")
            dispatch(repo, "attempted", "--prompt", "1", "--executor", "worker-b")
            dispatch(repo, "prepared", "--prompt", "2", "--note", "retry not yet sent")
            out = show(repo)
            self.assertIn("Dispatch state [reported]: prepared (3 history entries)", out)
            self.assertIn("    - prompt 1: attempted (executor worker-b)", out)
            self.assertIn("    - prompt 2: prepared (note: retry not yet sent)", out)
            self.assertLess(out.index("prompt 1: attempted"), out.index("prompt 2: prepared"))

    def test_each_prompt_keeps_its_own_latest_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            make_task(repo)
            dispatch(repo, "attempted", "--prompt", "1")
            dispatch(repo, "acknowledged", "--prompt", "1", "--executor", "w1")
            dispatch(repo, "attempted", "--prompt", "2")
            out = show(repo)
            self.assertIn("    - prompt 1: acknowledged (executor w1)", out)
            self.assertIn("    - prompt 2: attempted\n", out)
            self.assertNotIn("prompt 1: attempted", out)

    def test_entries_without_a_prompt_number_are_listed_last_and_named(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            make_task(repo)
            dispatch(repo, "uncertain")
            dispatch(repo, "attempted", "--prompt", "1")
            out = show(repo)
            self.assertLess(out.index("prompt 1: attempted"), out.index("no prompt number: uncertain"))

    def test_no_dispatch_adds_no_section_and_json_carries_the_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            make_task(repo)
            self.assertNotIn("Dispatch by prompt", show(repo))
            dispatch(repo, "attempted", "--prompt", "1", "--executor", "w1")
            data = json.loads(show(repo, "--json"))
            rows = data["dispatch"]["by_prompt"]
            self.assertEqual([(r["prompt_number"], r["state"], r["executor"]) for r in rows], [(1, "attempted", "w1")])


if __name__ == "__main__":
    unittest.main()
