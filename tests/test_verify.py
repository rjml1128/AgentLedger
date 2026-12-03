from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from agentledger.cli import main as cli_main
from agentledger.verify import parse_report, scope_matches

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git")


GIT_TEST_IDENTITY = {
    "GIT_AUTHOR_NAME": "AgentLedger Test",
    "GIT_AUTHOR_EMAIL": "agentledger-test@example.invalid",
    "GIT_COMMITTER_NAME": "AgentLedger Test",
    "GIT_COMMITTER_EMAIL": "agentledger-test@example.invalid",
}


def git(args: list[str], cwd: Path) -> bytes:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env={**os.environ, **GIT_TEST_IDENTITY},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr.decode(errors="replace"))
    return result.stdout


_TEMPLATE_DIR: tempfile.TemporaryDirectory[str] | None = None
_TEMPLATE_REPO: Path | None = None


def _get_template_repo() -> Path:
    global _TEMPLATE_DIR, _TEMPLATE_REPO
    if _TEMPLATE_REPO is None:
        _TEMPLATE_DIR = tempfile.TemporaryDirectory()
        tpl = Path(_TEMPLATE_DIR.name) / "tpl"
        tpl.mkdir(parents=True, exist_ok=True)
        git(["init"], tpl)
        git(["symbolic-ref", "HEAD", "refs/heads/" + "main"], tpl)
        # Background auto-maintenance can create lock files while the template is copied (seen on CI).
        git(["config", "maintenance.auto", "false"], tpl)
        git(["config", "gc.auto", "0"], tpl)
        (tpl / "allowed_dir").mkdir(exist_ok=True)
        (tpl / "allowed_dir" / "a.py").write_text("a = 1\n", encoding="utf-8")
        (tpl / "excluded_dir").mkdir(exist_ok=True)
        (tpl / "excluded_dir" / "secret.txt").write_text("secret\n", encoding="utf-8")
        (tpl / "other.txt").write_text("other\n", encoding="utf-8")
        git(["add", "."], tpl)
        git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", "initial"], tpl)
        _TEMPLATE_REPO = tpl
    return _TEMPLATE_REPO


def init_repo(root: Path, *, branch: str = "main") -> Path:
    if branch == "main":
        shutil.copytree(_get_template_repo(), root, dirs_exist_ok=True)
        return root
    root.mkdir(parents=True, exist_ok=True)
    git(["init"], root)
    git(["symbolic-ref", "HEAD", "refs/heads/" + branch], root)
    (root / "allowed_dir").mkdir(exist_ok=True)
    (root / "allowed_dir" / "a.py").write_text("a = 1\n", encoding="utf-8")
    (root / "excluded_dir").mkdir(exist_ok=True)
    (root / "excluded_dir" / "secret.txt").write_text("secret\n", encoding="utf-8")
    (root / "other.txt").write_text("other\n", encoding="utf-8")
    git(["add", "."], root)
    git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", "initial"], root)
    return root


def run_cli(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[bytes]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        try:
            rc = cli_main(args)
        except SystemExit as exc:
            rc = int(exc.code) if isinstance(exc.code, int) else 2
    return subprocess.CompletedProcess(
        args=args,
        returncode=rc,
        stdout=out_buf.getvalue().encode("utf-8"),
        stderr=err_buf.getvalue().encode("utf-8"),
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
            # AL-FIX-002: the two command or test claims cite no recorded run, so the ceiling stays below the top one.
            self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")
            self.assertEqual(data["counts"]["command_claims_unrecorded"], 2)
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
            (repo / "other.txt").write_text("dirty out of scope before task\n", encoding="utf-8")
            store = Path(tmp) / "store"
            # Without hashes (--no-hash), pre-existing dirty files are ambiguous_preexisting.
            res_new = run_cli(
                ["task", "new", "--repo", str(repo), "--store", str(store), "--title", "NoHash", "--objective", "T", "--allowed", "allowed_dir/", "--no-hash"]
            )
            self.assertEqual(res_new.returncode, 0)
            (repo / "allowed_dir" / "a.py").write_text("edited again\n", encoding="utf-8")
            rep_file = Path(tmp) / "report.md"
            rep_file.write_text("## Files changed\n- modified: allowed_dir/a.py\n", encoding="utf-8")
            run_cli(["report", "import", "TASK-0001", "--repo", str(repo), "--store", str(store), "--file", str(rep_file)])
            run_cli(["snapshot", "--repo", str(repo), "--store", str(store), "--task", "TASK-0001", "--label", "end", "--no-hash"])

            res = run_cli(["verify", "TASK-0001", "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout.decode("utf-8"))
            self.assertIn("allowed_dir/a.py", data["ambiguous_preexisting"])
            self.assertEqual(data["claim_evaluations"][0]["status"], "unverifiable")
            self.assertEqual(data["counts"]["unverifiable"], 1)
            self.assertEqual(data["scope_unknown"][0]["path"], "other.txt")
            self.assertEqual(data["mechanical_ceiling"], "no_objections_with_unknowns")

    def test_preexisting_untracked_resolved_with_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            untracked_out = repo / "preexisting_out_of_scope.txt"
            untracked_out.write_text("untouched\n", encoding="utf-8")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["allowed_dir/"])
            (repo / "allowed_dir" / "a.py").write_text("a = 2\n", encoding="utf-8")
            _import_and_end(repo, store, tid, "## Files changed\n- modified: allowed_dir/a.py\n")

            res1 = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            self.assertEqual(res1.returncode, 0)
            d1 = json.loads(res1.stdout.decode("utf-8"))
            self.assertEqual(d1["scope_violations"], [])
            self.assertEqual(d1["mechanical_ceiling"], "no_mechanical_objections")

            # Now edit the pre-existing out-of-scope file -> classified changed + scope violation.
            untracked_out.write_text("edited!\n", encoding="utf-8")
            run_cli(["snapshot", "--repo", str(repo), "--store", str(store), "--task", tid, "--label", "end"])
            res2 = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--json"])
            d2 = json.loads(res2.stdout.decode("utf-8"))
            self.assertIn("preexisting_out_of_scope.txt", d2["observed_new_or_changed"])
            self.assertEqual(d2["scope_violations"][0]["path"], "preexisting_out_of_scope.txt")
            self.assertEqual(d2["mechanical_ceiling"], "needs_changes")

    def test_tolerant_plain_heading_and_crlf_fixture(self):
        plain_fixture = (
            "Files changed\n\n"
            "Checked against final git status --porcelain=v2 --branch (no discrepancies; the four pre-existing architecture/WORKSPACE_OBSERVATION_*.md files remain untracked):\n\n"
            "created: agentledger/verify.py\n"
            "created: skills/agentledger/templates/EXECUTOR_PROMPT_BOILERPLATE.md\n"
            "created: skills/agentledger/templates/EXECUTOR_REPORT.md\n"
            "created: tests/test_verify.py\n"
            "modified: agentledger/store.py\n"
            "modified: agentledger/cli.py\n"
            "modified: docs/QUICKSTART.md\n"
            "modified: tests/test_snapshot.py\n"
            "modified: tests/test_store.py\n\n"
            "(Note: python -m agentledger snapshot --task TASK-0001 --label end also wrote end-0002.json and appended snapshot_recorded inside .git/agentledger/tasks/TASK-0001/.)\n"
            "Commands run\n"
            "python -m agentledger task show TASK-0001 => exit 0\n"
        )
        p1 = parse_report(plain_fixture)
        self.assertTrue(p1["claims_parsed"])
        self.assertEqual(len(p1["claimed_files"]), 9)
        self.assertEqual(sum(1 for c in p1["claimed_files"] if c["action"] == "modified"), 5)
        self.assertEqual(sum(1 for c in p1["claimed_files"] if c["action"] == "created"), 4)
        self.assertEqual(p1["external_paths"], [])
        self.assertEqual(len(p1["unverified_claims"]), 1)

        md_bullets = "## Files changed\r\n" + "\r\n".join(
            f"- {c['action']}: {c['path']}" for c in p1["claimed_files"]
        ) + "\r\n"
        p2 = parse_report(md_bullets)
        self.assertTrue(p2["claims_parsed"])
        self.assertEqual(len(p2["claimed_files"]), 9)

    def test_report_encoding_tolerance_and_invalid_bytes(self):
        report_text = "## Files changed\n- modified: tests/a.py\n"
        encodings = [
            ("utf8.md", report_text.encode("utf-8")),
            ("utf8bom.md", report_text.encode("utf-8-sig")),
            ("utf16le.md", b"\xff\xfe" + report_text.encode("utf-16-le")),
            ("utf16be.md", b"\xfe\xff" + report_text.encode("utf-16-be")),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            tid = _setup_task(repo, store, allowed=["tests/"])
            (repo / "tests").mkdir(exist_ok=True)
            (repo / "tests" / "a.py").write_text("x = 1\n", encoding="utf-8")
            run_cli(["snapshot", "--repo", str(repo), "--store", str(store), "--task", tid, "--label", "end"])

            for idx, (fname, raw_bytes) in enumerate(encodings, 1):
                rep_file = Path(tmp) / fname
                rep_file.write_bytes(raw_bytes)
                expected_sha = hashlib.sha256(raw_bytes).hexdigest()

                r_imp = run_cli(["report", "import", tid, "--repo", str(repo), "--store", str(store), "--file", str(rep_file), "--json"])
                self.assertEqual(r_imp.returncode, 0, r_imp.stderr.decode(errors="replace"))
                imp_data = json.loads(r_imp.stdout.decode("utf-8"))
                self.assertEqual(imp_data["sha256"], expected_sha)
                self.assertEqual(Path(imp_data["report_file"]).read_bytes(), raw_bytes)

                r_ver = run_cli(["verify", tid, "--repo", str(repo), "--store", str(store), "--report", str(idx), "--json"])
                self.assertEqual(r_ver.returncode, 0, r_ver.stderr.decode(errors="replace"))
                ver_data = json.loads(r_ver.stdout.decode("utf-8"))
                self.assertTrue(ver_data["claims_parsed"], f"failed for {fname}")
                self.assertEqual(ver_data["claim_evaluations"][0]["path"], "tests/a.py")
                self.assertEqual(ver_data["claim_evaluations"][0]["status"], "corroborated")

            # Undecodable input must exit 2, no Traceback, and not be stored.
            bad_file = Path(tmp) / "bad.bin"
            bad_file.write_bytes(b"\x80\x81\xfe\xff\x00")
            before_reports = sorted((store / "tasks" / tid / "reports").iterdir())
            r_bad = run_cli(["report", "import", tid, "--repo", str(repo), "--store", str(store), "--file", str(bad_file)])
            self.assertEqual(r_bad.returncode, 2)
            self.assertNotIn("Traceback", r_bad.stderr.decode("utf-8", errors="replace"))
            self.assertEqual(sorted((store / "tasks" / tid / "reports").iterdir()), before_reports)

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
