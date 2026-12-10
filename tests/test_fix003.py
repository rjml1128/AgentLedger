"""AL-FIX-003: dispatch refuses an unrecorded prompt, a verdict is recorded by its reviewer, task show counts what is unverified."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


def ok(result) -> str:
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode("utf-8")


class Fix003Tests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ.pop("AGENTLEDGER_ACTOR", None)

    def new_task(self, tmp: str) -> Path:
        repo = init_repo(Path(tmp) / "repo")
        ok(run_cli(["task", "new", "--repo", str(repo), "--title", "t", "--objective", "o", "--allowed", "app.py"]))
        return repo

    def test_dispatch_refuses_a_prompt_number_that_is_not_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            refused = run_cli(["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", "prepared", "--prompt", "1"])
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("prompt 1 is not recorded", refused.stderr.decode(errors="replace"))
            self.assertIn("dispatch state: not_recorded", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))
            # no prompt number: still allowed; after the prompt is recorded, the number is accepted
            ok(run_cli(["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", "prepared"]))
            prompt_file = Path(tmp) / "p.md"
            prompt_file.write_text("do it\n", encoding="utf-8")
            ok(run_cli(["task", "prompt", "TASK-0001", "--repo", str(repo), "--file", str(prompt_file)]))
            ok(run_cli(["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", "attempted", "--prompt", "1"]))
            refused_two = run_cli(["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", "attempted", "--prompt", "2"])
            self.assertNotEqual(refused_two.returncode, 0)

    def test_a_verdict_is_recorded_by_its_reviewer_unless_an_actor_is_given(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            ok(run_cli(["task", "verdict", "TASK-0001", "--repo", str(repo), "--verdict", "accepted", "--reviewer", "lead"]))
            self.assertIn("recorded by lead", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))
            ok(run_cli(["task", "verdict", "TASK-0001", "--repo", str(repo), "--verdict", "accepted", "--reviewer", "lead", "--actor", "scribe"]))
            self.assertIn("recorded by scribe", ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])))

    def test_task_show_lists_what_the_latest_verification_left_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.new_task(tmp)
            (repo / "app.py").write_text("print('x')\n", encoding="utf-8")
            report = Path(tmp) / "report.md"
            report.write_text(
                "## Files changed\n- modified: app.py\n## Tests\n- python -m unittest => OK\n## Open risks\nnone\n",
                encoding="utf-8",
            )
            ok(run_cli(["snapshot", "--repo", str(repo), "--task", "TASK-0001", "--label", "end"]))
            ok(run_cli(["report", "import", "TASK-0001", "--repo", str(repo), "--file", str(report), "--executor", "worker-1"]))
            ok(run_cli(["verify", "TASK-0001", "--repo", str(repo)]))
            shown = ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo)]))
            tail = shown.split("Not yet recorded / unknown [unknown]:", 1)[1]
            self.assertIn("non-file claim(s) in the report are unverified", tail)
            self.assertIn("1 command or test claim(s) cite no recorded run", tail)
            info = json.loads(ok(run_cli(["task", "show", "TASK-0001", "--repo", str(repo), "--json"])))
            self.assertTrue(any("cite no recorded run" in item for item in info["unknowns"]))


if __name__ == "__main__":
    unittest.main()
