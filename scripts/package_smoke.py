"""AL-PKG-001: smoke test of an INSTALLED agentledger package (run after `python -m pip install .`).

Runs from a temporary directory so the checkout cannot be imported by accident, then checks the version, the
console script and one real task in a throwaway Git repository. Prints OK lines and exits 1 on the first failure.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> None:
    print("FAIL:", message)
    raise SystemExit(1)


def run(argv: list[str], cwd: Path, **kwargs):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120, **kwargs)


def main() -> int:
    expected = re.search(r'VERSION = "([^"]+)"', (ROOT / "agentledger" / "snapshot.py").read_text(encoding="utf-8")).group(1)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        where = run([sys.executable, "-c", "import agentledger; print(agentledger.__file__)"], work)
        if where.returncode != 0:
            fail("the installed package cannot be imported: " + where.stderr)
        location = Path(where.stdout.strip()).resolve()
        if ROOT in location.parents:
            fail(f"imported the checkout, not an installed copy: {location}")
        print("OK installed copy:", location)

        scripts_dir = Path(sysconfig.get_path("scripts"))
        found = shutil.which("agentledger", path=str(scripts_dir) + os.pathsep + os.environ.get("PATH", ""))
        if found is None:
            fail(f"the agentledger console script was not found in {scripts_dir} or on PATH")
        for argv in ([sys.executable, "-m", "agentledger", "--version"], [found, "--version"]):
            result = run(argv, work)
            if result.returncode != 0 or result.stdout.strip() != f"agentledger {expected}":
                fail(f"{argv[0]} --version printed {result.stdout!r} {result.stderr!r}, expected 'agentledger {expected}'")
            print("OK", " ".join(argv[-2:]), "->", result.stdout.strip())

        repo = work / "repo"
        repo.mkdir()
        for argv in (["git", "init", "-q"], ["git", "config", "user.name", "Smoke"], ["git", "config", "user.email", "smoke@example.invalid"]):
            if run(argv, repo).returncode != 0:
                fail("git setup failed: " + " ".join(argv))
        (repo / "a.txt").write_text("a\n", encoding="utf-8")
        for argv in (["git", "add", "a.txt"], ["git", "commit", "-q", "-m", "init"]):
            if run(argv, repo).returncode != 0:
                fail("git setup failed: " + " ".join(argv))
        store = work / "store"
        created = run([sys.executable, "-m", "agentledger", "task", "new", "--repo", str(repo), "--store", str(store),
                       "--title", "Smoke", "--objective", "Smoke", "--allowed", "a.txt"], work)
        if created.returncode != 0 or "TASK-0001" not in created.stdout:
            fail("task new failed: " + created.stdout + created.stderr)
        listed = run([sys.executable, "-m", "agentledger", "task", "list", "--repo", str(repo), "--store", str(store)], work)
        if listed.returncode != 0 or "TASK-0001" not in listed.stdout:
            fail("task list failed: " + listed.stdout + listed.stderr)
        print("OK task new and task list in a throwaway repository")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
