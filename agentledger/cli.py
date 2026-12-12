"""Command-line interface for the AgentLedger task store."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from agentledger import __version__
from agentledger.diffcap import DEFAULT_MAX_DIFF_BYTES
from agentledger.handoff import DEFAULT_MAX_DIFF_CHARS, build_handoff
from agentledger.runs import (
    DEFAULT_TIMEOUT_SECONDS,
    current_workspace_digest,
    record_run,
    run_freshness,
    wrapper_exit_code,
)
from agentledger.closeout import NEXT_STEPS_HEADER, closeout, report_template
from agentledger import rules as rules_store
from agentledger.project import DEFAULT_CLOSED_SHOWN, build_project_handoff
from agentledger.guide import TOPICS as GUIDE_TOPICS, guide_text
from agentledger.snapshot import GitError
from agentledger.store import (
    _git_date_to_utc,
    decode_report_bytes,
    EXPORT_NOTICE,
    SENSITIVE_DATA_NOTICE,
    StoreError,
    VALID_CHECK_RESULTS,
    VALID_CI,
    VALID_CLOSURES,
    VALID_DISPATCH_STATES,
    VALID_NOTE_KINDS,
    VALID_SNAPSHOT_LABELS,
    VALID_VERDICTS,
    clear_rules,
    create_task,
    export_task,
    get_rules,
    import_report,
    record_diff,
    record_closure,
    record_dispatch,
    record_note,
    record_prompt,
    record_snapshot,
    record_verdict,
    resolve_store_dir,
    set_rules,
    show_task,
)
from agentledger.board import board_rows, duplicate_title_warning, format_board, lane_warnings
from agentledger.verify import check_report_text, verify_task


def _add_common_options(parser: argparse.ArgumentParser, *, suppress_defaults: bool = False) -> None:
    d_repo = argparse.SUPPRESS if suppress_defaults else "."
    d_store = argparse.SUPPRESS if suppress_defaults else None
    d_json = argparse.SUPPRESS if suppress_defaults else False
    d_actor = argparse.SUPPRESS if suppress_defaults else (os.environ.get("AGENTLEDGER_ACTOR") or "unknown")
    parser.add_argument("--repo", default=d_repo, help="Repository path (default: .)")
    parser.add_argument("--store", default=d_store, help="Override store directory path")
    parser.add_argument("--json", action="store_true", default=d_json, help="Emit JSON output")
    parser.add_argument("--actor", default=d_actor, help="Actor name for recorded events (default: $AGENTLEDGER_ACTOR, else unknown)")


def _warn_no_actor(args: argparse.Namespace) -> None:
    """Say so when a statement is recorded without a name: 'recorded by unknown' tells a later reader nothing."""
    if getattr(args, "actor", "unknown") in (None, "unknown", ""):
        print(
            "warning: no actor given, so this is recorded as 'unknown'. Pass --actor NAME "
            "(for example --actor owner) or set AGENTLEDGER_ACTOR once.",
            file=sys.stderr,
        )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentledger", description="AgentLedger task and evidence store CLI.")
    parser.add_argument("--version", action="version", version=f"agentledger {__version__}")
    _add_common_options(parser, suppress_defaults=False)

    subparsers = parser.add_subparsers(dest="command", required=True)

    # task ...
    task_parser = subparsers.add_parser("task", help="Manage tasks, prompts, and dispatch states.")
    _add_common_options(task_parser, suppress_defaults=True)
    task_sub = task_parser.add_subparsers(dest="task_command", required=True)

    p_new = task_sub.add_parser("new", help="Create a new task and capture baseline snapshot.")
    _add_common_options(p_new, suppress_defaults=True)
    p_new.add_argument("--title", required=True, help="Short task title")
    p_new.add_argument("--objective", required=True, help="Task objective")
    p_new.add_argument("--allowed", nargs="*", action="extend", default=[], help="Allowed scope paths (may be repeated; every occurrence counts)")
    p_new.add_argument("--excluded", nargs="*", action="extend", default=[], help="Excluded scope paths (may be repeated; every occurrence counts)")
    p_new.add_argument(
        "--check", action="append", default=[], metavar="COMMAND",
        help="Required check: a command that must have a passing recorded run on the final state (repeatable)",
    )
    p_new.add_argument("--no-snapshot", action="store_true", help="Skip automatic baseline snapshot")
    p_new.add_argument("--no-hash", action="store_true", help="Disable content hashing in baseline snapshot")

    p_prompt = task_sub.add_parser("prompt", help="Store verbatim prompt bytes for a task.")
    _add_common_options(p_prompt, suppress_defaults=True)
    p_prompt.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_prompt.add_argument(
        "--reason", default=None, metavar="TEXT",
        help="Why this prompt exists, in one sentence (for example: the reviewer found a state-reset bug in the diff). Shown in the handoff packet as reported.",
    )
    p_prompt.add_argument(
        "--expect-sha256", default=None, metavar="HASH",
        help="Refuse to store the prompt unless its SHA-256 (CRLF as LF, trailing newlines removed) equals HASH",
    )
    prompt_src = p_prompt.add_mutually_exclusive_group(required=True)
    prompt_src.add_argument("--file", help="Path to prompt file")
    prompt_src.add_argument("--stdin", action="store_true", help="Read prompt bytes from stdin")

    p_note = task_sub.add_parser("note", help="Store a note verbatim (a review, an owner decision, an open gate, what was not verified).")
    _add_common_options(p_note, suppress_defaults=True)
    p_note.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_note.add_argument("--kind", required=True, choices=[k for k in VALID_NOTE_KINDS if k != "check"], help="What the note is (a manual check has its own command: task check)")
    p_note.add_argument("--prompt", type=int, default=None, help="Prompt number the note is about")
    p_note.add_argument("--report", type=int, default=None, help="Report number the note is about")
    note_src = p_note.add_mutually_exclusive_group(required=True)
    note_src.add_argument("--file", help="Path to the note file")
    note_src.add_argument("--stdin", action="store_true", help="Read note bytes from stdin")

    p_handoff = task_sub.add_parser(
        "handoff",
        help="Print a paste-able packet of everything a replacement orchestrator needs for one task (read-only).",
    )
    _add_common_options(p_handoff, suppress_defaults=True)
    p_handoff.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_handoff.add_argument("--out", default=None, help="Write the packet to this file as UTF-8 instead of printing it")
    p_handoff.add_argument("--full", action="store_true", help="Include every prompt and report in full, not only the latest")
    p_handoff.add_argument("--no-diff", action="store_true", help="Leave the diff text out (the stat stays)")
    p_handoff.add_argument("--short", action="store_true", help="Only the summary part: read-this-first, timeline, state and the changed files (no prompts, reports, notes or diff text)")
    p_handoff.add_argument(
        "--max-diff-chars", type=int, default=DEFAULT_MAX_DIFF_CHARS,
        help="Leave the diff text out when it is longer than this (default: 100000)",
    )

    p_check = task_sub.add_parser(
        "check",
        help="Record the owner's manual check of the work (what was looked at on screen or in use) with a result: passed, failed or partial.",
    )
    _add_common_options(p_check, suppress_defaults=True)
    p_check.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_check.add_argument("--result", required=True, choices=VALID_CHECK_RESULTS, help="The outcome of the check")
    p_check.add_argument("--prompt", type=int, default=None, help="Prompt number the check is about")
    p_check.add_argument("--report", type=int, default=None, help="Report number the check is about")
    check_src = p_check.add_mutually_exclusive_group(required=True)
    check_src.add_argument("--text", help="What was checked and what was seen (a sentence or more)")
    check_src.add_argument("--file", help="Path to a file with that text")
    check_src.add_argument("--stdin", action="store_true", help="Read that text from stdin")

    p_dispatch = task_sub.add_parser("dispatch", help="Record a dispatch state for a task.")
    _add_common_options(p_dispatch, suppress_defaults=True)
    p_dispatch.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_dispatch.add_argument("--state", required=True, choices=VALID_DISPATCH_STATES, help="Dispatch state")
    p_dispatch.add_argument("--prompt", type=int, default=None, help="Prompt number")
    p_dispatch.add_argument("--executor", default=None, help="Executor name")
    p_dispatch.add_argument("--note", default=None, help="Optional note")

    p_close = task_sub.add_parser("close", help="Record how a task ended outside the ledger: merged, superseded or abandoned (not a verdict).")
    _add_common_options(p_close, suppress_defaults=True)
    p_close.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_close.add_argument("--as", dest="closed_as", required=True, choices=VALID_CLOSURES, help="How the task ended")
    p_close.add_argument("--commit", default=None, help="With --as merged: the merge or squash commit hash on main")
    p_close.add_argument("--by", dest="by_task", default=None, help="With --as superseded: the task that replaced this one")
    p_close.add_argument("--ci", default=None, choices=VALID_CI, help="The CI result of the merged work, as the person says (green, red or unknown); shown in the packet")
    p_close.add_argument("--note", default=None, help="Why (required with --as abandoned)")

    p_closeout = task_sub.add_parser(
        "closeout",
        help="After an executor reports: import the report, capture the diff, then verify, in that order. Records no note and no verdict.",
    )
    _add_common_options(p_closeout, suppress_defaults=True)
    p_closeout.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    closeout_src = p_closeout.add_mutually_exclusive_group(required=True)
    closeout_src.add_argument("--report", dest="report_file", metavar="FILE", help="Path to the executor's report file")
    closeout_src.add_argument("--stdin", action="store_true", help="Read the report bytes from stdin")
    p_closeout.add_argument("--executor", default=None, help="Executor name")
    p_closeout.add_argument(
        "--base", default=None, metavar="REF",
        help="Compare from the merge base of REF and HEAD (committed work); default: HEAD, or the task's base commit when the work is committed and HEAD shows no changes",
    )
    p_closeout.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_DIFF_BYTES, help="Refuse a larger diff (default: 2 MiB)")
    p_closeout.add_argument("--handoff", default=None, metavar="FILE", help="Also write the full handoff packet to FILE as UTF-8 (replaces FILE if it exists)")

    p_show = task_sub.add_parser("show", help="Show task summary with provenance and unknowns.")
    _add_common_options(p_show, suppress_defaults=True)
    p_show.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_show.add_argument(
        "--workspace",
        action="store_true",
        help="Also compare each recorded run with the current workspace (starts Git; never writes).",
    )

    p_list = task_sub.add_parser("list", help="State board: every task with its phase, base commit, branch and who acts next.")
    _add_common_options(p_list, suppress_defaults=True)
    p_list.add_argument("--open", action="store_true", dest="open_only", help="Leave out tasks whose verdict is accepted or rejected")

    p_verdict = task_sub.add_parser("verdict", help="Record a reviewer verdict for a task.")
    _add_common_options(p_verdict, suppress_defaults=True)
    p_verdict.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_verdict.add_argument("--verdict", required=True, choices=VALID_VERDICTS, help="Verdict")
    p_verdict.add_argument("--reviewer", required=True, help="Reviewer name")
    p_verdict.add_argument("--note", default=None, help="Optional note")
    p_verdict.add_argument("--verification", type=int, default=None, help="Verification number")
    p_verdict.add_argument(
        "--strict", action="store_true",
        help="Refuse to record the verdict while evidence is missing from the ledger (prompt, report, verification, diff, review note); default: warn",
    )

    # snapshot ...
    p_snap = subparsers.add_parser("snapshot", help="Capture a workspace snapshot for a task.")
    _add_common_options(p_snap, suppress_defaults=True)
    p_snap.add_argument("--task", required=True, dest="task_id", help="Task ID (e.g. TASK-0001)")
    p_snap.add_argument("--label", required=True, choices=VALID_SNAPSHOT_LABELS, help="Snapshot label")
    p_snap.add_argument("--note", default=None, help="Optional note")
    p_snap.add_argument("--force", action="store_true", help="Allow snapshot from a different repository")
    p_snap.add_argument("--no-hash", action="store_true", help="Disable content hashing in snapshot")

    # guide ...
    p_guide = subparsers.add_parser(
        "guide",
        help="Print a guide to the workflow for an orchestrator, executor, reviewer or owner (works without a repository).",
    )
    _add_common_options(p_guide, suppress_defaults=True)
    p_guide.add_argument("topic", nargs="?", choices=sorted(GUIDE_TOPICS), default=None, help="Who the guide is for (omit to list them)")

    # diff ...
    p_diff = subparsers.add_parser(
        "diff",
        help="Capture the working tree's diff against a base (new files included) and store it for a task. Never writes to the repository.",
    )
    _add_common_options(p_diff, suppress_defaults=True)
    p_diff.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_diff.add_argument(
        "--base", default=None, metavar="REF",
        help="Compare from the merge base of REF and HEAD (for work that is already committed on a branch); default: HEAD",
    )
    p_diff.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_DIFF_BYTES, help="Refuse a larger diff (default: 2 MiB)")
    p_diff.add_argument("--force", action="store_true", help="Allow a diff from a different repository")

    # verify ...
    p_verify = subparsers.add_parser("verify", help="Mechanically verify a report against snapshots.")
    _add_common_options(p_verify, suppress_defaults=True)
    p_verify.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_verify.add_argument("--report", type=int, default=None, help="Report number (default: latest)")
    p_verify.add_argument("--baseline", type=int, default=None, help="Baseline snapshot number (default: latest)")
    p_verify.add_argument("--end", type=int, default=None, help="End snapshot number (default: latest)")

    # run ...
    p_run = subparsers.add_parser("run", help="Run a command and record it as observed evidence for a task. Usage: run TASK-ID [options] -- COMMAND [ARGS...]")
    _add_common_options(p_run, suppress_defaults=True)
    p_run.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_run.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="Timeout in seconds (default: 900)")
    p_run.add_argument("--shell", action="store_true", help="Run the joined command string through the system shell")

    # export ...
    p_export = subparsers.add_parser("export", help="Export a task directory and manifest to a zip archive.")
    _add_common_options(p_export, suppress_defaults=True)
    p_export.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_export.add_argument("--out", default=None, help="Output zip file path")

    # project ...
    project_parser = subparsers.add_parser("project", help="Whole-repository views of the ledger.")
    _add_common_options(project_parser, suppress_defaults=True)
    project_sub = project_parser.add_subparsers(dest="project_command", required=True)
    p_project_handoff = project_sub.add_parser("handoff", help="One page about every task and the standing rules, for a replacement orchestrator (generated now; do not commit it)")
    _add_common_options(p_project_handoff, suppress_defaults=True)
    p_project_handoff.add_argument("--out", default=None, help="Write to this file (UTF-8) instead of printing")
    p_project_handoff.add_argument("--closed", type=int, default=DEFAULT_CLOSED_SHOWN, metavar="N", help="How many closed tasks to list, newest first (default %(default)s)")

    # rules ...
    rules_parser = subparsers.add_parser("rules", help="Name the files that hold the owner's standing rules (shown in every handoff packet).")
    _add_common_options(rules_parser, suppress_defaults=True)
    rules_sub = rules_parser.add_subparsers(dest="rules_command", required=True)
    p_rules_set = rules_sub.add_parser("set", help="Record the names (not the content) of the rules files, for example AGENTS.md docs/governing/")
    _add_common_options(p_rules_set, suppress_defaults=True)
    p_rules_set.add_argument("names", nargs="*", help="File or folder names in the repository, as the owner would give them to a newcomer")
    p_rules_set.add_argument(
        "--outside", action="append", default=None, metavar="TEXT",
        help="Standing rules that are NOT in the repository, in plain words (repeat for more), for example: \"planner's Claude Project memory: commit trailers\"",
    )
    p_rules_show = rules_sub.add_parser("show", help="Print the recorded names and the rules store (confirmed entries; --all for every status)")
    _add_common_options(p_rules_show, suppress_defaults=True)
    p_rules_show.add_argument("--kind", choices=rules_store.KINDS, default=None, help="Only entries of this kind")
    p_rules_show.add_argument("--scope", choices=rules_store.SCOPES, default=None, help="Only entries of this scope")
    p_rules_show.add_argument("--since", default=None, metavar="DATE", help="Only entries added or changed on or after this date (YYYY-MM-DD)")
    p_rules_show.add_argument("--all", action="store_true", help="Include proposed, rejected and retired entries")
    p_rules_clear = rules_sub.add_parser("clear", help="Forget the names recorded by rules set (the rules store is not touched)")
    _add_common_options(p_rules_clear, suppress_defaults=True)
    p_rules_add = rules_sub.add_parser("add", help="Record a claim (a rule that exists in no file) or, with --pointer, a rule file or heading")
    _add_common_options(p_rules_add, suppress_defaults=True)
    p_rules_add.add_argument("--kind", choices=rules_store.KINDS, required=True, help="process, preference, syntax, review or mistake")
    p_rules_add.add_argument("--scope", choices=rules_store.SCOPES, default="project", help="Whom the rule is for (default: project)")
    p_rules_add.add_argument("--topic", default=None, help="Claim: a few words that name it; a new claim with the same topic and scope replaces the old one")
    p_rules_add.add_argument("--text", default=None, help="Claim: one to three sentences")
    p_rules_add.add_argument("--reason", default=None, help="Claim: why the rule exists (entries with a reason are repeated wrongly less often)")
    p_rules_add.add_argument("--pointer", default=None, metavar="PATH", help="Instead of a claim: a file, folder or file#Heading in the repository; only the place and a hash are stored")
    p_rules_add.add_argument("--supersedes", default=None, metavar="ID", help="Also retire this entry (for example R-003)")
    p_rules_add.add_argument("--propose", action="store_true", help="Store the claim as a proposal that someone must confirm")
    p_rules_add.add_argument("--tool-version", default=None, metavar="X.Y.Z", help="Syntax claims: the AgentLedger version the commands were written for (default: installed)")
    p_rules_propose = rules_sub.add_parser("propose", help="Propose one pointer per heading of the rules files (default AGENTS.md, CLAUDE.md, CONTRIBUTING.md, docs guides); nothing becomes a rule until confirmed")
    _add_common_options(p_rules_propose, suppress_defaults=True)
    p_rules_propose.add_argument("files", nargs="*", help="Rules files in the repository (default: the usual names)")
    p_rules_proposals = rules_sub.add_parser("proposals", help="List proposed entries that wait for rules confirm or rules reject")
    _add_common_options(p_rules_proposals, suppress_defaults=True)
    p_rules_confirm = rules_sub.add_parser("confirm", help="Confirm proposed entries (records the file's size, hash and commit now)")
    _add_common_options(p_rules_confirm, suppress_defaults=True)
    p_rules_confirm.add_argument("ids", nargs="*", help="Entry ids, for example R-001 R-002")
    p_rules_confirm.add_argument("--all", action="store_true", help="Confirm every proposed entry")
    p_rules_confirm.add_argument("--kind", choices=rules_store.KINDS, default=None, help="Change the kind while confirming")
    p_rules_confirm.add_argument("--scope", choices=rules_store.SCOPES, default=None, help="Change the scope while confirming")
    p_rules_reject = rules_sub.add_parser("reject", help="Reject proposed entries")
    _add_common_options(p_rules_reject, suppress_defaults=True)
    p_rules_reject.add_argument("ids", nargs="+", help="Entry ids")
    p_rules_retire = rules_sub.add_parser("retire", help="Retire a confirmed entry that no longer holds")
    _add_common_options(p_rules_retire, suppress_defaults=True)
    p_rules_retire.add_argument("ids", nargs="+", help="Entry ids")
    p_rules_retire.add_argument("--reason", default=None, help="Why it no longer holds")
    p_rules_export = rules_sub.add_parser("export", help="Print confirmed entries as text ending in a SHA-256 line, to commit if the owner wants a copy")
    _add_common_options(p_rules_export, suppress_defaults=True)
    p_rules_export.add_argument("--out", default=None, help="Write to this file (UTF-8) instead of printing")
    p_rules_check = rules_sub.add_parser("check", help="Report rules that look out of date or unsafe; only reports, never blocks. Run before a handover")
    _add_common_options(p_rules_check, suppress_defaults=True)
    p_rules_check.add_argument("--max-age-days", type=int, default=rules_store.DEFAULT_MAX_AGE_DAYS, help="Flag claims older than this (0 turns it off; default %(default)s)")

    # report ...
    report_parser = subparsers.add_parser("report", help="Manage executor/human reports.")
    _add_common_options(report_parser, suppress_defaults=True)
    report_sub = report_parser.add_subparsers(dest="report_command", required=True)

    p_import = report_sub.add_parser("import", help="Import a report verbatim for a task.")
    _add_common_options(p_import, suppress_defaults=True)
    p_import.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    report_src = p_import.add_mutually_exclusive_group(required=True)
    report_src.add_argument("--file", help="Path to report file")
    report_src.add_argument("--stdin", action="store_true", help="Read report bytes from stdin")
    p_import.add_argument("--executor", default=None, help="Executor name")

    p_template = report_sub.add_parser(
        "template",
        help="Print a report skeleton for a task, with the start state, changed files and recorded runs already filled in (drafts to check).",
    )
    _add_common_options(p_template, suppress_defaults=True)
    p_template.add_argument("task_id", help="Task ID (e.g. TASK-0001)")
    p_template.add_argument("--out", default=None, metavar="FILE", help="Write the skeleton to FILE instead of printing it")
    p_template.add_argument("--force", action="store_true", help="With --out: replace FILE if it exists")

    p_check = report_sub.add_parser(
        "check",
        help="Dry run: show which headings, files and run ids verify would find in a report (needs no task and writes nothing).",
    )
    _add_common_options(p_check, suppress_defaults=True)
    check_src = p_check.add_mutually_exclusive_group(required=True)
    check_src.add_argument("--file", help="Path to report file")
    check_src.add_argument("--stdin", action="store_true", help="Read report bytes from stdin")

    return parser


def _read_input_bytes(file_path: str | None, from_stdin: bool) -> bytes:
    if from_stdin:
        return sys.stdin.buffer.read()
    assert file_path is not None
    try:
        return Path(file_path).read_bytes()
    except OSError as exc:
        raise StoreError(f"failed to read input file {file_path}: {exc}") from exc


def _print_utf8(text: str) -> None:
    """Print text that may hold any character a person typed (a legacy Windows console cannot encode all of them)."""
    out = getattr(sys.stdout, "buffer", None)
    if out is not None:
        out.write(text.encode("utf-8"))
        out.flush()
    else:
        sys.stdout.write(text)


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=True, indent=2))


_FRESHNESS_TEXT = {
    "unchanged": " [workspace unchanged since this run]",
    "changed": " [workspace CHANGED since this run: its result may be stale]",
    "unknown": " [freshness unknown: digests cannot be compared]",
    "earlier_prompt": " [recorded under an earlier prompt: not compared with the workspace]",
}


def _format_task_show(info: dict[str, Any]) -> str:
    lines = [
        f"Task: {info['task_id']} - {info['title']}",
        f"Objective [reported]: {info['objective']}",
        f"Scope allowed [reported]: {', '.join(info['scope']['allowed']) or '(none)'}",
        f"Scope excluded [reported]: {', '.join(info['scope']['excluded']) or '(none)'}",
        f"Required checks [reported]: {'; '.join(info.get('checks') or []) or '(none)'}",
        f"Base commit [{info['base_commit_provenance']}]: {info['base_commit'] or 'null (unborn)'}",
        f"Dispatch state [{info['dispatch']['provenance']}]: {info['dispatch']['current_state']} ({info['dispatch']['history_count']} history entries)",
        f"Prompts [reported]: {len(info['prompts'])}",
    ]
    by_prompt = info["dispatch"].get("by_prompt") or []
    if by_prompt:
        # Insert the per-prompt dispatch lines right after the headline.
        per_prompt = ["  Dispatch by prompt (latest entry for each):"]
        for item in by_prompt:
            which = f"prompt {item['prompt_number']}" if item["prompt_number"] is not None else "no prompt number"
            extra = []
            if item.get("executor"):
                extra.append(f"executor {item['executor']}")
            if item.get("note"):
                extra.append(f"note: {item['note']}")
            per_prompt.append(f"    - {which}: {item['state']}" + (f" ({'; '.join(extra)})" if extra else ""))
        index = next(i for i, line in enumerate(lines) if line.startswith("Dispatch state ["))
        lines[index + 1:index + 1] = per_prompt
    for p in info["prompts"]:
        check = (
            "hash check: passed"
            if p.get("expected_sha256_verified")
            else "hash check: not requested"
        )
        normalized = f" normalized_sha256={p['normalized_sha256']}" if p.get("normalized_sha256") else ""
        lines.append(f"  - {p['filename']} sha256={p['sha256']}{normalized} ({p['size']} bytes) [{p['provenance']}; {check}]")
        if p.get("reason"):
            lines.append(f"      reason [reported]: {p['reason']}")
    lines.append(f"Snapshots [observed]: {len(info['snapshots'])}")
    for s in info["snapshots"]:
        counts = s.get("change_counts") or {}
        lines.append(
            f"  - {s['label']} ({s['filename']}) at={s['at']} head={s['head'] or 'null'} "
            f"changes={counts} [{s['provenance']}]"
        )
    lines.append(f"Command runs [observed]: {len(info['runs'])}")
    for run in info["runs"]:
        lines.append(
            f"  - {run['run_id']} exit_code={run['exit_code']} timed_out={run['timed_out']} "
            f"actor={run['actor']} cmd={' '.join(run['argv'])}"
            + _FRESHNESS_TEXT.get(run.get("freshness"), "")
        )
    if info["runs"] and not any("freshness" in run for run in info["runs"]):
        lines.append("  (run freshness not checked; add --workspace to compare each run with the current workspace)")
    lines.append(f"Reports [reported]: {len(info['reports'])}")
    for r in info["reports"]:
        ex = f" executor={r['executor']}" if r.get("executor") else ""
        lines.append(f"  - {r['filename']} sha256={r['sha256']} ({r['size']} bytes){ex} [{r['provenance']}]")
    lines.append(f"Diffs [observed]: {len(info.get('diffs') or [])}")
    for d in info.get("diffs") or []:
        lines.append(
            f"  - {d['filename']} sha256={d['sha256']} ({d['size']} bytes, {d['file_count']} file(s)) "
            f"from {d['base_commit'][:12]} ({d['base_ref']}) [{d['provenance']}]"
        )
    lines.append(f"Notes [reported]: {len(info.get('notes') or [])}")
    for n in info.get("notes") or []:
        about = "".join(
            f", {label} {n[key]}" for key, label in (("prompt_number", "prompt"), ("report_number", "report")) if n.get(key) is not None
        )
        lines.append(
            f"  - {n['filename']} [{n['kind']}{about}] sha256={n['sha256']} ({n['size']} bytes) "
            f"by {n.get('actor') or 'unknown'} [{n['provenance']}]"
        )
    if info.get("latest_verification"):
        v = info["latest_verification"]
        lines.append(
            f"Verification [{v['provenance']}]: {v['verification_id']} "
            f"ceiling={v['mechanical_ceiling']} counts={v['counts']}"
        )
    if info.get("latest_verdict"):
        vd = info["latest_verdict"]
        lines.append(
            f"Verdict [{vd['provenance']}]: {vd['verdict']} by {vd['reviewer']} "
            f"(recorded by {vd.get('actor') or 'unknown'} at {vd['at']}, seq={vd.get('seq')}; "
            f"{vd.get('count', 1)} verdict entries, latest shown)"
        )
        if vd.get("note"):
            lines.append(f"  note: {vd['note']}")
    if info.get("closure"):
        cl = info["closure"]
        extra = "".join(f", {k} {cl[k]}" for k in ("commit", "by_task") if cl.get(k))
        if cl.get("commit_date"):
            extra += f" (commit dated {_git_date_to_utc(cl['commit_date'])} in git)"
        if cl.get("ci"):
            extra += f", CI {cl['ci']} (as the person said)"
        lines.append(f"Closure [{cl['provenance']}]: {cl['closed_as']}{extra} (recorded by {cl.get('actor') or 'unknown'} at {cl['at']}, seq={cl['seq']})")
        if cl.get("note"):
            lines.append(f"  note: {cl['note']}")
    lines.append("Not yet recorded / unknown [unknown]:")
    for item in info["unknowns"]:
        lines.append(f"  - {item}")
    missing = [x for x in info.get("readiness") or [] if not x["ok"]]
    if info["prompts"] and not info.get("closure") and missing:
        lines.append("Next command before a verdict (in this order):")
        for step in missing:
            lines.append(f"  - {step['step']}: {step['command']}")
    return "\n".join(lines)


def _verify_detail_lines(res: dict, limit: int = 15) -> list[str]:
    """Names behind the counts: ceiling reasons, unreported files, uncited command claims, ignored Files lines."""

    def block(title: str, items: list[str]) -> list[str]:
        if not items:
            return []
        out = [f"{title}:"]
        out.extend(f"  - {item}" for item in items[:limit])
        if len(items) > limit:
            out.append(f"  ... and {len(items) - limit} more (see the verification file)")
        return out

    lines = block("Reasons", list(res.get("reasons") or []))
    lines += block("Changed files not named in the report", list(res.get("unreported_changes") or []))
    lines += block("Of these, changed by commits after the baseline (a stale baseline can cause this)", list(res.get("unreported_from_commits") or []))
    lines += block("Command or test lines with no run id", list(res.get("unrecorded_command_claims") or []))
    lines += block("Lines in the Files section that were not understood", list(res.get("skipped_file_lines") or []))
    return lines


def _report_check_lines(res: dict) -> list[str]:
    lines = ["Headings found: " + (", ".join(res["headings"]) if res["headings"] else "(none)")]
    lines.append(f"Files section found: {'yes' if res['files_section_found'] else 'NO'}")
    lines.append(f"Files understood: {len(res['claimed_files'])}")
    lines += [f"  - {f['action']}: {f['path']}" for f in res["claimed_files"]]
    if res["skipped_file_lines"]:
        lines.append(f"Files-section lines ignored: {len(res['skipped_file_lines'])}")
        lines += [f"  - {item}" for item in res["skipped_file_lines"]]
    lines.append("Run ids cited: " + (", ".join(res["run_ids"]) if res["run_ids"] else "(none)"))
    if res["uncited_command_claims"]:
        lines.append(f"Command or test lines with no run id: {len(res['uncited_command_claims'])}")
        for item in res.get("uncited_command_lines") or []:
            where = ("line " + ", ".join(str(n) for n in item["lines"]) + ": ") if item["lines"] else ""
            hint = " (the run id is on the next line; put it on the same line)" if item["run_id_on_next_line"] else ""
            lines.append(f"  - {where}{item['claim']}{hint}")
    if res.get("unrecognised_headings"):
        lines.append("Headings not recognised (their lines are read as unverified claims, not as part of the section above): " + ", ".join(res["unrecognised_headings"]))
    if res["problems"]:
        lines.append("Problems:")
        lines += [f"  - {item}" for item in res["problems"]]
    else:
        lines.append("No problems found (this checks the shape only, not whether the claims are true).")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    raw_args = list(sys.argv[1:] if argv is None else argv)
    run_tail: list[str] = []
    if "--" in raw_args:
        split_at = raw_args.index("--")
        if "run" in raw_args[:split_at]:
            run_tail = raw_args[split_at + 1:]
            raw_args = raw_args[:split_at]
    args = parser.parse_args(raw_args)
    try:
        if args.command == "report" and args.report_command == "check":
            res = check_report_text(decode_report_bytes(_read_input_bytes(args.file, args.stdin)))
            if args.json:
                _print_json(res)
            else:
                for line in _report_check_lines(res):
                    print(line)
            return 0 if not res["problems"] else 1

        if args.command == "guide":
            text = guide_text(args.topic)
            stdout_bytes = getattr(sys.stdout, "buffer", None)
            if stdout_bytes is not None:
                stdout_bytes.write(text.encode("utf-8"))
                stdout_bytes.flush()
            else:
                sys.stdout.write(text)
            return 0

        store_dir = resolve_store_dir(args.repo, args.store)

        if args.command == "project":
            text = build_project_handoff(store_dir, args.repo, closed_shown=max(args.closed, 0))
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(text.encode("utf-8"))
                print(f"Wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
            else:
                _print_utf8(text)
            print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
            return 0

        if args.command == "rules":
            if args.rules_command == "set":
                rec = set_rules(store_dir, names=args.names, outside=args.outside, actor=args.actor)
                if args.json:
                    print(json.dumps(rec, ensure_ascii=True))
                else:
                    print(f"Recorded rules files: {'; '.join(rec['names']) or '(none)'}")
                    if rec["outside"]:
                        print(f"Recorded rules outside the repository: {'; '.join(rec['outside'])}")
                _warn_no_actor(args)
                return 0
            if args.rules_command == "show":
                rec = get_rules(store_dir)
                shown = rules_store.filter_entries(rules_store.list_entries(store_dir), status=None if args.all else "confirmed", kind=args.kind, scope=args.scope, since=args.since)
                if args.json:
                    out = dict(rec or {"names": []})
                    out["entries"] = shown
                    _print_json(out)
                else:
                    lines: list[str] = []
                    if rec:
                        lines.append(f"Rules files (recorded by {rec.get('set_by') or 'unknown'} at {rec.get('set_at')}): {'; '.join(rec['names']) or '(none)'}")
                        if rec.get("outside"):
                            lines.append(f"Rules outside the repository: {'; '.join(rec['outside'])}")
                    has_any = bool(rules_store.list_entries(store_dir))
                    if not rec and not has_any:
                        lines.append("No rules files are recorded. Use: rules set NAME ... (or rules add / rules propose for the rules store)")
                    if shown:
                        lines.append("Rules store:")
                        lines += ["  " + rules_store.entry_line(e) for e in shown]
                    elif rec or has_any:
                        lines.append("Rules store: no entries match" + ("" if args.all else " (only confirmed ones are shown; --all adds proposed, rejected and retired)"))
                    _print_utf8("\n".join(lines) + "\n")
                return 0
            if args.rules_command == "add":
                if args.pointer:
                    if args.text or args.topic or args.reason or args.propose:
                        raise StoreError("--pointer stores a place, not words: leave out --text, --topic, --reason and --propose")
                    res = rules_store.add_pointer(store_dir, Path(args.repo), spec=args.pointer, kind=args.kind, scope=args.scope, actor=args.actor)
                    snap = res["snap"]
                    if args.json:
                        _print_json(res)
                    else:
                        print(f"Recorded {res['id']}: pointer {args.pointer} at {snap.get('commit', 'unknown')}")
                else:
                    res = rules_store.add_claim(store_dir, kind=args.kind, scope=args.scope, topic=args.topic or "", text=args.text or "", reason=args.reason,
                                                actor=args.actor, proposed=args.propose, supersedes=args.supersedes, tool_version=args.tool_version)
                    if args.json:
                        _print_json(res)
                    else:
                        print(f"Recorded {res['id']} ({res['status']})" + (f", replacing {', '.join(res['replaced'])}" if res["replaced"] else ""))
                        if not res["has_reason"]:
                            print("note: no --reason given; entries that say why are the ones later readers get right.")
                if not args.json:
                    print(rules_store.SHARED_NOTICE)
                _warn_no_actor(args)
                return 0
            if args.rules_command == "propose":
                res = rules_store.propose(store_dir, Path(args.repo), args.files or None, actor=args.actor)
                if args.json:
                    _print_json(res)
                else:
                    for item in res["created"]:
                        print(f"proposed {item['id']}: {item['kind']}  {item['label']}")
                    print(f"{len(res['created'])} proposed, {res['skipped_known']} already known" + (f", not found: {', '.join(res['missing'])}" if res["missing"] else "") + (f"; stopped at {rules_store.MAX_PROPOSALS_PER_RUN}, run again for the rest" if res["capped"] else ""))
                    print("Nothing is a rule yet. Look at `rules proposals`, then `rules confirm ID ...` (or `--all`) or `rules reject ID ...`.")
                _warn_no_actor(args)
                return 0
            if args.rules_command == "proposals":
                items = rules_store.filter_entries(rules_store.list_entries(store_dir), status="proposed")
                if args.json:
                    _print_json(items)
                else:
                    _print_utf8(("\n".join(rules_store.entry_line(e) for e in items) if items else "No proposed entries.") + "\n")
                return 0
            if args.rules_command in ("confirm", "reject", "retire"):
                done = rules_store.change_status(
                    store_dir, Path(args.repo), args.ids, args.rules_command, actor=args.actor, reason=getattr(args, "reason", None),
                    kind=getattr(args, "kind", None), scope=getattr(args, "scope", None), all_proposed=getattr(args, "all", False),
                )
                if args.json:
                    _print_json({"changed": done, "action": args.rules_command})
                else:
                    print(f"{args.rules_command}: {', '.join(done)}")
                _warn_no_actor(args)
                return 0
            if args.rules_command == "export":
                text = rules_store.export_text(store_dir)
                if args.out:
                    Path(args.out).write_bytes(text.encode("utf-8"))
                    print(f"Wrote {args.out}")
                else:
                    _print_utf8(text)
                return 0
            if args.rules_command == "check":
                res = rules_store.check(store_dir, Path(args.repo), max_age_days=args.max_age_days)
                if args.json:
                    _print_json(res)
                else:
                    lines = [f"- {f['id']} {f['message']}" for f in res["flags"]]
                    if res["attach"]:
                        lines.append("Files to give the new orchestrator (as they are now): " + ", ".join(res["attach"][:60]))
                    lines.append(f"rules check: {len(res['flags'])} flag{'s' if len(res['flags']) != 1 else ''} (a report only; nothing was changed)")
                    _print_utf8("\n".join(lines) + "\n")
                return 0
            removed = clear_rules(store_dir)
            print("Cleared." if removed else "Nothing was recorded.")
            return 0

        if args.command == "task":
            if args.task_command == "new":
                res = create_task(
                    store_dir,
                    repo=args.repo,
                    title=args.title,
                    objective=args.objective,
                    allowed=args.allowed,
                    excluded=args.excluded,
                    no_snapshot=args.no_snapshot,
                    no_hash=args.no_hash,
                    actor=args.actor,
                    checks=args.check,
                )
                if args.json:
                    _print_json(res)
                else:
                    print(f"Created {res['task_id']}")
                    print(f"  task_file: {res['task_file']}")
                    print(f"  events_file: {res['events_file']}")
                    if res["baseline_snapshot"]:
                        print(f"  baseline_snapshot: {res['baseline_snapshot']}")
                    for warning in res["warnings"]:
                        print(f"warning: {warning}", file=sys.stderr)
                    twin = duplicate_title_warning(store_dir, res["task_id"], args.title)
                    if twin:
                        print(f"warning: {twin}", file=sys.stderr)
                return 0

            if args.task_command == "prompt":
                raw = _read_input_bytes(args.file, args.stdin)
                res = record_prompt(
                    store_dir,
                    task_id=args.task_id,
                    raw_bytes=raw,
                    actor=args.actor,
                    expect_sha256=args.expect_sha256,
                    reason=args.reason,
                )
                if args.json:
                    _print_json(res)
                    print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
                else:
                    print(f"Recorded {res['prompt_file']} (sha256={res['sha256']}, size={res['size']})")
                    print(
                        f"  normalized_sha256={res['normalized_sha256']} "
                        + ("[expected hash verified]" if res["expected_sha256_verified"] else "[no expected hash given]")
                    )
                    print(SENSITIVE_DATA_NOTICE)
                for warning in res.get("warnings", []):
                    print(f"warning: {warning}", file=sys.stderr)
                return 0

            if args.task_command == "closeout":
                raw = _read_input_bytes(args.report_file, args.stdin)
                res = closeout(
                    store_dir,
                    task_id=args.task_id,
                    repo=args.repo,
                    report_bytes=raw,
                    executor=args.executor,
                    base=args.base,
                    max_bytes=args.max_bytes,
                    actor=args.actor,
                )
                if args.handoff:
                    packet = build_handoff(store_dir, task_id=args.task_id, full=True, repo=args.repo)
                    packet_path = Path(args.handoff)
                    packet_path.parent.mkdir(parents=True, exist_ok=True)
                    packet_path.write_bytes(packet.encode("utf-8"))
                    res["handoff_file"] = str(packet_path)
                if args.json:
                    _print_json(res)
                    print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
                else:
                    imp, dif, ver = res["import"], res["diff"], res["verification"]
                    print(f"1. Imported {imp['report_file']} (sha256={imp['sha256']}, size={imp['size']})")
                    print("   what it does: records what the executor claims")
                    print(f"2. Recorded {dif['diff_file']} (files={dif['file_count']}, compared from {dif['base_commit']} with the working tree at {dif['head']})")
                    print("   what it does: records what really changed on disk, as evidence to compare with the claims")
                    if res["diff_base_chosen"]:
                        print(f"   HEAD showed no changes, so the task's base commit {res['diff_base_chosen']} was used as the base")
                    print(
                        f"3. Verified {ver['task_id']}: {ver['verification_id']} "
                        f"ceiling={ver['mechanical_ceiling']} counts={ver['counts']}"
                    )
                    print("   what it does: compares the report with the evidence and prints a ceiling and reasons")
                    for line in _verify_detail_lines(ver):
                        print(f"   {line}")
                    if args.handoff:
                        print(f"4. Wrote the full handoff packet {res['handoff_file']} (UTF-8; read it before you share it: it holds prompts, the report and the diff)")
                    print(NEXT_STEPS_HEADER)
                    print(f"  4. python -m agentledger task note {args.task_id} --kind review --stdin   (the review, then the manual-check or decision notes)")
                    print("  The verdict is the reviewer's decision after reading the report, the diff and the verification. The tool never makes it.")
                    print(
                        f"  5. python -m agentledger task verdict {args.task_id} --verdict accepted|needs_changes|rejected|unable_to_verify "
                        "--reviewer NAME --strict"
                    )
                    print("  --strict refuses a verdict while the newest diff is older than the newest report; closeout just recorded both in the right order.")
                    print(SENSITIVE_DATA_NOTICE)
                for warning in res["warnings"]:
                    print(f"warning: {warning}", file=sys.stderr)
                _warn_no_actor(args)
                return 0

            if args.task_command == "handoff":
                text = build_handoff(
                    store_dir,
                    task_id=args.task_id,
                    full=args.full,
                    include_diff=not args.no_diff,
                    max_diff_chars=args.max_diff_chars,
                    repo=args.repo,
                    short=args.short,
                )
                if args.out:
                    out_path = Path(args.out)
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(text.encode("utf-8"))
                    print(f"Wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
                else:
                    if hasattr(sys.stdout, "reconfigure"):
                        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
                    sys.stdout.write(text)
                print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
                return 0

            if args.task_command == "note":
                raw = _read_input_bytes(args.file, args.stdin)
                res = record_note(
                    store_dir,
                    task_id=args.task_id,
                    raw_bytes=raw,
                    kind=args.kind,
                    prompt_number=args.prompt,
                    report_number=args.report,
                    actor=args.actor,
                )
                if args.json:
                    _print_json(res)
                    print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
                else:
                    print(f"Recorded {res['note_file']} (kind={res['kind']}, sha256={res['sha256']}, size={res['size']})")
                    print(SENSITIVE_DATA_NOTICE)
                _warn_no_actor(args)
                return 0

            if args.task_command == "check":
                if args.text is not None:
                    body = args.text.encode("utf-8")
                else:
                    body = _read_input_bytes(args.file, args.stdin)
                text = decode_report_bytes(body).strip()
                raw = f"Manual check: {args.result}\n\n{text}\n".encode("utf-8")
                res = record_note(
                    store_dir,
                    task_id=args.task_id,
                    raw_bytes=raw,
                    kind="check",
                    prompt_number=args.prompt,
                    report_number=args.report,
                    result=args.result,
                    actor=args.actor,
                ) if text else None
                if res is None:
                    raise StoreError("the check text is empty; say what was checked and what was seen; nothing was stored")
                if args.json:
                    _print_json(res)
                    print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
                else:
                    print(f"Recorded manual check ({args.result}) {res['note_file']} (sha256={res['sha256']}, size={res['size']})")
                    print(SENSITIVE_DATA_NOTICE)
                _warn_no_actor(args)
                return 0

            if args.task_command == "dispatch":
                res = record_dispatch(
                    store_dir,
                    task_id=args.task_id,
                    state=args.state,
                    prompt_number=args.prompt,
                    executor=args.executor,
                    note=args.note,
                    actor=args.actor,
                    repo=args.repo,
                )
                if args.json:
                    _print_json(res)
                else:
                    print(f"Recorded dispatch for {res['task_id']}: state={res['state']} (seq={res['seq']})")
                for warning in res["warnings"]:
                    print(f"warning: {warning}", file=sys.stderr)
                return 0

            if args.task_command == "close":
                res = record_closure(
                    store_dir,
                    task_id=args.task_id,
                    closed_as=args.closed_as,
                    commit=args.commit,
                    by_task=args.by_task,
                    note=args.note,
                    actor=args.actor,
                    repo=args.repo,
                    ci=args.ci,
                )
                if args.json:
                    _print_json(res)
                else:
                    print(f"Recorded closure for {res['task_id']}: {res['closed_as']} (seq={res['seq']})")
                for warning in res["warnings"]:
                    print(f"warning: {warning}", file=sys.stderr)
                _warn_no_actor(args)
                return 0

            if args.task_command == "show":
                info = show_task(store_dir, task_id=args.task_id)
                if args.workspace:
                    current = current_workspace_digest(args.repo)
                    latest_prompt = max((p["prompt_number"] for p in info["prompts"]), default=None)
                    for run in info["runs"]:
                        earlier = latest_prompt is not None and run.get("after_prompt") is not None and run["after_prompt"] < latest_prompt
                        run["freshness"] = "earlier_prompt" if earlier else run_freshness(run, current)
                if args.json:
                    _print_json(info)
                else:
                    print(_format_task_show(info))
                return 0

            if args.task_command == "list":
                items = board_rows(store_dir, open_only=args.open_only)
                if args.json:
                    _print_json(items)
                else:
                    if not items:
                        print("No tasks recorded." if not args.open_only else "No open tasks.")
                    for line in format_board(items):
                        print(line)
                    for warning in lane_warnings(items):
                        print(f"warning: {warning}", file=sys.stderr)
                return 0

            if args.task_command == "verdict":
                res = record_verdict(
                    store_dir,
                    task_id=args.task_id,
                    verdict=args.verdict,
                    reviewer=args.reviewer,
                    note=args.note,
                    verification_number=args.verification,
                    actor=args.actor if args.actor not in (None, "unknown") else args.reviewer,
                    strict=args.strict,
                )
                if args.json:
                    _print_json(res)
                else:
                    print(
                        f"Recorded verdict for {res['task_id']}: "
                        f"{res['verdict']} by {res['reviewer']} (seq={res['seq']})"
                    )
                for warning in res["warnings"]:
                    print(f"warning: {warning}", file=sys.stderr)
                return 0

        if args.command == "snapshot":
            res = record_snapshot(
                store_dir,
                repo=args.repo,
                task_id=args.task_id,
                label=args.label,
                note=args.note,
                force=args.force,
                no_hash=args.no_hash,
                actor=args.actor,
            )
            if args.json:
                _print_json(res)
            else:
                print(f"Recorded {res['label']} snapshot: {res['snapshot_file']} (sha256={res['sha256']})")
            return 0

        if args.command == "verify":
            res = verify_task(
                store_dir,
                repo=args.repo,
                task_id=args.task_id,
                report_number=args.report,
                baseline_number=args.baseline,
                end_number=args.end,
                actor=args.actor,
            )
            if args.json:
                _print_json(res)
            else:
                print(
                    f"Verified {res['task_id']}: {res['verification_id']} "
                    f"ceiling={res['mechanical_ceiling']} counts={res['counts']}"
                )
                for line in _verify_detail_lines(res):
                    print(line)
            return 0

        if args.command == "run":
            rec = record_run(
                store_dir,
                repo=args.repo,
                task_id=args.task_id,
                argv=run_tail,
                shell=args.shell,
                timeout=args.timeout,
                actor=args.actor,
            )
            raw_output = rec.pop("_raw_output")
            if args.json:
                _print_json(rec)
            else:
                stdout_bytes = getattr(sys.stdout, "buffer", None)
                if stdout_bytes is not None:
                    stdout_bytes.write(raw_output)
                    stdout_bytes.flush()
                else:
                    sys.stdout.write(raw_output.decode("utf-8", errors="replace"))
                    sys.stdout.flush()
                print(
                    f"[agentledger] {rec['run_id']} recorded: exit_code={rec['exit_code']} timed_out={rec['timed_out']} "
                    f"workspace_after={rec['workspace_after']['digest'][:12]}"
                    f"{' (partial)' if rec['workspace_after']['partial'] else ''}",
                    file=sys.stderr,
                )
            return wrapper_exit_code(rec)

        if args.command == "export":
            res = export_task(store_dir, task_id=args.task_id, out_path=args.out)
            if args.json:
                _print_json(res)
                print(EXPORT_NOTICE, file=sys.stderr)
            else:
                print(f"Exported {res['task_id']} ({res['file_count']} files): {res['export_file']}")
                print(EXPORT_NOTICE)
            return 0

        if args.command == "diff":
            res = record_diff(
                store_dir,
                task_id=args.task_id,
                repo=args.repo,
                base=args.base,
                max_bytes=args.max_bytes,
                force=args.force,
                actor=args.actor,
            )
            if args.json:
                _print_json(res)
                print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
            else:
                print(
                    f"Recorded {res['diff_file']} (sha256={res['sha256']}, size={res['size']}, files={res['file_count']})"
                )
                print(f"  compared from {res['base_commit']} ({res['base_ref']}) with the working tree at {res['head']}")
                if res["file_count"] == 0:
                    print("  the diff is empty: no changes against that base (use --base REF if the work is already committed)")
                print(SENSITIVE_DATA_NOTICE)
            return 0

        if args.command == "report" and args.report_command == "template":
            text = report_template(store_dir, task_id=args.task_id, repo=args.repo)
            if args.out:
                target = Path(args.out)
                if target.exists() and not args.force:
                    raise StoreError(f"{args.out} already exists (pass --force to replace it)")
                target.write_bytes(text.encode("utf-8"))
                print(f"Wrote {args.out}")
            else:
                stdout_bytes = getattr(sys.stdout, "buffer", None)
                if stdout_bytes is not None:
                    stdout_bytes.write(text.encode("utf-8"))
                    stdout_bytes.flush()
                else:
                    sys.stdout.write(text)
            return 0

        if args.command == "report" and args.report_command == "import":
            raw = _read_input_bytes(args.file, args.stdin)
            res = import_report(
                store_dir,
                task_id=args.task_id,
                raw_bytes=raw,
                executor=args.executor,
                actor=args.actor,
            )
            if args.json:
                _print_json(res)
                print(SENSITIVE_DATA_NOTICE, file=sys.stderr)
            else:
                print(f"Imported {res['report_file']} (sha256={res['sha256']}, size={res['size']})")
                print(SENSITIVE_DATA_NOTICE)
            for warning in res.get("warnings", []):
                print(f"warning: {warning}", file=sys.stderr)
            _warn_no_actor(args)
            return 0

        raise StoreError("unknown command")
    except (StoreError, GitError, OSError) as exc:
        if getattr(args, "json", False):
            print(json.dumps({"kind": "error", "message": str(exc)}, ensure_ascii=True), file=sys.stderr)
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
