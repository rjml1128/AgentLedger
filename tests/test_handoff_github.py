"""AL-FIX-005: the handoff packet says that GitHub state is not in the ledger."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_store import run_cli
from tests.test_verify import init_repo


class HandoffGithubTests(unittest.TestCase):
    def test_the_packet_tells_the_reader_to_ask_the_owner_about_pull_request_ci_and_merge(self) -> None:
        with mock.patch.dict(os.environ):
            os.environ.pop("AGENTLEDGER_HOME", None)
            with tempfile.TemporaryDirectory() as tmp:
                repo = init_repo(Path(tmp) / "repo")
                created = run_cli(["task", "new", "--title", "t", "--objective", "o", "--allowed", "src", "--repo", str(repo)])
                self.assertEqual(created.returncode, 0, created.stderr.decode(errors="replace"))
                result = run_cli(["task", "handoff", "TASK-0001", "--repo", str(repo)])
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
                text = result.stdout.decode("utf-8")
                self.assertIn("The ledger does not see GitHub", text)
                self.assertIn("task note --kind decision", text)


if __name__ == "__main__":
    unittest.main()
