"""AL-FIX-006: writers to one task take turns (no duplicate sequence numbers, no overwritten numbered files)."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from agentledger import store
from tests.test_store import run_cli
from tests.test_verify import init_repo

WRITERS = 16


class TaskLockTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)

    def make_task(self, tmp: str) -> tuple[Path, Path]:
        repo = init_repo(Path(tmp) / "repo")
        result = run_cli(["task", "new", "--title", "t", "--objective", "o", "--allowed", "src", "--repo", str(repo)])
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return repo, repo / ".git" / "agentledger"

    def test_sixteen_simultaneous_notes_get_sixteen_numbers_and_sixteen_sequence_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, store_dir = self.make_task(tmp)
            barrier = threading.Barrier(WRITERS)
            errors: list[BaseException] = []

            def write(i: int) -> None:
                try:
                    barrier.wait()
                    store.record_note(store_dir, task_id="TASK-0001", raw_bytes=f"note {i}\n".encode(), kind="other", actor=f"w{i}")
                except BaseException as exc:  # noqa: BLE001 - reported below
                    errors.append(exc)

            threads = [threading.Thread(target=write, args=(i,)) for i in range(WRITERS)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [])
            tdir = store_dir / "tasks" / "TASK-0001"
            events = [json.loads(line) for line in (tdir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            seqs = [e["seq"] for e in events]
            self.assertEqual(seqs, list(range(1, len(seqs) + 1)))
            notes = sorted(p.name for p in (tdir / "notes").iterdir())
            self.assertEqual(len(notes), WRITERS)
            bodies = {(tdir / "notes" / n).read_text(encoding="utf-8") for n in notes}
            self.assertEqual(len(bodies), WRITERS)
            self.assertFalse((tdir / ".lock").exists())

    def test_simultaneous_runs_and_notes_on_one_task_keep_every_record(self) -> None:
        import sys

        from agentledger import runs

        with tempfile.TemporaryDirectory() as tmp:
            repo, store_dir = self.make_task(tmp)
            barrier = threading.Barrier(8)
            errors: list[BaseException] = []

            def do_run(i: int) -> None:
                try:
                    barrier.wait()
                    runs.record_run(store_dir, repo=repo, task_id="TASK-0001", argv=[sys.executable, "-c", "pass"], actor=f"r{i}")
                except BaseException as exc:  # noqa: BLE001 - reported below
                    errors.append(exc)

            def do_note(i: int) -> None:
                try:
                    barrier.wait()
                    store.record_note(store_dir, task_id="TASK-0001", raw_bytes=f"n{i}\n".encode(), kind="other", actor=f"n{i}")
                except BaseException as exc:  # noqa: BLE001 - reported below
                    errors.append(exc)

            threads = [threading.Thread(target=do_run, args=(i,)) for i in range(4)]
            threads += [threading.Thread(target=do_note, args=(i,)) for i in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [])
            tdir = store_dir / "tasks" / "TASK-0001"
            events = [json.loads(line) for line in (tdir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))
            self.assertEqual(len(list((tdir / "runs").glob("run-*.json"))), 4)
            self.assertEqual(len(list((tdir / "notes").iterdir())), 4)

    def test_the_lock_is_reentrant_and_is_removed_afterwards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            with store._task_lock(tdir):
                self.assertTrue((tdir / ".lock").exists())
                with store._task_lock(tdir):
                    self.assertTrue((tdir / ".lock").exists())
                self.assertTrue((tdir / ".lock").exists())
            self.assertFalse((tdir / ".lock").exists())

    def test_a_lock_held_by_someone_else_times_out_without_writing_and_a_stale_one_is_taken_over(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            lock = tdir / ".lock"
            lock.write_text("999999\n", encoding="ascii")
            started = time.monotonic()
            with self.assertRaises(store.StoreError) as ctx:
                with store._task_lock(tdir, timeout=0.3):
                    self.fail("the lock must not be granted while another writer holds it")
            self.assertIn("another writer holds", str(ctx.exception))
            self.assertLess(time.monotonic() - started, 5)
            self.assertTrue(lock.exists())
            old = time.time() - 1000
            os.utime(lock, (old, old))
            with store._task_lock(tdir, timeout=0.3, stale_after=60):
                pass
            self.assertFalse(lock.exists())

    def test_a_leftover_lock_does_not_end_up_in_an_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, store_dir = self.make_task(tmp)
            tdir = store_dir / "tasks" / "TASK-0001"
            (tdir / ".lock").write_text("1\n", encoding="ascii")
            out = Path(tmp) / "export.zip"
            store.export_task(store_dir, task_id="TASK-0001", out_path=out)
            import zipfile

            with zipfile.ZipFile(out) as z:
                self.assertFalse([n for n in z.namelist() if n.endswith(".lock")])


if __name__ == "__main__":
    unittest.main()
