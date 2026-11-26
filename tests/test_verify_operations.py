from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_verify import GIT, _import_and_end, _setup_task, git, init_repo, run_cli

_ENV = {
    "GIT_AUTHOR_NAME": "AgentLedger Test",
    "GIT_AUTHOR_EMAIL": "agentledger-test@example.invalid",
    "GIT_COMMITTER_NAME": "AgentLedger Test",
    "GIT_COMMITTER_EMAIL": "agentledger-test@example.invalid",
    "GIT_EDITOR": "true",
    "GIT_TERMINAL_PROMPT": "0",
}


def run_git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    env.update(_ENV)
    result = subprocess.run(["git", *args], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if check and result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace')}")
    return result


def conflicting_merge(repo: Path) -> None:
    """Leave repo on main in the middle of a conflicted merge of branch 'side' (both changed allowed_dir/a.py)."""
    run_git(["switch", "-c", "side"], repo)
    (repo / "allowed_dir" / "a.py").write_text("a = 'side'\n", encoding="utf-8")
    run_git(["commit", "-am", "side change"], repo)
    run_git(["switch", "main"], repo)
    (repo / "allowed_dir" / "a.py").write_text("a = 'main'\n", encoding="utf-8")
    run_git(["commit", "-am", "main change"], repo)
    if run_git(["merge", "side"], repo, check=False).returncode == 0:
        raise AssertionError("expected the merge to conflict")


def verify_json(repo: Path, store: Path) -> dict:
    res = run_cli(["verify", "TASK-0001", "--repo", str(repo), "--store", str(store), "--json"])
    assert res.returncode == 0, res.stderr.decode(errors="replace")
    return json.loads(res.stdout.decode("utf-8"))


@unittest.skipUnless(GIT, "Git is required")
class VerifyOperationStateTests(unittest.TestCase):
    def test_clean_snapshots_keep_the_top_ceiling(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "b.py").write_text("b = 1\n", encoding="utf-8")
            _import_and_end(repo, store, "TASK-0001", "## Files changed\n- created: allowed_dir/b.py\n")
            data = verify_json(repo, store)
            self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
            self.assertEqual(data["operation_checks"]["baseline"]["state"], "none")
            self.assertEqual(data["operation_checks"]["end"]["state"], "none")

    def test_end_snapshot_in_the_middle_of_a_merge_lowers_the_ceiling(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            _setup_task(repo, store, allowed=["allowed_dir/"])
            conflicting_merge(repo)
            _import_and_end(repo, store, "TASK-0001", "## Files changed\n- modified: allowed_dir/a.py\n")
            before = git(["status", "--porcelain=v2"], repo)
            data = verify_json(repo, store)
            self.assertEqual(git(["status", "--porcelain=v2"], repo), before)
            self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
            self.assertEqual(data["operation_checks"]["end"]["state"], "in_progress")
            self.assertEqual(data["operation_checks"]["end"]["operations"], ["merge"])
            self.assertTrue(any("end snapshot" in r and "merge" in r for r in data["reasons"]), data["reasons"])

    def test_baseline_in_the_middle_of_an_operation_lowers_the_ceiling(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            conflicting_merge(repo)
            _setup_task(repo, store, allowed=["allowed_dir/"])
            run_git(["merge", "--abort"], repo)
            (repo / "allowed_dir" / "b.py").write_text("b = 1\n", encoding="utf-8")
            _import_and_end(repo, store, "TASK-0001", "## Files changed\n- created: allowed_dir/b.py\n")
            data = verify_json(repo, store)
            self.assertEqual(data["operation_checks"]["baseline"]["state"], "in_progress")
            self.assertEqual(data["operation_checks"]["end"]["state"], "none")
            self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
            self.assertTrue(any(r.startswith("baseline snapshot") for r in data["reasons"]), data["reasons"])

    def test_contradiction_still_wins_over_operation_state(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            _setup_task(repo, store, allowed=["allowed_dir/"])
            conflicting_merge(repo)
            _import_and_end(repo, store, "TASK-0001", "## Files changed\n- modified: allowed_dir/never_touched.py\n")
            data = verify_json(repo, store)
            self.assertEqual(data["mechanical_ceiling"], "needs_changes")

    def test_snapshot_without_the_field_warns_but_does_not_lower_the_ceiling(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "b.py").write_text("b = 1\n", encoding="utf-8")
            _import_and_end(repo, store, "TASK-0001", "## Files changed\n- created: allowed_dir/b.py\n")
            baselines = sorted(store.rglob("baseline*.json"))
            self.assertEqual(len(baselines), 1)
            snap = json.loads(baselines[0].read_text(encoding="utf-8"))
            snap["current_worktree"].pop("operation_in_progress", None)
            for wt in snap.get("worktrees", []):
                wt.pop("operation_in_progress", None)
            baselines[0].write_text(json.dumps(snap), encoding="utf-8")
            data = verify_json(repo, store)
            self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
            self.assertIsNone(data["operation_checks"]["baseline"])
            self.assertTrue(any("no operation_in_progress field" in w for w in data["warnings"]), data["warnings"])


if __name__ == "__main__":
    unittest.main()
