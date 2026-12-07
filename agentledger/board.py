"""A state board over every task in the ledger: where each one stands and who acts next (read-only).

Everything shown is derived mechanically from recorded events. It is a reading aid, not a decision, and it
cannot see GitHub: a pull request, CI or a merge is known only if a note says so.
"""
from __future__ import annotations

from typing import Any

from agentledger.store import _TASK_ID_RE, _read_events, _task_dir, show_task

CLOSED_PHASES = ("accepted", "rejected", "merged", "superseded", "abandoned")
IN_FLIGHT_PHASES = ("prompt-ready", "with-executor", "report-pending")

_NEXT_ACTION = {
    "no-prompt": "orchestrator: record the prompt (task prompt)",
    "prompt-ready": "owner: send the prompt to the executor, then record the dispatch",
    "with-executor": "executor: working; the owner imports the report when it arrives",
    "report-pending": "owner: import the report (report import); the executor has recorded an end snapshot",
    "needs-verify": "orchestrator: run verify on the latest report",
    "in-review": "orchestrator: read the evidence and record a verdict",
    "accepted": "owner: CI and merge (the ledger does not track them)",
    "rejected": "closed: rejected",
    "merged": "done: merged",
    "superseded": "closed: superseded",
    "abandoned": "closed: abandoned",
    "needs_changes": "orchestrator: write the next prompt for this task",
    "unable_to_verify": "orchestrator: get the missing evidence, or write the next prompt",
}


def _last_seq(events: list[dict[str, Any]], event_type: str) -> int:
    seqs = [int(e.get("seq") or 0) for e in events if e.get("type") == event_type]
    return max(seqs) if seqs else 0


def _last_end_snapshot_seq(events: list[dict[str, Any]]) -> int:
    seqs = [int(e.get("seq") or 0) for e in events if e.get("type") == "snapshot_recorded" and e.get("data", {}).get("label") == "end"]
    return max(seqs) if seqs else 0


def executors_seen(events: list[dict[str, Any]]) -> list[str]:
    """Names that recorded command runs after the latest prompt (a sign the executor is working, whatever the dispatch says)."""
    prompt_seq = _last_seq(events, "prompt_recorded")
    names: list[str] = []
    for e in events:
        if e.get("type") == "command_run" and int(e.get("seq") or 0) > prompt_seq:
            who = e.get("actor") or "unknown"
            if who != "unknown" and who not in names:
                names.append(who)
    return names


def derive_phase(events: list[dict[str, Any]], latest_verdict: str | None, latest_closure: str | None = None) -> str:
    """Name the phase of a task from the order of its recorded events.

    A closure (merged, superseded, abandoned) counts when nothing was recorded after it; a later prompt, dispatch,
    report, verification or verdict reopens the task.
    """
    prompt_seq = _last_seq(events, "prompt_recorded")
    dispatch_seq = _last_seq(events, "dispatch_recorded")
    report_seq = _last_seq(events, "report_imported")
    verification_seq = _last_seq(events, "verification_recorded")
    verdict_seq = _last_seq(events, "verdict_recorded")
    closure_seq = _last_seq(events, "task_closed")
    newest_work = max(prompt_seq, dispatch_seq, report_seq, verification_seq, verdict_seq)
    if closure_seq > newest_work and latest_closure:
        return latest_closure
    newest_work = max(prompt_seq, dispatch_seq, report_seq, verification_seq)
    if verdict_seq > newest_work and latest_verdict:
        return latest_verdict
    if not prompt_seq:
        return "no-prompt"
    if report_seq > prompt_seq:
        return "in-review" if verification_seq > report_seq else "needs-verify"
    if _last_end_snapshot_seq(events) > prompt_seq:
        return "report-pending"
    if dispatch_seq > prompt_seq or executors_seen(events):
        return "with-executor"
    return "prompt-ready"


def duplicate_title_warning(store_dir, task_id: str, title: str) -> str | None:
    """Say so when another task that is still open has the same title (read-only)."""
    wanted = " ".join(title.split()).casefold()
    twins = [
        f"{r['task_id']} ({r['phase']})"
        for r in board_rows(store_dir)
        if r["task_id"] != task_id and r["open"] and " ".join(r["title"].split()).casefold() == wanted
    ]
    if not twins:
        return None
    return (
        f"another open task has the same title: {', '.join(twins)}. If this is a retry or a correction, it is the next prompt "
        f"of that task, not a new task; close the extra one with `task close {task_id} --as abandoned --note WHY` if it was a mistake."
    )


def _next_action_text(phase: str, closure: dict[str, Any] | None, dispatch_missing: bool = False) -> str:
    text = _NEXT_ACTION[phase]
    if phase == "with-executor" and dispatch_missing:
        text = "executor: working (commands were recorded after the prompt but no dispatch is); the owner records the dispatch and imports the report when it arrives"
    if closure and phase == closure.get("closed_as"):
        if phase == "merged" and closure.get("commit"):
            text += f" (commit {closure['commit'][:7]})"
        if phase == "superseded" and closure.get("by_task"):
            text += f" by {closure['by_task']}"
    return text


def board_rows(store_dir, *, open_only: bool = False) -> list[dict[str, Any]]:
    tasks_dir = store_dir / "tasks"
    rows: list[dict[str, Any]] = []
    if not tasks_dir.exists():
        return rows
    for entry in sorted(tasks_dir.iterdir(), key=lambda p: p.name):
        if not (entry.is_dir() and _TASK_ID_RE.match(entry.name) and (entry / "task.json").is_file()):
            continue
        info = show_task(store_dir, task_id=entry.name)
        events = _read_events(_task_dir(store_dir, entry.name))
        verdict = info.get("latest_verdict")
        closure = info.get("closure")
        phase = derive_phase(events, verdict["verdict"] if verdict else None, closure["closed_as"] if closure else None)
        baselines = [s for s in info["snapshots"] if s["label"] == "baseline"]
        by_prompt = info["dispatch"]["by_prompt"]
        executor = next((d["executor"] for d in reversed(by_prompt) if d.get("executor")), None)
        seen = executors_seen(events)
        executor_from_runs = executor is None and bool(seen)
        if executor_from_runs:
            executor = seen[0]
        rows.append({
            "task_id": info["task_id"],
            "title": info["title"],
            "phase": phase,
            "next_action": _next_action_text(phase, closure, dispatch_missing=not by_prompt),
            "open": phase not in CLOSED_PHASES,
            "base_commit": info["base_commit"],
            "branch": baselines[-1].get("branch") if baselines else None,
            "executor": executor,
            "executor_from_runs": executor_from_runs,
            "last_event_at": events[-1].get("at") if events else None,
            "dispatch_state": info["dispatch"]["current_state"],
            "snapshots": len(info["snapshots"]),
            "prompts": len(info["prompts"]),
            "reports": len(info["reports"]),
            "closure": closure if phase == (closure or {}).get("closed_as") else None,
            "shares_branch_with": [],
        })
    open_by_branch: dict[str, list[str]] = {}
    for row in rows:
        if row["phase"] in IN_FLIGHT_PHASES and row["branch"]:
            open_by_branch.setdefault(row["branch"], []).append(row["task_id"])
    for row in rows:
        if row["phase"] in IN_FLIGHT_PHASES and row["branch"]:
            row["shares_branch_with"] = [t for t in open_by_branch[row["branch"]] if t != row["task_id"]]
    if open_only:
        rows = [row for row in rows if row["open"]]
    return rows


def format_board(rows: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for row in rows:
        base = (row["base_commit"] or "-")[:7]
        branch = row["branch"] or "-"
        who = f"  executor={row['executor']}" if row["executor"] else ""
        if row.get("executor_from_runs"):
            who += " (seen in runs; no dispatch recorded)"
        lines.append(f"{row['task_id']}  {row['phase']}  base={base}  branch={branch}{who}  {row['title']}")
        lines.append(f"    next: {row['next_action']}")
    return lines


def lane_warnings(rows: list[dict[str, Any]]) -> list[str]:
    warnings: list[str] = []
    seen: set[tuple[str, ...]] = set()
    for row in rows:
        if not row["shares_branch_with"]:
            continue
        group = tuple(sorted([row["task_id"], *row["shares_branch_with"]]))
        if group in seen:
            continue
        seen.add(group)
        warnings.append(
            f"{', '.join(group)} are in flight on the same branch ({row['branch']}). If they also share one folder, "
            "each task's changes show up in the other's diff and verification. Give each its own worktree "
            "(see 'Two executors at the same time' in ORCHESTRATOR_AGENTS.md) or finish one first."
        )
    return warnings
