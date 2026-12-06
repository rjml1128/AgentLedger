"""Recorded command runs: observed evidence of what ran, how it ended and on what workspace state."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from agentledger.snapshot import GitError, collect_workspace_state
from agentledger.store import (
    StoreError,
    _append_event,
    _next_numbered_path,
    _task_lock,
    _sha256_bytes,
    _task_dir,
    _utc_now,
    _write_atomic_bytes,
    ensure_store,
)

MAX_STORED_OUTPUT_BYTES = 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 900.0


def workspace_digest(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Digest of HEAD plus the path and content hash of every changed or untracked file.

    ``partial`` is true when some content could not be hashed or the path list was truncated, so equal
    digests then prove less. Deleted files count as ``absent``.
    """
    head = (snapshot.get("repository") or {}).get("head")
    worktree = snapshot.get("current_worktree") or {}
    hashes = worktree.get("content_hashes") or {}
    if "content_hashes" not in worktree and worktree.get("changes"):
        hashes_missing = True
    else:
        hashes_missing = False
    partial = (
        hashes_missing or
        not worktree.get("status_collected", False)
        or bool(worktree.get("changes_truncated"))
        or bool(worktree.get("content_hashes_truncated"))
    )
    entries: list[str] = []
    for item in worktree.get("changes") or []:
        path = item.get("path")
        if not path:
            continue
        entry = hashes.get(path)
        if isinstance(entry, dict) and isinstance(entry.get("sha256"), str):
            token = entry["sha256"]
        elif isinstance(entry, dict) and "skipped" in entry:
            token = "skipped:" + str(entry["skipped"])
            partial = True
        else:
            token = "absent"
        entries.append(f"{path}\t{token}")
    entries.sort()
    text = "\n".join([f"head:{head}", *entries])
    return {
        "digest": hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest(),
        "partial": partial,
        "changed_path_count": len(entries),
    }


def run_freshness(run: dict[str, Any], current: dict[str, Any]) -> str:
    """Compare one recorded run with the current workspace digest.

    ``unchanged``: the digests are equal and both are complete. ``changed``: they differ. ``unknown``: the run or the
    current digest is partial, or the run has no recorded digest, so equality would prove too little.
    """
    recorded = run.get("workspace_after_digest")
    if not isinstance(recorded, str) or run.get("workspace_after_partial") or current.get("partial"):
        return "unknown"
    return "unchanged" if recorded == current.get("digest") else "changed"


def current_workspace_digest(repo: str | Path) -> dict[str, Any]:
    """Digest of the repository's present state, computed exactly as a recorded run computes it."""
    return _digest_now(repo)[0]


def _digest_now(repo: str | Path) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        snap = collect_workspace_state(repo, max_paths=None)
    except GitError as exc:
        raise StoreError(str(exc)) from exc
    return workspace_digest(snap), snap


def _bounded_output(data: bytes) -> tuple[bytes, bool]:
    if len(data) <= MAX_STORED_OUTPUT_BYTES:
        return data, False
    half = MAX_STORED_OUTPUT_BYTES // 2
    omitted = len(data) - 2 * half
    marker = f"\n[... {omitted} bytes omitted by agentledger ...]\n".encode("ascii")
    return data[:half] + marker + data[-half:], True


def start_error_message(exc: OSError, *, shell: bool, os_name: str) -> str:
    message = f"could not start command: {exc}"
    if not shell and os_name == "nt" and isinstance(exc, FileNotFoundError):
        message += " (on Windows, commands such as pnpm, npm and yarn are .cmd scripts: run them with --shell)"
    return message


def record_run(
    store_dir: Path,
    *,
    repo: str | Path,
    task_id: str,
    argv: list[str],
    shell: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Run *argv* in *repo*, record the observation under *task_id*, and return the record plus raw output."""
    if not argv:
        raise StoreError("no command given; usage: run TASK-ID -- <command> [args...]")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)

    before, before_snap = _digest_now(repo)
    started_at = _utc_now()
    t0 = time.monotonic()
    exit_code: int | None = None
    timed_out = False
    start_error: str | None = None
    output = b""
    try:
        command: Any = " ".join(argv) if shell else argv
        proc = subprocess.run(
            command,
            cwd=os.fspath(repo),
            shell=shell,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        exit_code = proc.returncode
        output = proc.stdout or b""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        output = exc.stdout or b""
    except OSError as exc:
        start_error = start_error_message(exc, shell=shell, os_name=os.name)
        output = start_error.encode("utf-8", errors="replace")
    duration = round(time.monotonic() - t0, 3)
    finished_at = _utc_now()
    after, _ = _digest_now(repo)

    stored, truncated = _bounded_output(output)
    with _task_lock(tdir):
        number, json_path = _next_numbered_path(tdir / "runs", "run", ".json")
        run_id = f"run-{number:04d}"
        out_path = json_path.with_suffix(".out")
        _write_atomic_bytes(out_path, stored)

        record: dict[str, Any] = {
            "run_id": run_id,
            "run_number": number,
            "task_id": task_id,
            "argv": list(argv),
            "shell": shell,
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_s": duration,
            "timeout_s": timeout,
            "timed_out": timed_out,
            "start_error": start_error,
            "exit_code": exit_code,
            "output_file": out_path.name,
            "output_sha256": _sha256_bytes(output),
            "output_bytes": len(output),
            "output_truncated": truncated,
            "workspace_before": before,
            "workspace_after": after,
            "python_version": platform.python_version(),
            "git_version": (before_snap.get("observation") or {}).get("git_version"),
            "platform": platform.platform(),
            "actor": actor,
            "provenance": "observed",
        }
        _write_atomic_bytes(json_path, (json.dumps(record, ensure_ascii=True, indent=2) + "\n").encode("utf-8"))
        event = _append_event(
            tdir,
            event_type="command_run",
            actor=actor,
            provenance="observed",
            data={
                "run_id": run_id,
                "run_number": number,
                "json_file": json_path.name,
                "output_file": out_path.name,
                "argv": list(argv),
                "exit_code": exit_code,
                "timed_out": timed_out,
                "workspace_after_digest": after["digest"],
                "workspace_after_partial": after["partial"],
            },
        )
        record["seq"] = event["seq"]
    record["json_file"] = str(json_path)
    record["output_path"] = str(out_path)
    record["_raw_output"] = output
    return record


def wrapper_exit_code(record: dict[str, Any]) -> int:
    """Map a run record to the process exit code of the ``run`` command."""
    if record["timed_out"]:
        return 124
    if record["exit_code"] is None:
        return 127
    code = int(record["exit_code"])
    return code if 0 <= code <= 255 else 1
