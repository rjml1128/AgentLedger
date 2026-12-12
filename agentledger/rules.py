"""AL-FEAT-012: the rules store.

Two kinds of entry, kept in an append-only log (``rules.jsonl``) next to the task events:

* a pointer names a file (or a heading in a file, or a folder) that holds standing rules. It stores the place, never a copy of
  the text, plus what the file looked like when it was confirmed (size, hash, commit), so a later change can be flagged;
* a claim is one to three sentences typed by a person, for a rule that exists in no file.

Nothing here decides anything and nothing is rewritten silently: a changed or missing source is reported by ``check``.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import shlex
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from agentledger.snapshot import VERSION, GitError, git
from agentledger.store import StoreError, _utc_now, ensure_store, normalized_sha256

RULES_LOG = "rules.jsonl"
KINDS = ("process", "preference", "syntax", "review", "mistake")
SCOPES = ("project", "orchestrator", "executor", "reviewer", "owner")
STATUSES = ("proposed", "confirmed", "retired", "rejected")
CAP_BYTES = 20 * 1024
MAX_TEXT = 600
MAX_REASON = 400
MAX_TOPIC = 80
MAX_PROPOSALS_PER_RUN = 60
MAX_DIR_FILES = 200
DEFAULT_MAX_AGE_DAYS = 90
DEFAULT_RULE_FILES = ("AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md")
SHARED_NOTICE = "Rule entries are copied into every handoff packet, which may be shared with other tools or people. Never record secrets here."

_SECRET_PATTERNS = (
    ("a password, key or token assignment", re.compile(r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|access[_-]?key)\b\s*[:=]\s*[\"']?[^\s\"',;]{6,}")),
    ("a NAME=long-value assignment", re.compile(r"\b[A-Z][A-Z0-9_]{2,}=[^\s]{16,}")),
    ("a connection string with credentials", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@")),
    ("a private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a well-known token format", re.compile(r"\b(?:ghp_|gho_|ghs_|github_pat_|sk-|xox[baprs]-|AKIA|AIza)[A-Za-z0-9_-]{12,}")),
    ("a JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
)
_KIND_WORDS = (
    ("mistake", ("mistake", "pitfall", "avoid", "lesson")),
    ("review", ("review", "checklist")),
    ("syntax", ("command", "shell", "syntax", "flags")),
    ("preference", ("preference",)),
)
_PATH_TOKEN = re.compile(r"^[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*/?$")
_EXT = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,4}$")
_DOMAINS = re.compile(r"\.(?:com|org|net|io|dev|app|ai)$", re.I)
_VERSION_IN_TEXT = re.compile(r"\b(\d+)\.(\d+)\.(\d+)\b")


# ---------------------------------------------------------------- log


def _log_path(store_dir: Path) -> Path:
    return Path(store_dir) / RULES_LOG


def _read_events(store_dir: Path) -> list[dict[str, Any]]:
    path = _log_path(store_dir)
    if not path.is_file():
        return []
    events = []
    for line in path.read_bytes().decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            events.append(item)
    return events


def _append(store_dir: Path, event: dict[str, Any]) -> None:
    ensure_store(store_dir)
    with open(_log_path(store_dir), "ab") as handle:
        handle.write((json.dumps(event, ensure_ascii=True, sort_keys=True) + "\n").encode("utf-8"))


def list_entries(store_dir: Path) -> list[dict[str, Any]]:
    """Fold the log into one record per id, in id order."""
    entries: dict[str, dict[str, Any]] = {}
    for ev in _read_events(store_dir):
        op, rid = ev.get("op"), ev.get("id")
        if not isinstance(rid, str):
            continue
        if op == "add":
            entry = {k: ev.get(k) for k in ("id", "type", "kind", "scope", "status", "topic", "text", "reason", "path", "heading", "supersedes", "tool_version", "snap")}
            entry.update(by=ev.get("by") or "unknown", at=ev.get("at"), updated_at=ev.get("at"), confirmed_at=ev.get("at") if ev.get("status") == "confirmed" else None)
            entries[rid] = entry
            continue
        entry = entries.get(rid)
        if entry is None:
            continue
        entry["updated_at"] = ev.get("at")
        if op == "confirm":
            entry["status"] = "confirmed"
            entry["confirmed_at"] = ev.get("at")
            entry["confirmed_by"] = ev.get("by")
            for key in ("kind", "scope", "snap"):
                if ev.get(key):
                    entry[key] = ev[key]
        elif op == "reject":
            entry["status"] = "rejected"
        elif op == "retire":
            entry["status"] = "retired"
            entry["retired_reason"] = ev.get("reason")
    return sorted(entries.values(), key=lambda e: e["id"])


def _next_id(store_dir: Path) -> str:
    count = sum(1 for ev in _read_events(store_dir) if ev.get("op") == "add")
    return f"R-{count + 1:03d}"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _topic_key(topic: str) -> str:
    return _norm(topic).casefold()


# ---------------------------------------------------------------- secrets


def find_secret(text: str) -> str | None:
    """Name the kind of secret the text looks like (never the value), or None."""
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            return label
    return None


def _refuse_secrets(**fields: str | None) -> None:
    for name, value in fields.items():
        if value:
            label = find_secret(value)
            if label:
                raise StoreError(f"the {name} looks like {label}; nothing was stored. Describe the rule without the value (name the variable or the place, not its content).")


# ---------------------------------------------------------------- files


def _clean_relative(spec: str) -> str:
    rel = spec.strip().replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or ".." in rel.split("/"):
        raise StoreError(f"{spec!r} is not a path inside the repository (give a relative path such as docs/GUIDE.md)")
    return rel


def split_pointer(spec: str) -> tuple[str, str | None]:
    path, _, heading = spec.partition("#")
    return _clean_relative(path).rstrip("/"), (_norm(heading) or None)


def _headings(text: str) -> list[tuple[int, str, int]]:
    """(level, title, line index) for each Markdown heading outside code fences."""
    found = []
    fence = None
    for number, line in enumerate(text.splitlines()):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            fence = None if fence == marker else (fence or marker)
            continue
        if fence:
            continue
        match = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if match:
            found.append((len(match.group(1)), match.group(2), number))
    return found


def _section(text: str, heading: str) -> str | None:
    lines = text.splitlines()
    heads = _headings(text)
    for index, (level, title, start) in enumerate(heads):
        if _norm(title).casefold() == heading.casefold():
            end = len(lines)
            for later_level, _t, later_start in heads[index + 1:]:
                if later_level <= level:
                    end = later_start
                    break
            return "\n".join(lines[start:end])
    return None


def _decode(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace").lstrip("﻿")


def _commit_label(repo: Path, rel: str) -> str:
    try:
        head = git(["rev-parse", "--short", "HEAD"], cwd=repo).stdout.decode("utf-8", errors="replace").strip()
    except (GitError, OSError):
        return "unknown"
    try:
        dirty = git(["status", "--porcelain", "--", rel], cwd=repo, check=False).stdout.strip()
    except (GitError, OSError):
        dirty = b""
    return f"{head}, with uncommitted changes" if dirty else head


def _dir_files(repo: Path, rel: str) -> dict[str, int]:
    base = Path(repo) / rel
    files: dict[str, int] = {}
    for item in sorted(base.rglob("*")):
        if item.is_file() and ".git" not in item.relative_to(repo).parts:
            files[item.relative_to(repo).as_posix()] = item.stat().st_size
            if len(files) >= MAX_DIR_FILES:
                break
    return files


def snapshot_pointer(repo: Path, rel: str, heading: str | None) -> dict[str, Any]:
    """What the pointed-to file, section or folder looks like now."""
    target = Path(repo) / rel
    if target.is_dir():
        files = _dir_files(repo, rel)
        joined = "\n".join(f"{name} {size}" for name, size in files.items())
        return {"dir": True, "files": files, "sha256": hashlib.sha256(joined.encode("utf-8")).hexdigest(), "commit": _commit_label(Path(repo), rel)}
    if not target.is_file():
        raise StoreError(f"{rel} was not found in the repository folder; nothing was stored")
    raw = target.read_bytes()
    snap: dict[str, Any] = {"dir": False, "size": len(raw), "sha256": normalized_sha256(raw), "lines": len(raw.splitlines()), "commit": _commit_label(Path(repo), rel)}
    if heading:
        section = _section(_decode(raw), heading)
        if section is None:
            raise StoreError(f"the heading {heading!r} was not found in {rel}; nothing was stored")
        snap["section_sha256"] = normalized_sha256(section.encode("utf-8"))
        snap["section_lines"] = len(section.splitlines())
    return snap


def _human_size(size: int) -> str:
    return f"{size / 1024:.0f} KB" if size >= 1024 else f"{size} bytes"


def _label(entry: dict[str, Any]) -> str:
    return entry["path"] + (f"#{entry['heading']}" if entry.get("heading") else "")


def _guess_kind(heading: str) -> str:
    lowered = heading.casefold()
    for kind, words in _KIND_WORDS:
        if any(w in lowered for w in words):
            return kind
    return "process"


def _guess_scope(path: str) -> str:
    name = path.casefold()
    if "agents" in name or "claude.md" in name:
        return "executor" if "orchestrator" not in name else "orchestrator"
    if "planner" in name or "orchestrator" in name:
        return "orchestrator"
    return "project"


def _version_in(heading: str) -> str | None:
    match = _VERSION_IN_TEXT.search(heading)
    return ".".join(match.groups()) if match else None


def _version_tuple(text: str | None) -> tuple[int, ...] | None:
    if not text:
        return None
    match = _VERSION_IN_TEXT.search(text)
    return tuple(int(x) for x in match.groups()) if match else None


# ---------------------------------------------------------------- writing


def _check_choice(value: str, allowed: tuple[str, ...], name: str) -> str:
    if value not in allowed:
        raise StoreError(f"--{name} must be one of: {', '.join(allowed)}")
    return value


def _claim_bytes(entries: list[dict[str, Any]]) -> int:
    return sum(len((e.get("text") or "").encode("utf-8")) + len((e.get("reason") or "").encode("utf-8")) + len((e.get("topic") or "").encode("utf-8"))
               for e in entries if e["type"] == "claim" and e["status"] in ("confirmed", "proposed"))


def add_claim(
    store_dir: Path, *, kind: str, scope: str, topic: str, text: str, reason: str | None = None, actor: str = "unknown",
    proposed: bool = False, supersedes: str | None = None, tool_version: str | None = None, now: str | None = None,
) -> dict[str, Any]:
    kind = _check_choice(kind, KINDS, "kind")
    scope = _check_choice(scope, SCOPES, "scope")
    topic, text, reason = _norm(topic or ""), _norm(text or ""), _norm(reason or "")
    if not topic or not text:
        raise StoreError("a claim needs --topic (a few words that name it) and --text (one to three sentences); nothing was stored")
    if len(topic) > MAX_TOPIC or len(text) > MAX_TEXT or len(reason) > MAX_REASON:
        raise StoreError(f"topic at most {MAX_TOPIC}, text at most {MAX_TEXT}, reason at most {MAX_REASON} characters; nothing was stored")
    _refuse_secrets(topic=topic, text=text, reason=reason)
    entries = list_entries(store_dir)
    live = [e for e in entries if e["status"] in ("confirmed", "proposed")]
    replaced = [e for e in live if e["type"] == "claim" and e["scope"] == scope and _topic_key(e["topic"] or "") == _topic_key(topic)]
    if supersedes:
        target = next((e for e in entries if e["id"] == supersedes), None)
        if target is None:
            raise StoreError(f"no entry {supersedes}")
        if target not in replaced:
            replaced.append(target)
    kept = [e for e in live if e not in replaced]
    added_bytes = len(text.encode("utf-8")) + len(reason.encode("utf-8")) + len(topic.encode("utf-8"))
    if _claim_bytes(kept) + added_bytes > CAP_BYTES:
        raise StoreError(f"the claims would exceed {CAP_BYTES // 1024} KB; retire an old claim first (rules retire ID --reason TEXT). Nothing was stored")
    at = now or _utc_now()
    rid = _next_id(store_dir)
    _append(store_dir, {
        "op": "add", "id": rid, "type": "claim", "kind": kind, "scope": scope, "status": "proposed" if proposed else "confirmed",
        "topic": topic, "text": text, "reason": reason or None, "by": actor, "at": at,
        "supersedes": [e["id"] for e in replaced] or None, "tool_version": (tool_version or VERSION) if kind == "syntax" else None,
    })
    if not proposed:
        for old in replaced:
            _append(store_dir, {"op": "retire", "id": old["id"], "reason": f"replaced by {rid}", "by": actor, "at": at})
    return {"id": rid, "replaced": [e["id"] for e in replaced], "has_reason": bool(reason), "status": "proposed" if proposed else "confirmed"}


def add_pointer(store_dir: Path, repo: Path, *, spec: str, kind: str, scope: str, actor: str = "unknown", now: str | None = None) -> dict[str, Any]:
    kind = _check_choice(kind, KINDS, "kind")
    scope = _check_choice(scope, SCOPES, "scope")
    rel, heading = split_pointer(spec)
    snap = snapshot_pointer(repo, rel, heading)
    if any(e["type"] == "pointer" and e["status"] in ("confirmed", "proposed") and e["path"] == rel and (e.get("heading") or None) == heading for e in list_entries(store_dir)):
        raise StoreError(f"{spec} is already recorded; nothing was stored")
    rid = _next_id(store_dir)
    _append(store_dir, {"op": "add", "id": rid, "type": "pointer", "kind": kind, "scope": scope, "status": "confirmed", "path": rel, "heading": heading,
                        "by": actor, "at": now or _utc_now(), "snap": snap, "tool_version": _version_in(heading or "") if kind == "syntax" else None})
    return {"id": rid, "snap": snap}


def propose(store_dir: Path, repo: Path, files: list[str] | None, *, actor: str = "unknown", now: str | None = None) -> dict[str, Any]:
    """One proposed pointer per heading of each rules file. The tool only splits; it does not understand the text."""
    repo = Path(repo)
    names = [_clean_relative(f).rstrip("/") for f in files] if files else []
    if not names:
        names = [n for n in DEFAULT_RULE_FILES if (repo / n).is_file()]
        docs = repo / "docs"
        if docs.is_dir():
            names += sorted(p.relative_to(repo).as_posix() for p in docs.rglob("*") if p.is_file() and p.suffix.lower() == ".md" and "guide" in p.name.casefold())
    if not names:
        raise StoreError("no rules file found (looked for AGENTS.md, CLAUDE.md, CONTRIBUTING.md and docs/**/*GUIDE*.md); name the files: rules propose FILE ...")
    known = {(e["path"], e.get("heading") or None) for e in list_entries(store_dir) if e["type"] == "pointer"}
    created: list[dict[str, Any]] = []
    skipped = 0
    missing: list[str] = []
    at = now or _utc_now()
    for rel in names:
        target = repo / rel
        if not target.is_file():
            missing.append(rel)
            continue
        raw = target.read_bytes()
        text = _decode(raw)
        heads = _headings(text)
        level = 2 if any(h[0] == 2 for h in heads) else (1 if any(h[0] == 1 for h in heads) else None)
        titles = [h[1] for h in heads if h[0] == level] if level else [None]
        for title in titles:
            key = (rel, title)
            if key in known:
                skipped += 1
                continue
            if len(created) >= MAX_PROPOSALS_PER_RUN:
                break
            rid = _next_id(store_dir)
            kind = _guess_kind(title or Path(rel).name)
            _append(store_dir, {"op": "add", "id": rid, "type": "pointer", "kind": kind, "scope": _guess_scope(rel), "status": "proposed",
                                "path": rel, "heading": title, "by": actor, "at": at, "tool_version": _version_in(title or "") if kind == "syntax" else None})
            known.add(key)
            created.append({"id": rid, "label": rel + (f"#{title}" if title else ""), "kind": kind})
    return {"created": created, "skipped_known": skipped, "missing": missing, "capped": len(created) >= MAX_PROPOSALS_PER_RUN}


def change_status(
    store_dir: Path, repo: Path | None, ids: list[str], action: str, *, actor: str = "unknown", reason: str | None = None,
    kind: str | None = None, scope: str | None = None, all_proposed: bool = False, now: str | None = None,
) -> list[str]:
    if kind:
        _check_choice(kind, KINDS, "kind")
    if scope:
        _check_choice(scope, SCOPES, "scope")
    entries = {e["id"]: e for e in list_entries(store_dir)}
    if all_proposed:
        ids = [i for i, e in entries.items() if e["status"] == "proposed"]
        if not ids:
            raise StoreError("no proposed entries")
    if not ids:
        raise StoreError("give at least one entry id (for example R-001)")
    for rid in ids:
        if rid not in entries:
            raise StoreError(f"no entry {rid}; nothing was changed")
        if action == "confirm" and entries[rid]["status"] != "proposed":
            raise StoreError(f"{rid} is {entries[rid]['status']}, not proposed; nothing was changed")
        if action == "reject" and entries[rid]["status"] != "proposed":
            raise StoreError(f"{rid} is {entries[rid]['status']}, not proposed; nothing was changed")
        if action == "retire" and entries[rid]["status"] not in ("confirmed", "proposed"):
            raise StoreError(f"{rid} is already {entries[rid]['status']}; nothing was changed")
    if action == "retire" and not (reason and reason.strip()):
        raise StoreError("rules retire needs --reason TEXT; nothing was changed")
    at = now or _utc_now()
    snaps: dict[str, dict[str, Any]] = {}
    if action == "confirm":
        for rid in ids:
            e = entries[rid]
            if e["type"] == "pointer":
                if repo is None:
                    raise StoreError("a repository is needed to confirm a pointer")
                snaps[rid] = snapshot_pointer(Path(repo), e["path"], e.get("heading"))
    for rid in ids:
        event: dict[str, Any] = {"op": action, "id": rid, "by": actor, "at": at}
        if action == "confirm":
            if rid in snaps:
                event["snap"] = snaps[rid]
            if kind:
                event["kind"] = kind
            if scope:
                event["scope"] = scope
        if action == "retire":
            event["reason"] = _norm(reason or "")
        _append(store_dir, event)
    return ids


# ---------------------------------------------------------------- reading


def filter_entries(entries: list[dict[str, Any]], *, status: str | None = "confirmed", kind: str | None = None, scope: str | None = None, since: str | None = None) -> list[dict[str, Any]]:
    out = []
    since_dt = _parse_date(since) if since else None
    for e in entries:
        if status and e["status"] != status:
            continue
        if kind and e["kind"] != kind:
            continue
        if scope and e["scope"] != scope:
            continue
        if since_dt and (_parse_iso(e.get("updated_at")) or datetime.min.replace(tzinfo=timezone.utc)) < since_dt:
            continue
        out.append(e)
    return out


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _parse_date(text: str) -> datetime:
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise StoreError("--since must be a date like 2026-12-11") from exc


def _day(value: str | None) -> str:
    return (value or "")[:10] or "unknown date"


def entry_line(e: dict[str, Any]) -> str:
    head = f"[{e['id']}] {e['kind']}, scope {e['scope']}, {e['status']}"
    if e["type"] == "pointer":
        snap = e.get("snap") or {}
        where = f"{_label(e)}"
        if snap.get("dir"):
            detail = f"folder, {len(snap.get('files') or {})} files, recorded at {snap.get('commit', 'unknown')}"
        elif snap:
            detail = f"file {_human_size(snap['size'])}, recorded at {snap.get('commit', 'unknown')}"
        else:
            detail = "not confirmed yet, so not recorded at any commit"
        return f"{head}: pointer {where} ({detail}) - added by {e['by']} on {_day(e.get('at'))}"
    reason = f" Reason: {e['reason']}" if e.get("reason") else " (no reason recorded)"
    version = f" [written for AgentLedger {e['tool_version']}]" if e.get("tool_version") else ""
    return f"{head}: claim \"{e['topic']}\": {e['text']}{reason}{version} - recorded by {e['by']} on {_day(e.get('at'))}"


def export_text(store_dir: Path) -> str:
    confirmed = filter_entries(list_entries(store_dir), status="confirmed")
    lines = ["# AgentLedger rules export", "", f"Confirmed entries: {len(confirmed)}. Written by AgentLedger {VERSION}.", ""]
    lines += [entry_line(e) for e in confirmed] or ["(no confirmed entries)"]
    body = "\n".join(lines) + "\n"
    return body + f"\nsha256 of the text above (UTF-8, LF line endings): {hashlib.sha256(body.encode('utf-8')).hexdigest()}\n"


# ---------------------------------------------------------------- check


def _backticked(text: str) -> list[str]:
    return [t.strip() for t in re.findall(r"`([^`\n]+)`", text)]


def _command_problem(token: str) -> str | None:
    words = token.split()
    if words[:3] == ["python", "-m", "agentledger"]:
        argv = words[3:]
    elif words and words[0] == "agentledger":
        argv = words[1:]
    else:
        return None
    if not argv or any(re.match(r"^[A-Z][A-Z0-9_]+$", w) or "..." in w for w in argv):
        return None
    try:
        argv = shlex.split(" ".join(argv))
    except ValueError:
        return None
    from agentledger.cli import _build_parser

    try:
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            _build_parser().parse_args(argv)
    except SystemExit as exc:
        if exc.code not in (0, None):
            return "does not parse with this version of the tool"
    return None


def _path_problem(repo: Path, token: str) -> bool:
    if "://" in token or token.startswith(("-", "$", "%", "~", "/", ".")) or "*" in token or "<" in token or "=" in token or _DOMAINS.search(token):
        return False
    if not _PATH_TOKEN.match(token):
        return False
    if "/" not in token and not _EXT.search(token):
        return False
    return not (Path(repo) / token).exists()


def check(store_dir: Path, repo: Path | None, *, max_age_days: int = DEFAULT_MAX_AGE_DAYS, now: datetime | None = None) -> dict[str, Any]:
    """Report problems with the recorded rules. Only reports: nothing is changed and nothing is blocked."""
    flags: list[dict[str, str]] = []
    attach: list[str] = []
    now = now or datetime.now(timezone.utc)
    entries = filter_entries(list_entries(store_dir), status="confirmed")
    installed = _version_tuple(VERSION)

    def flag(entry: dict[str, Any], code: str, message: str) -> None:
        flags.append({"id": entry["id"], "code": code, "message": message})

    seen_claims: dict[tuple[str, str], str] = {}
    for e in entries:
        if e["type"] == "pointer":
            if repo is None:
                continue
            recorded = e.get("snap") or {}
            target = Path(repo) / e["path"]
            label = _label(e)
            if not target.exists():
                flag(e, "missing", f"{label}: the file or folder is missing from the repository folder")
                continue
            if target.is_dir():
                now_files = _dir_files(Path(repo), e["path"])
                old_files = recorded.get("files") or {}
                if not now_files:
                    flag(e, "empty", f"{label}: the folder is empty")
                for name in sorted(set(now_files) - set(old_files)):
                    flag(e, "new_file", f"{label}: new file since recorded: {name}")
                for name in sorted(set(old_files) - set(now_files)):
                    flag(e, "removed_file", f"{label}: file gone since recorded: {name}")
                for name in sorted(set(now_files) & set(old_files)):
                    if now_files[name] != old_files[name]:
                        flag(e, "changed", f"{label}: {name} changed size since recorded ({old_files[name]} -> {now_files[name]} bytes)")
                attach += list(now_files)
                for name in list(now_files)[:40]:
                    _scan_file(Path(repo) / name, name, e, flags)
                continue
            raw = target.read_bytes()
            if not raw.strip():
                flag(e, "empty", f"{label}: the file is empty")
                continue
            attach.append(e["path"])
            if e.get("heading"):
                section = _section(_decode(raw), e["heading"])
                if section is None:
                    flag(e, "heading_gone", f"{label}: the heading is no longer in the file (renamed? then record the new heading with rules add --pointer)")
                elif recorded.get("section_sha256") and normalized_sha256(section.encode("utf-8")) != recorded["section_sha256"]:
                    flag(e, "changed", f"{label}: the section changed since it was recorded at {recorded.get('commit', 'unknown')} ({recorded.get('section_lines', '?')} lines then, {len(section.splitlines())} now)")
            elif recorded.get("sha256") and normalized_sha256(raw) != recorded["sha256"]:
                flag(e, "changed", f"{label}: the file changed since it was recorded at {recorded.get('commit', 'unknown')} (size {recorded.get('size', '?')} -> {len(raw)} bytes)")
            _scan_file(target, e["path"], e, flags)
            wrote = _version_tuple(e.get("tool_version"))
            if e["kind"] == "syntax" and wrote and installed and wrote < installed:
                flag(e, "old_syntax", f"{label}: written for AgentLedger {e['tool_version']}, installed is {VERSION}; check its commands against `python -m agentledger COMMAND --help`")
            continue
        label = f"claim \"{e['topic']}\""
        key = (e["scope"], _topic_key(e["topic"] or ""))
        if key in seen_claims:
            flag(e, "duplicate", f"{label}: same topic and scope as {seen_claims[key]}")
        seen_claims[key] = e["id"]
        if max_age_days and max_age_days > 0:
            when = _parse_iso(e.get("confirmed_at") or e.get("at"))
            if when and now - when > timedelta(days=max_age_days):
                flag(e, "old_claim", f"{label}: recorded {_day(e.get('at'))}, more than {max_age_days} days ago; confirm it still holds (record it again with the same topic to replace it)")
        secret = find_secret(f"{e['topic']} {e['text']} {e.get('reason') or ''}")
        if secret:
            flag(e, "secret", f"{label}: looks like {secret}; retire it")
        wrote = _version_tuple(e.get("tool_version"))
        if e["kind"] == "syntax" and wrote and installed and wrote < installed:
            flag(e, "old_syntax", f"{label}: written for AgentLedger {e['tool_version']}, installed is {VERSION}; check it against `python -m agentledger COMMAND --help`")
        if repo is not None:
            for token in _backticked(f"{e['text']} {e.get('reason') or ''}"):
                if _path_problem(Path(repo), token):
                    flag(e, "missing_path", f"{label}: names `{token}`, which is not in the repository folder")
                problem = _command_problem(token)
                if problem:
                    flag(e, "bad_command", f"{label}: the command `{token}` {problem}")
    return {"flags": flags, "attach": sorted(dict.fromkeys(attach))}


def _scan_file(path: Path, name: str, entry: dict[str, Any], flags: list[dict[str, str]]) -> None:
    try:
        text = _decode(path.read_bytes())
    except OSError:
        return
    for number, line in enumerate(text.splitlines(), 1):
        label = find_secret(line)
        if label:
            flags.append({"id": entry["id"], "code": "secret", "message": f"{name} line {number} looks like {label} (value not shown)"})
            return


# ---------------------------------------------------------------- packet


def packet_lines(store_dir: Path, repo: str | Path | None) -> list[str]:
    entries = list_entries(store_dir)
    confirmed = filter_entries(entries, status="confirmed")
    proposed = filter_entries(entries, status="proposed")
    if not confirmed and not proposed:
        return []
    lines: list[str] = []
    claims = [e for e in confirmed if e["type"] == "claim"]
    pointers = [e for e in confirmed if e["type"] == "pointer"]
    if claims:
        lines.append("- Rules recorded as claims (full text, because no file holds these words; who recorded each and when):")
        for e in claims:
            reason = f" Reason: {e['reason']}" if e.get("reason") else ""
            lines.append(f"  - [{e['id']}] {e['kind']}, for {e['scope']}: {e['text']}{reason} (recorded by {e['by']} on {_day(e.get('at'))})")
    if pointers:
        lines.append("- Rule files, as an index (one line per file: size, the commit it was recorded at, and the parts recorded by kind; the text is in the files, which the owner has):")
        by_path: dict[str, list[dict[str, Any]]] = {}
        for e in pointers:
            by_path.setdefault(e["path"], []).append(e)
        for path, group in by_path.items():
            snap = group[-1].get("snap") or {}
            size = f"{len(snap.get('files') or {})} files" if snap.get("dir") else _human_size(snap.get("size", 0))
            parts = []
            for kind in KINDS:
                names = [e.get("heading") or "whole file" for e in group if e["kind"] == kind]
                if names:
                    parts.append(f"{kind}: {', '.join(names)}")
            lines.append(f"  - {path} ({size}, recorded at {snap.get('commit', 'unknown')} on {_day(group[-1].get('confirmed_at'))}) - " + "; ".join(parts))
        lines.append("- Ask the owner for those files before you continue. If the copy you are given is another version than the commit shown, say so.")
    if proposed:
        lines.append(f"- {len(proposed)} proposed rule entries are NOT rules yet (nobody confirmed them): {', '.join(e['id'] for e in proposed[:10])}{' ...' if len(proposed) > 10 else ''}.")
    if repo is not None:
        try:
            result = check(store_dir, Path(repo))
        except (StoreError, OSError):
            result = None
        if result is not None:
            count = len(result["flags"])
            lines.append(f"- rules check: {count} flag{'s' if count != 1 else ''}." + (" Run `python -m agentledger rules check` to see them; a flagged rule may be out of date." if count else ""))
    return lines


def has_confirmed(store_dir: Path) -> bool:
    return bool(filter_entries(list_entries(store_dir), status="confirmed"))


def pointer_paths(store_dir: Path) -> list[str]:
    return sorted({e["path"] for e in filter_entries(list_entries(store_dir), status="confirmed") if e["type"] == "pointer"})
