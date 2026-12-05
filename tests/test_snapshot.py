from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from agentledger.snapshot import (
    GitError,
    _bounded_payload,
    collect_snapshot,
    parse_porcelain_v2,
)

GIT = shutil.which("git")


GIT_TEST_IDENTITY = {
    "GIT_AUTHOR_NAME": "AgentLedger Test",
    "GIT_AUTHOR_EMAIL": "agentledger-test@example.invalid",
    "GIT_COMMITTER_NAME": "AgentLedger Test",
    "GIT_COMMITTER_EMAIL": "agentledger-test@example.invalid",
}


def git(args: list[str], cwd: Path, *, check: bool = True) -> bytes:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env={**os.environ, **GIT_TEST_IDENTITY},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and result.returncode:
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
        (tpl / "base.txt").write_text("base\n", encoding="utf-8")
        git(["add", "base.txt"], tpl)
        git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", "initial"], tpl)
        _TEMPLATE_REPO = tpl
    return _TEMPLATE_REPO


def init_repo(root: Path, *, branch: str = "main", commit: bool = True) -> Path:
    if commit and branch == "main":
        shutil.copytree(_get_template_repo(), root, dirs_exist_ok=True)
        return root
    root.mkdir(parents=True, exist_ok=True)
    git(["init"], root)
    git(["symbolic-ref", "HEAD", "refs/heads/" + branch], root)
    if commit:
        (root / "base.txt").write_text("base\n", encoding="utf-8")
        git(["add", "base.txt"], root)
        git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", "initial"], root)
    return root


@unittest.skipUnless(GIT, "Git is required")
class PorcelainParserTests(unittest.TestCase):
    def test_parses_branch_and_all_change_record_types(self):
        parsed = parse_porcelain_v2(
            b"# branch.oid abc123\0"
            b"# branch.head main\0"
            b"1 M. N... 100644 100644 100644 abc abc staged.txt\0"
            b"? new file.txt\0"
            b"2 R. N... 100644 100644 100644 abc def R100 new name.txt\0old name.txt\0"
        )
        self.assertEqual(parsed["branch"]["head"], "main")
        self.assertEqual(parsed["changes"][0]["xy"], "M.")
        self.assertEqual(parsed["changes"][1]["path"], "new file.txt")
        self.assertEqual(parsed["changes"][2]["path"], "new name.txt")
        self.assertEqual(parsed["changes"][2]["orig_path"], "old name.txt")

    def test_parser_preserves_special_and_non_utf8_path_bytes(self):
        raw_name = b"odd\tquote'\nname-\xff.txt"
        parsed = parse_porcelain_v2(b"? " + raw_name + b"\0")
        # Round-trip through the same UTF-8/surrogateescape codec used by
        # _decode. os.fsencode does not reverse surrogates on every Windows
        # build, so use the symmetric encode call for the assertion.
        self.assertEqual(
            parsed["changes"][0]["path"].encode("utf-8", errors="surrogateescape"),
            raw_name,
        )


@unittest.skipUnless(GIT, "Git is required")
class SnapshotIntegrationTests(unittest.TestCase):
    def test_staged_unstaged_both_and_untracked_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            for name in ("staged.txt", "unstaged.txt", "both.txt"):
                (root / name).write_text("initial\n", encoding="utf-8")
            git(["add", "."], root)
            git(["commit", "-m", "add fixtures"], root)
            (root / "staged.txt").write_text("staged\n", encoding="utf-8")
            git(["add", "staged.txt"], root)
            (root / "unstaged.txt").write_text("unstaged\n", encoding="utf-8")
            (root / "both.txt").write_text("staged version\n", encoding="utf-8")
            git(["add", "both.txt"], root)
            (root / "both.txt").write_text("unstaged version\n", encoding="utf-8")
            (root / "untracked.txt").write_text("new\n", encoding="utf-8")

            counts = collect_snapshot(root)["current_worktree"]["change_counts"]
            self.assertEqual(counts, {"total": 4, "staged": 2, "unstaged": 2, "untracked": 1})

    def test_index_hash_is_unchanged_even_when_stat_cache_is_dirty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            index_path = Path(git(["rev-parse", "--git-path", "index"], root).decode().strip())
            if not index_path.is_absolute():
                index_path = root / index_path
            stat = (root / "base.txt").stat()
            before = hashlib.sha256(index_path.read_bytes()).hexdigest()
            os.utime(root / "base.txt", ns=(stat.st_atime_ns, stat.st_mtime_ns + 3_000_000_000))

            collect_snapshot(root)
            after = hashlib.sha256(index_path.read_bytes()).hexdigest()
            self.assertEqual(before, after)

    def test_repo_local_fsmonitor_command_is_not_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            marker = root / "fsmonitor-was-run"
            hook = root / "fsmonitor-hook.sh"
            hook.write_text(f'#!/bin/sh\ntouch "{marker}"\nprintf "\\n"\n', encoding="utf-8")
            hook.chmod(0o755)
            git(["config", "core.fsmonitor", str(hook)], root)
            collect_snapshot(root)
            self.assertFalse(marker.exists())

    def test_local_only_commits_and_upstream_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            remote = Path(tmp).parent / (Path(tmp).name + "-remote.git")
            try:
                subprocess.run(["git", "init", "--bare", str(remote)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                git(["remote", "add", "origin", str(remote)], root)
                git(["push", "-u", "origin", "main"], root)
                git(["checkout", "-b", "feat/local-only"], root)
                (root / "local.txt").write_text("local\n", encoding="utf-8")
                git(["add", "local.txt"], root)
                git(["commit", "-m", "local only"], root)
                snapshot = collect_snapshot(root)
                feature = next(item for item in snapshot["branches"] if item["name"] == "feat/local-only")
                self.assertFalse(feature["has_upstream"])
                self.assertIsNone(feature["ahead_of_upstream"])
                self.assertEqual(feature["local_only_commits"], 1)
                self.assertGreaterEqual(snapshot["branch_inventory"]["local_only_commits_across_local_branches"], 1)
                main = next(item for item in snapshot["branches"] if item["name"] == "main")
                self.assertTrue(main["has_upstream"])
                self.assertFalse(main["upstream_gone"])
                self.assertEqual(main["ahead_of_upstream"], 0)
            finally:
                shutil.rmtree(remote, ignore_errors=True)

    def test_deleted_upstream_is_distinguished_from_no_upstream(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            git(["checkout", "-b", "gone"], root)
            remote = Path(tmp).parent / (Path(tmp).name + "-gone-remote.git")
            try:
                subprocess.run(["git", "init", "--bare", str(remote)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                git(["remote", "add", "origin", str(remote)], root)
                git(["update-ref", "refs/remotes/origin/gone", git(["rev-parse", "HEAD"], root).decode().strip()], root)
                git(["branch", "--set-upstream-to=origin/gone", "gone"], root)
                git(["update-ref", "-d", "refs/remotes/origin/gone"], root)
                branch = next(item for item in collect_snapshot(root)["branches"] if item["name"] == "gone")
            finally:
                shutil.rmtree(remote, ignore_errors=True)
            self.assertTrue(branch["has_upstream"])
            self.assertTrue(branch["upstream_gone"])
            self.assertIsNone(branch["ahead_of_upstream"])

    def test_dirty_linked_worktree_is_collected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            linked = Path(tmp).parent / (Path(tmp).name + "-linked")
            try:
                git(["worktree", "add", "-b", "linked", str(linked)], root)
                (linked / "base.txt").write_text("changed in linked worktree\n", encoding="utf-8")
                (linked / "untracked-linked.txt").write_text("new\n", encoding="utf-8")
                snapshot = collect_snapshot(root)
                linked_record = next(item for item in snapshot["worktrees"] if item.get("branch") == "linked")
                self.assertTrue(linked_record["status_collected"])
                paths = {change["path"] for change in linked_record["changes"]}
                self.assertIn("base.txt", paths)
                self.assertIn("untracked-linked.txt", paths)
                self.assertEqual(linked_record["change_counts"]["unstaged"], 1)
                self.assertEqual(linked_record["change_counts"]["untracked"], 1)
            finally:
                shutil.rmtree(linked, ignore_errors=True)

    def test_rename_and_odd_paths_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            (root / "old name.txt").write_text("rename me\n", encoding="utf-8")
            git(["add", "old name.txt"], root)
            git(["commit", "-m", "add rename source"], root)
            git(["mv", "old name.txt", "new name.txt"], root)
            # Paths that are legal on all supported host filesystems. Tab and
            # newline characters cannot appear in Windows filenames; they are
            # covered at the parser level by test_parser_preserves_special_and
            # _non_utf8_path_bytes using synthetic NUL-delimited Git output.
            names = ["quote'name.txt", "café.txt"]
            for name in names:
                (root / name).write_text("x", encoding="utf-8")
            snapshot = collect_snapshot(root, max_paths=None)
            changes = snapshot["current_worktree"]["changes"]
            rename = next(item for item in changes if item["kind"] == "renamed_or_copied")
            self.assertEqual(rename["path"], "new name.txt")
            self.assertEqual(rename["orig_path"], "old name.txt")
            observed = {item["path"] for item in changes}
            for name in names:
                self.assertIn(name, observed)

    def test_parser_preserves_tab_and_newline_paths(self):
        # Tab, newline, and quote characters within path bytes must survive
        # parsing. These characters cannot be used in real Windows filenames,
        # so synthetic NUL-delimited Git output is used instead of creating
        # files on disk. This keeps the parser behavior test executable on
        # every host.
        parsed = parse_porcelain_v2(
            b"? tab\tname.txt\0"
            b"? line\nbreak.txt\0"
            b"? quote'name.txt\0"
        )
        paths = [item["path"] for item in parsed["changes"]]
        self.assertEqual(os.fsencode(paths[0]), b"tab\tname.txt")
        self.assertEqual(os.fsencode(paths[1]), b"line\nbreak.txt")
        self.assertEqual(os.fsencode(paths[2]), b"quote'name.txt")

    def test_package_version_matches_collector_version(self):
        from agentledger import __version__
        from agentledger.snapshot import VERSION
        self.assertEqual(__version__, VERSION)
        self.assertEqual(__version__, "1.1.0")

    @unittest.skipIf(os.name == "nt", "non-UTF-8 filenames are not supported on Windows")
    def test_non_utf8_filename_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            raw_path = os.fsencode(root) + b"/bad-\xff.txt"
            try:
                fd = os.open(raw_path, os.O_WRONLY | os.O_CREAT, 0o600)
            except OSError as exc:  # for example macOS (APFS) rejects names that are not valid UTF-8
                self.skipTest(f"this file system refuses non-UTF-8 file names: {exc}")
            os.write(fd, b"x")
            os.close(fd)
            snapshot = collect_snapshot(root, max_paths=None)
            found = next(item["path"] for item in snapshot["current_worktree"]["changes"] if item["kind"] == "untracked")
            self.assertEqual(os.fsencode(found), b"bad-\xff.txt")
            json.dumps(snapshot, ensure_ascii=True)

    def test_detached_unborn_and_bare_repositories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            init_repo(root)
            git(["checkout", "--detach"], root)
            detached = collect_snapshot(root)
            self.assertIsNone(detached["repository"]["branch"])
            self.assertTrue(detached["current_worktree"]["status_collected"])

            unborn = Path(tmp) / "unborn"
            unborn.mkdir()
            init_repo(unborn, branch="new-main", commit=False)
            snapshot = collect_snapshot(unborn)
            self.assertIsNone(snapshot["repository"]["head"])
            self.assertEqual(snapshot["repository"]["branch"], "new-main")

            bare = Path(tmp) / "bare.git"
            subprocess.run(["git", "init", "--bare", str(bare)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            with self.assertRaisesRegex(GitError, "bare repositories"):
                collect_snapshot(bare)

    def test_branch_tag_name_collision_uses_full_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            git(["branch", "dup"], root)
            git(["tag", "dup"], root)
            names = {item["name"] for item in collect_snapshot(root)["branches"]}
            self.assertIn("dup", names)
            self.assertNotIn("heads/dup", names)

    def test_default_output_is_bounded_for_two_thousand_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            for index in range(2_000):
                (root / f"untracked-{index:05}.txt").touch()
            snapshot = collect_snapshot(root)
            payload, truncated = _bounded_payload(snapshot, 64 * 1024)
            self.assertTrue(truncated or snapshot["current_worktree"]["changes_truncated"])
            self.assertEqual(snapshot["current_worktree"]["change_counts"]["untracked"], 2_000)
            self.assertLessEqual(len(payload.encode("utf-8")), 64 * 1024)
            self.assertTrue(json.loads(payload)["current_worktree"]["changes_truncated"])

    @unittest.skipUnless(
        os.environ.get("AGENTLEDGER_SLOW_TESTS") == "1",
        "set AGENTLEDGER_SLOW_TESTS=1 to run the 30,000-file bounded-output test",
    )
    def test_default_output_is_bounded_for_thirty_thousand_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            for index in range(30_000):
                (root / f"untracked-{index:05}.txt").touch()
            snapshot = collect_snapshot(root)
            payload, truncated = _bounded_payload(snapshot, 64 * 1024)
            self.assertTrue(truncated or snapshot["current_worktree"]["changes_truncated"])
            self.assertEqual(snapshot["current_worktree"]["change_counts"]["untracked"], 30_000)
            self.assertLessEqual(len(payload.encode("utf-8")), 64 * 1024)
            self.assertTrue(json.loads(payload)["current_worktree"]["changes_truncated"])

    def test_default_output_redacts_absolute_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            snapshot = collect_snapshot(root)
            encoded = json.dumps(snapshot)
            self.assertTrue(snapshot["repository"]["paths_redacted"])
            self.assertNotIn(str(root), encoded)
            self.assertNotIn(str(root.parent), encoded)

    def test_error_for_non_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(GitError):
                collect_snapshot(tmp)

    def test_content_hashes_raw_bytes_and_no_hash(self):
        import unittest.mock
        import agentledger.snapshot as snap_mod

        with tempfile.TemporaryDirectory() as tmp:
            root = init_repo(Path(tmp))
            crlf_file = root / "crlf.txt"
            crlf_file.write_bytes(b"line1\r\nline2\r\n")
            s1 = collect_snapshot(root)
            s2 = collect_snapshot(root)
            h1 = s1["current_worktree"]["content_hashes"]["crlf.txt"]
            h2 = s2["current_worktree"]["content_hashes"]["crlf.txt"]
            self.assertEqual(h1, h2)
            self.assertEqual(h1["sha256"], hashlib.sha256(b"line1\r\nline2\r\n").hexdigest())
            self.assertEqual(h1["size"], 14)

            crlf_file.write_bytes(b"line1\r\nline3\r\n")
            s3 = collect_snapshot(root)
            self.assertNotEqual(s3["current_worktree"]["content_hashes"]["crlf.txt"]["sha256"], h1["sha256"])

            no_hash_snap = collect_snapshot(root, include_hashes=False)
            self.assertFalse(no_hash_snap["hash_policy"]["enabled"])
            self.assertNotIn("content_hashes", no_hash_snap["current_worktree"])

            # Limits: too_large and limit skipped entries
            (root / "big.bin").write_bytes(b"0123456789")
            with unittest.mock.patch.object(snap_mod, "MAX_HASH_FILE_BYTES", 5):
                s_big = collect_snapshot(root)
                self.assertEqual(s_big["current_worktree"]["content_hashes"]["big.bin"], {"skipped": "too_large"})

            with unittest.mock.patch.object(snap_mod, "MAX_HASH_FILES", 1):
                s_lim = collect_snapshot(root)
                self.assertTrue(s_lim["current_worktree"]["content_hashes_truncated"])
                self.assertTrue(
                    any(v == {"skipped": "limit"} for v in s_lim["current_worktree"]["content_hashes"].values())
                )


if __name__ == "__main__":
    unittest.main()
