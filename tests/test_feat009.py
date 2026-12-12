"""AL-FEAT-009: handoff packet v3 - prompt one-liners and reasons, standing rules section with outside-the-repo entries,
verdict count and repeats, failed runs, scope warnings, review notes, closed-without-decision hint, identical diffs."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agentledger.handoff import _nonzero_run_lines, _prompt_label, timeline_lines
from tests.test_board import ok
from tests.test_store import run_cli
from tests.test_verify import init_repo


def ev(seq: int, kind: str, actor: str = "owner", at: str = "2026-12-08T10:00:00+00:00", **data) -> dict:
    return {"seq": seq, "at": at, "type": kind, "actor": actor, "provenance": "reported", "data": data}


class PromptLabelTests(unittest.TestCase):
    def test_label_is_the_first_heading_else_the_first_line(self) -> None:
        self.assertEqual(_prompt_label("intro line\n\n# Task: move the panel\nbody\n"), "intro line")
        self.assertEqual(_prompt_label("# Task: move the panel\nbody\n"), "Task: move the panel")
        self.assertEqual(_prompt_label("\n\nFix the CSS regression\nmore\n"), "Fix the CSS regression")
        self.assertEqual(_prompt_label(""), "(empty)")
        self.assertTrue(_prompt_label("# " + "x" * 300).endswith("..."))
        self.assertLessEqual(len(_prompt_label("# " + "x" * 300)), 103)

    def test_timeline_shows_label_and_reason_of_each_prompt(self) -> None:
        events = [
            ev(1, "prompt_recorded", prompt_number=1, normalized_sha256="a" * 64),
            ev(2, "prompt_recorded", prompt_number=2, normalized_sha256="b" * 64, reason="reviewer found a state-reset bug"),
        ]
        lines = timeline_lines(events, {1: "Move the panel", 2: "Fix the reset"})
        self.assertTrue(lines[0].endswith("(hash " + "a" * 12 + "): Move the panel"))
        self.assertIn(": Fix the reset - reason [reported]: reviewer found a state-reset bug", lines[1])
        self.assertNotIn("reason", lines[0])


class VerdictTimelineTests(unittest.TestCase):
    def test_same_verdict_by_same_reviewer_within_hours_is_marked_a_repeat(self) -> None:
        events = [
            ev(1, "verdict_recorded", verdict="accepted", reviewer="claude", at="2026-12-09T00:43:00+00:00"),
            ev(2, "verdict_recorded", verdict="accepted", reviewer="claude", at="2026-12-09T04:47:00+00:00", note="Ceiling is report format only.\nMore."),
        ]
        lines = timeline_lines(events)
        self.assertNotIn("REPEAT", lines[0])
        self.assertIn("REPEAT of the 2026-12-09 00:43 UTC verdict (same verdict and reviewer", lines[1])
        self.assertIn("- note: Ceiling is report format only.", lines[1])
        self.assertNotIn("More.", lines[1])

    def test_a_changed_verdict_a_different_reviewer_or_a_long_gap_is_not_a_repeat(self) -> None:
        base = dict(reviewer="claude")
        changed = timeline_lines([ev(1, "verdict_recorded", verdict="needs_changes", **base), ev(2, "verdict_recorded", verdict="accepted", at="2026-12-08T11:00:00+00:00", **base)])
        other = timeline_lines([ev(1, "verdict_recorded", verdict="accepted", **base), ev(2, "verdict_recorded", verdict="accepted", at="2026-12-08T11:00:00+00:00", reviewer="owner")])
        late = timeline_lines([ev(1, "verdict_recorded", verdict="accepted", **base), ev(2, "verdict_recorded", verdict="accepted", at="2026-12-10T11:00:00+00:00", **base)])
        for lines in (changed, other, late):
            self.assertNotIn("REPEAT", "\n".join(lines))


class FailedRunTests(unittest.TestCase):
    def run_row(self, n: int, code: int, argv: list[str], timed_out: bool = False) -> dict:
        return {"run_id": f"run-{n:04d}", "exit_code": code, "timed_out": timed_out, "argv": argv}

    def test_failed_runs_are_listed_with_whether_a_later_run_of_the_same_command_passed(self) -> None:
        runs = [
            self.run_row(1, 0, ["a"]),
            self.run_row(2, 2, ["pnpm", "build"]),
            self.run_row(3, 0, ["pnpm", "build"]),
            self.run_row(4, 1, ["cargo", "test"]),
            self.run_row(5, 0, ["slow"], timed_out=True),
        ]
        lines = _nonzero_run_lines(runs)
        self.assertIn("3 of 5", lines[0])
        self.assertIn("run-0002 exit 2: pnpm build; the same command exited 0 in run-0003", "\n".join(lines))
        self.assertIn("run-0004 exit 1: cargo test; no later run of the same command exited 0", "\n".join(lines))
        self.assertIn("run-0005 exit 0 (timed out): slow; no later run", "\n".join(lines))

    def test_no_failed_runs_gives_no_lines_and_long_lists_are_capped(self) -> None:
        self.assertEqual(_nonzero_run_lines([self.run_row(1, 0, ["a"])]), [])
        many = [self.run_row(n, 1, [f"c{n}"]) for n in range(1, 13)]
        lines = _nonzero_run_lines(many)
        self.assertEqual(len(lines), 1 + 8 + 1)
        self.assertIn("[4 more not shown here]", lines[-1])


class PacketTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AGENTLEDGER_HOME", None)
        os.environ["AGENTLEDGER_ACTOR"] = "owner"

    def cli(self, repo: Path, *args: str, stdin: bytes | None = None):
        return run_cli([*args, "--repo", str(repo)], stdin_bytes=stdin)

    def make_task(self, repo: Path, *extra: str) -> str:
        return json.loads(ok(self.cli(repo, "task", "new", "--title", "t", "--objective", "o", "--json", *extra)))["task_id"]

    def short(self, repo: Path, tid: str) -> str:
        return ok(self.cli(repo, "task", "handoff", tid, "--short"))

    def test_prompt_reason_is_stored_shown_in_task_show_and_in_the_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            ok(self.cli(repo, "task", "prompt", tid, "--stdin", stdin=b"# Move the panel\nbody\n"))
            res = self.cli(repo, "task", "prompt", tid, "--stdin", "--reason", "  reviewer   found a\nstate-reset bug ", stdin=b"# Fix the reset\nbody\n")
            self.assertEqual(res.returncode, 0, res.stderr.decode())
            self.assertIn("reason [reported]: reviewer found a state-reset bug", ok(self.cli(repo, "task", "show", tid)))
            text = self.short(repo, tid)
            self.assertIn("prompt 1 recorded by owner", text)
            self.assertIn(": Move the panel", text)
            self.assertIn(": Fix the reset - reason [reported]: reviewer found a state-reset bug", text)

    def test_a_reason_over_the_limit_is_refused_and_nothing_is_stored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            res = self.cli(repo, "task", "prompt", tid, "--stdin", "--reason", "x" * 301, stdin=b"p\n")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("at most 300 characters", res.stderr.decode())
            self.assertIn("Prompts [reported]: 0", ok(self.cli(repo, "task", "show", tid)))

    def test_rules_outside_entries_get_their_own_line_and_the_section_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            out = ok(self.cli(repo, "rules", "set", "AGENTS.md", "--outside", "planner's Claude Project memory: commit trailers", "--outside", "UI copy rules"))
            self.assertIn("Recorded rules outside the repository: planner's Claude Project memory: commit trailers; UI copy rules", out)
            shown = ok(self.cli(repo, "rules", "show"))
            self.assertIn("Rules files (recorded by owner", shown)
            self.assertIn("Rules outside the repository: planner's Claude Project memory: commit trailers; UI copy rules", shown)
            data = json.loads(ok(self.cli(repo, "rules", "show", "--json")))
            self.assertEqual(data["outside"], ["planner's Claude Project memory: commit trailers", "UI copy rules"])
            text = self.short(repo, tid)
            self.assertIn("## Standing rules", text)
            self.assertLess(text.index("## Standing rules"), text.index("## Timeline"))
            self.assertIn("- In the repository (names only, recorded by owner): AGENTS.md.", text)
            self.assertIn("- NOT in the repository (recorded by owner): planner's Claude Project memory: commit trailers; UI copy rules. The owner has to give you these directly", text)

    def test_outside_only_is_enough_and_nothing_at_all_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            self.assertEqual(self.cli(repo, "rules", "set").returncode, 2)
            ok(self.cli(repo, "rules", "set", "--outside", "owner's memory"))
            text = self.short(repo, tid)
            self.assertIn("- NOT in the repository (recorded by owner): owner's memory.", text)
            self.assertNotIn("- In the repository (names only", text)
            self.assertIn("(none)", ok(self.cli(repo, "rules", "show")))
            self.assertEqual(self.cli(repo, "rules", "set", "--outside", "x" * 301).returncode, 2)

    def test_a_rules_file_written_by_1_3_0_without_outside_still_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            from agentledger.store import RULES_FILE, ensure_store, resolve_store_dir

            store = resolve_store_dir(str(repo), None)
            ensure_store(store)
            (Path(store) / RULES_FILE).write_text(json.dumps({"names": ["AGENTS.md"], "set_at": "2026-12-09T00:00:00+00:00", "set_by": "owner"}), encoding="utf-8")
            self.assertIn("AGENTS.md", ok(self.cli(repo, "rules", "show")))
            text = self.short(repo, tid)
            self.assertIn("- In the repository (names only, recorded by owner): AGENTS.md.", text)
            self.assertNotIn("NOT in the repository", text)

    def test_verdict_count_is_shown_in_state_and_a_repeat_in_the_timeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            for _ in range(2):
                ok(self.cli(repo, "task", "verdict", tid, "--verdict", "accepted", "--reviewer", "technical-lead", "--note", "Reviewed the diff."))
            text = self.short(repo, tid)
            self.assertIn("- Verdicts recorded: 2 (only the latest is shown above", text)
            self.assertIn("REPEAT of the ", text)
            self.assertIn("- note: Reviewed the diff.", text)

    def test_failed_runs_appear_in_the_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            fail = ["python", "-c", "import sys; sys.exit(2)"]
            self.assertEqual(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", *fail]).returncode, 2)
            ok(run_cli(["run", tid, "--repo", str(repo), "--actor", "codex", "--", "python", "-c", "print(1)"]))
            text = self.short(repo, tid)
            self.assertIn("- Command runs that did not succeed: 1 of 2", text)
            self.assertIn("run-0001 exit 2: python -c import sys; sys.exit(2); no later run of the same command exited 0", text)

    def test_scope_and_check_warnings_show_only_when_nothing_was_declared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            bare = self.make_task(repo)
            text = self.short(repo, bare)
            self.assertIn("WARNING: no allowed or excluded paths were declared", text)
            self.assertIn("WARNING: no required checks were declared", text)
            declared = json.loads(ok(self.cli(repo, "task", "new", "--title", "d", "--objective", "o", "--allowed", "src/", "--check", "python -c print(1)", "--json")))["task_id"]
            text = self.short(repo, declared)
            self.assertNotIn("WARNING: no allowed", text)
            self.assertNotIn("WARNING: no required checks", text)

    def test_review_notes_are_counted_and_their_first_line_is_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            ok(self.cli(repo, "task", "note", tid, "--kind", "review", "--stdin", stdin=b"Found a state-reset bug in the diff.\nMore.\n"))
            text = self.short(repo, tid)
            self.assertIn("- Review notes: 1", text)
            self.assertIn("note-0001.md [review] by owner: Found a state-reset bug in the diff.", text)
            self.assertIn("- Decision notes: 0", text)

    def test_a_closed_task_without_a_decision_note_gets_the_hint_until_one_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            ok(self.cli(repo, "task", "close", tid, "--as", "abandoned", "--note", "dropped"))
            hint = "No CI result and no decision note are recorded for this task."
            self.assertIn(hint, self.short(repo, tid))
            ok(self.cli(repo, "task", "note", tid, "--kind", "decision", "--stdin", stdin=b"PR merged, CI green.\n"))
            self.assertNotIn(hint, self.short(repo, tid))
            open_task = self.make_task(repo)
            self.assertNotIn(hint, self.short(repo, open_task))

    def test_identical_diffs_are_counted_as_distinct_and_the_repeat_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_repo(Path(tmp) / "repo")
            tid = self.make_task(repo)
            (repo / "new.txt").write_text("x\n", encoding="utf-8")
            self.assertEqual(run_cli(["diff", tid, "--repo", str(repo)]).returncode, 0)
            self.assertEqual(run_cli(["diff", tid, "--repo", str(repo)]).returncode, 0)
            text = self.short(repo, tid)
            self.assertIn("diffs 2 (1 distinct)", text)
            self.assertIn("(diff 2 is identical to diff 1)", text)


if __name__ == "__main__":
    unittest.main()
