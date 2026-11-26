from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_store import init_repo

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git")


def _run_real_cli(
    args: list[str],
    *,
    cwd: Path | None = None,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, *args],
        cwd=cwd or REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


@unittest.skipUnless(GIT, "Git is required")
class EntrypointSmokeTests(unittest.TestCase):
    def test_real_subprocess_entrypoints(self):
        # 1. python -m agentledger --help
        r_mod_help = _run_real_cli(["-m", "agentledger", "--help"])
        self.assertEqual(r_mod_help.returncode, 0, r_mod_help.stderr.decode(errors="replace"))
        self.assertIn("usage:", r_mod_help.stdout.decode("utf-8", errors="replace").lower())

        # 2. python <repo>/scripts/agentledger.py --help
        r_script_help = _run_real_cli([str(REPO_ROOT / "scripts" / "agentledger.py"), "--help"])
        self.assertEqual(r_script_help.returncode, 0, r_script_help.stderr.decode(errors="replace"))

        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            ext_store = Path(tmp) / "external-store"
            env_ext = {"AGENTLEDGER_HOME": str(ext_store)}

            # 3. task new in temp repo with AGENTLEDGER_HOME outside repo
            r_new = _run_real_cli(
                ["-m", "agentledger", "task", "new", "--title", "t", "--objective", "o", "--allowed", "src/"],
                cwd=repo,
                env_extra=env_ext,
            )
            self.assertEqual(r_new.returncode, 0, r_new.stderr.decode(errors="replace"))

            # 4. task show TASK-0001
            r_show = _run_real_cli(
                ["-m", "agentledger", "task", "show", "TASK-0001"],
                cwd=repo,
                env_extra=env_ext,
            )
            self.assertEqual(r_show.returncode, 0, r_show.stderr.decode(errors="replace"))
            self.assertIn("TASK-0001", r_show.stdout.decode("utf-8", errors="replace"))

            # 5. export TASK-9999 -> exit 2, no Traceback
            r_bad = _run_real_cli(
                ["-m", "agentledger", "export", "TASK-9999"],
                cwd=repo,
                env_extra=env_ext,
            )
            self.assertEqual(r_bad.returncode, 2)
            self.assertNotIn("Traceback", r_bad.stderr.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    unittest.main()
