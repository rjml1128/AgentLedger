"""AL-PERF-004: the branch inventory uses a fixed number of Git processes and gives the same answers as before."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agentledger.snapshot as snapshot_module
from agentledger.snapshot import _branch_inventory, _parse_track, git as run_git
from tests.test_verify import GIT, git, init_repo

REAL_RUN = subprocess.run


def reference_inventory(repo_root: str):
    """The previous implementation: up to three Git processes per branch."""
    result = run_git([
        "for-each-ref",
        "--format=%(refname)%09%(objectname)%09%(upstream)%09%(upstream:track)",
        "refs/heads",
    ], repo_root, extra_env={"LC_ALL": "C", "LANGUAGE": "C"})
    branches = []
    for line in [item for item in result.stdout.splitlines() if item]:
        full_ref, commit_b, upstream_b, tracking_b = line.split(b"\t")[:4]
        full_ref_s = full_ref.decode()
        upstream = upstream_b.decode() or None
        gone = False
        ahead = behind = None
        if upstream:
            exists = run_git(["show-ref", "--verify", "--quiet", upstream], repo_root, check=False)
            gone = exists.returncode != 0
            if not gone:
                counts = run_git(["rev-list", "--left-right", "--count", full_ref_s + "..." + upstream], repo_root, check=False)
                values = counts.stdout.strip().split()
                ahead, behind = int(values[0]), int(values[1])
        local_only = run_git(["rev-list", "--count", full_ref_s, "--not", "--remotes"], repo_root, check=False)
        branches.append({
            "name": full_ref_s.removeprefix("refs/heads/"),
            "head": commit_b.decode(),
            "upstream": upstream,
            "upstream_gone": gone,
            "ahead_of_upstream": ahead,
            "behind_upstream": behind,
            "local_only_commits": int(local_only.stdout.strip() or b"0"),
        })
    total = run_git(["rev-list", "--count", "--branches", "--not", "--remotes"], repo_root, check=False)
    return branches, int(total.stdout.strip() or b"0")


def trimmed(branches):
    keys = ("name", "head", "upstream", "upstream_gone", "ahead_of_upstream", "behind_upstream", "local_only_commits")
    return [{key: item[key] for key in keys} for item in branches]


def commit(repo: Path, name: str, text: str = "x") -> None:
    (repo / name).write_text(text, encoding="utf-8")
    git(["add", name], repo)
    git(["commit", "-q", "-m", f"add {name}"], repo)


@unittest.skipUnless(GIT, "Git is required")
class BranchInventoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.repo = init_repo(root / "repo")
        self.origin = root / "origin.git"
        git(["init", "--bare", str(self.origin)], root)
        git(["remote", "add", "origin", str(self.origin)], self.repo)
        git(["push", "-q", "origin", "main"], self.repo)
        git(["branch", "--set-upstream-to=origin/main", "main"], self.repo)

    def build_varied_branches(self) -> None:
        git(["switch", "-q", "-c", "ahead_only"], self.repo)
        commit(self.repo, "a1.txt")
        git(["push", "-q", "-u", "origin", "ahead_only"], self.repo)
        commit(self.repo, "a2.txt")  # one commit ahead of its upstream
        git(["switch", "-q", "-c", "stacked"], self.repo)  # shares a2 with ahead_only
        commit(self.repo, "s1.txt")
        git(["switch", "-q", "main"], self.repo)
        git(["switch", "-q", "-c", "behind_only", "main"], self.repo)
        git(["push", "-q", "-u", "origin", "behind_only"], self.repo)
        git(["switch", "-q", "main"], self.repo)
        commit(self.repo, "m1.txt")
        git(["push", "-q", "origin", "main"], self.repo)
        git(["branch", "-f", "behind_only", "HEAD~1"], self.repo)  # tip moves back: behind by 0, ahead by 0 of old
        git(["switch", "-q", "-c", "diverged", "origin/main~1"], self.repo)
        git(["branch", "--set-upstream-to=origin/main", "diverged"], self.repo)
        commit(self.repo, "d1.txt")
        git(["switch", "-q", "-c", "merged_in"], self.repo)
        commit(self.repo, "x1.txt")
        git(["switch", "-q", "diverged"], self.repo)
        git(["merge", "-q", "--no-ff", "-m", "merge", "merged_in"], self.repo)
        git(["switch", "-q", "-c", "gone_branch", "main"], self.repo)
        git(["push", "-q", "-u", "origin", "gone_branch"], self.repo)
        git(["push", "-q", "origin", "--delete", "gone_branch"], self.repo)
        git(["fetch", "-q", "--prune", "origin"], self.repo)
        git(["switch", "-q", "-c", "plain_local", "main"], self.repo)
        commit(self.repo, "p1.txt")
        git(["switch", "-q", "main"], self.repo)

    def test_inventory_equals_the_per_branch_reference(self) -> None:
        self.build_varied_branches()
        new, summary = _branch_inventory(str(self.repo))
        old, total = reference_inventory(str(self.repo))
        self.assertGreaterEqual(len(old), 7)
        self.assertEqual(trimmed(new), old)
        self.assertEqual(summary["local_only_commits_across_local_branches"], total)
        self.assertTrue(any(item["upstream_gone"] for item in new))
        self.assertTrue(any((item["ahead_of_upstream"] or 0) > 0 and (item["behind_upstream"] or 0) > 0 for item in new))
        self.assertTrue(any((item["local_only_commits"] or 0) > 1 for item in new))

    def test_inventory_uses_a_fixed_number_of_git_processes(self) -> None:
        self.build_varied_branches()
        with mock.patch.object(snapshot_module.subprocess, "run", wraps=REAL_RUN) as spy:
            _branch_inventory(str(self.repo))
        self.assertLessEqual(spy.call_count, 2)

    def test_fallback_for_a_large_commit_graph_gives_the_same_answers(self) -> None:
        self.build_varied_branches()
        with mock.patch.object(snapshot_module, "LOCAL_ONLY_WALK_LIMIT", 1):
            with mock.patch.object(snapshot_module.subprocess, "run", wraps=REAL_RUN) as spy:
                new, summary = _branch_inventory(str(self.repo))
        old, total = reference_inventory(str(self.repo))
        self.assertEqual(trimmed(new), old)
        self.assertEqual(summary["local_only_commits_across_local_branches"], total)
        self.assertGreater(spy.call_count, 2)

    def test_parse_track_reads_the_c_locale_forms(self) -> None:
        self.assertEqual(_parse_track(""), (False, 0, 0))
        self.assertEqual(_parse_track("[ahead 2]"), (False, 2, 0))
        self.assertEqual(_parse_track("[behind 3]"), (False, 0, 3))
        self.assertEqual(_parse_track("[ahead 2, behind 3]"), (False, 2, 3))
        self.assertEqual(_parse_track("[gone]"), (True, None, None))
        self.assertIsNone(_parse_track("[something else]"))


if __name__ == "__main__":
    unittest.main()
