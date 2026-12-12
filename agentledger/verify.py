"""Mechanical verification of executor reports against workspace snapshots.

Compares claimed file changes from an imported report against baseline and end
workspace snapshots (and read-only ``git diff`` when HEAD moved). Uses
``content_hashes`` when available to resolve pre-existing dirty files. Issues
no verdict; computes ``mechanical_ceiling`` only.
"""
from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path
from typing import Any

from agentledger.runs import workspace_digest
from agentledger.snapshot import git
from agentledger.store import (
    StoreError,
    _append_event,
    _next_numbered_path,
    _task_lock,
    _read_json,
    _task_dir,
    _utc_now,
    _write_atomic_bytes,
    _write_atomic_json,
    decode_report_bytes,
    ensure_store,
)

_ACTION_LINE_RE = re.compile(
    r"^(?:[-*]\s+)?(created|modified|deleted|renamed|added|removed|moved|updated|changed|edited)\s*:\s*(.+?)\s*$",
    re.IGNORECASE,
)
_ACTION_ALIASES = {"added": "created", "removed": "deleted", "moved": "renamed", "updated": "modified", "changed": "modified", "edited": "modified"}
_BARE_BULLET_RE = re.compile(r"^[-*]\s+(.+?)\s*$")
_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
_TRAILING_NOTE_RE = re.compile(r"\s*\([^)]*\)\s*$")

_FILES_HEADING_RE = re.compile(
    r"^(?:files?\s+(?:changed|created|modified)(?:\s*/\s*(?:changed|created|modified))*|(?:created|modified)\s+files?)$",
    re.IGNORECASE,
)
_PLAIN_SECTION_RE = re.compile(
    r"^(?:start\s+state|commands?\s+run|tests?|deviations?|not\s+verified(?:\s*/\s*not\s+done)?|"
    r"not\s+done|unfinished\s+work|open\s+risks?|confirmation|files?\s+changed|files?\s+created)$",
    re.IGNORECASE,
)


def normalize_rel_path(path: str) -> str:
    """Normalize ``\\`` to ``/`` and strip leading ``./``."""
    norm = path.strip().strip("`").replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _is_external_path(raw: str) -> bool:
    s = raw.strip().strip("`")
    if not s:
        return False
    if s.startswith("/") or s.startswith("\\\\") or _DRIVE_RE.match(s):
        return True
    if "%" in s or "$env:" in s.lower():
        return True
    return False


def _strip_trailing_note(text: str) -> str:
    """Drop a closing "(note)" and any full stop, comma or semicolon around it: "path (why)." names the path."""
    text = text.strip().rstrip(".,;").rstrip()
    text = _TRAILING_NOTE_RE.sub("", text).strip()
    return text.rstrip(".,;").rstrip()


def _path_key(path: str) -> str:
    norm = normalize_rel_path(path)
    return norm.lower() if os.name == "nt" else norm


def scope_matches(entry: str, path: str) -> bool:
    """Return True if *entry* covers *path* (exact, directory prefix, or fnmatch)."""
    norm_entry = normalize_rel_path(entry).rstrip("/")
    norm_path = normalize_rel_path(path)
    if not norm_entry:
        return False
    if os.name == "nt":
        e_cmp = norm_entry.lower()
        p_cmp = norm_path.lower()
    else:
        e_cmp = norm_entry
        p_cmp = norm_path
    if p_cmp == e_cmp or p_cmp.startswith(e_cmp + "/"):
        return True
    return fnmatch.fnmatchcase(p_cmp, e_cmp)


def _normalize_heading_candidate(line: str) -> tuple[bool, str]:
    """Return (is_hash_heading, normalized_heading_text)."""
    s = line.strip()
    is_hash = s.startswith("#")
    s = s.lstrip("#").strip()
    s = re.sub(r"^\d+[.)]\s*", "", s)
    s = s.strip("*_`").strip()
    if s.endswith(":"):
        s = s[:-1].strip("*_`").strip()
    return is_hash, s


def _classify_heading(line: str) -> str | None:
    """Return normalized heading name if *line* is a section heading, else None."""
    stripped = line.strip()
    if not stripped:
        return None
    is_hash, candidate = _normalize_heading_candidate(stripped)
    if is_hash:
        return candidate or None
    if len(candidate) > 60:
        return None
    # Plain line: must not have ':' followed by a path/value (trailing ':' already stripped).
    if re.search(r":\s*\S", stripped):
        return None
    if _FILES_HEADING_RE.match(candidate) or _PLAIN_SECTION_RE.match(candidate):
        return candidate
    return None


def _is_files_heading(heading: str) -> bool:
    return bool(_FILES_HEADING_RE.match(heading.strip()))


_TABLE_SEPARATOR_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")
_RULE_RE = re.compile(r"^(?:-{3,}|\*{3,}|_{3,})$")
_FENCE_RE = re.compile(r"^(```|~~~)")


def _claim_units(body: list[str]) -> list[str]:
    """Turn the lines of a report section (other than Files) into the statements that count as unverified claims.

    A markdown table is one statement (not one per row) and so is a fenced code block; table separator lines, rules,
    fences, labels that end with a colon and plain "none" lines are not statements. A line, row or code line that
    cites a run id always stays on its own, because the cited run is checked separately.
    """
    units: list[str] = []
    i, n = 0, len(body)
    while i < n:
        s = body[i].strip()
        if not s:
            i += 1
            continue
        if _FENCE_RE.match(s):
            j, block = i + 1, []
            while j < n and not _FENCE_RE.match(body[j].strip()):
                if body[j].strip():
                    block.append(body[j].strip())
                j += 1
            i = j + 1
            units.extend(b for b in block if _RUN_ID_RE.search(b))
            rest = [b for b in block if not _RUN_ID_RE.search(b)]
            if rest:
                units.append(f"(code block, {len(rest)} line(s)) {rest[0]}")
            continue
        if s.startswith("|"):
            j, rows = i, []
            while j < n and body[j].strip().startswith("|"):
                rows.append(body[j].strip())
                j += 1
            i = j
            header = rows[0] if len(rows) > 1 and _TABLE_SEPARATOR_RE.match(rows[1]) else None
            data = [r for r in (rows[2:] if header else rows) if not _TABLE_SEPARATOR_RE.match(r)]
            units.extend(r for r in data if _RUN_ID_RE.search(r))
            rest = [r for r in data if not _RUN_ID_RE.search(r)]
            if rest:
                units.append(f"(table, {len(rest)} row(s)) {header if header else rest[0]}")
            continue
        i += 1
        if _RULE_RE.match(s):
            continue
        if not _RUN_ID_RE.search(s):
            text = re.sub(r"^[-*+]\s+", "", s).strip()
            if text.endswith(":") or text.strip("`*_ .").casefold() in _NOTHING_CLAIMED:
                continue
        units.append(s)
    return units


def parse_report(text: str) -> dict[str, Any]:
    """Parse the Files section and collect unverified non-file claims."""
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    current_body: list[str] = []

    for line in lines:
        heading = _classify_heading(line)
        if heading is not None:
            if current_heading is not None:
                sections.append((current_heading, current_body))
            current_heading = heading
            current_body = []
        elif current_heading is not None:
            current_body.append(line)
    if current_heading is not None:
        sections.append((current_heading, current_body))

    files_body: list[str] | None = None
    unverified_claims: list[dict[str, str]] = []

    for heading, body in sections:
        if _is_files_heading(heading):
            if files_body is None:
                files_body = body
            continue
        for stripped in _claim_units(body):
            unverified_claims.append({
                "section": heading,
                "claim": stripped,
                "status": "unverified: no captured evidence",
                "provenance": "reported",
            })

    headings = [h for h, _ in sections]
    if files_body is None:
        return {
            "claims_parsed": False,
            "claimed_files": [],
            "external_paths": [],
            "unverified_claims": unverified_claims,
            "headings": headings,
            "skipped_file_lines": [],
        }

    claimed_files: list[dict[str, str]] = []
    external_paths: list[str] = []
    skipped_file_lines: list[str] = []

    for raw_line in files_body:
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("(") or stripped.lower().startswith("note:") or stripped.lower().startswith("note "):
            continue

        if stripped.lower().startswith("external") and ":" in stripped:
            _, _, rhs = stripped.partition(":")
            for part in rhs.split(","):
                item = part.strip().strip("`")
                if item:
                    external_paths.append(item)
            continue

        m_act = _ACTION_LINE_RE.match(stripped)
        if m_act:
            action = m_act.group(1).lower()
            action = _ACTION_ALIASES.get(action, action)
            rhs = _strip_trailing_note(m_act.group(2))
            if action == "renamed" and ("=>" in rhs or "->" in rhs):
                sep = "=>" if "=>" in rhs else "->"
                old_p, new_p = [x.strip() for x in rhs.split(sep, 1)]
                if _is_external_path(old_p) or _is_external_path(new_p):
                    external_paths.append(rhs)
                else:
                    claimed_files.append({
                        "action": "renamed",
                        "path": normalize_rel_path(new_p),
                        "orig_path": normalize_rel_path(old_p),
                    })
            else:
                if _is_external_path(rhs):
                    external_paths.append(rhs.strip("`"))
                elif rhs:
                    claimed_files.append({
                        "action": action,
                        "path": normalize_rel_path(rhs),
                    })
            continue

        m_bul = _BARE_BULLET_RE.match(stripped)
        if m_bul:
            rhs = _strip_trailing_note(m_bul.group(1))
            if _is_external_path(rhs):
                external_paths.append(rhs.strip("`"))
            elif rhs and " " not in rhs.strip("`"):
                claimed_files.append({
                    "action": "modified",
                    "path": normalize_rel_path(rhs),
                })
            else:
                skipped_file_lines.append(stripped)
        else:
            skipped_file_lines.append(stripped)

    return {
        "claims_parsed": True,
        "claimed_files": claimed_files,
        "external_paths": external_paths,
        "unverified_claims": unverified_claims,
        "headings": headings,
        "skipped_file_lines": skipped_file_lines,
    }


FILES_SECTION_HELP = (
    'Use a heading named "Files changed" (or "Files created" / "Files modified") and one line per file: '
    "'- modified: path' (also updated, changed, edited), '- created: path' (also added), '- deleted: path' (also removed) "
    "or '- renamed: old => new' (also moved); "
    "a note goes in parentheses at the end of the line, not after a colon."
)


def _is_known_heading(heading: str) -> bool:
    h = heading.strip()
    return bool(
        _FILES_HEADING_RE.match(h)
        or _PLAIN_SECTION_RE.match(h)
        or _COMMAND_SECTION_RE.match(h)
        or re.match(r"^(executor\s+)?report\b|^summary\b|^notes?\b", h, re.IGNORECASE)
    )


def _uncited_line_details(text: str, claims: list[str]) -> list[dict[str, Any]]:
    """Where each uncited command line is (1-based line numbers) and whether a run id sits alone on the line after it."""
    lines = text.splitlines()
    details: list[dict[str, Any]] = []
    for claim in dict.fromkeys(claims):
        numbers = [i + 1 for i, line in enumerate(lines) if line.strip() == claim]
        next_line = False
        for number in numbers:
            nxt = next((ln.strip() for ln in lines[number:] if ln.strip()), "")
            if re.match(r"^[-*+]?\s*\[run-\d{4,}\]", nxt):
                next_line = True
        details.append({"claim": claim, "lines": numbers, "run_id_on_next_line": next_line})
    return details


def check_report_text(text: str) -> dict[str, Any]:
    """Dry run of the report parser, for ``report check``: what was found, what was ignored, what to fix."""
    parsed = parse_report(text)
    run_ids = sorted(set(_RUN_ID_RE.findall(text)))
    uncited = [c["claim"] for c in parsed["unverified_claims"] if not _RUN_ID_RE.search(c["claim"]) and _is_unrecorded_command_claim(c)]
    problems: list[str] = []
    if not parsed["claims_parsed"]:
        problems.append("no Files section was found, so every changed file would count as unreported and the ceiling would be unable_to_verify. " + FILES_SECTION_HELP)
    if parsed["skipped_file_lines"]:
        problems.append(
            f"{len(parsed['skipped_file_lines'])} line(s) in the Files section were not understood and would be ignored. " + FILES_SECTION_HELP
        )
    uncited_lines = _uncited_line_details(text, uncited)
    if uncited:
        problems.append(
            f"{len(uncited)} command or test line(s) cite no run id; run the command with `agentledger run` and end the line with [run-NNNN]"
        )
    if any(item["run_id_on_next_line"] for item in uncited_lines):
        problems.append("a run id stands alone on the line after its command; put the run id at the end of the same line as the command")
    odd = [f["path"] for f in parsed["claimed_files"] if " (" in f["path"] or f["path"].endswith(("(", ")", ".", ",", ";"))]
    if odd:
        problems.append(
            f"{len(odd)} file path(s) look like they include a note or punctuation ({odd[0]}); "
            "end the line with the path, or with a note in parentheses, and no other text"
        )
    unrecognised = [h for h in parsed["headings"] if not _is_known_heading(h)]
    return {
        "headings": parsed["headings"],
        "files_section_found": parsed["claims_parsed"],
        "claimed_files": parsed["claimed_files"],
        "external_paths": parsed["external_paths"],
        "skipped_file_lines": parsed["skipped_file_lines"],
        "run_ids": run_ids,
        "uncited_command_claims": uncited,
        "uncited_command_lines": uncited_lines,
        "unrecognised_headings": unrecognised,
        "problems": problems,
    }


def _extract_dirty_paths(snapshot: dict[str, Any]) -> dict[str, str]:
    """Return mapping of normalized path key -> normalized path from ``current_worktree.changes``."""
    changes = snapshot.get("current_worktree", {}).get("changes", [])
    result: dict[str, str] = {}
    for item in changes:
        p = item.get("path")
        if p:
            norm = normalize_rel_path(p)
            result[_path_key(norm)] = norm
    return result


def _extract_content_hashes(snapshot: dict[str, Any]) -> dict[str, str]:
    """Return mapping of normalized path key -> sha256 hex for hashed entries."""
    raw = snapshot.get("current_worktree", {}).get("content_hashes") or {}
    out: dict[str, str] = {}
    for p, entry in raw.items():
        if isinstance(entry, dict) and isinstance(entry.get("sha256"), str):
            out[_path_key(p)] = entry["sha256"]
    return out


_RUN_ID_RE = re.compile(r"\[(run-\d{4,})\]")
_CLAIM_EXIT_RE = re.compile(r"\bexit(?:\s*code)?\s*[:=]?\s*(-?\d+)", re.IGNORECASE)
_SUCCESS_WORD_RE = re.compile(r"\b(ok|pass|passed|passing|success|successful|succeeded)\b", re.IGNORECASE)
_COMMAND_BOUNDARY = " =-:(,;"
# AL-FIX-002: report sections whose lines claim that a command, test or check was run.
_COMMAND_SECTION_RE = re.compile(r"^(commands?(\s+run)?|tests?|test\s+results?|checks?|validation|verification)\b", re.IGNORECASE)
_NOTHING_CLAIMED = {"none", "n/a", "na", "nothing", "no tests", "no commands", "not run", "not applicable"}


def _is_unrecorded_command_claim(claim: dict[str, Any]) -> bool:
    """A line in a Commands or Tests section that cites no recorded run and is not a plain "none"."""
    if not _COMMAND_SECTION_RE.match(str(claim.get("section", "")).strip()):
        return False
    text = re.sub(r"^[-*+]\s+", "", str(claim.get("claim", "")).strip()).strip("`*_ .").casefold()
    return bool(text) and text not in _NOTHING_CLAIMED


def _command_variants(argv: list[str]) -> list[str]:
    """Spellings of a recorded command that a report may use (full program path or bare program name)."""
    if not argv:
        return []
    program = argv[0].replace("\\", "/").rsplit("/", 1)[-1]
    variants = [" ".join(argv), " ".join([program, *argv[1:]])]
    if program.lower().endswith(".exe"):
        variants.append(" ".join([program[:-4], *argv[1:]]))
    return [" ".join(v.split()).casefold() for v in variants]


def _claim_text_without_run_ids(claim: str) -> str:
    text = _RUN_ID_RE.sub("", claim).replace("`", "").strip()
    text = re.sub(r"^[-*+]\s+", "", text)
    return " ".join(text.split())


def _without_quotes(text: str) -> str:
    """Drop quote characters and squeeze spaces: a report may quote an argument the way a shell user types it."""
    return " ".join(text.replace('"', "").replace("'", "").split())


def _claim_tail_after_command(claim_text: str, argv: list[str]) -> str | None:
    """Return the claim text after the recorded command, or None if the claim does not start with it.

    Quote characters are ignored on both sides, because the recorded argv holds the arguments without the quotes
    that a shell user types around them (AL-FIX-001).
    """
    unquoted = _without_quotes(claim_text)
    folded = unquoted.casefold()
    for variant in _command_variants(argv):
        variant = _without_quotes(variant)
        if folded == variant:
            return ""
        if folded.startswith(variant) and folded[len(variant)] in _COMMAND_BOUNDARY:
            return unquoted[len(variant):]
    return None


def _evaluate_command_claims(
    claims: list[dict[str, Any]],
    runs_dir: Path,
    end_snap: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Check every report claim that cites ``[run-NNNN]`` against the recorded run."""
    end_digest = workspace_digest(end_snap) if end_snap else None
    results: list[dict[str, Any]] = []
    for item in claims:
        claim_text = _claim_text_without_run_ids(item["claim"])
        for run_id in _RUN_ID_RE.findall(item["claim"]):
            entry: dict[str, Any] = {
                "section": item["section"],
                "claim": item["claim"],
                "run_id": run_id,
                "provenance": "derived",
            }
            run_path = runs_dir / f"{run_id}.json"
            record = _read_json(run_path) if run_path.is_file() else None
            if not isinstance(record, dict):
                entry.update(status="contradicted", detail="cited run was not found in the store")
                results.append(entry)
                continue
            argv = [str(a) for a in record.get("argv") or []]
            entry["run"] = {
                "argv": argv,
                "exit_code": record.get("exit_code"),
                "timed_out": bool(record.get("timed_out")),
                "actor": record.get("actor"),
            }
            exit_code = record.get("exit_code")
            failed = exit_code != 0 or bool(record.get("timed_out")) or bool(record.get("start_error"))
            outcome = "timed out" if record.get("timed_out") else f"exit {exit_code}"
            tail = _claim_tail_after_command(claim_text, argv)
            if tail is None:
                later = " ".join(argv).casefold() in _without_quotes(claim_text).casefold()
                entry.update(
                    status="contradicted",
                    format_mismatch=True,
                    detail=("the line holds only a run id; put it at the end of the same line as the command, not on the next line. " if not claim_text else "")
                    + "the claim does not start with the command the cited run recorded: " + " ".join(argv)
                    + (" (the command appears later in the line: move it to the start and put the prose after the run id)" if later else "")
                    + " (start the line with the command exactly as it was run, quotes aside, and cite one command per line)",
                )
                results.append(entry)
                continue
            claimed = _CLAIM_EXIT_RE.search(tail)
            if claimed is not None and int(claimed.group(1)) != exit_code:
                entry.update(status="contradicted", detail=f"claim says exit {claimed.group(1)} but the run recorded {outcome}")
            elif failed:
                if claimed is None and _SUCCESS_WORD_RE.search(tail):
                    entry.update(status="contradicted", detail=f"claim reports success but the run recorded {outcome}")
                else:
                    entry.update(status="corroborated", detail=f"the run recorded {outcome}")
            else:
                after = record.get("workspace_after") or {}
                if end_digest is None or after.get("partial") or end_digest["partial"]:
                    entry.update(
                        status="corroborated_freshness_unknown",
                        detail="exit 0 recorded, but the workspace digest cannot be compared with the end snapshot",
                    )
                elif after.get("digest") == end_digest["digest"]:
                    entry.update(status="corroborated", detail="exit 0 on the final workspace state")
                else:
                    entry.update(
                        status="corroborated_stale",
                        detail="exit 0 recorded, but the workspace changed after this run",
                    )
            results.append(entry)
    return results


def _evaluate_required_checks(
    checks: list[str],
    runs_dir: Path,
    end_snap: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Judge each required check by the latest recorded run of exactly that command (any actor).

    met: exit 0 on the final workspace state. failed: the latest run did not exit 0. stale: exit 0, but the
    workspace changed afterwards. freshness_unknown: exit 0, but digests cannot be compared. missing: no run.
    """
    end_digest = workspace_digest(end_snap) if end_snap else None
    records: list[tuple[int, dict[str, Any]]] = []
    for path in sorted(runs_dir.glob("run-*.json")) if runs_dir.is_dir() else []:
        record = _read_json(path)
        if isinstance(record, dict) and isinstance(record.get("run_number"), int):
            records.append((record["run_number"], record))
    records.sort(key=lambda item: item[0])
    results: list[dict[str, Any]] = []
    for check in checks:
        wanted = " ".join(str(check).split()).casefold()
        entry: dict[str, Any] = {"check": check, "provenance": "derived"}
        matching = [
            rec for _, rec in records
            if wanted in _command_variants([str(a) for a in rec.get("argv") or []])
        ]
        if not matching:
            entry.update(status="missing", detail="no recorded run of this command", run_id=None)
            results.append(entry)
            continue
        latest = matching[-1]
        entry["run_id"] = latest.get("run_id")
        entry["actor"] = latest.get("actor")
        exit_code = latest.get("exit_code")
        if exit_code != 0 or latest.get("timed_out") or latest.get("start_error"):
            outcome = "timed out" if latest.get("timed_out") else f"exit {exit_code}"
            entry.update(status="failed", detail=f"the latest run recorded {outcome}")
        else:
            after = latest.get("workspace_after") or {}
            if end_digest is None or after.get("partial") or end_digest["partial"]:
                entry.update(
                    status="freshness_unknown",
                    detail="exit 0 recorded, but the workspace digest cannot be compared with the end snapshot",
                )
            elif after.get("digest") == end_digest["digest"]:
                entry.update(status="met", detail="exit 0 on the final workspace state")
            else:
                entry.update(status="stale", detail="exit 0 recorded, but the workspace changed after this run")
        results.append(entry)
    return results


def _operation_summary(snapshot: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return the current worktree's operation_in_progress record, or None when it is absent."""
    if snapshot is None:
        return None
    record = (snapshot.get("current_worktree") or {}).get("operation_in_progress")
    if not isinstance(record, dict):
        return None
    return {
        "state": record.get("state"),
        "operations": [str(item) for item in (record.get("operations") or [])],
        "unmerged_path_count": record.get("unmerged_path_count"),
    }


def _select_numbered_file(directory: Path, prefix: str, suffix: str, number: int | None) -> Path | None:
    if not directory.is_dir():
        return None
    pat = re.compile(rf"^{re.escape(prefix)}-(\d{{4,}}){re.escape(suffix)}$")
    matches: list[tuple[int, Path]] = []
    for entry in directory.iterdir():
        m = pat.match(entry.name)
        if m:
            matches.append((int(m.group(1)), entry))
    if not matches:
        return None
    matches.sort(key=lambda pair: pair[0])
    if number is None:
        return matches[-1][1]
    for num, path in matches:
        if num == number:
            return path
    raise StoreError(f"{prefix}-{number:04d}{suffix} not found in {directory}")


def _committed_diff_paths(
    repo: str | Path,
    baseline_head: str | None,
    end_head: str | None,
) -> tuple[list[str] | str, int | None, list[str]]:
    warnings: list[str] = []
    if not baseline_head or not end_head or baseline_head == end_head:
        return [], 0 if (baseline_head and end_head and baseline_head == end_head) else None, warnings

    diff_res = git(["-C", os.fspath(repo), "diff", "--name-only", "-z", baseline_head, end_head], check=False)
    if diff_res.returncode != 0:
        warnings.append("git diff between baseline and end HEAD failed; committed_paths unknown")
        return "unknown", None, warnings

    committed = [
        normalize_rel_path(tok.decode("utf-8", errors="surrogateescape"))
        for tok in diff_res.stdout.split(b"\0")
        if tok
    ]
    cnt_res = git(["-C", os.fspath(repo), "rev-list", "--count", f"{baseline_head}..{end_head}"], check=False)
    commit_count = int(cnt_res.stdout.strip() or b"0") if cnt_res.returncode == 0 else None
    return committed, commit_count, warnings


def _format_verification_md(v: dict[str, Any]) -> str:
    lines = [
        f"# Verification {v['verification_id']} for {v['task_id']}",
        "",
        f"- Generated at: {v['generated_at']}",
        f"- Mechanical ceiling [derived]: `{v['mechanical_ceiling']}`",
        "  - Note: `no_mechanical_objections` does NOT mean acceptance criteria were evaluated.",
        "- Reasons:",
    ]
    for r in v["reasons"]:
        lines.append(f"  - {r}")
    lines.extend([
        "",
        "## Base Checks [observed / derived]",
        f"- Baseline HEAD: `{v['base_checks']['baseline_head']}` (task base_commit: `{v['base_checks']['task_base_commit']}`)",
        f"- End HEAD: `{v['base_checks']['end_head']}` (moved: {v['base_checks']['head_moved']}, commits: {v['base_checks']['commit_count']})",
        f"- Branch changed: {v['base_checks']['branch_changed']} ({v['base_checks']['baseline_branch']} -> {v['base_checks']['end_branch']})",
        f"- Staged changes at end: {v['base_checks']['staged_changes_at_end']}",
        "",
        "## Git Operation State [observed]",
        *[
            f"- {label}: " + ("not recorded" if rec is None else f"`{rec['state']}` ({', '.join(rec['operations']) or 'none'})")
            for label, rec in v.get("operation_checks", {}).items()
        ],
        *(["- (not recorded)"] if not v.get("operation_checks") else []),
        "",
        "## File Claim Evaluations [derived]",
    ])
    for item in v["claim_evaluations"]:
        lines.append(f"- `{item['path']}` ({item['action']}): **{item['status']}** ({item['classification']})")
    if not v["claim_evaluations"]:
        lines.append("- (none)")
    lines.extend([
        "",
        "## Unreported Changes [derived]",
        *[f"- `{p}`" for p in v["unreported_changes"]],
        *(["- (none)"] if not v["unreported_changes"] else []),
        "",
        "## Scope Violations [derived]",
        *[f"- `{s['path']}`: {s['reason']}" for s in v["scope_violations"]],
        *(["- (none)"] if not v["scope_violations"] else []),
        *(["- WARNING: no allowed or excluded paths were declared for this task, so nothing could be a violation; \"none\" means nothing here (declare them with `task new --allowed`)."] if v.get("scope_declared") is False else []),
        "",
        "## Scope Unknown (Ambiguous Pre-existing) [derived]",
        *[f"- `{s['path']}`: {s['reason']}" for s in v["scope_unknown"]],
        *(["- (none)"] if not v["scope_unknown"] else []),
        "",
        "## Command Claims With Recorded Runs [derived]",
        *[
            f"- {e['run_id']} {e['section']}: **{e['status']}** - {e['detail']} (claim: {e['claim']})"
            for e in v.get("command_claim_evaluations", [])
        ],
        *(["- (none)"] if not v.get("command_claim_evaluations") else []),
        "",
        "## Required Checks [derived]",
        *[
            f"- `{e['check']}`: **{e['status']}** - {e['detail']}" + (f" ({e['run_id']})" if e.get("run_id") else "")
            for e in v.get("required_checks", [])
        ],
        *(["- (none declared)"] if not v.get("required_checks") else []),
        *(["- WARNING: no required checks were declared for this task, so no check was required to pass (declare them with `task new --check`)."] if v.get("checks_declared") is False else []),
        "",
        "## Command Or Test Claims With No Run Id [reported]",
        *[f"- {c}" for c in v.get("unrecorded_command_claims", [])],
        *(["- (none)"] if not v.get("unrecorded_command_claims") else []),
        "",
        "## Unverified Non-File Claims [reported]",
        *[f"- [{c['section']}] {c['claim']} -> {c['status']}" for c in v["unverified_claims"]],
        *(["- (none)"] if not v["unverified_claims"] else []),
        "",
    ])
    return "\n".join(lines)


def verify_task(
    store_dir: Path,
    *,
    repo: str | Path,
    task_id: str,
    report_number: int | None = None,
    baseline_number: int | None = None,
    end_number: int | None = None,
    actor: str = "unknown",
) -> dict[str, Any]:
    """Run mechanical verification for *task_id* and store JSON/MD artifacts + event."""
    ensure_store(store_dir)
    tdir = _task_dir(store_dir, task_id)
    task_record = _read_json(tdir / "task.json")

    baseline_path = _select_numbered_file(tdir / "snapshots", "baseline", ".json", baseline_number)
    end_path = _select_numbered_file(tdir / "snapshots", "end", ".json", end_number)
    report_path = _select_numbered_file(tdir / "reports", "report", ".md", report_number)
    if report_path is None:
        raise StoreError(f"no report found for {task_id}; import a report first")

    report_text = decode_report_bytes(report_path.read_bytes())
    parsed = parse_report(report_text)

    baseline_snap = _read_json(baseline_path) if baseline_path else None
    end_snap = _read_json(end_path) if end_path else None

    warnings: list[str] = []
    if end_snap is None:
        warnings.append("end snapshot is missing")
    if baseline_snap is None:
        warnings.append("baseline snapshot is missing")

    baseline_head = baseline_snap["repository"]["head"] if baseline_snap else None
    baseline_branch = baseline_snap["repository"]["branch"] if baseline_snap else None
    end_head = end_snap["repository"]["head"] if end_snap else None
    end_branch = end_snap["repository"]["branch"] if end_snap else None

    baseline_dirty = _extract_dirty_paths(baseline_snap) if baseline_snap else {}
    end_dirty = _extract_dirty_paths(end_snap) if end_snap else {}
    baseline_hashes = _extract_content_hashes(baseline_snap) if baseline_snap else {}
    end_hashes = _extract_content_hashes(end_snap) if end_snap else {}

    if end_snap and end_snap.get("current_worktree", {}).get("changes_truncated"):
        warnings.append("end snapshot path list was truncated")

    operation_checks: dict[str, Any] = {
        "baseline": _operation_summary(baseline_snap),
        "end": _operation_summary(end_snap),
    }
    operation_flags: list[str] = []
    for label, snap in (("baseline", baseline_snap), ("end", end_snap)):
        record = operation_checks[label]
        if snap is None:
            continue
        if record is None:
            warnings.append(
                f"{label} snapshot has no operation_in_progress field (taken before that field existed); Git operation state not checked"
            )
        elif record["state"] != "none":
            names = ", ".join(record["operations"]) if record["operations"] else "no named operation"
            operation_flags.append(
                f"{label} snapshot was taken with Git operation state '{record['state']}' ({names}); file evidence may be unreliable"
            )

    cited_claims = [c for c in parsed["unverified_claims"] if _RUN_ID_RE.search(c["claim"])]
    uncited_claims = [c for c in parsed["unverified_claims"] if not _RUN_ID_RE.search(c["claim"])]
    unrecorded_command_claims = [c for c in uncited_claims if _is_unrecorded_command_claim(c)]
    if parsed.get("skipped_file_lines"):
        warnings.append(
            f"{len(parsed['skipped_file_lines'])} line(s) in the report's Files section were not understood and ignored "
            "(`report check FILE` shows which)"
        )
    command_evals = _evaluate_command_claims(cited_claims, tdir / "runs", end_snap)
    command_contradictions = [e for e in command_evals if e["status"] == "contradicted"]
    command_flags = [
        f"{e['run_id']}: {e['detail']}"
        for e in command_evals
        if e["status"] in ("corroborated_stale", "corroborated_freshness_unknown")
    ]

    required = [str(c) for c in task_record.get("checks") or []]
    check_evals = _evaluate_required_checks(required, tdir / "runs", end_snap)
    check_failures = [e for e in check_evals if e["status"] == "failed"]
    check_flags = [
        f"required check '{e['check']}': " + (e["detail"] if e["status"] != "missing" else "no recorded run")
        for e in check_evals
        if e["status"] in ("missing", "stale", "freshness_unknown")
    ]

    committed_paths: list[str] | str = []
    commit_count: int | None = None
    if baseline_snap and end_snap:
        committed_paths, commit_count, diff_warnings = _committed_diff_paths(repo, baseline_head, end_head)
        warnings.extend(diff_warnings)

    committed_map: dict[str, str] = {}
    if isinstance(committed_paths, list):
        for p in committed_paths:
            committed_map[_path_key(p)] = p

    end_observed: dict[str, str] = dict(end_dirty)
    end_observed.update(committed_map)

    new_or_changed: dict[str, str] = {}
    change_reasons: dict[str, str] = {}
    ambiguous_preexisting: dict[str, str] = {}
    unchanged_already_modified: dict[str, str] = {}
    for k, p in end_observed.items():
        if k in baseline_dirty and k in end_dirty and k not in committed_map:
            b_sha = baseline_hashes.get(k)
            e_sha = end_hashes.get(k)
            if b_sha and e_sha:
                if b_sha == e_sha:
                    # Identical content at baseline and end -> unchanged; exclude from changed & scope.
                    unchanged_already_modified[k] = p
                    continue
                new_or_changed[k] = p
                change_reasons[k] = "modified while already dirty"
            else:
                ambiguous_preexisting[k] = p
        else:
            new_or_changed[k] = p

    def _classify(path: str) -> str:
        k = _path_key(path)
        if k in new_or_changed:
            return "new_or_changed"
        if k in ambiguous_preexisting:
            return "ambiguous_preexisting"
        if k in unchanged_already_modified:
            return "unchanged_already_modified"
        return "unchanged"

    repo_root_path = Path(os.path.realpath(os.fspath(repo)))
    claim_evaluations: list[dict[str, Any]] = []
    claimed_keys: set[str] = set()
    for claim in parsed["claimed_files"]:
        c_path = claim["path"]
        c_action = claim["action"]
        c_key = _path_key(c_path)
        claimed_keys.add(c_key)
        if "orig_path" in claim:
            claimed_keys.add(_path_key(claim["orig_path"]))

        cls = _classify(c_path)
        if cls in ("ambiguous_preexisting", "unchanged_already_modified"):
            status = "unverifiable"
        elif cls == "new_or_changed":
            if c_action == "created" and repo_root_path.is_dir() and not (repo_root_path / c_path).exists() and c_key not in committed_map:
                status = "contradicted"
            else:
                status = "corroborated"
        else:
            status = "contradicted"

        ev_entry: dict[str, Any] = {
            "action": c_action,
            "path": c_path,
            "classification": cls,
            "status": status,
            "provenance": "derived",
        }
        if c_key in change_reasons:
            ev_entry["reason"] = change_reasons[c_key]
        if cls == "unchanged_already_modified":
            ev_entry["reason"] = (
                "already modified (uncommitted) at the baseline and identical at the end, so this task did not change it; "
                "the earlier work may be what the report means"
            )
        claim_evaluations.append(ev_entry)

    unreported_changes = sorted(
        p for k, p in new_or_changed.items() if k not in claimed_keys
    )

    unreported_from_commits = sorted(p for p in unreported_changes if _path_key(p) in committed_map)
    if unreported_from_commits and baseline_head and end_head:
        warnings.append(
            f"{len(unreported_from_commits)} unreported file(s) were changed by commits between the baseline ({baseline_head[:7]}) and the end "
            f"HEAD ({end_head[:7]}), not by uncommitted edits. If those commits were made before this task started, the baseline is stale: "
            "take a new baseline before the executor starts (`snapshot --label baseline`)."
        )

    allowed = task_record.get("scope", {}).get("allowed") or []
    excluded = task_record.get("scope", {}).get("excluded") or []
    scope_violations: list[dict[str, str]] = []
    scope_unknown: list[dict[str, str]] = []

    for k, p in sorted(new_or_changed.items(), key=lambda kv: kv[1]):
        if excluded and any(scope_matches(ex, p) for ex in excluded):
            scope_violations.append({"path": p, "reason": "matches excluded scope", "provenance": "derived"})
        elif allowed and not any(scope_matches(al, p) for al in allowed):
            scope_violations.append({"path": p, "reason": "outside allowed scope", "provenance": "derived"})

    for k, p in sorted(ambiguous_preexisting.items(), key=lambda kv: kv[1]):
        if excluded and any(scope_matches(ex, p) for ex in excluded):
            scope_unknown.append({"path": p, "reason": "ambiguous pre-existing in excluded scope", "provenance": "derived"})
        elif allowed and not any(scope_matches(al, p) for al in allowed):
            scope_unknown.append({"path": p, "reason": "ambiguous pre-existing outside allowed scope", "provenance": "derived"})

    staged_at_end = bool(
        end_snap and (end_snap.get("current_worktree", {}).get("change_counts", {}).get("staged", 0) > 0)
    )
    base_checks = {
        "task_base_commit": task_record.get("base_commit"),
        "baseline_head": baseline_head,
        "baseline_matches_task_base": baseline_head == task_record.get("base_commit"),
        "end_head": end_head,
        "head_moved": bool(baseline_head and end_head and baseline_head != end_head),
        "commit_count": commit_count,
        "baseline_branch": baseline_branch,
        "end_branch": end_branch,
        "branch_changed": bool(baseline_snap and end_snap and baseline_branch != end_branch),
        "staged_changes_at_end": staged_at_end,
        "committed_paths": committed_paths,
        "provenance": "observed",
    }

    contradictions = [c for c in claim_evaluations if c["status"] == "contradicted"]
    dirty_unchanged_claims = [c for c in claim_evaluations if c["classification"] == "unchanged_already_modified"]
    reasons: list[str] = []
    if end_snap is None or not parsed["claims_parsed"]:
        ceiling = "unable_to_verify"
        if end_snap is None:
            reasons.append("end snapshot is missing")
        if not parsed["claims_parsed"]:
            reasons.append("report has no parsable Files section (claims_parsed=false)")
    elif contradictions or scope_violations or command_contradictions or check_failures:
        ceiling = "needs_changes"
        if contradictions:
            reasons.append(f"{len(contradictions)} contradicted file claim(s)")
        if scope_violations:
            reasons.append(f"{len(scope_violations)} scope violation(s)")
        for e in command_contradictions:
            if e.get("format_mismatch"):
                reasons.append(f"command claim has the wrong format ({e['run_id']}): {e['detail']}")
            else:
                reasons.append(f"command claim contradicted ({e['run_id']}): {e['detail']}")
        for e in check_failures:
            reasons.append(f"required check failed ({e['run_id']}): {e['check']}: {e['detail']}")
    elif ambiguous_preexisting or scope_unknown or dirty_unchanged_claims or operation_flags or command_flags or check_flags or unrecorded_command_claims or unreported_changes:
        ceiling = "no_objections_with_unknowns"
        if unreported_changes:
            shown = ", ".join(unreported_changes[:5]) + (f" and {len(unreported_changes) - 5} more" if len(unreported_changes) > 5 else "")
            reasons.append(
                f"{len(unreported_changes)} changed file(s) are not named in the report's Files section: {shown}"
            )
        if unrecorded_command_claims:
            reasons.append(
                f"{len(unrecorded_command_claims)} command or test claim(s) in the report cite no recorded run "
                "(run the command with `run` and cite [run-NNNN]); they are unverified"
            )
        reasons.extend(operation_flags)
        reasons.extend(command_flags)
        reasons.extend(check_flags)
        if dirty_unchanged_claims:
            shown = ", ".join(c["path"] for c in dirty_unchanged_claims[:5]) + (f" and {len(dirty_unchanged_claims) - 5} more" if len(dirty_unchanged_claims) > 5 else "")
            reasons.append(
                f"{len(dirty_unchanged_claims)} file(s) named in the report were already modified (uncommitted) at the baseline and are unchanged at the end, "
                f"so this task's changes to them cannot be told apart from the earlier work: {shown}"
            )
        if ambiguous_preexisting:
            reasons.append(f"{len(ambiguous_preexisting)} ambiguous pre-existing path(s) without comparable hashes")
        if scope_unknown:
            reasons.append(f"{len(scope_unknown)} ambiguous path(s) outside allowed/in excluded scope")
    else:
        ceiling = "no_mechanical_objections"
        reasons.append(
            "no contradicted file claims, scope violations, or ambiguous pre-existing paths; acceptance criteria were not evaluated"
        )

    counts = {
        "corroborated": sum(1 for c in claim_evaluations if c["status"] == "corroborated"),
        "contradicted": len(contradictions),
        "unverifiable": sum(1 for c in claim_evaluations if c["status"] == "unverifiable"),
        "unreported": len(unreported_changes),
        "scope_violations": len(scope_violations),
        "scope_unknown": len(scope_unknown),
        "ambiguous_preexisting": len(ambiguous_preexisting),
        "unverified_non_file_claims": len(uncited_claims),
        "command_claims_corroborated": sum(1 for e in command_evals if e["status"] == "corroborated"),
        "command_claims_stale_or_unknown": len(command_flags),
        "command_claims_unrecorded": len(unrecorded_command_claims),
        "command_claims_contradicted": len(command_contradictions),
        "command_claims_format_mismatch": sum(1 for e in command_contradictions if e.get("format_mismatch")),
    }
    if required:
        counts.update({
            "checks_met": sum(1 for e in check_evals if e["status"] == "met"),
            "checks_failed": len(check_failures),
            "checks_stale_or_unknown": sum(1 for e in check_evals if e["status"] in ("stale", "freshness_unknown")),
            "checks_missing": sum(1 for e in check_evals if e["status"] == "missing"),
        })

    with _task_lock(tdir):
        v_dir = tdir / "verification"
        num, v_json_path = _next_numbered_path(v_dir, "verification", ".json")
        v_md_path = v_dir / f"verification-{num:04d}.md"
        verification_id = f"verification-{num:04d}"

        result: dict[str, Any] = {
            "verification_id": verification_id,
            "verification_number": num,
            "task_id": task_id,
            "generated_at": _utc_now(),
            "report_file": report_path.name,
            "baseline_snapshot": baseline_path.name if baseline_path else None,
            "end_snapshot": end_path.name if end_path else None,
            "claims_parsed": parsed["claims_parsed"],
            "external_paths": parsed["external_paths"],
            "base_checks": base_checks,
            "operation_checks": operation_checks,
            "observed_new_or_changed": sorted(new_or_changed.values()),
            "ambiguous_preexisting": sorted(ambiguous_preexisting.values()),
            "claim_evaluations": claim_evaluations,
            "unreported_changes": unreported_changes,
            "unreported_from_commits": unreported_from_commits,
            "unrecorded_command_claims": [c["claim"] for c in unrecorded_command_claims],
            "skipped_file_lines": parsed.get("skipped_file_lines", []),
            "scope_violations": scope_violations,
            "scope_unknown": scope_unknown,
            "unverified_claims": uncited_claims,
            "command_claim_evaluations": command_evals,
            "required_checks": check_evals,
            "scope_declared": bool(allowed or excluded),
            "checks_declared": bool(required),
            "warnings": warnings,
            "counts": counts,
            "mechanical_ceiling": ceiling,
            "reasons": reasons,
            "provenance": "derived",
        }

        _write_atomic_json(v_json_path, result)
        _write_atomic_bytes(v_md_path, _format_verification_md(result).encode("utf-8"))

        ev = _append_event(
            tdir,
            event_type="verification_recorded",
            actor=actor,
            provenance="derived",
            data={
                "verification_number": num,
                "verification_id": verification_id,
                "json_file": v_json_path.name,
                "md_file": v_md_path.name,
                "mechanical_ceiling": ceiling,
                "counts": counts,
                "claims_parsed": parsed["claims_parsed"],
            },
        )
        result["seq"] = ev["seq"]
    result["json_file"] = str(v_json_path)
    result["md_file"] = str(v_md_path)
    return result
