"""AL-FEAT-010: `task closeout` (import, diff, verify in one ordered step) and `report template` (a skeleton filled from the ledger)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agentledger.closeout import _files_from_diff
from agentledger.store import _read_events, _task_dir, resolve_store_dir
from tests.test_board import commit, ok
from tests.test_store import run_cli
from tests.test_verify import git, init_repo

REPORT = b"# Executor Report\n\n## Files changed\n- modified: other.txt\n\n## Commands run\n- none\n"


def cli(repo: Path, *args: str, stdin: bytes | None = None):
    return run_cli([*args, "--repo", str(repo)], stdin_bytes=stdin)


def make_task(repo: Path) -> str:
    tid = json.loads(ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--allowed", "other.txt", "--json")))["task_id"]
    return tid


def event_types(repo: Path, tid: str) -> list[str]:
    store = resolve_store_dir(repo)
    return [e["type"] for e in _read_events(_task_dir(store, tid))]


class DiffFileParsingTests(unittest.TestCase):
    def test_actions_are_read_from_the_diff_headers(self) -> None:
        diff = (
            b"diff --git a/new.txt b/new.txt\nnew file mode 100644\nindex 0000000..1111111\n--- /dev/null\n+++ b/new.txt\n@@ -0,0 +1 @@\n+x\n"
            b"diff --git a/old.txt b/old.txt\ndeleted file mode 100644\nindex 1111111..0000000\n--- a/old.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
            b"diff --git a/dir/a b.txt b/dir/a b.txt\nindex 1..2 100644\n--- a/dir/a b.txt\n+++ b/dir/a b.txt\n@@ -1 +1 @@\n-a\n+b\n"
            b'diff --git "a/caf\\303\\251.txt" "b/caf\\303\\251.txt"\nnew file mode 100644\n'
        )
        files, skipped = _files_from_diff(diff)
        self.assertEqual(files, [("created", "new.txt"), ("deleted", "old.txt"), ("modified", "dir/a b.txt")])
        self.assertEqual(len(skipped), 1)

    def test_an_empty_diff_has_no_files(self) -> None:
        self.assertEqual(_files_from_diff(b""), ([], []))


class CloseoutTests(unittest.TestCase):
    def test_closeout_imports_then_diffs_then_verifies_and_prints_the_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            text = ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            self.assertLess(text.index("1. Imported"), text.index("2. Recorded"))
            self.assertLess(text.index("2. Recorded"), text.index("3. Verified"))
            self.assertIn("Next, in this order", text)
            self.assertIn(f"task note {tid} --kind review", text)
            self.assertIn(f"task verdict {tid}", text)
            self.assertIn("--strict", text)
            types = event_types(repo, tid)
            order = [types.index(t) for t in ("report_imported", "diff_captured", "verification_recorded")]
            self.assertEqual(order, sorted(order))
            self.assertNotIn("verdict_recorded", types)
            self.assertNotIn("note_recorded", types)

    def test_a_strict_verdict_is_accepted_right_after_closeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            ok(cli(repo, "task", "prompt", tid, "--stdin", "--actor", "owner", stdin=b"# Change the file\nbody\n"))
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            ok(cli(repo, "task", "note", tid, "--kind", "review", "--stdin", "--actor", "owner", stdin=b"The change is wrong.\n"))
            res = cli(repo, "task", "verdict", tid, "--verdict", "needs_changes", "--reviewer", "technical-lead", "--strict", "--actor", "owner")
            self.assertEqual(res.returncode, 0, res.stderr.decode())

    def test_a_strict_verdict_is_still_refused_when_a_newer_report_follows_the_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            ok(cli(repo, "report", "import", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            res = cli(repo, "task", "verdict", tid, "--verdict", "accepted", "--reviewer", "technical-lead", "--strict", "--actor", "owner")
            self.assertEqual(res.returncode, 2)
            self.assertIn("no diff has been captured since the latest report", res.stderr.decode())

    def test_committed_work_is_diffed_against_the_task_base_when_head_shows_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            git(["checkout", "-q", "-b", "work"], repo)
            commit(repo, "other.txt", "committed\n")
            text = ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            self.assertIn("HEAD showed no changes, so the task's base commit", text)
            self.assertIn("files=1", text)
            res = json.loads(ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", "--json", stdin=REPORT)))
            self.assertEqual(res["diff"]["file_count"], 1)

    def test_an_explicit_base_is_not_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            git(["checkout", "-q", "-b", "work"], repo)
            commit(repo, "other.txt", "committed\n")
            res = json.loads(ok(cli(repo, "task", "closeout", tid, "--base", "main", "--stdin", "--actor", "owner", "--json", stdin=REPORT)))
            self.assertIsNone(res["diff_base_chosen"])
            self.assertEqual(res["diff"]["file_count"], 1)

    def test_a_diff_that_cannot_be_taken_leaves_nothing_half_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n" * 50, encoding="utf-8")
            res = cli(repo, "task", "closeout", tid, "--max-bytes", "10", "--stdin", "--actor", "owner", stdin=REPORT)
            self.assertEqual(res.returncode, 2)
            self.assertNotIn("report_imported", event_types(repo, tid))

    def test_warnings_name_a_missing_end_snapshot_and_an_empty_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            res = cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT)
            self.assertEqual(res.returncode, 0, res.stderr.decode())
            err = res.stderr.decode()
            self.assertIn("no end snapshot is recorded", err)
            self.assertIn("the captured diff is empty", err)

    def test_a_second_closeout_with_the_same_report_warns_of_the_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            ok(cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT))
            res = cli(repo, "task", "closeout", tid, "--stdin", "--actor", "owner", stdin=REPORT)
            self.assertEqual(res.returncode, 0)
            self.assertIn("byte for byte the same", res.stderr.decode())


class ReportTemplateTests(unittest.TestCase):
    def test_skeleton_has_the_repository_headings_and_fills_start_state_files_and_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = json.loads(ok(cli(repo, "task", "new", "--title", "t", "--objective", "o", "--check", "python -c print(1)", "--json")))["task_id"]
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            (repo / "fresh.txt").write_text("new\n", encoding="utf-8")
            (repo / "allowed_dir" / "a.py").unlink()
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            text = ok(cli(repo, "report", "template", tid))
            for heading in ("## Start state", "## Files changed", "## Commands run", "## Tests", "## Deviations", "## Not verified / not done", "## Unfinished work", "## Confirmation"):
                self.assertIn(heading, text)
            self.assertIn("- Branch: main", text)
            self.assertIn("- created: fresh.txt", text)
            self.assertIn("- modified: other.txt", text)
            self.assertIn("- deleted: allowed_dir/a.py", text)
            self.assertIn("- python -c print(1) => exit 0 [run-0001]", text)
            self.assertNotIn("`", text.split("## Start state", 1)[1])

    def test_the_filled_lines_are_understood_by_report_check_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            (repo / "other.txt").write_text("changed\n", encoding="utf-8")
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            text = ok(cli(repo, "report", "template", tid))
            checked = ok(cli(repo, "report", "check", "--stdin", stdin=text.encode("utf-8")))
            self.assertIn("Files understood: 1", checked)
            self.assertIn("run-0001", checked)

    def test_out_refuses_an_existing_file_unless_forced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            target = Path(tmp) / "report.md"
            ok(cli(repo, "report", "template", tid, "--out", str(target)))
            self.assertIn("## Confirmation", target.read_text(encoding="utf-8"))
            res = cli(repo, "report", "template", tid, "--out", str(target))
            self.assertEqual(res.returncode, 2)
            self.assertIn("already exists", res.stderr.decode())
            ok(cli(repo, "report", "template", tid, "--out", str(target), "--force"))

    def test_committed_work_is_listed_from_the_task_base(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = make_task(repo)
            git(["checkout", "-q", "-b", "work"], repo)
            commit(repo, "extra.txt", "x\n")
            text = ok(cli(repo, "report", "template", tid))
            self.assertIn("- created: extra.txt", text)
            self.assertIn("- Branch: work", text)


if __name__ == "__main__":
    unittest.main()
