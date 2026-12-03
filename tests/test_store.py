from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from agentledger.cli import main as cli_main
from agentledger.store import EXPORT_NOTICE, SENSITIVE_DATA_NOTICE

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git")


def git(args: list[str], cwd: Path) -> bytes:
    # AL-TEST-001: ignore the caller's GIT_CONFIG_COUNT / GIT_CONFIG_KEY_n / GIT_CONFIG_VALUE_n. Some agent shells define
    # them (a blank or missing value makes Git stop with "missing config value"), and they are not part of what is tested.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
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
        (tpl / "app.py").write_text("print('hello')\n", encoding="utf-8")
        git(["add", "app.py"], tpl)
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
    (root / "app.py").write_text("print('hello')\n", encoding="utf-8")
    git(["add", "app.py"], root)
    git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", "initial"], root)
    return root


class _BytesStdin:
    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)


def run_cli(
    args: list[str],
    *,
    cwd: Path | None = None,
    stdin_bytes: bytes | None = None,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    old_env = os.environ.copy()
    old_stdin = sys.stdin
    try:
        if env_extra:
            os.environ.update(env_extra)
        if stdin_bytes is not None:
            sys.stdin = _BytesStdin(stdin_bytes)  # type: ignore[assignment]
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = cli_main(args)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
    finally:
        sys.stdin = old_stdin
        os.environ.clear()
        os.environ.update(old_env)
    return subprocess.CompletedProcess(
        args=args,
        returncode=rc,
        stdout=out_buf.getvalue().encode("utf-8"),
        stderr=err_buf.getvalue().encode("utf-8"),
    )


@unittest.skipUnless(GIT, "Git is required")
class TaskStoreTests(unittest.TestCase):
    def test_the_git_helper_does_not_pass_on_the_callers_git_config_variables(self):
        # Newer Git versions stop with "missing config value" when a KEY has no (or a blank) VALUE, so the helper must not
        # hand such variables to Git. The check looks at the environment the helper passes, which works on every platform.
        broken = {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "core.abc", "GIT_CONFIG_VALUE_0": "", "GIT_CONFIG_KEY_1": "core.def"}
        done = subprocess.CompletedProcess([], 0, b"", b"")
        with mock.patch.dict(os.environ, broken), mock.patch.object(subprocess, "run", return_value=done) as run:
            git(["status"], Path("."))
        passed = run.call_args.kwargs["env"]
        self.assertEqual([k for k in passed if k.startswith("GIT_CONFIG_")], [])
        self.assertTrue(passed, "the other variables (PATH and so on) must still be passed on")

    def test_end_to_end_workflow_and_working_tree_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            baseline_status = git(["status", "--porcelain=v2"], repo)

            # 1. task new (default store under .git/agentledger)
            r_new = run_cli(
                [
                    "task", "new",
                    "--repo", str(repo),
                    "--title", "Add auth",
                    "--objective", "Implement token check",
                    "--allowed", "app.py",
                    "--excluded", "secrets/",
                    "--actor", "lead",
                ]
            )
            self.assertEqual(r_new.returncode, 0, r_new.stderr.decode(errors="replace"))
            self.assertIn("TASK-0001", r_new.stdout.decode("utf-8"))
            self.assertEqual(git(["status", "--porcelain=v2"], repo), baseline_status)

            store_dir = repo / ".git" / "agentledger"
            self.assertEqual(json.loads((store_dir / "store.json").read_text(encoding="utf-8")), {"store_version": 1})
            task_dir = store_dir / "tasks" / "TASK-0001"
            self.assertTrue((task_dir / "snapshots" / "baseline-0001.json").is_file())

            # 2. task prompt (exact bytes: CRLF + unicode)
            prompt_bytes = b"Line 1\r\nLine 2: caf\xc3\xa9 \xe2\x80\x94 \xe6\x97\xa5\xe6\x9c\xac\xe8\xaa\x9e\r\n"
            prompt_src = Path(tmp) / "prompt_input.md"
            prompt_src.write_bytes(prompt_bytes)
            r_prompt = run_cli(
                ["task", "prompt", "TASK-0001", "--repo", str(repo), "--file", str(prompt_src), "--actor", "lead"]
            )
            self.assertEqual(r_prompt.returncode, 0, r_prompt.stderr.decode(errors="replace"))
            self.assertIn(SENSITIVE_DATA_NOTICE, r_prompt.stdout.decode("utf-8"))
            stored_prompt = task_dir / "prompts" / "prompt-0001.md"
            self.assertEqual(stored_prompt.read_bytes(), prompt_bytes)
            self.assertEqual(git(["status", "--porcelain=v2"], repo), baseline_status)

            # 3. task dispatch prepared then attempted (both kept, latest = attempted)
            r_d1 = run_cli(
                ["task", "dispatch", "TASK-0001", "--repo", str(repo), "--state", "prepared", "--prompt", "1"]
            )
            self.assertEqual(r_d1.returncode, 0, r_d1.stderr.decode(errors="replace"))
            r_d2 = run_cli(
                [
                    "task", "dispatch", "TASK-0001",
                    "--repo", str(repo),
                    "--state", "attempted",
                    "--prompt", "1",
                    "--executor", "worker-a",
                    "--note", "sent to worker",
                ]
            )
            self.assertEqual(r_d2.returncode, 0, r_d2.stderr.decode(errors="replace"))
            self.assertEqual(git(["status", "--porcelain=v2"], repo), baseline_status)

            # 4. Modify a file and capture end snapshot
            (repo / "app.py").write_text("print('updated')\n", encoding="utf-8")
            modified_status = git(["status", "--porcelain=v2"], repo)
            r_end = run_cli(
                ["snapshot", "--repo", str(repo), "--task", "TASK-0001", "--label", "end", "--note", "done"]
            )
            self.assertEqual(r_end.returncode, 0, r_end.stderr.decode(errors="replace"))
            self.assertEqual(git(["status", "--porcelain=v2"], repo), modified_status)

            # 5. report import via --stdin
            report_bytes = b"Modified app.py\r\nTests: 1 passed\n"
            r_rep = run_cli(
                ["report", "import", "TASK-0001", "--repo", str(repo), "--stdin", "--executor", "worker-a"],
                stdin_bytes=report_bytes,
            )
            self.assertEqual(r_rep.returncode, 0, r_rep.stderr.decode(errors="replace"))
            self.assertIn(SENSITIVE_DATA_NOTICE, r_rep.stdout.decode("utf-8"))
            stored_report = task_dir / "reports" / "report-0001.md"
            self.assertEqual(stored_report.read_bytes(), report_bytes)
            self.assertEqual(git(["status", "--porcelain=v2"], repo), modified_status)

            # 6. task show checks all sections, dispatch history, and verification unknown
            r_show = run_cli(["task", "show", "TASK-0001", "--repo", str(repo)])
            self.assertEqual(r_show.returncode, 0, r_show.stderr.decode(errors="replace"))
            out = r_show.stdout.decode("utf-8")
            for expected in (
                "TASK-0001",
                "Objective [reported]: Implement token check",
                "Scope allowed [reported]: app.py",
                "Base commit [observed]:",
                "Dispatch state [reported]: attempted (2 history entries)",
                "Prompts [reported]: 1",
                "Snapshots [observed]: 2",
                "Reports [reported]: 1",
                "Not yet recorded / unknown [unknown]:",
                "verification: not_recorded (unknown)",
                "verdict: unknown",
            ):
                self.assertIn(expected, out)

            # 7. Verify events.jsonl seq strictly increasing and sha256 matches stored files
            events = [
                json.loads(line)
                for line in (task_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))
            prompt_ev = next(e for e in events if e["type"] == "prompt_recorded")
            self.assertEqual(prompt_ev["data"]["sha256"], hashlib.sha256(prompt_bytes).hexdigest())
            report_ev = next(e for e in events if e["type"] == "report_imported")
            self.assertEqual(report_ev["data"]["sha256"], hashlib.sha256(report_bytes).hexdigest())
            for snap_ev in (e for e in events if e["type"] == "snapshot_recorded"):
                snap_file = task_dir / "snapshots" / snap_ev["data"]["filename"]
                self.assertEqual(snap_ev["data"]["sha256"], hashlib.sha256(snap_file.read_bytes()).hexdigest())

    def test_sequential_task_ids_and_store_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store_flag = Path(tmp) / "custom-store-flag"
            store_env = Path(tmp) / "custom-store-env"

            r1 = run_cli(["task", "new", "--repo", str(repo), "--store", str(store_flag), "--title", "T1", "--objective", "O1"])
            r2 = run_cli(["task", "new", "--repo", str(repo), "--store", str(store_flag), "--title", "T2", "--objective", "O2"])
            self.assertEqual(r1.returncode, 0)
            self.assertEqual(r2.returncode, 0)
            self.assertIn("TASK-0001", r1.stdout.decode("utf-8"))
            self.assertIn("TASK-0002", r2.stdout.decode("utf-8"))

            r_list = run_cli(["task", "list", "--store", str(store_flag), "--json"])
            self.assertEqual(r_list.returncode, 0)
            listed = json.loads(r_list.stdout.decode("utf-8"))
            self.assertEqual([item["task_id"] for item in listed], ["TASK-0001", "TASK-0002"])

            r_env = run_cli(
                ["task", "new", "--repo", str(repo), "--title", "EnvTask", "--objective", "O3", "--json"],
                env_extra={"AGENTLEDGER_HOME": str(store_env)},
            )
            self.assertEqual(r_env.returncode, 0)
            self.assertTrue((store_env / "tasks" / "TASK-0001" / "task.json").is_file())

    def test_cross_repo_snapshot_refused_unless_forced(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_a = init_repo(Path(tmp) / "repo-a")
            repo_b = Path(tmp) / "repo-b"
            repo_b.mkdir(parents=True, exist_ok=True)
            git(["init"], repo_b)
            git(["symbolic-ref", "HEAD", "refs/heads/" + "main"], repo_b)
            git(["config", "user.name", "AgentLedger Test"], repo_b)
            git(["config", "user.email", "agentledger-test@example.invalid"], repo_b)
            (repo_b / "other.txt").write_text("different root history\n", encoding="utf-8")
            git(["add", "other.txt"], repo_b)
            git(["commit", "-m", "other initial"], repo_b)

            store = Path(tmp) / "store"
            r_new = run_cli(["task", "new", "--repo", str(repo_a), "--store", str(store), "--title", "A", "--objective", "OA"])
            self.assertEqual(r_new.returncode, 0)

            r_refused = run_cli(
                ["snapshot", "--repo", str(repo_b), "--store", str(store), "--task", "TASK-0001", "--label", "checkpoint"]
            )
            self.assertEqual(r_refused.returncode, 2)
            self.assertNotIn("Traceback", r_refused.stderr.decode("utf-8"))

            r_forced = run_cli(
                ["snapshot", "--repo", str(repo_b), "--store", str(store), "--task", "TASK-0001", "--label", "checkpoint", "--force"]
            )
            self.assertEqual(r_forced.returncode, 0, r_forced.stderr.decode(errors="replace"))
            events = [
                json.loads(line)
                for line in (store / "tasks" / "TASK-0001" / "events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertTrue(any(e["type"] == "snapshot_repo_mismatch_warning" for e in events))

    def test_error_exit_codes_and_no_tracebacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            non_repo = Path(tmp) / "plain"
            non_repo.mkdir()
            r_non_repo = run_cli(["task", "new", "--repo", str(non_repo), "--title", "X", "--objective", "Y"])
            self.assertEqual(r_non_repo.returncode, 2)
            err_non = r_non_repo.stderr.decode("utf-8")
            self.assertTrue(err_non.strip())
            self.assertNotIn("Traceback", err_non)

            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            r_unknown = run_cli(["task", "show", "TASK-9999", "--repo", str(repo), "--store", str(store)])
            self.assertEqual(r_unknown.returncode, 2)
            err_unk = r_unknown.stderr.decode("utf-8")
            self.assertIn("unknown task ID", err_unk)
            self.assertNotIn("Traceback", err_unk)

            # Unwritable store: file blocking directory creation
            blocker = Path(tmp) / "not-a-dir"
            blocker.write_text("file\n", encoding="utf-8")
            r_unwritable = run_cli(
                ["task", "new", "--repo", str(repo), "--store", str(blocker), "--title", "X", "--objective", "Y"]
            )
            self.assertEqual(r_unwritable.returncode, 2)
            err_unw = r_unwritable.stderr.decode("utf-8")
            self.assertIn("--store", err_unw)
            self.assertNotIn("Traceback", err_unw)

    def test_help_and_global_options_in_both_positions(self):
        r_help = run_cli(["--help"])
        self.assertEqual(r_help.returncode, 0)
        self.assertIn("usage: agentledger", r_help.stdout.decode("utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "custom-store"

            # Global options BEFORE subcommand
            r_before = run_cli(
                [
                    "--repo", str(repo),
                    "--store", str(store),
                    "--json",
                    "--actor", "lead-before",
                    "task", "new",
                    "--title", "Pos1",
                    "--objective", "Test before",
                ],
                cwd=Path(tmp),
            )
            self.assertEqual(r_before.returncode, 0, r_before.stderr.decode(errors="replace"))
            data_before = json.loads(r_before.stdout.decode("utf-8"))
            self.assertEqual(data_before["task_id"], "TASK-0001")
            t1_events = [
                json.loads(line)
                for line in (store / "tasks" / "TASK-0001" / "events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(t1_events[0]["actor"], "lead-before")

            # Global options AFTER subcommand
            r_after = run_cli(
                [
                    "task", "new",
                    "--repo", str(repo),
                    "--store", str(store),
                    "--json",
                    "--actor", "lead-after",
                    "--title", "Pos2",
                    "--objective", "Test after",
                ],
                cwd=Path(tmp),
            )
            self.assertEqual(r_after.returncode, 0, r_after.stderr.decode(errors="replace"))
            data_after = json.loads(r_after.stdout.decode("utf-8"))
            self.assertEqual(data_after["task_id"], "TASK-0002")
            t2_events = [
                json.loads(line)
                for line in (store / "tasks" / "TASK-0002" / "events.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(t2_events[0]["actor"], "lead-after")

            # task show with options before vs after
            r_show_before = run_cli(["--repo", str(repo), "--store", str(store), "--json", "task", "show", "TASK-0001"], cwd=Path(tmp))
            r_show_after = run_cli(["task", "show", "TASK-0001", "--repo", str(repo), "--store", str(store), "--json"], cwd=Path(tmp))
            self.assertEqual(r_show_before.returncode, 0)
            self.assertEqual(r_show_after.returncode, 0)
            self.assertEqual(
                json.loads(r_show_before.stdout.decode("utf-8"))["task_id"],
                json.loads(r_show_after.stdout.decode("utf-8"))["task_id"],
            )

    def test_export_zip_manifest_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            store = Path(tmp) / "store"
            r_new = run_cli(["task", "new", "--repo", str(repo), "--store", str(store), "--title", "Exp", "--objective", "Export"])
            self.assertEqual(r_new.returncode, 0)
            before_status = git(["status", "--porcelain=v2"], repo)

            r_exp = run_cli(["export", "TASK-0001", "--repo", str(repo), "--store", str(store)])
            self.assertEqual(r_exp.returncode, 0, r_exp.stderr.decode(errors="replace"))
            out = r_exp.stdout.decode("utf-8")
            self.assertIn(EXPORT_NOTICE, out)
            self.assertEqual(git(["status", "--porcelain=v2"], repo), before_status)

            zips = list((store / "exports").glob("TASK-0001-*.zip"))
            self.assertEqual(len(zips), 1)
            with zipfile.ZipFile(zips[0], "r") as zf:
                names = set(zf.namelist())
                self.assertIn("manifest.json", names)
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                self.assertEqual(manifest["store_version"], 1)
                self.assertEqual(manifest["task_id"], "TASK-0001")
                for entry in manifest["files"]:
                    self.assertIn(entry["path"], names)
                    data = zf.read(entry["path"])
                    self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                    self.assertEqual(len(data), entry["size"])

            r_bad = run_cli(["export", "TASK-9999", "--repo", str(repo), "--store", str(store)])
            self.assertEqual(r_bad.returncode, 2)
            self.assertNotIn("Traceback", r_bad.stderr.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
