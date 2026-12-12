"""Local task and evidence store for AgentLedger.

Stores task metadata, append-only event logs, verbatim prompts, workspace
snapshots, and imported reports outside the Git working tree (defaulting to
``<git-common-dir>/agentledger/``).

Single-writer assumption: event sequence numbers (``seq``) are allocated by
reading the last recorded sequence number in ``events.jsonl`` and incrementing
by 1. Concurrent writers to the same task are not supported.
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import os
import re
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentledger.diffcap import DEFAULT_MAX_DIFF_BYTES, DiffError, capture_diff
from agentledger.snapshot import VERSION, GitError, collect_snapshot, git

STORE_VERSION = 1
VALID_SNAPSHOT_LABELS = ("baseline", "checkpoint", "end")
VALID_DISPATCH_STATES = ("prepared", "attempted", "acknowledged", "uncertain")
VALID_VERDICTS = ("accepted", "needs_changes", "rejected", "unable_to_verify")
VALID_CI = ("green", "red", "unknown")
MAX_PROMPT_REASON_CHARS = 300
VALID_NOTE_KINDS = ("review", "decision", "gate", "unverified", "other", "check")
VALID_CHECK_RESULTS = ("passed", "failed", "partial")
VALID_CLOSURES = ("merged", "superseded", "abandoned")
SENSITIVE_DATA_NOTICE = "Records may contain sensitive data; the store is local and untracked."
EXPORT_NOTICE = "Export may contain sensitive prompts, reports and paths."
_TASK_ID_RE = re.compile(r"^TASK-(\d{4,})$")


MAX_REQUIRED_CHECKS = 20


class StoreError(RuntimeError):
    """Raised on store, validation, or repository-identity errors."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_report_bytes(raw_bytes: bytes) -> str:
    """Decode report bytes from UTF-8, UTF-8 with BOM, or UTF-16 (LE/BE BOM).

    Raises ``StoreError`` on undecodable input. Strips any leading BOM from the
    decoded text while leaving the caller's raw bytes untouched.
    """
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            text = raw_bytes.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise StoreError(f"report is not valid UTF-16 text: {exc}") from exc
    elif raw_bytes.startswith(b"\xef\xbb\xbf"):
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise StoreError(f"report is not valid UTF-8 text: {exc}") from exc
    else:
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise StoreError(f"report is not valid UTF-8 or UTF-16 text: {exc}") from exc
    return text.lstrip("\ufeff")


def _write_atomic_bytes(target: Path, data: bytes) -> None:
    """Write *data* to *target* atomically via a same-directory temp file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=os.fspath(target.parent))
    try:
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _write_atomic_json(target: Path, payload: Any) -> None:
    text = json.dumps(payload, ensure_ascii=True, indent=2) + "\n"
    _write_atomic_bytes(target, text.encode("utf-8"))


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StoreError(f"failed to read JSON file {path}: {exc}") from exc


def resolve_store_dir(
    repo: str | Path = ".",
    store_override: str | Path | None = None,
) -> Path:
    """Resolve the store directory: ``--store`` > ``AGENTLEDGER_HOME`` > ``<git-common-dir>/agentledger``."""
    if store_override is not None:
        return Path(os.path.abspath(os.fspath(store_override)))
    env_home = os.environ.get("AGENTLEDGER_HOME")
    if env_home:
        return Path(os.path.abspath(env_home))

    repo_str = os.fspath(repo)
    common = git(["-C", repo_str, "rev-parse", "--git-common-dir"], check=False)
    if common.returncode != 0:
        raise StoreError(
            "not a Git repository or repository is unavailable; pass --repo PATH or --store PATH"
        )
    common_raw = common.stdout.decode("utf-8", errors="surrogateescape").strip()
    if not common_raw:
        raise StoreError("could not determine Git common directory; use --store PATH")
    if os.path.isabs(common_raw):
        common_dir = Path(os.path.realpath(common_raw))
    else:
        repo_real = os.path.realpath(repo_str)
        common_dir = Path(os.path.realpath(os.path.join(repo_real, common_raw)))
    return common_dir / "agentledger"


def ensure_store(store_dir: Path) -> Path:
    """Ensure *store_dir* exists, is writable, and has ``store.json``."""
    try:
        if store_dir.exists() and not store_dir.is_dir():
            raise StoreError(
                f"store path is not a directory: {store_dir}; use --store PATH to specify a writable store"
            )
        store_dir.mkdir(parents=True, exist_ok=True)
        (store_dir / "tasks").mkdir(parents=True, exist_ok=True)
        store_file = store_dir / "store.json"
        if not store_file.exists():
            _write_atomic_json(store_file, {"store_version": STORE_VERSION})
        else:
            # Probe writability in case directory permissions changed.
            fd, tmp_name = tempfile.mkstemp(prefix=".probe-", dir=os.fspath(store_dir))
            os.close(fd)
            os.unlink(tmp_name)
    except OSError as exc:
        raise StoreError(
            f"store is not writable ({store_dir}): {exc}; use --store PATH to specify a writable location"
        ) from exc
    return store_dir


LOCK_FILE_NAME = ".lock"
LOCK_TIMEOUT_SECONDS = 60.0
LOCK_STALE_SECONDS = 300.0
_LOCK_STATE = threading.local()


@contextlib.contextmanager
def _task_lock(task_dir: Path, *, timeout: float = LOCK_TIMEOUT_SECONDS, stale_after: float = LOCK_STALE_SECONDS):
    """Take the task's write lock so two writers never read the same last number.

    The lock is a file created exclusively in the task directory. It is re-entrant inside one thread. A lock file older
    than ``stale_after`` seconds is taken to belong to a process that died and is removed. Waiting longer than
    ``timeout`` seconds raises StoreError; nothing is written in that case.
    """
    held = getattr(_LOCK_STATE, "held", None)
    if held is None:
        held = _LOCK_STATE.held = {}
    key = os.path.realpath(task_dir)
    if held.get(key):
        held[key] += 1
        try:
            yield
        finally:
            held[key] -= 1
        return
    lock_path = Path(task_dir) / LOCK_FILE_NAME
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):
            try:
                age = time.time() - lock_path.stat().st_mtime
            except OSError:
                age = 0.0
            if age > stale_after:
                with contextlib.suppress(OSError):
                    lock_path.unlink()
                continue
            if time.monotonic() > deadline:
                raise StoreError(
                    f"another writer holds {lock_path} (waited {timeout:.0f} s); if no agentledger command is running, delete that file and retry"
                ) from None
            time.sleep(0.02)
        except OSError as exc:
            raise StoreError(f"cannot take the write lock {lock_path}: {exc}") from exc
    try:
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
    finally:
        os.close(fd)
    held[key] = 1
    try:
        yield
    finally:
        held.pop(key, None)
        with contextlib.suppress(OSError):
            lock_path.unlink()


def _locked(func):
    """Run a store function that takes ``task_id`` while holding that task's write lock."""

    @functools.wraps(func)
    def wrapper(store_dir, *args, **kwargs):
        task_id = kwargs.get("task_id")
        if task_id is None:
            return func(store_dir, *args, **kwargs)
        with _task_lock(_task_dir(Path(store_dir), task_id)):
            return func(store_dir, *args, **kwargs)

    return wrapper


def _validate_task_id(task_id: str) -> str:
    if not _TASK_ID_RE.match(task_id):
        raise StoreError(f"invalid task ID {task_id!r}; expected format TASK-0001")
    return task_id


def _task_dir(store_dir: Path, task_id: str) -> Path:
    _validate_task_id(task_id)
    tdir = store_dir / "tasks" / task_id
    if not tdir.is_dir() or not (tdir / "task.json").is_file():
        raise StoreError(f"unknown task ID: {task_id}")
    return tdir


def _read_events(task_dir: Path) -> list[dict[str, Any]]:
    events_path = task_dir / "events.jsonl"
    if not events_path.exists():
        return []
    events: list[dict[str, Any]] = []
    try:
        with events_path.open("r", encoding="utf-8", newline="\n") as fh:
            for line_no, raw in enumerate(fh, 1):
                stripped = raw.strip()
                if not stripped:
                    continue
                try:
                    events.append(json.loads(stripped))
                except json.JSONDecodeError as exc:
                    raise StoreError(
                        f"corrupt event log {events_path} at line {line_no}: {exc}"
                    ) from exc
    except OSError as exc:
        raise StoreError(f"failed to read {events_path}: {exc}") from exc
    return events


def _append_event(
    task_dir: Path,
    *,
    event_type: str,
    actor: str,
    provenance: str,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Append a single event to ``events.jsonl`` (single-writer assumed)."""
    existing = _read_events(task_dir)
    next_seq = (existing[-1]["seq"] + 1) if existing else 1
    event = {
        "seq": next_seq,
        "at": _utc_now(),
        "type": event_type,
        "actor": actor,
        "provenance": provenance,
        "data": data,
    }
    events_path = task_dir / "events.jsonl"
    try:
        with events_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(event, ensure_ascii=True, separators=(",", ":")) + "\n")
    except OSError as exc:
        raise StoreError(f"failed to append event to {events_path}: {exc}") from exc
    return event


def _allocate_task_dir(tasks_dir: Path) -> tuple[str, Path]:
    existing_nums: list[int] = []
    for entry in tasks_dir.iterdir():
        if entry.is_dir():
            m = _TASK_ID_RE.match(entry.name)
            if m:
                existing_nums.append(int(m.group(1)))
    next_num = max(existing_nums, default=0) + 1
    while True:
        task_id = f"TASK-{next_num:04d}"
        candidate = tasks_dir / task_id
        try:
            candidate.mkdir(exist_ok=False)
            return task_id, candidate
        except FileExistsError:
            next_num += 1
        except OSError as exc:
            raise StoreError(f"failed to allocate task directory {candidate}: {exc}") from exc


def _next_numbered_path(directory: Path, prefix: str, suffix: str) -> tuple[int, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    pat = re.compile(rf"^{re.escape(prefix)}-(\d{{4,}}){re.escape(suffix)}$")
    nums: list[int] = []
    for entry in directory.iterdir():
        m = pat.match(entry.name)
        if m:
            nums.append(int(m.group(1)))
    num = max(nums, default=0) + 1
    while True:
        candidate = directory / f"{prefix}-{num:04d}{suffix}"
        if not candidate.exists():
            return num, candidate
        num += 1


def _collect_repo_snapshot(repo: str | Path, *, include_hashes: bool = True) -> dict[str, Any]:
    try:
        return collect_snapshot(repo, include_hashes=include_hashes)
    except GitError as exc:
        raise StoreError(str(exc)) from exc


def _repo_root_commits(repo: str | Path) -> list[str]:
    bare = git(["-C", os.fspath(repo), "rev-parse", "--is-bare-repository"], check=False)
    if bare.returncode != 0:
        raise StoreError("not a Git repository or repository is unavailable")
    if bare.stdout.strip() == b"true":
        raise StoreError("bare repositories are not supported")
    res = git(["-C", os.fspath(repo), "rev-list", "--max-parents=0", "HEAD"], check=False)
    if res.returncode != 0:
        return []
    return [line.decode("utf-8", errors="surrogateescape") for line in res.stdout.splitlines() if line]


def create_task(
    store_dir: Path,
    *,
    repo: str | Path,
    title: str,
    objective: str,
    allowed: list[str] | None = None,
    excluded: list[str] | None = None,
    no_snapshot: bool = False,
    no_hash: bool = False,
    actor: str = "unknown",
    checks: list[str] | None = None,
) -> dict[str, Any]:
    """Create a new task, write ``task.json``, and optionally capture a baseline snapshot.

    ``checks`` are required commands (for example the test command); ``verify`` reports whether a
    recorded run of each one passed on the final workspace state.
    """
    ensure_store(store_dir)
    required_checks = [" ".join(str(item).split()) for item in (checks or [])]
    if any(not item for item in required_checks):
        raise StoreError("a required check must not be empty")
    if len(required_checks) > MAX_REQUIRED_CHECKS or any(len(item) > 500 for item in required_checks):
        raise StoreError(f"at most {MAX_REQUIRED_CHECKS} required checks of up to 500 characters each are allowed")
    if no_snapshot:
        root_commits = _repo_root_commits(repo)
        snap_data: dict[str, Any] | None = None
        base_commit: str | None = None
    else:
        snap_data = _collect_repo_snapshot(repo, include_hashes=not no_hash)
        base_commit = snap_data["repository"]["head"]
        root_commits = snap_data["repository"]["root_commits"]

    task_id, tdir = _allocate_task_dir(store_dir / "tasks")
    (tdir / "prompts").mkdir(exist_ok=True)
    (tdir / "snapshots").mkdir(exist_ok=True)
    (tdir / "reports").mkdir(exist_ok=True)

    scope = {
        "allowed": list(allowed or []),
        "excluded": list(excluded or []),
    }
    task_record = {
        "task_id": task_id,
        "title": title,
        "objective": objective,
        "scope": scope,
        "checks": required_checks,
        "base_commit": base_commit,
        "root_commits": root_commits,
        "created_at": _utc_now(),
        "created_by": actor,
    }
    _write_atomic_json(tdir / "task.json", task_record)
    _append_event(
        tdir,
        event_type="task_created",
        actor=actor,
        provenance="reported",
        data={
            "task_id": task_id,
            "title": title,
            "objective": objective,
            "scope": scope,
            "checks": required_checks,
            "base_commit": base_commit,
        },
    )

    snapshot_path: Path | None = None
    if snap_data is not None:
        _, snapshot_path = _next_numbered_path(tdir / "snapshots", "baseline", ".json")
        snap_bytes = (json.dumps(snap_data, ensure_ascii=True, indent=2) + "\n").encode("utf-8")
        _write_atomic_bytes(snapshot_path, snap_bytes)
        _append_event(
            tdir,
            event_type="snapshot_recorded",
            actor=actor,
            provenance="observed",
            data={
                "label": "baseline",
                "filename": snapshot_path.name,
                "sha256": _sha256_bytes(snap_bytes),
                "head": snap_data["repository"]["head"],
                "branch": snap_data["repository"]["branch"],
                "change_counts": snap_data["current_worktree"].get("change_counts"),
                "collected_at": snap_data["observation"]["collected_at"],
            },
        )

    warnings: list[str] = []
    if not (allowed or excluded or required_checks):
        warnings.append(
            "no allowed paths and no required checks were declared: verify will have no scope to check and no check to require, "
            "so \"no scope violations\" will mean nothing. Add --allowed PATH ... and --check COMMAND (a new task is the cheapest time to do it)."
        )
    counts = (snap_data or {}).get("current_worktree", {}).get("change_counts") or {}
    if isinstance(counts.get("total"), int) and counts["total"] > 0:
        warnings.append(
            f"the working tree has {counts['total']} uncommitted change(s) (staged {counts.get('staged', 0)}, unstaged {counts.get('unstaged', 0)}, "
            f"untracked {counts.get('untracked', 0)}) and the baseline includes them. If this task corrects earlier uncommitted work, record the "
            "correction as the next prompt of that earlier task instead (`task prompt`); otherwise commit or stash first, so verify can tell the two pieces of work apart."
        )
    return {
        "task_id": task_id,
        "task_dir": str(tdir),
        "task_file": str(tdir / "task.json"),
        "events_file": str(tdir / "events.jsonl"),
        "baseline_snapshot": str(snapshot_path) if snapshot_path else None,
        "base_commit": base_commit,
        "warnings": warnings,
    }


@_locked
def record_snapshot(
    store_dir: Path,
    *,
    repo: str | Path,
    task_id: str,
    label: str,
    note: str | None = None,
    force: bool = False,
    no_hash: bool = False,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Collect a workspace snapshot for *task_id* and record its sha256."""
    if label not in VALID_SNAPSHOT_LABELS:
        raise StoreError(f"invalid snapshot label {label!r}; expected one of {VALID_SNAPSHOT_LABELS}")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    task_record = _read_json(tdir / "task.json")

    snap_data = _collect_repo_snapshot(repo, include_hashes=not no_hash)
    task_roots = task_record.get("root_commits") or []
    snap_roots = snap_data["repository"]["root_commits"] or []
    mismatch = bool(task_roots) and (snap_roots != task_roots)
    if mismatch and not force:
        raise StoreError(
            f"repository root commits {snap_roots} do not match task {task_id} root commits {task_roots}; pass --force to override"
        )
    if mismatch and force:
        _append_event(
            tdir,
            event_type="snapshot_repo_mismatch_warning",
            actor=actor,
            provenance="observed",
            data={
                "task_root_commits": task_roots,
                "snapshot_root_commits": snap_roots,
                "note": note,
            },
        )

    _, snap_path = _next_numbered_path(tdir / "snapshots", label, ".json")
    snap_bytes = (json.dumps(snap_data, ensure_ascii=True, indent=2) + "\n").encode("utf-8")
    _write_atomic_bytes(snap_path, snap_bytes)
    sha256 = _sha256_bytes(snap_bytes)

    event_data: dict[str, Any] = {
        "label": label,
        "filename": snap_path.name,
        "sha256": sha256,
        "head": snap_data["repository"]["head"],
        "branch": snap_data["repository"]["branch"],
        "change_counts": snap_data["current_worktree"].get("change_counts"),
        "collected_at": snap_data["observation"]["collected_at"],
    }
    if note is not None:
        event_data["note"] = note
    event = _append_event(
        tdir,
        event_type="snapshot_recorded",
        actor=actor,
        provenance="observed",
        data=event_data,
    )
    return {
        "task_id": task_id,
        "label": label,
        "snapshot_file": str(snap_path),
        "sha256": sha256,
        "seq": event["seq"],
        "forced_mismatch": mismatch and force,
    }


def normalized_sha256(raw_bytes: bytes) -> str:
    """SHA-256 of the bytes with CRLF turned into LF and trailing newlines removed.

    This is the hash the paste-in prompt format asks the executor to print, so it does not depend on
    the line endings the executor's editor wrote.
    """
    return hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n").rstrip(b"\n")).hexdigest()


@_locked
def record_prompt(
    store_dir: Path,
    *,
    task_id: str,
    raw_bytes: bytes,
    actor: str = "unknown",
    expect_sha256: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """Store exact prompt bytes without newline normalization and record sha256.

    With ``expect_sha256`` the normalized hash of the bytes must equal it, or nothing is stored.
    """
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    normalized = normalized_sha256(raw_bytes)
    if expect_sha256 is not None:
        expected = expect_sha256.strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise StoreError("--expect-sha256 must be 64 hexadecimal characters")
        if expected != normalized:
            raise StoreError(
                f"prompt SHA-256 mismatch: expected {expected}, got {normalized}; nothing was stored"
            )
    cleaned_reason = " ".join(reason.split()) if reason else ""
    if len(cleaned_reason) > MAX_PROMPT_REASON_CHARS:
        raise StoreError(f"--reason is at most {MAX_PROMPT_REASON_CHARS} characters; nothing was stored")
    warnings: list[str] = []
    for earlier in _read_events(tdir):
        if earlier.get("type") == "prompt_recorded" and earlier["data"].get("normalized_sha256") == normalized:
            warnings.append(
                f"this prompt has the same content as prompt {earlier['data'].get('prompt_number')} of this task. "
                "If you meant a different file, record that one too; a repeated prompt hides the one that was actually sent."
            )
            break
    num, prompt_path = _next_numbered_path(tdir / "prompts", "prompt", ".md")
    _write_atomic_bytes(prompt_path, raw_bytes)
    sha256 = _sha256_bytes(raw_bytes)
    size = len(raw_bytes)
    data: dict[str, Any] = {
        "prompt_number": num,
        "filename": prompt_path.name,
        "sha256": sha256,
        "normalized_sha256": normalized,
        "size": size,
    }
    if expect_sha256 is not None:
        data["expected_sha256_verified"] = True
    if cleaned_reason:
        data["reason"] = cleaned_reason
    event = _append_event(
        tdir,
        event_type="prompt_recorded",
        actor=actor,
        provenance="reported",
        data=data,
    )
    return {
        "task_id": task_id,
        "prompt_number": num,
        "prompt_file": str(prompt_path),
        "sha256": sha256,
        "normalized_sha256": normalized,
        "expected_sha256_verified": expect_sha256 is not None,
        "size": size,
        "seq": event["seq"],
        "warnings": warnings,
    }


def baseline_warning(events: list[dict[str, Any]], task_id: str, repo: str | Path) -> str | None:
    """Say so when the repository's HEAD is not the HEAD of the task's latest baseline snapshot (read-only).

    Files changed by commits made after the baseline count as this task's changes in ``verify``, so work that starts
    on a stale baseline is reported as having unreported files. Returns None when the baseline is current or Git
    cannot answer.
    """
    heads = [e["data"].get("head") for e in events if e.get("type") == "snapshot_recorded" and e["data"].get("label") == "baseline"]
    base = heads[-1] if heads else None
    if not base:
        return None
    try:
        now = git(["-C", os.fspath(repo), "rev-parse", "HEAD"], check=False)
        if now.returncode != 0:
            return None
        head = now.stdout.decode("utf-8", errors="replace").strip()
        if head == base:
            return None
        count = git(["-C", os.fspath(repo), "rev-list", "--count", f"{base}..{head}"], check=False)
    except (GitError, OSError):
        return None
    fix = f"Take a new baseline before the executor starts: `snapshot --task {task_id} --label baseline` (verify uses the latest baseline)."
    if count.returncode != 0:
        return (
            f"the task's baseline is {base[:7]} but the repository is at {head[:7]}, which does not contain it (another branch?). "
            f"Files that differ between the two would count as this task's changes. {fix}"
        )
    n = int(count.stdout.strip() or b"0")
    if n == 0:
        return (
            f"the task's baseline is {base[:7]} but the repository is at {head[:7]}, which is not ahead of it. "
            f"{fix}"
        )
    return (
        f"the task's baseline is {base[:7]} but the repository is now at {head[:7]}, {n} commit(s) later. "
        f"Files those commits changed would count as this task's changes and verify would list them as not reported. {fix}"
    )


@_locked
def record_dispatch(
    store_dir: Path,
    *,
    task_id: str,
    state: str,
    prompt_number: int | None = None,
    executor: str | None = None,
    note: str | None = None,
    actor: str = "unknown",
    repo: str | Path | None = None,
) -> dict[str, Any]:
    """Record a dispatch state transition without inferring prior or next states.

    When *repo* is given and the state is ``prepared`` or ``attempted``, a warning says whether the repository's HEAD
    has moved since the task's latest baseline snapshot (see ``baseline_warning``).
    """
    if state not in VALID_DISPATCH_STATES:
        raise StoreError(f"invalid dispatch state {state!r}; expected one of {VALID_DISPATCH_STATES}")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    if prompt_number is not None and not (tdir / "prompts" / f"prompt-{prompt_number:04d}.md").is_file():
        raise StoreError(
            f"prompt {prompt_number} is not recorded for {task_id}; record it with `task prompt` first "
            "(or leave out --prompt)"
        )
    data: dict[str, Any] = {"state": state}
    if prompt_number is not None:
        data["prompt_number"] = prompt_number
    if executor is not None:
        data["executor"] = executor
    if note is not None:
        data["note"] = note
    event = _append_event(
        tdir,
        event_type="dispatch_recorded",
        actor=actor,
        provenance="reported",
        data=data,
    )
    warnings: list[str] = []
    if prompt_number is None:
        has_prompt = any(e.get("type") == "prompt_recorded" for e in _read_events(tdir))
        warnings.append(
            "no --prompt N was given, so this entry is not tied to a recorded prompt"
            + (" (add --prompt N)" if has_prompt else "; no prompt is recorded for this task yet (task prompt, then dispatch with --prompt N)")
        )
    if repo is not None and state in ("prepared", "attempted"):
        stale = baseline_warning(_read_events(tdir), task_id, repo)
        if stale:
            warnings.append(stale)
    return {
        "task_id": task_id,
        "state": state,
        "seq": event["seq"],
        "warnings": warnings,
    }


@_locked
def import_report(
    store_dir: Path,
    *,
    task_id: str,
    raw_bytes: bytes,
    executor: str | None = None,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Store an executor/human report verbatim and record its sha256."""
    decode_report_bytes(raw_bytes)
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    sha256 = _sha256_bytes(raw_bytes)
    warnings: list[str] = []
    for earlier in _read_events(tdir):
        if earlier.get("type") == "report_imported" and earlier["data"].get("sha256") == sha256:
            warnings.append(
                f"this report is byte for byte the same as report {earlier['data'].get('report_number')} of this task. "
                "If the executor wrote a new report, import that file; a repeated import changes nothing and the next verify checks the same text."
            )
            break
    num, report_path = _next_numbered_path(tdir / "reports", "report", ".md")
    _write_atomic_bytes(report_path, raw_bytes)
    size = len(raw_bytes)
    data: dict[str, Any] = {
        "report_number": num,
        "filename": report_path.name,
        "sha256": sha256,
        "size": size,
    }
    if executor is not None:
        data["executor"] = executor
    event = _append_event(
        tdir,
        event_type="report_imported",
        actor=actor,
        provenance="reported",
        data=data,
    )
    return {
        "task_id": task_id,
        "report_number": num,
        "report_file": str(report_path),
        "sha256": sha256,
        "size": size,
        "seq": event["seq"],
        "warnings": warnings,
    }


_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")


@_locked
def record_closure(
    store_dir: Path,
    *,
    task_id: str,
    closed_as: str,
    commit: str | None = None,
    by_task: str | None = None,
    note: str | None = None,
    actor: str = "unknown",
    repo: str | Path | None = None,
    ci: str | None = None,
) -> dict[str, Any]:
    """Record how a task ended outside the ledger: merged, superseded by another task, or abandoned.

    This is not a verdict: nothing is accepted or rejected, and the verdict history stays as it is. The tool cannot
    see GitHub, so ``merged`` and its commit are what the person says. A later prompt for the task reopens it.
    """
    if closed_as not in VALID_CLOSURES:
        raise StoreError(f"invalid closure {closed_as!r}; expected one of {VALID_CLOSURES}")
    if commit is not None and closed_as != "merged":
        raise StoreError("--commit only goes with --as merged; nothing was stored")
    if by_task is not None and closed_as != "superseded":
        raise StoreError("--by only goes with --as superseded; nothing was stored")
    if commit is not None and not _COMMIT_RE.match(commit):
        raise StoreError(f"{commit!r} is not a commit hash (7 to 64 hex characters); nothing was stored")
    if ci is not None and ci not in VALID_CI:
        raise StoreError(f"invalid --ci {ci!r}; expected one of {VALID_CI}; nothing was stored")
    if closed_as == "abandoned" and not (note or "").strip():
        raise StoreError("--as abandoned needs --note with the reason; nothing was stored")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    if by_task is not None:
        if by_task == task_id:
            raise StoreError("a task cannot supersede itself; nothing was stored")
        if not _TASK_ID_RE.match(by_task) or not (Path(store_dir) / "tasks" / by_task / "task.json").is_file():
            raise StoreError(f"{by_task} is not a task in this store; nothing was stored")
    events = _read_events(tdir)
    warnings: list[str] = []
    verdicts = [e for e in events if e.get("type") == "verdict_recorded"]
    if closed_as == "merged" and not (verdicts and verdicts[-1]["data"].get("verdict") == "accepted"):
        warnings.append("no accepted verdict is recorded for this task; the ledger will show it as merged without one")
    data: dict[str, Any] = {"closed_as": closed_as}
    if commit:
        data["commit"] = commit.lower()
        if repo is not None:
            try:
                shown = git(["-C", os.fspath(repo), "show", "-s", "--format=%cI", f"{commit}^{{commit}}"], check=False)
            except (GitError, OSError):
                shown = None
            if shown is not None and shown.returncode == 0 and shown.stdout.strip():
                data["commit_date"] = _git_date_to_utc(shown.stdout.decode("utf-8", errors="replace").strip())
            else:
                warnings.append(f"commit {commit[:7]} was not found in this repository, so its date is not recorded")
    if by_task:
        data["by_task"] = by_task
    if ci:
        data["ci"] = ci
    if note and note.strip():
        data["note"] = note.strip()
    event = _append_event(tdir, event_type="task_closed", actor=actor, provenance="reported", data=data)
    return {"task_id": task_id, "closed_as": closed_as, "seq": event["seq"], "warnings": warnings, **{k: v for k, v in data.items() if k != "closed_as"}}


def _git_date_to_utc(raw: str) -> str:
    """Convert a Git strict-ISO date to UTC text. Git prints a trailing Z for UTC, which Python 3.10 cannot parse."""
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        return datetime.fromisoformat(text).astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        return raw


RULES_FILE = "rules.json"


def get_rules(store_dir: Path) -> dict[str, Any] | None:
    """The names of the files that hold the owner's standing rules, as the owner recorded them (None if never set)."""
    path = Path(store_dir) / RULES_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("names"), list) else None


def set_rules(store_dir: Path, *, names: list[str], outside: list[str] | None = None, actor: str = "unknown") -> dict[str, Any]:
    """Record where the owner's standing rules live, for the handoff packet.

    ``names`` are files or folders in the repository (names only, never their content). ``outside`` are free-text
    entries for rules that are not in the repository, for example "planner's Claude Project memory: commit trailers".
    """
    cleaned = [" ".join(n.split()) for n in names if n and n.strip()]
    cleaned_outside = [" ".join(n.split()) for n in (outside or []) if n and n.strip()]
    if not cleaned and not cleaned_outside:
        raise StoreError("give at least one file or folder name, or one --outside entry; nothing was stored")
    if len(cleaned) > 20 or any(len(n) > 200 for n in cleaned):
        raise StoreError("at most 20 names of at most 200 characters; nothing was stored")
    if len(cleaned_outside) > 10 or any(len(n) > 300 for n in cleaned_outside):
        raise StoreError("at most 10 --outside entries of at most 300 characters; nothing was stored")
    ensure_store(store_dir)
    record = {"names": cleaned, "outside": cleaned_outside, "set_at": _utc_now(), "set_by": actor}
    _write_atomic_json(Path(store_dir) / RULES_FILE, record)
    return record


def clear_rules(store_dir: Path) -> bool:
    path = Path(store_dir) / RULES_FILE
    if not path.is_file():
        return False
    path.unlink()
    return True


@_locked
def record_note(
    store_dir: Path,
    *,
    task_id: str,
    raw_bytes: bytes,
    kind: str,
    prompt_number: int | None = None,
    report_number: int | None = None,
    result: str | None = None,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Store a note verbatim (a review, an owner decision, an open gate, what was not verified).

    A note says what a person wrote or decided; the tool does not check it. It may point at a prompt or a report
    of the task. Notes are append-only, like prompts and reports.
    """
    if kind not in VALID_NOTE_KINDS:
        raise StoreError(f"invalid note kind {kind!r}; expected one of {VALID_NOTE_KINDS}")
    if not decode_report_bytes(raw_bytes).strip():
        raise StoreError("the note is empty; nothing was stored")
    if result is not None and result not in VALID_CHECK_RESULTS:
        raise StoreError(f"invalid check result {result!r}; expected one of {VALID_CHECK_RESULTS}")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    if prompt_number is not None and not (tdir / "prompts" / f"prompt-{prompt_number:04d}.md").is_file():
        raise StoreError(f"prompt {prompt_number} is not recorded for {task_id}; nothing was stored")
    if report_number is not None and not (tdir / "reports" / f"report-{report_number:04d}.md").is_file():
        raise StoreError(f"report {report_number} is not recorded for {task_id}; nothing was stored")
    num, note_path = _next_numbered_path(tdir / "notes", "note", ".md")
    _write_atomic_bytes(note_path, raw_bytes)
    sha256 = _sha256_bytes(raw_bytes)
    data: dict[str, Any] = {
        "note_number": num,
        "filename": note_path.name,
        "kind": kind,
        "sha256": sha256,
        "size": len(raw_bytes),
    }
    if prompt_number is not None:
        data["prompt_number"] = prompt_number
    if report_number is not None:
        data["report_number"] = report_number
    if result is not None:
        data["result"] = result
    event = _append_event(tdir, event_type="note_recorded", actor=actor, provenance="reported", data=data)
    return {
        "task_id": task_id,
        "note_number": num,
        "note_file": str(note_path),
        "kind": kind,
        "sha256": sha256,
        "size": len(raw_bytes),
        "seq": event["seq"],
    }


@_locked
def record_diff(
    store_dir: Path,
    *,
    task_id: str,
    repo: str | Path,
    base: str | None = None,
    max_bytes: int = DEFAULT_MAX_DIFF_BYTES,
    force: bool = False,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Capture the working tree's diff against *base* (default HEAD) for *task_id*, new files included.

    The diff is stored exactly as Git printed it (``diffs/diff-NNNN.patch``). It is observed evidence of what the
    workspace contained when it was captured, not proof of who changed it.
    """
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    task_record = _read_json(tdir / "task.json")
    try:
        captured = capture_diff(repo, base=base, max_bytes=max_bytes)
    except DiffError as exc:
        raise StoreError(str(exc)) from exc
    task_roots = task_record.get("root_commits") or []
    if task_roots and captured["root_commits"] != task_roots and not force:
        raise StoreError(
            f"repository root commits {captured['root_commits']} do not match task {task_id} root commits {task_roots}; "
            "pass --force to override"
        )
    num, diff_path = _next_numbered_path(tdir / "diffs", "diff", ".patch")
    _write_atomic_bytes(diff_path, captured["diff_bytes"])
    sha256 = _sha256_bytes(captured["diff_bytes"])
    data: dict[str, Any] = {
        "diff_number": num,
        "filename": diff_path.name,
        "sha256": sha256,
        "size": len(captured["diff_bytes"]),
        "base_commit": captured["base_commit"],
        "base_ref": captured["base_ref"],
        "head": captured["head"],
        "file_count": captured["file_count"],
        "stat": captured["stat"],
    }
    event = _append_event(tdir, event_type="diff_captured", actor=actor, provenance="observed", data=data)
    return {
        "task_id": task_id,
        "diff_number": num,
        "diff_file": str(diff_path),
        "sha256": sha256,
        "size": data["size"],
        "base_commit": data["base_commit"],
        "base_ref": data["base_ref"],
        "head": data["head"],
        "file_count": data["file_count"],
        "stat": data["stat"],
        "seq": event["seq"],
    }


def show_task(store_dir: Path, *, task_id: str) -> dict[str, Any]:
    """Build a structured summary of *task_id* with provenance tags and unknowns."""
    tdir = _task_dir(store_dir, task_id)
    task_record = _read_json(tdir / "task.json")
    events = _read_events(tdir)

    dispatch_events = [e for e in events if e.get("type") == "dispatch_recorded"]
    current_dispatch = dispatch_events[-1]["data"]["state"] if dispatch_events else "not_recorded"
    # The latest dispatch state of each prompt: the headline above only shows the newest entry, which can belong to a retry prompt.
    latest_by_prompt: dict[Any, dict[str, Any]] = {}
    for e in dispatch_events:
        d = e["data"]
        latest_by_prompt[d.get("prompt_number")] = {
            "prompt_number": d.get("prompt_number"),
            "state": d["state"],
            "executor": d.get("executor"),
            "note": d.get("note"),
            "seq": e["seq"],
        }
    dispatch_by_prompt = sorted(
        latest_by_prompt.values(),
        key=lambda item: (item["prompt_number"] is None, item["prompt_number"] or 0),
    )

    prompts = [
        {
            "prompt_number": e["data"]["prompt_number"],
            "filename": e["data"]["filename"],
            "sha256": e["data"]["sha256"],
            "normalized_sha256": e["data"].get("normalized_sha256"),
            "expected_sha256_verified": bool(e["data"].get("expected_sha256_verified")),
            "size": e["data"]["size"],
            "reason": e["data"].get("reason"),
            "at": e["at"],
            "provenance": e["provenance"],
        }
        for e in events
        if e.get("type") == "prompt_recorded"
    ]
    snapshots = [
        {
            "label": e["data"]["label"],
            "filename": e["data"]["filename"],
            "sha256": e["data"]["sha256"],
            "at": e["data"].get("collected_at") or e["at"],
            "head": e["data"].get("head"),
            "branch": e["data"].get("branch"),
            "change_counts": e["data"].get("change_counts"),
            "provenance": e["provenance"],
        }
        for e in events
        if e.get("type") == "snapshot_recorded"
    ]
    reports = [
        {
            "report_number": e["data"]["report_number"],
            "filename": e["data"]["filename"],
            "sha256": e["data"]["sha256"],
            "size": e["data"]["size"],
            "executor": e["data"].get("executor"),
            "at": e["at"],
            "provenance": e["provenance"],
        }
        for e in events
        if e.get("type") == "report_imported"
    ]
    notes = [
        {
            "note_number": e["data"]["note_number"],
            "filename": e["data"]["filename"],
            "kind": e["data"]["kind"],
            "result": e["data"].get("result"),
            "sha256": e["data"]["sha256"],
            "size": e["data"]["size"],
            "prompt_number": e["data"].get("prompt_number"),
            "report_number": e["data"].get("report_number"),
            "actor": e.get("actor"),
            "at": e["at"],
            "provenance": e["provenance"],
        }
        for e in events
        if e.get("type") == "note_recorded"
    ]
    diffs = [
        {
            "diff_number": e["data"]["diff_number"],
            "filename": e["data"]["filename"],
            "sha256": e["data"]["sha256"],
            "size": e["data"]["size"],
            "base_commit": e["data"]["base_commit"],
            "base_ref": e["data"]["base_ref"],
            "head": e["data"]["head"],
            "file_count": e["data"]["file_count"],
            "stat": e["data"].get("stat", ""),
            "at": e["at"],
            "provenance": e["provenance"],
        }
        for e in events
        if e.get("type") == "diff_captured"
    ]
    verifications = [e for e in events if e.get("type") == "verification_recorded"]
    latest_verification = (
        {
            "verification_id": verifications[-1]["data"]["verification_id"],
            "mechanical_ceiling": verifications[-1]["data"]["mechanical_ceiling"],
            "counts": verifications[-1]["data"]["counts"],
            "at": verifications[-1]["at"],
            "provenance": verifications[-1]["provenance"],
        }
        if verifications
        else None
    )
    prompt_before_run: dict[str, int | None] = {}
    current_prompt: int | None = None
    for e in events:
        if e.get("type") == "prompt_recorded":
            current_prompt = e["data"].get("prompt_number")
        elif e.get("type") == "command_run":
            prompt_before_run[e["data"]["run_id"]] = current_prompt
    closures = [e for e in events if e.get("type") == "task_closed"]
    latest_closure = (
        {**closures[-1]["data"], "seq": closures[-1]["seq"], "at": closures[-1]["at"], "actor": closures[-1].get("actor"), "provenance": closures[-1]["provenance"]}
        if closures
        else None
    )
    verdicts = [e for e in events if e.get("type") == "verdict_recorded"]
    latest_verdict = (
        {
            "verdict": verdicts[-1]["data"]["verdict"],
            "reviewer": verdicts[-1]["data"]["reviewer"],
            "verification_number": verdicts[-1]["data"].get("verification_number"),
            "note": verdicts[-1]["data"].get("note"),
            "at": verdicts[-1]["at"],
            "seq": verdicts[-1].get("seq"),
            "actor": verdicts[-1].get("actor"),
            "count": len(verdicts),
            "provenance": verdicts[-1]["provenance"],
        }
        if verdicts
        else None
    )

    unknowns: list[str] = []
    labels = {s["label"] for s in snapshots}
    if "baseline" not in labels:
        unknowns.append("baseline snapshot: not_recorded (unknown)")
    if "end" not in labels:
        unknowns.append("end snapshot: not_recorded (unknown)")
    if not prompts:
        unknowns.append("prompt: not_recorded (unknown)")
    if not dispatch_events:
        unknowns.append("dispatch state: not_recorded (unknown)")
    if not reports:
        unknowns.append("executor report: not_recorded (unknown)")
    if latest_verification is None:
        unknowns.append("verification: not_recorded (unknown)")
    if latest_verdict is None:
        unknowns.append("verdict: unknown (not recorded)")
    if latest_verification is not None:
        counts = latest_verification["counts"]
        vid = latest_verification["verification_id"]
        for key, text in (
            ("unverified_non_file_claims", "non-file claim(s) in the report are unverified (no captured evidence)"),
            ("command_claims_unrecorded", "command or test claim(s) cite no recorded run"),
            ("checks_failed", "required check(s) failed"),
            ("checks_missing", "required check(s) have no recorded run"),
            ("checks_stale_or_unknown", "required check(s) are stale or of unknown freshness"),
        ):
            n = counts.get(key, 0)
            if isinstance(n, int) and n > 0:
                unknowns.append(f"{vid}: {n} {text}")

    return {
        "task_id": task_record["task_id"],
        "title": task_record["title"],
        "objective": task_record["objective"],
        "scope": task_record["scope"],
        "checks": list(task_record.get("checks") or []),
        "base_commit": task_record.get("base_commit"),
        "readiness": readiness(events, task_record["task_id"], task_record.get("base_commit")),
        "base_commit_provenance": "observed" if snapshots else "unknown",
        "dispatch": {
            "current_state": current_dispatch,
            "history_count": len(dispatch_events),
            "provenance": "reported" if dispatch_events else "unknown",
            "by_prompt": dispatch_by_prompt,
        },
        "prompts": prompts,
        "snapshots": snapshots,
        "reports": reports,
        "notes": notes,
        "diffs": diffs,
        "runs": [
            {
                "after_prompt": prompt_before_run.get(e["data"]["run_id"]),
                "run_id": e["data"]["run_id"],
                "argv": e["data"]["argv"],
                "exit_code": e["data"]["exit_code"],
                "timed_out": e["data"]["timed_out"],
                "actor": e.get("actor"),
                "at": e["at"],
                "workspace_after_digest": e["data"].get("workspace_after_digest"),
                "workspace_after_partial": e["data"].get("workspace_after_partial"),
                "provenance": e["provenance"],
            }
            for e in events
            if e.get("type") == "command_run"
        ],
        "latest_verification": latest_verification,
        "latest_verdict": latest_verdict,
        "closure": latest_closure,
        "unknowns": unknowns,
        "event_count": len(events),
    }


def readiness(events: list[dict[str, Any]], task_id: str, base_commit: str | None = None) -> list[dict[str, Any]]:
    """The three steps that must be recorded, in order, before a reviewer can judge the work, with the command for each missing one."""

    def last_seq(event_type: str) -> int | None:
        seqs = [e["seq"] for e in events if e.get("type") == event_type]
        return max(seqs) if seqs else None

    report, diff, verification = last_seq("report_imported"), last_seq("diff_captured"), last_seq("verification_recorded")
    diff_cmd = f"python -m agentledger diff {task_id}"
    if base_commit:
        diff_cmd += f"   (if the work is already committed, add --base {base_commit})"
    steps = [
        {
            "step": "report imported",
            "meaning": "records what the executor claims",
            "ok": report is not None,
            "command": f"python -m agentledger task closeout {task_id} --report REPORT_FILE   (REPORT_FILE is the executor's report file; this also does the next two steps)",
        },
        {
            "step": "diff captured after the latest report",
            "meaning": "records what really changed on disk, as evidence to compare with the claims",
            "ok": report is not None and diff is not None and diff > report,
            "command": diff_cmd,
        },
        {
            "step": "verified after that diff",
            "meaning": "compares the report with the evidence and prints a ceiling and reasons",
            "ok": diff is not None and verification is not None and report is not None and verification > diff > report,
            "command": f"python -m agentledger verify {task_id}",
        },
    ]
    return steps


def verdict_warnings(events: list[dict[str, Any]], verdict: str, note: str | None = None, task_id: str = "TASK-ID") -> list[str]:
    """What is missing from the ledger that a reviewer should have in front of them before a verdict (advisory).

    The tool cannot know what the reviewer actually read; it only checks that the evidence exists in the ledger.
    """

    def last_seq(event_type: str) -> int | None:
        seqs = [e["seq"] for e in events if e.get("type") == event_type]
        return max(seqs) if seqs else None

    prompt, report = last_seq("prompt_recorded"), last_seq("report_imported")
    verification, diff = last_seq("verification_recorded"), last_seq("diff_captured")
    warnings: list[str] = []
    if prompt is None:
        warnings.append(f"no prompt is recorded for this task, so the work cannot be compared with what was asked (run: python -m agentledger task prompt {task_id} --file PROMPT_FILE)")
    if report is None:
        warnings.append(f"no executor report is imported, so there is nothing to compare the work with (run: python -m agentledger task closeout {task_id} --report REPORT_FILE)")
        return warnings
    if verification is None or verification < report:
        warnings.append(f"the latest report has not been verified (run: python -m agentledger verify {task_id})")
    if diff is None or diff < report:
        created = [e for e in events if e.get("type") == "task_created"]
        base = (created[0].get("data", {}).get("base_commit") if created else None) or "the task's base commit"
        warnings.append(
            f"no diff has been captured since the latest report (run: python -m agentledger diff {task_id}; "
            f"if the work is committed, HEAD equals the work and shows no changes, so add --base {base})"
        )
    if verdict == "accepted" and verification is not None and not (note or "").strip():
        latest = [e for e in events if e.get("type") == "verification_recorded" and e["seq"] == verification][0]
        ceiling = latest.get("data", {}).get("mechanical_ceiling")
        if ceiling in {"unable_to_verify", "needs_changes"}:
            warnings.append(
                f"accepted, but the latest verification ceiling is {ceiling}; give the reason with --note (the reasons are in the verification file)"
            )
    if verdict == "accepted":
        checks = [e for e in events if e.get("type") == "note_recorded" and e.get("data", {}).get("kind") == "check" and e.get("data", {}).get("result")]
        if checks and checks[-1]["data"]["result"] in {"failed", "partial"}:
            warnings.append(
                f"accepted, but the latest manual check is {checks[-1]['data']['result']}; record a later passing check "
                f"(python -m agentledger task check {task_id} --result passed --text WHAT_YOU_SAW) or give needs_changes"
            )
    if verdict in {"needs_changes", "rejected"}:
        review_notes = [e["seq"] for e in events if e.get("type") == "note_recorded" and e.get("data", {}).get("kind") == "review"]
        if not any(seq > report for seq in review_notes):
            warnings.append(f"no review note was recorded since the latest report; why the work is not accepted will be lost with the chat (run: python -m agentledger task note {task_id} --kind review --stdin)")
    return warnings


@_locked
def record_verdict(
    store_dir: Path,
    *,
    task_id: str,
    verdict: str,
    reviewer: str,
    note: str | None = None,
    verification_number: int | None = None,
    actor: str = "unknown",
    strict: bool = False,
) -> dict[str, Any]:
    """Record a human/orchestrator verdict, refusing executor self-approval.

    Missing evidence is reported as ``warnings`` and does not stop the verdict, unless ``strict`` is set.
    """
    if verdict not in VALID_VERDICTS:
        raise StoreError(f"invalid verdict {verdict!r}; expected one of {VALID_VERDICTS}")
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    events = _read_events(tdir)

    executors = {
        e["data"]["executor"].strip().casefold()
        for e in events
        if e.get("type") in {"dispatch_recorded", "report_imported"}
        and isinstance(e.get("data", {}).get("executor"), str)
        and e["data"]["executor"].strip()
    }
    if reviewer.strip().casefold() in executors:
        raise StoreError("executor cannot approve own work")

    warnings = verdict_warnings(events, verdict, note, task_id)
    if strict and warnings:
        raise StoreError("not recorded (--strict): " + "; ".join(warnings))

    data: dict[str, Any] = {
        "verdict": verdict,
        "reviewer": reviewer,
    }
    if note is not None:
        data["note"] = note
    if verification_number is not None:
        data["verification_number"] = verification_number

    ev = _append_event(
        tdir,
        event_type="verdict_recorded",
        actor=actor,
        provenance="reported",
        data=data,
    )
    return {
        "task_id": task_id,
        "verdict": verdict,
        "reviewer": reviewer,
        "seq": ev["seq"],
        "warnings": warnings,
    }


def export_task(
    store_dir: Path,
    *,
    task_id: str,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Export *task_id* directory and ``manifest.json`` into a deterministic zip archive."""
    tdir = _task_dir(store_dir, task_id)
    exported_at = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if out_path is not None:
        zip_path = Path(os.path.abspath(os.fspath(out_path)))
    else:
        zip_path = store_dir / "exports" / f"{task_id}-{exported_at}.zip"

    try:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StoreError(f"cannot create export directory {zip_path.parent}: {exc}") from exc

    files = sorted(
        (p for p in tdir.rglob("*") if p.is_file() and p.name != LOCK_FILE_NAME),
        key=lambda p: p.relative_to(tdir).as_posix(),
    )
    manifest_files: list[dict[str, Any]] = []
    for fpath in files:
        rel = fpath.relative_to(tdir).as_posix()
        data = fpath.read_bytes()
        manifest_files.append({
            "path": f"{task_id}/{rel}",
            "sha256": _sha256_bytes(data),
            "size": len(data),
        })

    manifest = {
        "task_id": task_id,
        "exported_at": _utc_now(),
        "tool_version": VERSION,
        "store_version": STORE_VERSION,
        "files": manifest_files,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=True, indent=2) + "\n").encode("utf-8")

    fixed_dt = (2026, 1, 1, 0, 0, 0)
    try:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fpath in files:
                rel = fpath.relative_to(tdir).as_posix()
                info = zipfile.ZipInfo(f"{task_id}/{rel}", date_time=fixed_dt)
                zf.writestr(info, fpath.read_bytes())
            m_info = zipfile.ZipInfo("manifest.json", date_time=fixed_dt)
            zf.writestr(m_info, manifest_bytes)
    except OSError as exc:
        raise StoreError(f"failed to write export zip {zip_path}: {exc}") from exc

    return {
        "task_id": task_id,
        "export_file": str(zip_path),
        "file_count": len(manifest_files),
        "exported_at": manifest["exported_at"],
    }


def list_tasks(store_dir: Path) -> list[dict[str, Any]]:
    """List all tasks in *store_dir* sorted by task ID."""
    tasks_dir = store_dir / "tasks"
    if not tasks_dir.exists():
        return []
    summaries: list[dict[str, Any]] = []
    for entry in sorted(tasks_dir.iterdir(), key=lambda p: p.name):
        if entry.is_dir() and _TASK_ID_RE.match(entry.name) and (entry / "task.json").is_file():
            info = show_task(store_dir, task_id=entry.name)
            summaries.append({
                "task_id": info["task_id"],
                "title": info["title"],
                "base_commit": info["base_commit"],
                "dispatch_state": info["dispatch"]["current_state"],
                "snapshots": len(info["snapshots"]),
                "prompts": len(info["prompts"]),
                "reports": len(info["reports"]),
            })
    return summaries
