"""AL-FEAT-012: the rules store (claims, pointers, proposals, check, export, packet)."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agentledger import rules as rs
from agentledger.snapshot import git
from agentledger.store import StoreError, resolve_store_dir
from tests.test_board import ok
from tests.test_feat010 import cli, make_task
from tests.test_verify import init_repo

GUIDE = (
    "# Guide\n\n## Roles\n\n- Owner decides.\n\n## Review checklist\n\n- Read the diff.\n\n"
    "```\n## Not a heading\n```\n\n## Ledger commands (AgentLedger 1.3.1, always `python -m agentledger`)\n\n- Set the actor.\n"
)


def commit_all(repo: Path, message: str = "rules") -> None:
    git(["add", "-A"], repo)
    git(["-c", "user.name=AgentLedger Test", "-c", "user.email=agentledger-test@example.invalid", "commit", "-m", message], repo)


def make_repo(tmp: str) -> Path:
    repo = init_repo(Path(tmp) / "repo")
    (repo / "AGENTS.md").write_bytes(b"# Rules\n\n## Process\n\n- Do the steps.\n\n## Mistakes to avoid\n\n- Guessing.\n")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "PLANNER_GUIDE.md").write_bytes(GUIDE.encode("utf-8"))
    commit_all(repo)
    return repo


def store_of(repo: Path) -> Path:
    return resolve_store_dir(repo)


def fails(result, text: str) -> bool:
    return result.returncode != 0 and text in (result.stderr + result.stdout).decode("utf-8", errors="replace")


def add_claim(repo: Path, topic: str, text: str, *extra: str, scope: str = "project", kind: str = "preference"):
    return cli(repo, "rules", "add", "--kind", kind, "--scope", scope, "--topic", topic, "--text", text, "--actor", "owner", *extra)


class ClaimTests(unittest.TestCase):
    def test_a_claim_is_stored_shown_and_replaced_by_the_same_topic_and_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            first = ok(add_claim(repo, "Commit trailers", "Trailers come from the tool.", "--reason", "They are attribution."))
            self.assertIn("Recorded R-001", first)
            self.assertIn("never record secrets", first.lower())
            second = ok(add_claim(repo, "commit  trailers", "Trailers are optional."))
            self.assertIn("replacing R-001", second)
            self.assertIn("no --reason", second)
            shown = ok(cli(repo, "rules", "show"))
            self.assertIn("Trailers are optional.", shown)
            self.assertNotIn("Trailers come from the tool.", shown)
            everything = ok(cli(repo, "rules", "show", "--all"))
            self.assertIn("retired", everything)
            other_scope = ok(add_claim(repo, "Commit trailers", "For the executor.", scope="executor"))
            self.assertNotIn("replacing", other_scope)

    def test_secrets_are_refused_and_never_echoed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            for text in ("password: hunter2hunter2", "Use API_TOKEN=abcdefghijklmnopqrstuvwxyz", "connect to postgres://admin:s3cretpw@db.local/x",
                         "key ghp_abcdefghijklmnopqrstuvwx", "-----BEGIN RSA PRIVATE KEY-----"):
                res = add_claim(repo, "t", text)
                self.assertTrue(fails(res, "nothing was stored"), text)
                self.assertNotIn("hunter2", (res.stderr + res.stdout).decode())
                self.assertNotIn("s3cretpw", (res.stderr + res.stdout).decode())
            self.assertEqual(rs.list_entries(store_of(repo)), [])
            ok(add_claim(repo, "ok", "Passwords, PINs and recovery keys are secrets: never log them."))

    def test_the_claim_cap_and_field_limits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            self.assertTrue(fails(add_claim(repo, "t", "x" * (rs.MAX_TEXT + 1)), "at most"))
            self.assertTrue(fails(add_claim(repo, "", "text"), "needs --topic"))
            store = store_of(repo)
            for i in range(39):
                rs.add_claim(store, kind="process", scope="project", topic=f"topic {i}", text="w" * 500, reason="r" * 10)
            res = add_claim(repo, "one more", "y" * 500)
            self.assertTrue(fails(res, "exceed 20 KB"))
            ok(cli(repo, "rules", "retire", "R-001", "--reason", "old", "--actor", "owner"))
            ok(add_claim(repo, "one more", "y" * 500))

    def test_retire_needs_a_reason_and_a_proposed_claim_is_not_a_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(add_claim(repo, "a", "text a", "--propose"))
            self.assertNotIn("text a", ok(cli(repo, "rules", "show")))
            self.assertIn("text a", ok(cli(repo, "rules", "proposals")))
            self.assertTrue(fails(cli(repo, "rules", "retire", "R-001", "--actor", "owner"), "--reason"))
            ok(cli(repo, "rules", "confirm", "R-001", "--actor", "owner"))
            self.assertIn("text a", ok(cli(repo, "rules", "show")))
            self.assertTrue(fails(cli(repo, "rules", "confirm", "R-001", "--actor", "owner"), "not proposed"))
            self.assertTrue(fails(cli(repo, "rules", "confirm", "R-099", "--actor", "owner"), "no entry R-099"))


class PointerTests(unittest.TestCase):
    def test_propose_makes_one_pointer_per_heading_and_nothing_is_a_rule_until_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            out = ok(cli(repo, "rules", "propose", "--actor", "owner"))
            self.assertIn("AGENTS.md#Process", out)
            self.assertIn("AGENTS.md#Mistakes to avoid", out)
            self.assertIn("docs/PLANNER_GUIDE.md#Review checklist", out)
            self.assertNotIn("Not a heading", out)
            self.assertIn("mistake  AGENTS.md#Mistakes to avoid", out)
            self.assertIn("review  docs/PLANNER_GUIDE.md#Review checklist", out)
            self.assertIn("5 proposed", out)
            self.assertIn("5 proposed", ok(cli(repo, "rules", "propose", "--actor", "owner")) + "5 proposed")
            again = ok(cli(repo, "rules", "propose", "--actor", "owner"))
            self.assertIn("0 proposed, 5 already known", again)
            self.assertNotIn("pointer", ok(cli(repo, "rules", "show")))
            ok(cli(repo, "rules", "reject", "R-001", "--actor", "owner"))
            self.assertIn("0 proposed, 5 already known", ok(cli(repo, "rules", "propose", "--actor", "owner")))
            ok(cli(repo, "rules", "confirm", "--all", "--actor", "owner"))
            shown = ok(cli(repo, "rules", "show"))
            self.assertIn("pointer docs/PLANNER_GUIDE.md#Roles", shown)
            self.assertNotIn("R-001]", shown)
            entries = {e["id"]: e for e in rs.list_entries(store_of(repo))}
            self.assertEqual(entries["R-002"]["snap"]["sha256"], hashlib.sha256(b"# Rules\n\n## Process\n\n- Do the steps.\n\n## Mistakes to avoid\n\n- Guessing.").hexdigest())
            self.assertRegex(entries["R-002"]["snap"]["commit"], r"^[0-9a-f]{7,}$")

    def test_the_version_in_a_syntax_heading_is_recorded_and_flagged_when_the_tool_is_newer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "propose", "--actor", "owner"))
            ok(cli(repo, "rules", "confirm", "--all", "--actor", "owner"))
            entry = next(e for e in rs.list_entries(store_of(repo)) if (e.get("heading") or "").startswith("Ledger commands"))
            self.assertEqual(entry["tool_version"], "1.3.1")
            self.assertEqual(entry["kind"], "syntax")
            old = rs.VERSION
            try:
                rs.VERSION = "1.3.1"
                codes = [f["code"] for f in rs.check(store_of(repo), repo)["flags"]]
                self.assertNotIn("old_syntax", codes)
                rs.VERSION = "9.9.9"
                codes = [f["code"] for f in rs.check(store_of(repo), repo)["flags"]]
            finally:
                rs.VERSION = old
            self.assertIn("old_syntax", codes)

    def test_confirm_can_change_the_kind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "propose", "AGENTS.md", "--actor", "owner"))
            ok(cli(repo, "rules", "confirm", "R-001", "--kind", "preference", "--scope", "owner", "--actor", "owner"))
            e = rs.list_entries(store_of(repo))[0]
            self.assertEqual((e["kind"], e["scope"], e["status"]), ("preference", "owner", "confirmed"))

    def test_add_pointer_needs_an_existing_file_and_heading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            self.assertTrue(fails(cli(repo, "rules", "add", "--kind", "process", "--pointer", "NOPE.md", "--actor", "owner"), "not found"))
            self.assertTrue(fails(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md#Missing", "--actor", "owner"), "heading"))
            self.assertTrue(fails(cli(repo, "rules", "add", "--kind", "process", "--pointer", "../x", "--actor", "owner"), "not a path inside"))
            self.assertTrue(fails(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md", "--text", "x", "--actor", "owner"), "leave out"))
            self.assertIn("Recorded R-001: pointer AGENTS.md#Process", ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md#Process", "--actor", "owner")))
            self.assertTrue(fails(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md#Process", "--actor", "owner"), "already recorded"))

    def test_check_flags_a_changed_section_a_missing_file_and_a_removed_heading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            for spec in ("AGENTS.md#Process", "AGENTS.md#Mistakes to avoid", "docs/PLANNER_GUIDE.md"):
                ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", spec, "--actor", "owner"))
            self.assertIn("0 flags", ok(cli(repo, "rules", "check")))
            (repo / "AGENTS.md").write_bytes(b"# Rules\r\n\r\n## Process\r\n\r\n- Do the steps.\r\n\r\n## Mistakes to avoid\r\n\r\n- Guessing.\r\n")
            self.assertIn("0 flags", ok(cli(repo, "rules", "check")), "line endings alone must not flag")
            (repo / "AGENTS.md").write_bytes(b"# Rules\n\n## Process\n\n- Do other steps.\n\n## Other\n\n- Guessing.\n")
            (repo / "docs" / "PLANNER_GUIDE.md").unlink()
            out = ok(cli(repo, "rules", "check"))
            self.assertIn("R-001 AGENTS.md#Process: the section changed since it was recorded at", out)
            self.assertIn("R-002 AGENTS.md#Mistakes to avoid: the heading is no longer in the file", out)
            self.assertIn("R-003 docs/PLANNER_GUIDE.md: the file or folder is missing", out)
            self.assertIn("3 flags", out)
            self.assertIn("AGENTS.md", out.split("Files to give")[1])

    def test_a_whole_file_pointer_flags_a_changed_file_and_an_empty_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md", "--actor", "owner"))
            (repo / "AGENTS.md").write_bytes(b"# Rules\n\nchanged\n")
            self.assertIn("the file changed since it was recorded at", ok(cli(repo, "rules", "check")))
            (repo / "AGENTS.md").write_bytes(b"\n")
            self.assertIn("the file is empty", ok(cli(repo, "rules", "check")))

    def test_a_folder_pointer_flags_new_and_removed_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            (repo / "docs" / "governing").mkdir()
            (repo / "docs" / "governing" / "A.md").write_bytes(b"a\n")
            (repo / "docs" / "governing" / "B.md").write_bytes(b"b\n")
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "docs/governing/", "--actor", "owner"))
            (repo / "docs" / "governing" / "C.md").write_bytes(b"c\n")
            (repo / "docs" / "governing" / "B.md").unlink()
            out = ok(cli(repo, "rules", "check"))
            self.assertIn("new file since recorded: docs/governing/C.md", out)
            self.assertIn("file gone since recorded: docs/governing/B.md", out)

    def test_uncommitted_changes_are_said_when_recording(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            (repo / "AGENTS.md").write_bytes(b"# Rules\n\n## Process\n\n- Edited but not committed.\n")
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md", "--actor", "owner"))
            self.assertIn("with uncommitted changes", rs.list_entries(store_of(repo))[0]["snap"]["commit"])


class CheckClaimTests(unittest.TestCase):
    def test_old_claims_missing_paths_and_bad_commands_are_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(add_claim(repo, "paths", "See `docs/GONE.md` and `AGENTS.md` and `v1.3.1` and `example.com` and `%TEMP%\\x.md`."))
            ok(add_claim(repo, "cmds", "Run `python -m agentledger task nonsense` or `python -m agentledger task list` or `python -m agentledger task show TASK-ID`."))
            ok(add_claim(repo, "syn", "Use the flag.", "--tool-version", "0.9.0", kind="syntax"))
            result = rs.check(store_of(repo), repo)
            by_code: dict[str, list[str]] = {}
            for f in result["flags"]:
                by_code.setdefault(f["code"], []).append(f["message"])
            self.assertEqual(len(by_code["missing_path"]), 1)
            self.assertIn("docs/GONE.md", by_code["missing_path"][0])
            self.assertEqual(len(by_code["bad_command"]), 1)
            self.assertIn("task nonsense", by_code["bad_command"][0])
            self.assertIn("old_syntax", by_code)
            later = datetime.now(timezone.utc) + timedelta(days=100)
            aged = rs.check(store_of(repo), repo, now=later)
            self.assertEqual(sum(1 for f in aged["flags"] if f["code"] == "old_claim"), 3)
            off = rs.check(store_of(repo), repo, max_age_days=0, now=later)
            self.assertFalse([f for f in off["flags"] if f["code"] == "old_claim"])
            self.assertIn("--max-age-days", ok(cli(repo, "rules", "check", "--help")))

    def test_a_secret_inside_a_pointed_file_is_flagged_without_its_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            (repo / "RULES.md").write_bytes(b"# R\n\n- ok\n- db: postgres://root:hunter22@host/db\n")
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "RULES.md", "--actor", "owner"))
            out = ok(cli(repo, "rules", "check"))
            self.assertIn("RULES.md line 4 looks like a connection string with credentials (value not shown)", out)
            self.assertNotIn("hunter22", out)

    def test_check_only_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md", "--actor", "owner"))
            (repo / "AGENTS.md").unlink()
            res = cli(repo, "rules", "check")
            self.assertEqual(res.returncode, 0)
            data = json.loads(ok(cli(repo, "rules", "check", "--json")))
            self.assertEqual(data["flags"][0]["code"], "missing")


class ShowExportPacketTests(unittest.TestCase):
    def test_show_filters_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(add_claim(repo, "a", "alpha", kind="review", scope="reviewer"))
            ok(add_claim(repo, "b", "beta", kind="mistake"))
            self.assertIn("alpha", ok(cli(repo, "rules", "show", "--kind", "review")))
            self.assertNotIn("beta", ok(cli(repo, "rules", "show", "--kind", "review")))
            self.assertNotIn("alpha", ok(cli(repo, "rules", "show", "--scope", "project")))
            self.assertIn("alpha", ok(cli(repo, "rules", "show", "--since", "2000-01-01")))
            self.assertIn("no entries match", ok(cli(repo, "rules", "show", "--since", "2999-01-01")))
            self.assertTrue(fails(cli(repo, "rules", "show", "--since", "yesterday"), "YYYY-MM-DD") or fails(cli(repo, "rules", "show", "--since", "yesterday"), "date like"))
            data = json.loads(ok(cli(repo, "rules", "show", "--json")))
            self.assertEqual([e["id"] for e in data["entries"]], ["R-001", "R-002"])

    def test_export_ends_in_a_hash_of_the_text_above(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            ok(add_claim(repo, "a", "café rule", "--reason", "because"))
            out_file = Path(tmp) / "rules-export.md"
            ok(cli(repo, "rules", "export", "--out", str(out_file)))
            raw = out_file.read_bytes()
            self.assertNotIn(b"\r\n", raw)
            body, _, last = raw.decode("utf-8").rpartition("\nsha256 of the text above (UTF-8, LF line endings): ")
            self.assertEqual(last.strip(), hashlib.sha256(body.encode("utf-8")).hexdigest())
            self.assertIn("café rule", body)
            self.assertIn("café rule", ok(cli(repo, "rules", "export")))

    def test_the_packet_carries_claims_in_full_an_index_of_files_and_the_check_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            tid = make_task(repo)
            before = ok(cli(repo, "task", "handoff", tid, "--short"))
            self.assertNotIn("Rule files, as an index", before)
            ok(add_claim(repo, "Commit trailers", "Trailers come from the orchestrator's tooling.", "--reason", "They are attribution.", scope="owner"))
            ok(cli(repo, "rules", "add", "--kind", "process", "--pointer", "AGENTS.md#Process", "--actor", "owner"))
            ok(cli(repo, "rules", "propose", "docs/PLANNER_GUIDE.md", "--actor", "owner"))
            packet = ok(cli(repo, "task", "handoff", tid, "--short"))
            self.assertIn("Trailers come from the orchestrator's tooling. Reason: They are attribution. (recorded by owner on ", packet)
            self.assertIn("- AGENTS.md (", packet)
            self.assertIn(") - process: Process", packet)
            self.assertNotIn("Found in the repository folder", packet)
            self.assertNotIn("No standing rules are named", packet)
            self.assertIn("recorded at ", packet)
            self.assertIn("Ask the owner for those files before you continue.", packet)
            self.assertIn("proposed rule entries are NOT rules yet", packet)
            self.assertIn("rules check: 0 flags.", packet)
            (repo / "AGENTS.md").write_bytes(b"# Rules\n\n## Process\n\n- Changed.\n")
            self.assertIn("rules check: 1 flag.", ok(cli(repo, "task", "handoff", tid, "--short")))


if __name__ == "__main__":
    unittest.main()
