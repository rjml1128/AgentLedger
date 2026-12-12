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
from agentledger.board import board_rows, executors_seen
from agentledger import rules as rules_store
from agentledger.store import StoreError, readiness, _git_date_to_utc, _read_events, _task_dir, decode_report_bytes, get_rules, show_task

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


def _prompt_label(text: str) -> str:
    """The first heading (or, without one, the first line) of a prompt, as a one-line label."""
    first = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if first is None:
            first = stripped
        if stripped.startswith("#"):
            first = stripped
            break
    label = (first or "").lstrip("#").strip().strip("*").strip()
    return (label[:100] + "...") if len(label) > 100 else (label or "(empty)")


def _parse_at(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


_REPEAT_WINDOW_HOURS = 12


def _nonzero_run_lines(runs: list[dict[str, Any]]) -> list[str]:
    bad = [r for r in runs if r.get("exit_code") != 0 or r.get("timed_out")]
    if not bad:
        return []
    lines = [f"- Command runs that did not succeed: {len(bad)} of {len(runs)} (the ledger records the exit code, not the reason):"]
    for r in bad[:8]:
        cmd = " ".join(r["argv"])
        cmd = cmd if len(cmd) <= 100 else cmd[:100] + "..."
        later = next((x for x in runs if x["run_id"] > r["run_id"] and x["argv"] == r["argv"] and x.get("exit_code") == 0 and not x.get("timed_out")), None)
        tail = f"the same command exited 0 in {later['run_id']}" if later else "no later run of the same command exited 0"
        lines.append(f"  - {r['run_id']} exit {r['exit_code']}{' (timed out)' if r.get('timed_out') else ''}: {cmd}; {tail}")
    if len(bad) > 8:
        lines.append(f"  - [{len(bad) - 8} more not shown here]")
    return lines


def _closure_sentence(closure: dict[str, Any]) -> str:
    extra = "".join(f", {k} {closure[k]}" for k in ("commit", "by_task") if closure.get(k))
    if closure.get("ci"):
        extra += f", CI {closure['ci']}"
    if closure.get("commit_date"):
        extra += f" (committed {_git_date_to_utc(closure['commit_date'])} according to git; the closure may have been recorded later)"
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
        + (
            f" After needs_changes, write prompt {prompts[-1]['prompt_number'] + 1} on this same task (`task prompt {info['task_id']} --file PROMPT_FILE --reason WHY`, then `task dispatch`); "
            "open a new task only if the scope changes."
            if verdict["verdict"] == "needs_changes"
            else ""
        )
    )


_RULES_FILES_IN_REPO = ("AGENTS.md", "CLAUDE.md")
_MAX_LISTED_CLAIMS = 10


def _stamp(event: dict[str, Any]) -> str:
    return str(event.get("at") or "")[:16].replace("T", " ") + " UTC"


def _prompt_before(events: list[dict[str, Any]], seq: int) -> int | None:
    """The number of the latest prompt recorded before the event with this seq (derived from the order of events)."""
    found = None
    for e in events:
        if int(e.get("seq") or 0) >= seq:
            break
        if e.get("type") == "prompt_recorded":
            found = e["data"].get("prompt_number")
    return found


def _after(prompt_number: int | None) -> str:
    return f" (after prompt {prompt_number})" if prompt_number is not None else ""


def timeline_lines(events: list[dict[str, Any]], prompt_labels: dict[int, str] | None = None) -> list[str]:
    """One compact line per recorded event, in order; consecutive command runs by one actor are one line."""
    lines: list[str] = []
    current: int | None = None
    last_verdict: dict[str, Any] | None = None
    seen_reports: dict[Any, Any] = {}
    i = 0
    while i < len(events):
        e = events[i]
        kind, d, who = e.get("type"), e.get("data") or {}, e.get("actor") or "unknown"
        when = _stamp(e)
        if kind == "command_run":
            group = [e]
            while i + 1 < len(events) and events[i + 1].get("type") == "command_run" and (events[i + 1].get("actor") or "unknown") == who:
                i += 1
                group.append(events[i])
            exits = sorted({str(g["data"].get("exit_code")) for g in group})
            first, last = group[0]["data"].get("run_id"), group[-1]["data"].get("run_id")
            span = f"{first}" if len(group) == 1 else f"{first} to {last}"
            lines.append(f"- {when}  {len(group)} command run(s) {span} by {who}, exit code(s) {', '.join(exits)}{_after(current)}")
            i += 1
            continue
        if kind == "task_created":
            text = f"task created by {who}"
        elif kind == "prompt_recorded":
            current = d.get("prompt_number")
            label = (prompt_labels or {}).get(current)
            text = f"prompt {current} recorded by {who} (hash {str(d.get('normalized_sha256') or '')[:12]})" + (f": {label}" if label else "")
            if d.get("reason"):
                text += f" - reason [reported]: {d['reason']}"
        elif kind == "dispatch_recorded":
            text = f"dispatch {d.get('state')}" + (f" for prompt {d['prompt_number']}" if d.get("prompt_number") is not None else " (no prompt number)") + (f", executor {d['executor']}" if d.get("executor") else "") + f", recorded by {who}"
        elif kind == "snapshot_recorded":
            text = f"{d.get('label')} snapshot{_after(current) if d.get('label') != 'baseline' else ''}"
        elif kind == "report_imported":
            text = f"report {d.get('report_number')} imported by {who}{_after(current)}"
            if d.get("sha256") in seen_reports:
                text += f"; REPEAT: byte for byte the same as report {seen_reports[d['sha256']]}"
            else:
                seen_reports[d.get("sha256")] = d.get("report_number")
        elif kind == "diff_captured":
            text = f"diff captured ({d.get('file_count')} file(s)){_after(current)}"
        elif kind == "verification_recorded":
            text = f"{d.get('verification_id')}: ceiling {d.get('mechanical_ceiling')}"
        elif kind == "verdict_recorded":
            text = f"verdict {d.get('verdict')} by {d.get('reviewer')} (recorded by {who})"
            if last_verdict is not None and last_verdict["data"].get("verdict") == d.get("verdict") and last_verdict["data"].get("reviewer") == d.get("reviewer"):
                a, b = _parse_at(last_verdict.get("at")), _parse_at(e.get("at"))
                if a is not None and b is not None and abs((b - a).total_seconds()) <= _REPEAT_WINDOW_HOURS * 3600:
                    text += f"; REPEAT of the {_stamp(last_verdict)} verdict (same verdict and reviewer; whether it was a rerun or a changed mind is not recorded unless its note says)"
            if d.get("note"):
                text += f" - note: {_first_line(str(d['note']))}"
            last_verdict = e
        elif kind == "note_recorded":
            text = f"note {d.get('filename')} [{d.get('kind')}] by {who}"
        elif kind == "task_closed":
            extra = f", commit {d['commit']}" if d.get("commit") else ""
            extra += f" (committed {_git_date_to_utc(d['commit_date'])})" if d.get("commit_date") else ""
            extra += f", CI {d['ci']}" if d.get("ci") else ""
            text = f"closed as {d.get('closed_as')}{extra}, recorded by {who}"
        else:
            text = f"{kind} by {who}"
        lines.append(f"- {when}  {text}")
        i += 1
    return lines


def _cap_bullets(lines: list[str], limit: int, what: str) -> list[str]:
    bullets = [n for n, line in enumerate(lines) if line.startswith("- ") and line != "- (none)"]
    if len(bullets) <= limit:
        return lines
    cut = bullets[limit]
    end = bullets[-1] + 1
    return lines[:cut] + [f"- [{len(bullets) - limit} more {what} not shown here (total {len(bullets)}); the full list is in the ledger's verification file]"] + lines[end:]


def collapse_verification(md: str) -> str:
    """Shorten a stored verification report for the packet without hiding counts.

    Command claims whose status and detail repeat are printed once with the run ids that share them; long lists of
    unverified claims show the first few and the total.
    """
    out: list[str] = []
    section: list[str] = []
    title = ""

    def flush() -> None:
        nonlocal section
        if title.startswith("## Command Claims With Recorded Runs"):
            out.extend(_group_command_claims(section))
        elif title.startswith("## Unverified Non-File Claims"):
            out.extend(_cap_bullets(section, _MAX_LISTED_CLAIMS, "unverified claims"))
        elif title.startswith("## Command Or Test Claims With No Run Id"):
            out.extend(_cap_bullets(section, _MAX_LISTED_CLAIMS, "claims without a run id"))
        else:
            out.extend(section)
        section = []

    for line in md.split("\n"):
        if line.startswith("## "):
            flush()
            title = line
            out.append(line)
        elif title:
            section.append(line)
        else:
            out.append(line)
    flush()
    return "\n".join(out)


_CLAIM_RE = re.compile(r"^- (run-\d+) (.+?): \*\*(\w+)\*\* - (.*?) \(claim: (.*)\)$")


def _group_command_claims(lines: list[str]) -> list[str]:
    out: list[str] = []
    groups: dict[tuple[str, str], list[str]] = {}
    order: list[tuple[str, str]] = []
    first_line: dict[tuple[str, str], str] = {}
    other: list[str] = []
    for line in lines:
        m = _CLAIM_RE.match(line)
        if not m:
            other.append(line)
            continue
        key = (m.group(3), m.group(4))
        if key not in groups:
            groups[key] = []
            order.append(key)
            first_line[key] = line
        groups[key].append(m.group(1))
    for key in order:
        out.append(first_line[key])
        if len(groups[key]) > 1:
            out.append(f"  - same status and detail for {len(groups[key]) - 1} more claim(s): {', '.join(groups[key][1:])}")
    return out + other


def _rules_lines(store_dir: Path, repo: str | Path | None) -> list[str]:
    rules = get_rules(store_dir)
    names = list(rules["names"]) if rules else []
    outside = list(rules.get("outside") or []) if rules else []
    covered = set(rules_store.pointer_paths(store_dir))
    found = [n for n in _RULES_FILES_IN_REPO if repo is not None and (Path(repo) / n).is_file() and n not in names and n not in covered]
    lines: list[str] = []
    who = (rules.get("set_by") or "unknown") if rules else "unknown"
    if names:
        lines.append(f"- In the repository (names only, recorded by {who}): {'; '.join(names)}. Ask the owner for these files before you continue.")
    if names and repo is not None:
        listed: list[str] = []
        for name in names:
            target = Path(repo) / name.strip().strip("/\\")
            try:
                if target.is_dir():
                    files = sorted(f for f in target.rglob("*") if f.is_file() and ".git" not in f.relative_to(repo).parts)
                    listed += [f"{f.relative_to(repo).as_posix()} ({f.stat().st_size} bytes)" for f in files[:40]]
                    if len(files) > 40:
                        listed.append(f"... and {len(files) - 40} more under {name}")
                    if not files:
                        listed.append(f"{name} (folder is empty)")
                elif target.is_file():
                    listed.append(f"{name} ({target.stat().st_size} bytes)")
                else:
                    listed.append(f"{name} (NOT FOUND in the repository folder on the owner's computer)")
            except OSError:
                listed.append(f"{name} (could not be read)")
        lines.append("- The files behind those names, as the owner's computer has them now: " + "; ".join(listed) + ". Attach these to the review chat.")
    if outside:
        lines.append(f"- NOT in the repository (recorded by {who}): {'; '.join(outside)}. The owner has to give you these directly; nothing in this packet or the repository contains them.")
    if not names and not outside and not rules_store.has_confirmed(store_dir):
        lines.append("- No standing rules are named in this ledger (`agentledger rules set NAME ...` records files, `--outside TEXT` records rules kept elsewhere). Ask the owner whether the project has any.")
    if found:
        lines.append(f"- Found in the repository folder: {', '.join(found)}. Ask the owner for it.")
    lines.extend(rules_store.packet_lines(store_dir, repo))
    lines.append(
        "- This packet does not contain the owner's standing preferences, the project's decisions, the repository's rules or any other task. "
        "Rules written in a prompt's RULES section are rules of that task unless the owner's rules files say they are standing."
    )
    return lines


def _lane_line(store_dir: Path, task_id: str) -> str | None:
    try:
        row = next((r for r in board_rows(store_dir) if r["task_id"] == task_id), None)
    except (StoreError, OSError):
        return None
    if row is None or not row.get("branch"):
        return None
    others = row.get("shares_branch_with") or []
    if others:
        return f"- Branch {row['branch']} is shared by tasks in flight: {', '.join(others)}. Their changes may be mixed into this task's diff."
    return f"- Branch {row['branch']} (from the baseline snapshot): no other task in flight is recorded on it. Whether the working tree is clean is not recorded here; check `git status`."


def build_handoff(
    store_dir: Path,
    *,
    task_id: str,
    full: bool = False,
    include_diff: bool = True,
    max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS,
    repo: str | Path | None = None,
    short: bool = False,
) -> str:
    info = show_task(store_dir, task_id=task_id)
    tdir = _task_dir(store_dir, task_id)
    events = _read_events(tdir)
    prompts, reports, notes, diffs = info["prompts"], info["reports"], info["notes"], info["diffs"]
    out: list[str] = []
    add = out.append
    prompt_labels = {p["prompt_number"]: _prompt_label(_read_text(tdir / "prompts" / p["filename"])) for p in prompts}

    add(f"# Handoff: {info['task_id']} - {info['title']}")
    add("")
    where = "in the full packet (run without --short)" if short else "below"
    add(
        f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by agentledger {VERSION}. This is a text copy of a local ledger; "
        "the ledger on the owner's computer is the source of truth. It contains prompts, reports and diffs: review it before sharing. "
        + (
            "This is the SHORT packet: the two-minute summary only, without prompts, reports, notes in full, verification or diff text."
            if short
            else "The first sections (up to \"Details\") are the two-minute summary; everything after them is the evidence."
        )
    )
    add("")
    steps = info.get("readiness") or readiness(events, info["task_id"], info.get("base_commit"))
    missing = [x for x in steps if not x["ok"]]
    add("## Ready to review?")
    for step in steps:
        add(f"- [{'yes' if step['ok'] else 'NO'}] {step['step']} ({step['meaning']})")
        if not step["ok"]:
            add(f"    run: {step['command']}")
    add("- " + ("Everything a reviewer needs is recorded: report, a diff taken after it, and a verification of that diff." if not missing else "NOT READY: the owner should run the commands above, in this order, before anyone gives a verdict. A verdict on this packet would rest on missing evidence."))
    add("")
    add("## Who does what")
    add("- No verdict is recorded unless the Latest verdict line under State says so. If you are reading this packet to review the work, you are the reviewer.")
    add("- The executor's report is a claim. The diff and the verification are the evidence. The tool never decides: it records, compares and prints a ceiling with reasons.")
    add("- Who records what: the executor writes the report and its command runs are recorded by `agentledger run`; the owner imports the report, captures the diff, runs verify, and records notes and the closure; the reviewer decides the verdict, and the owner or the reviewer records it (`task verdict`).")
    add(f"- Ledger position: {len(events)} events recorded for this task so far (last event number {events[-1]['seq'] if events else 0}). A packet made later has a higher number; compare the two to see whether anything was added.")
    add("")
    add("## Read this first")
    checks_made = [n for n in info["notes"] if n["kind"] == "check"]
    if checks_made:
        last = checks_made[-1]
        add(f"- Manual check by the owner [reported]: {last.get('result') or 'no result recorded'} ({len(checks_made)} recorded; the latest is by {last.get('actor') or 'unknown'} at {last['at']}; text in the notes)")
    else:
        add(f"- Manual check by the owner: none recorded. If the owner looked at the work on screen or in use, record what was seen (`task check {info['task_id']} --result passed --text WHAT_YOU_SAW`); the packet and a later reviewer rely on it.")
    unnamed = sum(1 for e in events if e.get("actor") in (None, "", "unknown"))
    if unnamed:
        add(f"- {unnamed} event(s) in this task are recorded by 'unknown': nobody can tell who did them. Pass --actor NAME or set AGENTLEDGER_ACTOR once.")
    add(f"- Next safe action (derived from recorded events, not a decision): {_next_action(info, events)}")
    add("- The ledger does not see GitHub: whether a pull request was opened, CI passed or the work was merged is not recorded here unless a note says so. Ask the owner, and record the answer as a note (`task note --kind decision`).")
    add("- Do not give a verdict from a summary: read the latest prompt, report, diff and notes " + where + " first.")
    gates = [n for n in notes if n["kind"] == "gate"]
    unverified = [n for n in notes if n["kind"] == "unverified"]
    add(f"- Gate notes: {len(gates)}" + (f" (read them {where}; the tool does not track whether a gate was resolved)" if gates else ""))
    add(f"- Notes about what was not verified: {len(unverified)}" + (f" ({where})" if unverified else ""))
    decisions = [n for n in notes if n["kind"] == "decision"]
    reviews = [n for n in notes if n["kind"] == "review"]
    add(f"- Review notes: {len(reviews)}" + (f" (the reviewer's reasons; first lines just below, full text {where})" if reviews else ""))
    add(f"- Decision notes: {len(decisions)}" + (f" (owner decisions and outcomes recorded outside the evidence; first lines just below, full text {where})" if decisions else " (decisions the owner made in chat are not here unless someone recorded them)"))
    digest = [n for n in notes if n["kind"] in ("review", "gate", "unverified", "decision", "check")]
    for n in digest[:8]:
        add(f"  - {n['filename']} [{n['kind']}] by {n.get('actor') or 'unknown'}: {_first_line(_read_text(tdir / 'notes' / n['filename']))}")
    if len(digest) > 8:
        add(f"  - [{len(digest) - 8} more review, gate, unverified, decision or check notes not shown here]")
    seen_hash: dict[str, int] = {}
    for p in prompts:
        first = seen_hash.setdefault(p["normalized_sha256"], p["prompt_number"])
        if first != p["prompt_number"]:
            add(f"- Prompt {p['prompt_number']} has the same content as prompt {first}: one of them may be a file recorded twice, so the prompt that was actually sent may be missing.")
    if reports and not diffs:
        add(f"- No diff is recorded. Run `agentledger diff {info['task_id']}` (with `--base main` if the work is already committed).")
    elif reports and diffs and diffs[-1]["at"] < reports[-1]["at"]:
        add("- The latest diff is older than the latest report; capture a new one if the work changed.")
    if not info["scope"]["allowed"] and not info["scope"]["excluded"]:
        add("- WARNING: no allowed or excluded paths were declared for this task, so the ledger could not check for scope violations; a report of \"no scope violations\" means nothing here.")
    if not info["checks"]:
        add("- WARNING: no required checks were declared for this task, so no check was required to pass.")
    if info.get("closure") and not decisions and not info["closure"].get("ci"):
        add("- No CI result and no decision note are recorded for this task. Ask the owner whether the pull request passed CI and was merged, and record it (`task note " + info["task_id"] + " --kind decision`; `task close --as merged --ci green` records the CI result when closing).")
    out.extend(_nonzero_run_lines(info["runs"]))
    lane = _lane_line(store_dir, info["task_id"])
    if lane:
        add(lane)
    add("")

    add("## Standing rules")
    out.extend(_rules_lines(store_dir, repo))
    add("")

    add("## Commands for the owner")
    add("A chat orchestrator cannot run these; the owner does. One block per step, one step at a time. Replace the capitalised words (TASK, REVIEWER_NAME and so on); never type the angle brackets of a placeholder in PowerShell. Use `agentledger` instead of `python -m agentledger` only if it is installed.")
    tid = info["task_id"]
    add("- Review note (PowerShell, then bash):")
    add("  ```")
    add(f"  @\"")
    add("  THE REVIEW TEXT")
    add(f"  \"@ | python -m agentledger task note {tid} --kind review --stdin")
    add("  ```")
    add("  ```")
    add(f"  python -m agentledger task note {tid} --kind review --stdin <<'EOF'")
    add("  THE REVIEW TEXT")
    add("  EOF")
    add("  ```")
    add("- Manual check, after looking at the work yourself (result is passed, failed or partial; say what you saw):")
    add("  ```")
    add(f"  python -m agentledger task check {tid} --result passed --text \"WHAT YOU SAW\"")
    add("  ```")
    add("- Verdict, made by the reviewer after reading the report, the diff and the verification (VERDICT is one of accepted, needs_changes, rejected, unable_to_verify; the reviewer's own name, never the executor's):")
    add("  ```")
    add(f"  python -m agentledger task verdict {tid} --verdict VERDICT --reviewer REVIEWER_NAME --strict --note \"REASON\"")
    add("  ```")
    add("- After needs_changes: write the next prompt on THIS task (`task prompt` then `task dispatch`); open a new task only if the scope changes.")
    add("- After the work is merged and CI has run:")
    add("  ```")
    add(f"  python -m agentledger task close {tid} --as merged --commit COMMIT_HASH --ci green")
    add("  ```")
    add("- Save this packet to a file (UTF-8, no BOM) to attach it to a chat:")
    add("  ```")
    add(f"  python -m agentledger task handoff {tid} --out handoff-{tid}.txt")
    add("  ```")
    add("")
    add("## Timeline [derived from recorded events; times are UTC]")
    out.extend(timeline_lines(events, prompt_labels) or ["(no events)"])
    add("")

    add("## Task")
    add(f"- Objective [reported]: {info['objective']}")
    add(f"- Allowed paths: {', '.join(info['scope']['allowed']) or '(none given)'}")
    add(f"- Excluded paths: {', '.join(info['scope']['excluded']) or '(none)'}")
    add(f"- Required checks: {'; '.join(info['checks']) or '(none)'}")
    add(f"- Base commit [{info['base_commit_provenance']}]: {info['base_commit']}")
    add("")

    add("## State")
    distinct_diffs = len({d["sha256"] for d in diffs})
    diff_count = f"{len(diffs)} ({distinct_diffs} distinct)" if distinct_diffs < len(diffs) else str(len(diffs))
    add(f"- Prompts {len(prompts)}, reports {len(reports)}, notes {len(notes)}, diffs {diff_count}, command runs {len(info['runs'])}")
    for d in info["dispatch"]["by_prompt"]:
        which = f"Prompt {d['prompt_number']} dispatch" if d["prompt_number"] is not None else "Dispatch with no prompt number"
        add(f"- {which} [reported]: {d['state']}" + (f", executor {d['executor']}" if d.get("executor") else ""))
    verdict = info.get("latest_verdict")
    if verdict:
        add(f"- Latest verdict [reported]: {verdict['verdict']} by {verdict['reviewer']} at {verdict['at']}" + (f" - {verdict['note']}" if verdict.get("note") else ""))
        add(f"- Verdicts recorded: {verdict.get('count', 1)} (only the latest is shown above; the others are in the Timeline)")
    else:
        add("- Latest verdict: none")
    closure = info.get("closure")
    if closure:
        add(f"- Closure [reported]: {closure['closed_as']}" + (f", commit {closure['commit']}" if closure.get("commit") else "") + (f", CI {closure['ci']}" if closure.get("ci") else "") + (f" (committed {_git_date_to_utc(closure['commit_date'])})" if closure.get("commit_date") else "") + f", recorded by {closure.get('actor') or 'unknown'} at {closure['at']}")
    if info["unknowns"]:
        add("- Unknowns:")
        out.extend(f"  - {u}" for u in info["unknowns"])
    add("")

    add("## Files in the latest diff [observed]")
    if len(diffs) > 1 and diffs[-1]["sha256"] == diffs[-2]["sha256"]:
        add(f"(diff {diffs[-1]['diff_number']} is identical to diff {diffs[-2]['diff_number']})")
    if diffs and diffs[-1].get("stat"):
        add(_fence(diffs[-1]["stat"]))
    elif diffs:
        add("(the diff has no file summary)")
    else:
        add("(no diff recorded)")
    add("")

    if short:
        add("[short packet: the notes, prompts, reports, verification, command runs and diff text are left out; run without --short to get them]")
        return "\n".join(out).rstrip("\n") + "\n"

    add("# Details")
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
    report_events = {int(e["data"].get("report_number") or 0): int(e.get("seq") or 0) for e in events if e.get("type") == "report_imported"}
    for r in reports:
        is_latest = r is reports[-1]
        head = f"### Report {r['report_number']} by {r.get('executor') or 'unknown'} at {r['at']}{_after(_prompt_before(events, report_events.get(int(r['report_number']), 0)))} sha256={r['sha256']}"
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
            add(re.sub(r"(?m)^(#+) ", r"##\1 ", collapse_verification(_read_text(md).rstrip("\n"))))
        else:
            add(f"{verification['verification_id']}: ceiling {verification['mechanical_ceiling']}")
    else:
        add("(none)")
    add("")

    add("## Command runs [observed]")
    if not info["runs"]:
        add("(none)")
    run_seq = {e["data"].get("run_id"): int(e.get("seq") or 0) for e in events if e.get("type") == "command_run"}
    for run in info["runs"]:
        argv = " ".join(run["argv"])
        add(f"- {run['run_id']} exit {run['exit_code']}{' (timed out)' if run['timed_out'] else ''} at {run['at']} by {run.get('actor') or 'unknown'}{_after(_prompt_before(events, run_seq.get(run['run_id'], 0)))}: {argv}")
    add("")

    add("## Diff (latest) [observed]")
    if not diffs:
        add("(none recorded)")
    else:
        d = diffs[-1]
        add(f"{d['filename']}: {d['file_count']} file(s), {d['size']} bytes, from {d['base_commit']} ({d['base_ref']}) at {d['at']} sha256={d['sha256']}")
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
