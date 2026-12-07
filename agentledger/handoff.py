"""Build a paste-able handover packet for one task from the local ledger (read-only).

A replacement orchestrator, or anyone who cannot read the ledger on the owner's computer, gets what is needed to
review the open work: the objective and scope, the exact prompt, every note (reviews, owner decisions, open gates,
what was not verified), the latest report, the latest verification, the recorded command runs and the latest diff.
Nothing is written to the store and Git is not started. What the packet says is copied from recorded events; the
"next safe action" is derived from them mechanically and is not a decision.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentledger.snapshot import VERSION
from agentledger.board import executors_seen
from agentledger.store import StoreError, _read_events, _task_dir, decode_report_bytes, show_task

DEFAULT_MAX_DIFF_CHARS = 100_000


def _fence(text: str, info: str = "") -> str:
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{info}\n{text.rstrip(chr(10))}\n{ticks}"


def _read_text(path: Path) -> str:
    """Read a stored text for the packet; line endings become LF so the packet has one kind (the hashes shown are of the stored bytes)."""
    raw = path.read_bytes()
    try:
        text = decode_report_bytes(raw)
    except StoreError:
        text = raw.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n")


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:120]
    return "(empty)"


def _closure_sentence(closure: dict[str, Any]) -> str:
    extra = "".join(f", {k} {closure[k]}" for k in ("commit", "by_task") if closure.get(k))
    if closure.get("commit_date"):
        extra += f" (committed {closure['commit_date']} according to git; the closure may have been recorded later)"
    note = f" Note: {closure['note']}" if closure.get("note") else ""
    return (
        f"The task is closed as {closure['closed_as']}{extra} (recorded by {closure.get('actor') or 'unknown'} at {closure['at']}; "
        f"what the person said, not checked against GitHub).{note} Nothing remains unless a new prompt reopens it."
    )


def _next_action(info: dict[str, Any], events: list[dict[str, Any]] | None = None) -> str:
    closure = info.get("closure")
    if closure and events is not None:
        newest = max((int(e.get("seq") or 0) for e in events if e.get("type") != "task_closed"), default=0)
        if int(closure["seq"]) > newest:
            return _closure_sentence(closure)
    prompts, reports = info["prompts"], info["reports"]
    verification, verdict = info.get("latest_verification"), info.get("latest_verdict")
    if not prompts:
        return "No prompt is recorded yet. Record the prompt that will be sent (`task prompt`)."
    if not info["dispatch"]["by_prompt"] and events is not None and not reports and executors_seen(events):
        return (
            f"No dispatch is recorded, but commands were recorded by {', '.join(executors_seen(events))} after prompt "
            f"{prompts[-1]['prompt_number']}: the executor appears to have started. Record the dispatch (`task dispatch --state attempted`) "
            "once the owner confirms, and wait for the report."
        )
    if not info["dispatch"]["by_prompt"]:
        return f"Prompt {prompts[-1]['prompt_number']} is recorded but not dispatched. Dispatch it (`task dispatch`) once the owner has sent it."
    if not reports:
        return "The executor's report has not been imported yet. Nothing to review until it arrives."
    latest_report = reports[-1]
    if not verification or verification["at"] < latest_report["at"]:
        return f"Run `agentledger verify {info['task_id']}` on report {latest_report['report_number']} before reviewing."
    if not verdict or verdict["at"] < verification["at"]:
        return (
            "The review is open. Read the prompt, the report, the diff, the notes and the verification below, then record a "
            f"verdict (`task verdict`). Record why an attempt is rejected as a note (`task note {info['task_id']} --kind review`)."
        )
    return (
        f"A verdict is recorded: {verdict['verdict']} by {verdict['reviewer']}. After needs_changes or rejected, write the next prompt; "
        "after accepted, the steps that remain (CI, merge) belong to the owner."
    )


def build_handoff(
    store_dir: Path,
    *,
    task_id: str,
    full: bool = False,
    include_diff: bool = True,
    max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS,
) -> str:
    info = show_task(store_dir, task_id=task_id)
    tdir = _task_dir(store_dir, task_id)
    prompts, reports, notes, diffs = info["prompts"], info["reports"], info["notes"], info["diffs"]
    out: list[str] = []
    add = out.append

    add(f"# Handoff: {info['task_id']} - {info['title']}")
    add("")
    add(
        f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by agentledger {VERSION}. This is a text copy of a local ledger; "
        "the ledger on the owner's computer is the source of truth. It contains prompts, reports and diffs: review it before sharing."
    )
    add("")
    add("## Read this first")
    add(f"- Next safe action (derived from recorded events, not a decision): {_next_action(info, _read_events(tdir))}")
    add("- The ledger does not see GitHub: whether a pull request was opened, CI passed or the work was merged is not recorded here unless a note says so. Ask the owner, and record the answer as a note (`task note --kind decision`).")
    add("- Do not give a verdict from a summary: read the latest prompt, report, diff and notes below first.")
    gates = [n for n in notes if n["kind"] == "gate"]
    unverified = [n for n in notes if n["kind"] == "unverified"]
    add(f"- Gate notes: {len(gates)}" + (" (read them below; the tool does not track whether a gate was resolved)" if gates else ""))
    add(f"- Notes about what was not verified: {len(unverified)}" + (" (below)" if unverified else ""))
    decisions = [n for n in notes if n["kind"] == "decision"]
    add(f"- Decision notes: {len(decisions)}" + (" (owner decisions and outcomes recorded outside the evidence; read them below)" if decisions else " (decisions the owner made in chat are not here unless someone recorded them)"))
    seen_hash: dict[str, int] = {}
    for p in prompts:
        first = seen_hash.setdefault(p["normalized_sha256"], p["prompt_number"])
        if first != p["prompt_number"]:
            add(f"- Prompt {p['prompt_number']} has the same content as prompt {first}: one of them may be a file recorded twice, so the prompt that was actually sent may be missing.")
    if reports and not diffs:
        add(f"- No diff is recorded. Run `agentledger diff {info['task_id']}` (with `--base main` if the work is already committed).")
    elif reports and diffs and diffs[-1]["at"] < reports[-1]["at"]:
        add("- The latest diff is older than the latest report; capture a new one if the work changed.")
    add("")

    add("## Task")
    add(f"- Objective [reported]: {info['objective']}")
    add(f"- Allowed paths: {', '.join(info['scope']['allowed']) or '(none given)'}")
    add(f"- Excluded paths: {', '.join(info['scope']['excluded']) or '(none)'}")
    add(f"- Required checks: {'; '.join(info['checks']) or '(none)'}")
    add(f"- Base commit [{info['base_commit_provenance']}]: {info['base_commit']}")
    add("")

    add("## State")
    add(f"- Prompts {len(prompts)}, reports {len(reports)}, notes {len(notes)}, diffs {len(diffs)}, command runs {len(info['runs'])}")
    for d in info["dispatch"]["by_prompt"]:
        which = f"Prompt {d['prompt_number']} dispatch" if d["prompt_number"] is not None else "Dispatch with no prompt number"
        add(f"- {which} [reported]: {d['state']}" + (f", executor {d['executor']}" if d.get("executor") else ""))
    verdict = info.get("latest_verdict")
    if verdict:
        add(f"- Latest verdict [reported]: {verdict['verdict']} by {verdict['reviewer']} at {verdict['at']}" + (f" - {verdict['note']}" if verdict.get("note") else ""))
    else:
        add("- Latest verdict: none")
    if info["unknowns"]:
        add("- Unknowns:")
        out.extend(f"  - {u}" for u in info["unknowns"])
    add("")

    add("## Notes [reported], in the order recorded")
    if not notes:
        add("(none)")
    for n in notes:
        about = "".join(f", {label} {n[key]}" for key, label in (("prompt_number", "prompt"), ("report_number", "report")) if n.get(key) is not None)
        add(f"### {n['filename']} [{n['kind']}{about}] by {n.get('actor') or 'unknown'} at {n['at']} sha256={n['sha256']}")
        add(_fence(_read_text(tdir / "notes" / n["filename"])))
        add("")

    add("## Prompts [reported]")
    for p in prompts:
        is_latest = p is prompts[-1]
        head = f"### Prompt {p['prompt_number']} sha256={p['normalized_sha256']} at {p['at']}"
        text = _read_text(tdir / "prompts" / p["filename"])
        if is_latest or full:
            add(head + (" (latest)" if is_latest else ""))
            add(_fence(text))
        else:
            add(f"{head}: {_first_line(text)}  [text omitted; use --full]")
        add("")

    add("## Reports [reported]")
    for r in reports:
        is_latest = r is reports[-1]
        head = f"### Report {r['report_number']} by {r.get('executor') or 'unknown'} at {r['at']} sha256={r['sha256']}"
        text = _read_text(tdir / "reports" / r["filename"])
        if is_latest or full:
            add(head + (" (latest)" if is_latest else ""))
            add(_fence(text))
        else:
            add(f"{head}: {_first_line(text)}  [text omitted; use --full]")
        add("")
    if not reports:
        add("(none)")
        add("")

    add("## Verification (latest) [derived]")
    verification = info.get("latest_verification")
    if verification:
        md = tdir / "verification" / f"{verification['verification_id']}.md"
        if md.is_file():
            # push the stored report's headings two levels down so they nest under this section
            add(re.sub(r"(?m)^(#+) ", r"##\1 ", _read_text(md).rstrip("\n")))
        else:
            add(f"{verification['verification_id']}: ceiling {verification['mechanical_ceiling']}")
    else:
        add("(none)")
    add("")

    add("## Command runs [observed]")
    if not info["runs"]:
        add("(none)")
    for run in info["runs"]:
        argv = " ".join(run["argv"])
        add(f"- {run['run_id']} exit {run['exit_code']}{' (timed out)' if run['timed_out'] else ''} at {run['at']} by {run.get('actor') or 'unknown'}: {argv}")
    add("")

    add("## Diff (latest) [observed]")
    if not diffs:
        add("(none recorded)")
    else:
        d = diffs[-1]
        add(f"{d['filename']}: {d['file_count']} file(s), {d['size']} bytes, from {d['base_commit']} ({d['base_ref']}) at {d['at']} sha256={d['sha256']}")
        if d.get("stat"):
            add(_fence(d["stat"]))
        text = (tdir / "diffs" / d["filename"]).read_bytes().decode("utf-8", errors="replace")
        if not include_diff:
            add("[diff text omitted: --no-diff]")
        elif len(text) > max_diff_chars:
            add(f"[diff text omitted: {len(text)} characters, over the limit of {max_diff_chars}; raise --max-diff-chars or ask the owner for the file]")
        elif text.strip():
            add(_fence(text, "diff"))
        else:
            add("[the diff is empty]")
    add("")
    return "\n".join(out).rstrip("\n") + "\n"
