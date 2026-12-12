"""AL-FEAT-013: the project handoff, one page about the whole ledger of a repository (read-only, generated on demand).

It is built from what the ledger recorded: tasks, their phases, closures and the standing rules. It cannot see GitHub, it does
not decide the next step (the project's own plan does), and it is meant to be regenerated, not committed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentledger.board import board_rows
from agentledger.handoff import _rules_lines
from agentledger.snapshot import VERSION, GitError, git
from agentledger.store import show_task

PLAN_FILES = ("docs/TASKS.md", "TASKS.md", "docs/ROADMAP.md", "ROADMAP.md", "docs/README.md", "README.md", "CHANGELOG.md", "docs/CHANGELOG.md")
DEFAULT_CLOSED_SHOWN = 10


def _git_line(repo: Path, args: list[str]) -> str | None:
    try:
        out = git(args, cwd=repo, check=False).stdout.decode("utf-8", errors="replace").strip()
    except (GitError, OSError):
        return None
    return out or None


def _closure_text(closure: dict[str, Any] | None, phase: str) -> str:
    if not closure:
        return phase
    parts = [phase]
    if closure.get("commit"):
        parts.append(f"commit {closure['commit'][:7]}")
    if closure.get("by_task"):
        parts.append(f"by {closure['by_task']}")
    parts.append(f"CI {closure['ci']}" if closure.get("ci") else "CI not recorded")
    return ", ".join(parts)


def build_project_handoff(store_dir: Path, repo: str | Path, *, closed_shown: int = DEFAULT_CLOSED_SHOWN, now: datetime | None = None) -> str:
    repo = Path(repo)
    now = now or datetime.now(timezone.utc)
    rows = board_rows(store_dir)
    details = {r["task_id"]: show_task(store_dir, task_id=r["task_id"]) for r in rows}
    open_rows = [r for r in rows if r["open"]]
    closed_rows = [r for r in rows if not r["open"]]

    lines: list[str] = []
    add = lines.append
    add("# AgentLedger project handoff")
    add("")
    add(f"Generated {now.strftime('%Y-%m-%d %H:%M')} UTC by AgentLedger {VERSION} from the ledger on the owner's computer. "
        "It is a snapshot of that moment: generate it again when you need it and do not commit it.")
    add("")
    add("## What this page is, and is not")
    add("- It lists the tasks the ledger recorded, where each stands, and the standing rules the owner recorded. Everything in it was recorded by people or tools; nothing was checked against GitHub.")
    add("- It does not say what to do next. The project's own plan does (see \"Where the plan lives\"). It does not hold the prompts, reports or diffs: use `task handoff TASK-ID` for one task.")
    add("- It may mention paths, titles and the owner's notes. Read it before you share it.")
    add("")

    add("## Repository now")
    branch = _git_line(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = _git_line(repo, ["rev-parse", "--short", "HEAD"])
    dirty = _git_line(repo, ["status", "--porcelain"])
    add(f"- Branch {branch or 'unknown'}, HEAD {head or 'unknown'}; working tree " + ("not clean (uncommitted changes exist; the ledger cannot say whose)" if dirty else ("clean" if branch else "not readable")) + ".")
    add(f"- Tasks recorded: {len(rows)} ({len(open_rows)} open, {len(closed_rows)} closed).")
    add("")

    add("## Open tasks")
    if not open_rows:
        add("- None. Every recorded task is closed.")
    for r in open_rows:
        who = f", executor {r['executor']}" if r.get("executor") else ""
        add(f"- {r['task_id']} {r['title']} - {r['phase']}{who}; last event {(r.get('last_event_at') or 'unknown')[:16].replace('T', ' ')} UTC")
        add(f"  next: {r['next_action']}")
        add(f"  full packet: `python -m agentledger task handoff {r['task_id']} --out handoff-{r['task_id']}.txt`")
    add("")

    attention: list[str] = []
    for r in rows:
        info = details[r["task_id"]]
        verdict = info.get("latest_verdict")
        closure = r.get("closure")
        if closure and closure.get("closed_as") == "merged":
            if not verdict:
                attention.append(f"{r['task_id']} {r['title']}: closed as merged with no verdict recorded (the review is not on the record)")
            if not closure.get("commit"):
                attention.append(f"{r['task_id']} {r['title']}: merged but no commit hash was recorded")
            if closure.get("ci") in (None, "unknown"):
                attention.append(f"{r['task_id']} {r['title']}: merged but no CI result was recorded (`task close` takes --ci green|red|unknown)")
            elif closure.get("ci") == "red":
                attention.append(f"{r['task_id']} {r['title']}: merged with CI red")
        elif r["phase"] == "accepted":
            attention.append(f"{r['task_id']} {r['title']}: accepted but not closed (merge and CI are not tracked until `task close`)")
    add("## Needs attention")
    if attention:
        lines.extend(f"- {a}" for a in attention)
    else:
        add("- Nothing the ledger can see. (It cannot see GitHub.)")
    add("")

    add(f"## Closed tasks (newest {min(closed_shown, len(closed_rows))} of {len(closed_rows)})")
    shown = sorted(closed_rows, key=lambda r: r.get("last_event_at") or "", reverse=True)[:closed_shown]
    if not shown:
        add("- None.")
    for r in shown:
        add(f"- {r['task_id']} {r['title']} - {_closure_text(r.get('closure'), r['phase'])}")
    add("")

    add("## Standing rules")
    lines.extend(_rules_lines(store_dir, repo))
    add("")

    add("## Where the plan lives")
    present = [p for p in PLAN_FILES if (repo / p).is_file()]
    if present:
        add(f"- Files in the repository that usually say what comes next: {', '.join(present)}. Ask the owner for them; this page does not choose the next step.")
    else:
        add("- No plan file was found (looked for " + ", ".join(PLAN_FILES) + "). Ask the owner what comes next and do not assume.")
    add("")

    add("## Before you hand over, the owner runs")
    add("  ```")
    add("  python -m agentledger rules check")
    add("  python -m agentledger task list --open")
    add("  python -m agentledger project handoff --out project-handoff.md")
    add("  ```")
    add("- A new orchestrator should then read `python -m agentledger guide orchestrator` and ask the cold-start questions it lists before writing anything.")
    return "\n".join(lines) + "\n"
