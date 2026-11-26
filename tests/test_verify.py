from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from agentledger.verify import parse_report, scope_matches

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git")


def git(args: list[str], cwd: Path) -> bytes:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr.decode(errors="replace"))
    return result.stdout


def init_repo(root: Path, *, branch: str = "main") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    git(["init", "-b", branch], root)
    git(["config", "user.name", "AgentLedger Test"], root)
    git(["config", "user.email", "agentledger-test@example.invalid"], root)
    (root / "allowed_dir").mkdir(exist_ok=True)
    (root / "allowed_dir" / "a.py").write_text("a = 1\n", encoding="utf-8")
    (root / "excluded_dir").mkdir(exist_ok=True)
    (root / "excluded_dir" / "secret.txt").write_text("secret\n", encoding="utf-8")
    (root / "other.txt").write_text("other\n", encoding="utf-8")
    git(["add", "."], root)
    git(["commit", "-m", "initial"], root)
    return root


def run_cli(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    return subprocess.run(
        [sys.executable, "-m", "agentledger", *args],
        cwd=cwd or REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def _setup_task(repo: Path, store: Path, *, allowed: list[str] | None = None, excluded: list[str] | None = None) -> str:
    cmd = ["task", "new", "--repo", str(repo), "--store", str(store), "--title", "Verify test", "--objective", "Test"]
    if allowed:
        cmd.extend(["--allowed", *allowed])
    if excluded:
        cmd.extend(["--excluded", *excluded])
    res = run_cli(cmd)
    assert res.returncode == 0, res.stderr.decode(errors="replace")
    return "TASK-0001"


def _import_and_end(repo: Path, store: Path, task_id: str, report_text: str, *, take_end: bool = True, executor: str = "worker-1") -> None:
    rep_file = store.parent / "report.md"
    rep_file.write_text(report_text, encoding="utf-8")
    r_rep = run_cli(["report", "import", task_id, "--repo", str(repo), "--store", str(store), "--file", str(rep_file), "--executor", executor])
    assert r_rep.returncode == 0, r_rep.stderr.decode(errors="replace")
    if take_end:
        r_end = run_cli(["snapshot", "--repo", str(repo), "--store", str(store), "--task", task_id, "--label", "end"])
        assert r_end.returncode == 0, r_end.stderr.decode(errors="replace")


@unittest.skipUnless(GIT, "Git is required")
class VerifyAndVerdictTests(unittest.TestCase):
    def test_parser_fixture_exact(self):
        fixture = (
            "3. Files Created / Modified\n"
            "Checked against final git status --porcelain=v2 --branch:\n"
            "Modified: README.md (Quick start section only)\n"
            "Created: agentledger/store.py\n"
            "Created: agentledger/cli.py\n"
            "Created: agentledger/__main__.py\n"
            "Created: scripts/agentledger.py\n"
            "Created: tests/test_store.py\n"
            "Created: docs/QUICKSTART.md (25 lines, <= 60 lines)\n"
            "External temp files (outside repo): %TEMP%\\al-m1-baseline.json, %TEMP%\\al-m1-end.json\n"
            "No discrepancy with git status --porcelain=v2 --branch.\n"
        )
        parsed = parse_report(fixture)
        self.assertTrue(parsed["claims_parsed"])
        self.assertEqual(
            parsed["claimed_files"],
            [
                {"action": "modified", "path": "README.md"},
                {"action": "created", "path": "agentledger/store.py"},
                {"action": "created", "path": "agentledger/cli.py"},
                {"action": "created", "path": "agentledger/__main__.py"},
                {"action": "created", "path": "scripts/agentledger.py"},
                {"action": "created", "path": "tests/test_store.py"},
                {"action": "created", "path": "docs/QUICKSTART.md"},
            ],
        )
        self.assertEqual(
            parsed["external_paths"],
            [r"%TEMP%\al-m1-baseline.json", r"%TEMP%\al-m1-end.json"],
        )

    def test_scope_matching_rules(self):
        self.assertTrue(scope_matches("agentledger", "agentledger/store.py"))
        self.assertTrue(scope_matches("agentledger/", "agentledger/store.py"))
        self.assertFalse(scope_matches("agentledger", "agentledger_old/x.py"))
        self.assertFalse(scope_matches("agentledger/", "agentledger_old/x.py"))

    def test_honest_report_corroborated_and_test_claims_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            (repo / "allowed_dir" / "b.py").write_text("b = 1\n", encoding="utf-8")
            report = (
                "## Files changed\n"
                "- modified: allowed_dir/a.py\n"
                "- created: allowed_dir/b.py\n"
                "## Tests\n"
                "- python -m unittest => Ran 1 test OK\n"
                "## Commands run\n"
                "- echo hi => exit 0\n"
            )
            _import_and_end(repo, store, tid, report)
            before_status = git(["status", "--porcelain=v2"], repo)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0, res.stderr.decode(errors="replace"))
            self.assertEqual(git(["status", "--porcelain=v2"], repo), before_status)

            data = json.loads(res.stdout.decode("utf-8"))
            self.assertEqual(data["mechanical_ceiling"], "no_mechanical_objections")
            self.assertEqual(data["counts"]["corroborated"], 2)
            self.assertEqual(data["counts"]["contradicted"], 0)
            self.assertTrue(all(c["status"] == "unverified: no captured evidence" for c in data["unverified_claims"]))
            self.assertGreaterEqual(len(data["unverified_claims"]), 2)

    def test_contradicted_claim_needs_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            report = "## Files changed\n- modified: allowed_dir/a.py\n"
            _import_and_end(repo, store, tid, report)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertEqual(data["mechanical_ceiling"], "needs_changes")
            self.assertEqual(data["counts"]["contradicted"], 1)

    def test_unreported_and_scope_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"], excluded=["excluded_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            (repo / "other.txt").write_text("outside\n", encoding="utf-8")
            (repo / "excluded_dir" / "secret.txt").write_text("touched\n", encoding="utf-8")
            report = "## Files changed\n- modified: allowed_dir/a.py\n"
            _import_and_end(repo, store, tid, report)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertEqual(data["mechanical_ceiling"], "needs_changes")
            self.assertIn("other.txt", data["unreported_changes"])
            self.assertIn("excluded_dir/secret.txt", data["unreported_changes"])
            violated_paths = {v["path"] for v in data["scope_violations"]}
            self.assertEqual(violated_paths, {"other.txt", "excluded_dir/secret.txt"})

    def test_preexisting_dirty_file_is_ambiguous_and_unverifiable(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            (repo / "allowed_dir" / "a.py").write_text("dirty before task\n", encoding="utf-8")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("edited again\n", encoding="utf-8")
            report = "## Files changed\n- modified: allowed_dir/a.py\n"
            _import_and_end(repo, store, tid, report)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertIn("allowed_dir/a.py", data["ambiguous_preexisting"])
            self.assertEqual(data["claim_evaluations"][0]["status"], "unverifiable")
            self.assertEqual(data["counts"]["unverifiable"], 1)

    def test_committed_changes_between_baseline_and_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("committed change\n", encoding="utf-8")
            git(["add", "allowed_dir/a.py"], repo)
            git(["commit", "-m", "work commit"], repo)
            report = "## Files changed\n- modified: allowed_dir/a.py\n"
            _import_and_end(repo, store, tid, report)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertTrue(data["base_checks"]["head_moved"])
            self.assertEqual(data["base_checks"]["commit_count"], 1)
            self.assertEqual(data["base_checks"]["committed_paths"], ["allowed_dir/a.py"])
            self.assertEqual(data["claim_evaluations"][0]["status"], "corroborated")

    def test_missing_end_snapshot_and_unparsable_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            _import_and_end(repo, store, tid, "No files section here.\n", take_end=False)
            res = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertFalse(data["claims_parsed"])
            self.assertEqual(data["mechanical_ceiling"], "unable_to_verify")

    def test_verdict_refuses_executor_self_approval_and_updates_task_show(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            _import_and_end(repo, store, tid, "## Files changed\n- modified: allowed_dir/a.py\n", executor="Alice")
            r_ver = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store)])
            self.assertEqual(r_ver.returncode, 0)

            before_status = git(["status", "--porcelain=v2"], repo)
            r_self = run_cli(
                ["task", "verdict", tid, "--repo", str(repo), "--store", str(store), "--verdict", "accepted", "--reviewer", "alice"]
            )
            self.assertEqual(r_self.returncode, 2)
            self.assertIn("executor cannot approve own work", r_self.stderr.decode("utf-8"))

            r_ok = run_cli(
                ["task", "verdict", tid, "--repo", str(repo), "--store", str(store), "--verdict", "accepted", "--reviewer", "Lead"]
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stderr.decode(errors="replace"))
            self.assertEqual(git(["status", "--porcelain=v2"], repo), before_status)

            r_show = run_cli(["task", "show", tid, "--repo", str(repo), "--store", str(store)])
            self.assertEqual(r_show.returncode, 0)
            out = r_show.stdout.decode("utf-8")
            self.assertIn("Verification [derived]:", out)
            self.assertIn("Verdict [reported]: accepted by Lead", out)


if __name__ == "__main__":
    unittest.main()
