from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any

from agentledger.runs import workspace_digest
from agentledger.snapshot import collect_snapshot
from tests.test_verify import GIT, _setup_task, git, init_repo, run_cli


def run_json(repo: Path, store: Path, argv: list[str], *extra: str, actor: str = "worker-1") -> tuple[int, dict[str, Any]]:
    args = ["run", "TASK-0001", "--repo", str(repo), "--store", str(store), "--actor", actor, "--json", *extra, "--", *argv]
    res = run_cli(args)
    text = res.stdout.decode("utf-8")
    return res.returncode, (json.loads(text) if text.strip().startswith("{") else {})


@unittest.skipUnless(GIT, "Git is required")
class RecordedRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.repo = init_repo(Path(self._tmp.name) / "my repo \u00e9")
        self.store = Path(self._tmp.name) / "store"
        _setup_task(self.repo, self.store, allowed=["allowed_dir/"])

    def test_successful_run_is_recorded_without_touching_the_tree(self) -> None:
        before = git(["status", "--porcelain=v2"], self.repo)
        code, rec = run_json(self.repo, self.store, [sys.executable, "-c", "print('hello run')"])
        self.assertEqual(code, 0)
        self.assertEqual(git(["status", "--porcelain=v2"], self.repo), before)
        self.assertEqual(rec["run_id"], "run-0001")
        self.assertEqual(rec["exit_code"], 0)
        self.assertFalse(rec["timed_out"])
        self.assertEqual(rec["actor"], "worker-1")
        self.assertEqual(rec["provenance"], "observed")
        self.assertEqual(rec["argv"][1:], ["-c", "print('hello run')"])
        out_file = next(self.store.rglob("run-0001.out"))
        data = out_file.read_bytes()
        self.assertIn(b"hello run", data)
        self.assertEqual(rec["output_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(rec["workspace_before"]["digest"], rec["workspace_after"]["digest"])

    def test_non_json_mode_shows_output_and_summary(self) -> None:
        res = run_cli(["run", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store), "--", sys.executable, "-c", "print('visible')"])
        self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
        self.assertIn("visible", res.stdout.decode("utf-8"))
        self.assertIn("run-0001 recorded", res.stderr.decode("utf-8"))

    def test_failing_command_keeps_its_exit_code(self) -> None:
        code, rec = run_json(self.repo, self.store, [sys.executable, "-c", "import sys; sys.exit(3)"])
        self.assertEqual(code, 3)
        self.assertEqual(rec["exit_code"], 3)

    def test_timeout_is_recorded(self) -> None:
        code, rec = run_json(self.repo, self.store, [sys.executable, "-c", "import time; time.sleep(30)"], "--timeout", "1")
        self.assertEqual(code, 124)
        self.assertTrue(rec["timed_out"])
        self.assertIsNone(rec["exit_code"])

    def test_command_that_cannot_start_is_recorded(self) -> None:
        code, rec = run_json(self.repo, self.store, ["agentledger-no-such-command-xyz"])
        self.assertEqual(code, 127)
        self.assertIsNone(rec["exit_code"])
        self.assertTrue(rec["start_error"])

    def test_workspace_digest_tracks_changes_and_matches_a_later_snapshot(self) -> None:
        script = "open('allowed_dir/new.py','w').write('x = 1\\n')"
        code, rec = run_json(self.repo, self.store, [sys.executable, "-c", script])
        self.assertEqual(code, 0)
        self.assertNotEqual(rec["workspace_before"]["digest"], rec["workspace_after"]["digest"])
        later = workspace_digest(collect_snapshot(self.repo, max_paths=None))
        self.assertEqual(later["digest"], rec["workspace_after"]["digest"])
        (self.repo / "allowed_dir" / "new.py").write_text("x = 2\n", encoding="utf-8")
        changed = workspace_digest(collect_snapshot(self.repo, max_paths=None))
        self.assertNotEqual(changed["digest"], rec["workspace_after"]["digest"])

    def test_large_output_is_truncated_but_hashed_in_full(self) -> None:
        size = 1_500_000
        code, rec = run_json(self.repo, self.store, [sys.executable, "-c", f"import sys; sys.stdout.write('x' * {size})"])
        self.assertEqual(code, 0)
        self.assertEqual(rec["output_bytes"], size)
        self.assertTrue(rec["output_truncated"])
        self.assertEqual(rec["output_sha256"], hashlib.sha256(b"x" * size).hexdigest())
        stored = next(self.store.rglob("run-0001.out")).read_bytes()
        self.assertLess(len(stored), 1_100_000)
        self.assertIn(b"bytes omitted by agentledger", stored)

    def test_shell_mode(self) -> None:
        code, rec = run_json(self.repo, self.store, ["echo", "shell-ok"], "--shell")
        self.assertEqual(code, 0)
        self.assertTrue(rec["shell"])
        self.assertIn(b"shell-ok", next(self.store.rglob("run-0001.out")).read_bytes())

    def test_task_show_lists_runs_and_export_contains_them(self) -> None:
        run_json(self.repo, self.store, [sys.executable, "-c", "print(1)"])
        run_json(self.repo, self.store, [sys.executable, "-c", "import sys; sys.exit(1)"], actor="technical-lead")
        shown = run_cli(["task", "show", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store), "--json"])
        info = json.loads(shown.stdout.decode("utf-8"))
        self.assertEqual([r["run_id"] for r in info["runs"]], ["run-0001", "run-0002"])
        self.assertEqual([r["actor"] for r in info["runs"]], ["worker-1", "technical-lead"])
        self.assertEqual([r["exit_code"] for r in info["runs"]], [0, 1])
        text = run_cli(["task", "show", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store)]).stdout.decode("utf-8")
        self.assertIn("Command runs [observed]: 2", text)
        zip_path = Path(self._tmp.name) / "export.zip"
        exp = run_cli(["export", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store), "--out", str(zip_path)])
        self.assertEqual(exp.returncode, 0, exp.stderr.decode(errors="replace"))
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        self.assertIn("TASK-0001/runs/run-0001.json", names)
        self.assertIn("TASK-0001/runs/run-0001.out", names)

    def test_usage_errors_exit_2(self) -> None:
        no_cmd = run_cli(["run", "TASK-0001", "--repo", str(self.repo), "--store", str(self.store)])
        self.assertEqual(no_cmd.returncode, 2)
        bad_task = run_cli(["run", "TASK-0099", "--repo", str(self.repo), "--store", str(self.store), "--", sys.executable, "-c", "pass"])
        self.assertEqual(bad_task.returncode, 2)
        self.assertFalse(list(self.store.rglob("run-0001.json")))


if __name__ == "__main__":
    unittest.main()
