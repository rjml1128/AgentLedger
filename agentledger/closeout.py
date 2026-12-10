"""Close-out helpers: a report skeleton filled from the ledger, and one command that imports, diffs and verifies.

``task closeout`` does the three steps that must happen in a fixed order after an executor reports (import the report,
capture the diff, verify) so the diff cannot be older than the report. It records no note and no verdict.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from agentledger.diffcap import DEFAULT_MAX_DIFF_BYTES, DiffError, capture_diff
from agentledger.snapshot import GitError, _decode, _repo_locations, git
from agentledger.store import StoreError, import_report, record_diff, show_task
from agentledger.verify import verify_task

NEXT_STEPS_HEADER = "Next, in this order (nothing below has been recorded yet):"


def _files_from_diff(diff_bytes: bytes) -> tuple[list[tuple[str, str]], list[str]]:
    """Return ([(action, path)], [skipped header lines]) read from the ``diff --git`` blocks of a captured diff."""
    files: list[tuple[str, str]] = []
    skipped: list[str] = []
    blocks = diff_bytes.split(b"\ndiff --git ")
    for index, block in enumerate(blocks):
        if index == 0:
            if not block.startswith(b"diff --git "):
                continue
            block = block[len(b"diff --git "):]
        lines = block.split(b"\n")
        header = _decode(lines[0])
        action = "modified"
        for line in lines[1:]:
            if line.startswith(b"new file mode"):
                action = "created"
                break
            if line.startswith(b"deleted file mode"):
                action = "deleted"
                break
            if line.startswith(b"@@") or line.startswith(b"Binary files") or line.startswith(b"GIT binary patch"):
                break
        if header.startswith('"'):
            skipped.append(header)
            continue
        size = len(header) - 5
        path = header[2 : 2 + size // 2] if size >= 0 and size % 2 == 0 else ""
        if not path or header != f"a/{path} b/{path}":
            skipped.append(header)
            continue
        files.append((action, path))
    return files, skipped


def _git_line(repo_root: str, args: list[str]) -> str:
    result = git(["-C", repo_root, *args], check=False)
    return _decode(result.stdout.strip()) if result.returncode == 0 else ""


def _work_diff(repo: str | Path, task_base: str | None, max_bytes: int) -> dict[str, Any]:
    """Diff against HEAD; when that is empty and the task base differs from HEAD, the committed work against the task base."""
    captured = capture_diff(repo, base=None, max_bytes=max_bytes)
    used_base: str | None = None
    if captured["file_count"] == 0 and task_base and task_base != captured["head"]:
        try:
            later = capture_diff(repo, base=task_base, max_bytes=max_bytes)
        except DiffError:
            later = None
        if later is not None and later["file_count"] > 0:
            captured, used_base = later, task_base
    captured["used_task_base"] = used_base
    return captured


def report_template(store_dir: Path, *, task_id: str, repo: str | Path) -> str:
    """A report skeleton in the repository's executor-report layout, filled with what the ledger and Git already know."""
    info = show_task(store_dir, task_id=task_id)
    try:
        repo_root, _common = _repo_locations(os.fspath(repo))
    except GitError as exc:
        raise StoreError(str(exc)) from exc
    branch = _git_line(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]) or "unknown"
    head = _git_line(repo_root, ["rev-parse", "HEAD"]) or "unknown"
    baselines = [s for s in info["snapshots"] if s["label"] == "baseline"]
    if baselines and baselines[-1].get("change_counts") is not None:
        dirty = f"{sum(v for v in baselines[-1]['change_counts'].values() if isinstance(v, int))} change(s) at the baseline snapshot (names are in the snapshot; list them here or write none)"
    else:
        dirty = "unknown: no baseline snapshot is recorded (write the paths or none)"

    files: list[str] = []
    note = ""
    try:
        work = _work_diff(repo, info.get("base_commit"), DEFAULT_MAX_DIFF_BYTES)
        found, skipped = _files_from_diff(work["diff_bytes"])
        files = [f"- {action}: {path}" for action, path in found]
        if skipped:
            note = f"{len(skipped)} file name(s) with unusual characters were left out; add them by hand."
    except DiffError as exc:
        note = f"the changed files could not be read from Git ({exc}); list them by hand."
    if not files:
        files = ["- (no changed files were found; write none, or list them by hand)"]

    runs = info["runs"]
    cmd_lines = []
    for run in runs:
        argv = " ".join(str(a) for a in run["argv"])
        code = "timed out" if run.get("timed_out") else f"exit {run['exit_code']}"
        cmd_lines.append(f"- {argv} => {code} [{run['run_id']}]")
    if not cmd_lines:
        cmd_lines = ["- (no run is recorded for this task yet; run each command with `agentledger run`, then list it here)"]

    out = [
        "# Executor Report",
        "",
        f"<!-- Skeleton for {task_id}, made by `agentledger report template`. Replace every line in angle brackets or parentheses.",
        "Filled from the ledger and Git: the Start state, Files changed and Commands run lines are drafts; check each one before you send the report.",
        "Start each command line with the exact command, end it with its run id, and put no backticks around the command.",
        "Under Tests write one line per test command with its summary line and run id, replacing the word none.",
        "Use only the verbs created, modified, deleted and renamed in Files changed, one file per line, notes in parentheses at the end of the line. -->",
        "",
        "## Start state",
        f"- Branch: {branch}",
        f"- HEAD: {head}",
        f"- Pre-existing dirty/untracked paths: {dirty}",
        "",
        "## Files changed",
    ]
    if note:
        out.append(f"({note})")
    out += files
    out += ["", "## Commands run", *cmd_lines, "", "## Tests"]
    checks = [str(c) for c in info.get("checks") or []]
    test_lines = []
    for check in checks:
        match = [r for r in runs if " ".join(str(a) for a in r["argv"]) == check]
        if match:
            r = match[-1]
            test_lines.append(f"- {check} => <one summary line> [{r['run_id']}]")
        else:
            test_lines.append(f"- {check} => <not run yet: run it with agentledger run, then write the summary line and its run id>")
    if not test_lines:
        test_lines = ["- none"]
    out += test_lines
    out += [
        "",
        "## Deviations",
        "- <none, or what differs from the prompt and why>",
        "",
        "## Not verified / not done",
        "- <items>",
        "",
        "## Unfinished work",
        "- <none, or items>",
        "",
        "## Confirmation",
        "I did not stage, commit, push, switch branches, or modify any pre-existing dirty or protected file.",
        "",
    ]
    return "\n".join(out)


def closeout(
    store_dir: Path,
    *,
    task_id: str,
    repo: str | Path,
    report_bytes: bytes,
    executor: str | None,
    base: str | None,
    max_bytes: int,
    actor: str,
) -> dict[str, Any]:
    """Import the report, capture the diff, verify, in that order. Records no note and no verdict."""
    info = show_task(store_dir, task_id=task_id)
    # Check the diff can be taken before anything is written, so a failure leaves no half-finished close-out.
    used_base = base
    try:
        probe = _work_diff(repo, info.get("base_commit"), max_bytes) if base is None else capture_diff(repo, base=base, max_bytes=max_bytes)
    except DiffError as exc:
        raise StoreError(f"{exc}; the report was not imported") from exc
    if base is None and probe.get("used_task_base"):
        used_base = probe["used_task_base"]
    imported = import_report(store_dir, task_id=task_id, raw_bytes=report_bytes, executor=executor, actor=actor)
    diff = record_diff(store_dir, task_id=task_id, repo=repo, base=used_base, max_bytes=max_bytes, actor=actor)
    verification = verify_task(store_dir, repo=repo, task_id=task_id, actor=actor)
    warnings = list(imported.get("warnings") or [])
    after = show_task(store_dir, task_id=task_id)
    if not any(s["label"] == "end" for s in after["snapshots"]):
        warnings.append("no end snapshot is recorded; verify compared the report with the baseline only (snapshot --label end)")
    if diff["file_count"] == 0:
        warnings.append("the captured diff is empty; if the work is committed, pass --base with the branch it started from")
    return {
        "task_id": task_id,
        "import": imported,
        "diff": diff,
        "diff_base_chosen": used_base if base is None and used_base else None,
        "verification": verification,
        "warnings": warnings,
    }
